import json
import io
import base64
import asyncio
from datetime import datetime, timedelta
import bcrypt
import qrcode
from fastapi import HTTPException, status, BackgroundTasks
from loguru import logger
from pymongo.errors import DuplicateKeyError

from app.models.url import Url
from app.schemas.url import UrlShortenRequest, UrlShortenResponse
from app.utils.snowflake import generate_id
from app.utils.base62 import encode
from app.config import settings
from app.utils.ai_worker import process_url_ai

async def increment_click_background(code: str):
    """Background task to increment click count in DB."""
    try:
        url = await Url.find_one(Url.shortCode == code)
        if url:
            url.clicks += 1
            await url.update_timestamp()
            await url.save()
    except Exception as err:
        logger.error(f"Failed to increment click count in background: {err}")

async def shorten_url(payload: UrlShortenRequest, background_tasks: BackgroundTasks) -> UrlShortenResponse:
    from app.database import redis_client

    long_url = payload.longUrl
    password = payload.password
    is_one_time = payload.isOneTime or False
    expiry_hours = payload.expiryHours

    # 1. Pre-check: Return existing non-one-time, non-password protected short URL
    if not is_one_time and not password:
        existing = await Url.find_one(
            Url.originalUrl == long_url,
            Url.isOneTime == False,
            Url.password == None
        )
        if existing:
            short_url = f"{settings.BASE_URL}/{existing.shortCode}"
            return UrlShortenResponse(
                originalUrl=existing.originalUrl,
                shortUrl=short_url,
                shortCode=existing.shortCode,
                qrCode=existing.qrCode,
                expiresAt=existing.expiresAt,
                isPasswordProtected=False,
                isOneTime=False,
                message="Existing short link returned"
            )

    try:
        # 2. Get unique 64-bit ID and convert it to Base62 shortcode
        snowflake_id = generate_id()
        short_code = encode(snowflake_id)
        short_url = f"{settings.BASE_URL}/{short_code}"

        # 3. Generate base64 QR Code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(short_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffered = io.BytesIO()
        img.save(buffered, format="PNG")
        qr_base64 = f"data:image/png;base64,{base64.b64encode(buffered.getvalue()).decode('utf-8')}"

        # 4. Hash password if provided
        hashed_password = None
        if password:
            hashed_password = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

        # 5. Expiration time
        expires_at = None
        if expiry_hours:
            expires_at = datetime.utcnow() + timedelta(hours=expiry_hours)

        # 6. Save Url document in MongoDB
        new_url = Url(
            originalUrl=long_url,
            shortCode=short_code,
            password=hashed_password,
            isOneTime=is_one_time,
            qrCode=qr_base64,
            expiresAt=expires_at
        )
        await new_url.create()

        # 6.5. Trigger background scraping & AI summary task
        background_tasks.add_task(process_url_ai, short_code, long_url)

        # 7. Cache in Redis (if no password and not one-time)
        if not password and not is_one_time and redis_client:
            ttl = expiry_hours * 3600 if expiry_hours else 3600
            cache_payload = {
                "url": long_url,
                "isOneTime": False
            }
            await redis_client.set(short_code, json.dumps(cache_payload), ex=ttl)

        logger.info(f"URL shortened successfully: {short_code}")
        
        return UrlShortenResponse(
            originalUrl=new_url.originalUrl,
            shortUrl=short_url,
            shortCode=new_url.shortCode,
            qrCode=new_url.qrCode,
            expiresAt=new_url.expiresAt,
            isPasswordProtected=bool(password),
            isOneTime=new_url.isOneTime
        )

    except Exception as err:
        # Handle duplicate key condition (just in case of Snowflake index conflicts)
        if isinstance(err, DuplicateKeyError):
            existing_url = await Url.find_one(
                Url.originalUrl == long_url,
                Url.isOneTime == is_one_time,
                Url.password == None
            )
            if existing_url:
                short_url = f"{settings.BASE_URL}/{existing_url.shortCode}"
                return UrlShortenResponse(
                    originalUrl=existing_url.originalUrl,
                    shortUrl=short_url,
                    shortCode=existing_url.shortCode,
                    qrCode=existing_url.qrCode,
                    expiresAt=existing_url.expiresAt,
                    isPasswordProtected=False,
                    isOneTime=existing_url.isOneTime,
                    message="Existing short link retrieved"
                )
        
        logger.error(f"Shorten URL execution failure: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to shorten URL."
        )

