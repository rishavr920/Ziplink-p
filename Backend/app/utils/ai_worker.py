import json
import asyncio
import httpx
from bs4 import BeautifulSoup
from sentence_transformers import SentenceTransformer
from loguru import logger

from app.config import settings
from app.models.url import Url

# Initialize the sentence transformer model globally
# It will download and cache the 120MB 'all-MiniLM-L6-v2' model on first launch
logger.info("Loading local SentenceTransformer model (all-MiniLM-L6-v2)...")
embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
logger.info("SentenceTransformer model loaded successfully.")

# Prompt template asking the LLM to output clean JSON structure
PROMPT_TEMPLATE = """
You are an AI assistant that analyzes webpage content.
Given the webpage Title, Description, and clean Page Content, perform two tasks:
1. Generate a concise 2-3 sentence summary explaining what the page is about.
2. Generate a list of 3-5 lowercase keyword tags representing the main topics.

If the Page Content is very brief, placeholder, or unavailable, use your general knowledge about the entity or topic mentioned in the Webpage Title to generate a helpful, descriptive summary of what the site is about (e.g. if the title refers to a specific place, business, or tool). Do NOT output messages like "Unable to summarize" or "Content not available".

Output the results strictly as a JSON object with this exact format:
{{
  "summary": "Your 2-3 sentence summary here",
  "tags": ["tag1", "tag2", "tag3"]
}}

Webpage Title: {title}
Webpage Description: {description}
Webpage Content:
{content}
"""

async def scrape_webpage(url: str) -> tuple[str, str, str]:
    """
    Asynchronously scrape a web page's title, description, and primary text content.
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        # Disable SSL verification (verify=False) to bypass certificate validation issues
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers, verify=False) as client:
            response = await client.get(url)
            if response.status_code != 200:
                logger.warning(f"Failed to scrape webpage {url}: status code {response.status_code}")
                return "Unknown Webpage", "", ""
            
            # Parse HTML
            soup = BeautifulSoup(response.text, "lxml")
            
            # 1. Title
            title = soup.title.string.strip() if soup.title else "Unknown Webpage"
            
            # 2. Description
            description = ""
            desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
            if desc_tag and desc_tag.get("content"):
                description = desc_tag.get("content").strip()
                
            # 3. Clean page text (paragraphs only, capped to avoid context length overflow)
            paragraphs = [p.get_text().strip() for p in soup.find_all("p") if p.get_text()]
            content = " ".join(paragraphs)[:1500]  # Cap at 1500 characters
            
            return title, description, content
            
    except Exception as err:
        logger.error(f"Web scraper error for {url}: {err}")
        return "Unknown Webpage", "", ""

async def query_ollama_llm(title: str, description: str, content: str) -> tuple[str, list[str]]:
    """
    Query the local Ollama instance to generate a summary and tags in structured JSON.
    """
    prompt = PROMPT_TEMPLATE.format(title=title, description=description, content=content)
    
    url = f"{settings.OLLAMA_HOST}/api/generate"
    payload = {
        "model": settings.OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json"  # Enforce JSON mode in Ollama
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, json=payload)
            if response.status_code != 200:
                logger.error(f"Ollama server returned error code {response.status_code}")
                return "Failed to generate summary.", []
                
            response_json = response.json()
            response_text = response_json.get("response", "{}")
            
            # Parse the structured JSON output from LLM
            data = json.loads(response_text)
            summary = data.get("summary", "Summary generation failed.")
            tags = [t.lower().strip() for t in data.get("tags", [])]
            return summary, tags
            
    except Exception as err:
        logger.error(f"Failed to query Ollama LLM: {err}")
        return "Failed to generate AI summary.", []

async def process_url_ai(code: str, original_url: str):
    """
    Complete background worker task:
    1. Scrape webpage.
    2. Summarize via Ollama.
    3. Generate vector embeddings in thread pool.
    4. Store in ChromaDB.
    5. Update MongoDB status.
    """
    from app.database import get_chroma_collection
    chroma_collection = get_chroma_collection()

    logger.info(f"AI Worker started for short code: {code} | URL: {original_url}")
    
    # Update MongoDB status to 'processing'
    url_doc = await Url.find_one(Url.shortCode == code)
    if not url_doc:
        logger.error(f"URL document not found in DB for code {code}")
        return
        
    url_doc.aiStatus = "processing"
    await url_doc.save()
    
    try:
        # Step 1: Scrape page content
        title, description, content = await scrape_webpage(original_url)
        if not content or len(content.strip()) < 100:
            if title and title != "Unknown Webpage":
                content = f"No readable body content was found. This webpage is titled '{title}' and is described as '{description or 'not described'}'. Use this information to describe the site."
            else:
                content = "No readable webpage content found."
            
        # Step 2: Query LLM (Ollama)
        summary, tags = await query_ollama_llm(title, description, content)
        
        # Step 3: Compute Vector Embeddings (CPU-heavy, run in thread pool to prevent blocking)
        # Summary vector is generated; fall back to title if summary generation failed
        embedding_text = summary if len(summary) > 20 else title
        embedding_vector = await asyncio.to_thread(embedding_model.encode, embedding_text)
        
        # Step 4: Index into ChromaDB
        if chroma_collection:
            # Add to local vector database
            chroma_collection.add(
                ids=[code],
                embeddings=[embedding_vector.tolist()],
                metadatas=[{
                    "originalUrl": original_url,
                    "shortCode": code,
                    "title": title
                }],
                documents=[embedding_text]
            )
            logger.info(f"Vector embedding successfully stored in ChromaDB for: {code}")
        else:
            logger.warning("ChromaDB collection is not initialized. Vector indexing skipped.")
            
        # Step 5: Update Beanie MongoDB document
        url_doc.summary = summary
        url_doc.tags = tags
        url_doc.aiStatus = "completed"
        await url_doc.update_timestamp()
        await url_doc.save()
        
        logger.info(f"AI Worker finished successfully for short code: {code}")
        
    except Exception as err:
        logger.error(f"AI Worker pipeline failed for {code}: {err}")
        url_doc.aiStatus = "failed"
        await url_doc.save()