async def resolve_url(code: str, is_info_api: bool = False):
    """
    Resolve shortened URL code.
    This logic handles caching checks, redirects, and password protection triggers.
    """
    from app.database import redis_client

    # 1. Try Redis cache (only works for non-password protected links)
    if redis_client:
        cached = await redis_client.get(code)
        if cached:
            cached_data = json.loads(cached)
            return {"redirect": True, "url": cached_data["url"]}

    # 2. Database query
    url = await Url.find_one(Url.shortCode == code)
    if not url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This shortened link does not exist or has been deleted."
        )

    # 3. Expiration checks
    if url.expiresAt and datetime.utcnow() > url.expiresAt:
        await url.delete()
        if redis_client:
            await redis_client.delete(code)
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This shortened link has expired."
        )

    # 4. Password Protection check
    if url.password:
        if is_info_api:
            # Info API returns requiresPassword: true JSON
            return {"requiresPassword": True, "shortCode": code}
        else:
            # Main Redirect API throws HTTP 403 to trigger password prompt on frontend
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This link requires a password to access."
            )

    # 5. One time redirects
    if url.isOneTime:
        await url.delete()
        if redis_client:
            await redis_client.delete(code)
    else:
        # Write-through cache (only if not one-time)
        if redis_client:
            ttl = 3600
            if url.expiresAt:
                remaining = int((url.expiresAt - datetime.utcnow()).total_seconds())
                ttl = min(remaining, 3600)
            if ttl > 5:
                cache_payload = {"url": url.originalUrl, "isOneTime": False}
                await redis_client.set(code, json.dumps(cache_payload), ex=ttl)

    return {"redirect": True, "url": url.originalUrl}

async def verify_url_password(code: str, password_attempt: str, client_ip: str):
    """
    Validate password for protected links, incorporating brute force protection.
    """
    from app.database import redis_client

    # 1. Custom rate limiting for password attempts (5 attempts per min per IP)
    if redis_client:
        attempts_key = f"pw_attempts:{code}:{client_ip}"
        attempts = await redis_client.incr(attempts_key)
        if attempts == 1:
            await redis_client.expire(attempts_key, 60)
        if attempts > 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts. Try again later."
            )

    # 2. Lookup database
    url = await Url.find_one(Url.shortCode == code)
    if not url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This shortened link does not exist."
        )

    # 3. Expiry verification
    if url.expiresAt and datetime.utcnow() > url.expiresAt:
        await url.delete()
        if redis_client:
            await redis_client.delete(code)
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This shortened link has expired."
        )

    if not url.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This link is not password protected."
        )

    # 4. Compare passwords using bcrypt
    is_valid = bcrypt.checkpw(password_attempt.encode("utf-8"), url.password.encode("utf-8"))
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The password you entered is incorrect."
        )

    # Password correct: clear block index attempts
    if redis_client:
        await redis_client.delete(attempts_key)

    # 5. One time URL handling
    if url.isOneTime:
        await url.delete()
        if redis_client:
            await redis_client.delete(code)
    else:
        # Increment click count (handled asynchronously on success)
        await increment_click_background(code)

    logger.info(f"Password verification successful for short code: {code}")

    return {
        "success": True,
        "originalUrl": url.originalUrl,
        "isOneTime": url.isOneTime
    }

async def semantic_search_urls(query_text: str):
    """
    Search database semantically by:
    1. Converting search string to vector embedding.
    2. Querying ChromaDB for nearest neighbor matches.
    3. Merging vectors with MongoDB document data.
    """
    from app.database import get_chroma_collection
    chroma_collection = get_chroma_collection()
    from app.utils.ai_worker import embedding_model

    if chroma_collection is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Vector search engine is not initialized."
        )

    try:
        # Generate query vector in thread pool to prevent blocking the async loop
        query_vector = await asyncio.to_thread(embedding_model.encode, query_text)

        # Search ChromaDB for nearest matches
        results = chroma_collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=10
        )

        ids = results.get("ids", [[]])[0]
        distances = results.get("distances", [[]])[0]

        if not ids:
            return []

        # Retrieve documents from MongoDB
        urls = await Url.find({"shortCode": {"$in": ids}}).to_list()

        # Map documents for fast score-ranked lookups
        url_map = {u.shortCode: u for u in urls}
        
        ranked_results = []
        for idx, code in enumerate(ids):
            if code in url_map:
                url_doc = url_map[code]
                distance = distances[idx]
                # Normalize score (L2 distance metric)
                similarity = max(0.0, 1.0 - (distance / 2.0))
                
                original_url = url_doc.originalUrl
                if url_doc.password:
                    original_url = "[PASSWORD PROTECTED]"

                ranked_results.append({
                    "shortCode": url_doc.shortCode,
                    "shortUrl": f"{settings.BASE_URL}/{url_doc.shortCode}",
                    "originalUrl": original_url,
                    "summary": url_doc.summary,
                    "tags": url_doc.tags,
                    "clicks": url_doc.clicks,
                    "isPasswordProtected": bool(url_doc.password),
                    "aiStatus": url_doc.aiStatus,
                    "score": round(float(similarity), 4)
                })
        return sorted(ranked_results, key=lambda x: x["score"], reverse=True)
    except Exception as err:
        logger.error(f"Semantic search logic failure: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute semantic search query."
        )
