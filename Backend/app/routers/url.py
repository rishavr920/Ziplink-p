from fastapi import APIRouter, Depends, Request, BackgroundTasks, status, HTTPException
from fastapi.responses import RedirectResponse
from app.schemas.url import UrlShortenRequest, UrlShortenResponse, PasswordVerifyRequest
from app.middleware.rate_limiter import limiter
from app.controllers import url as url_controller

router = APIRouter()

@router.post("/api/shorten", response_model=UrlShortenResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(limiter)])
async def shorten(payload: UrlShortenRequest, background_tasks: BackgroundTasks):
    """
    Shorten a URL with validation and sliding-window rate limiting.
    """
    return await url_controller.shorten_url(payload, background_tasks)

@router.get("/api/redirect/{code}", dependencies=[Depends(limiter)])
async def get_redirect_info(code: str, background_tasks: BackgroundTasks):
    """
    Retrieve redirection info (used by SPA frontend to resolve short URLs).
    Increments clicks asynchronously on success.
    """
    result = await url_controller.resolve_url(code, is_info_api=True)
    if "url" in result:
        background_tasks.add_task(url_controller.increment_click_background, code)
    return result

@router.post("/api/verify-password/{code}", dependencies=[Depends(limiter)])
async def verify_password(code: str, payload: PasswordVerifyRequest, request: Request):
    """
    Verify password for a password-protected short URL.
    """
    client_ip = request.client.host if request.client else "unknown"
    return await url_controller.verify_url_password(code, payload.password, client_ip)

@router.get("/{code}")
async def redirect_browser(code: str, background_tasks: BackgroundTasks):
    """
    Direct browser redirection endpoint (returns HTTP 302 Redirect).
    """
    result = await url_controller.resolve_url(code, is_info_api=False)
    if "url" in result:
        background_tasks.add_task(url_controller.increment_click_background, code)
        return RedirectResponse(url=result["url"])
    
    # Fallback response (failsafe)
    return result

@router.get("/api/search", dependencies=[Depends(limiter)])
async def search_semantically(q: str):
    """
    Semantically search shortened URLs based on their AI summaries.
    """
    if not q.strip():
        return []
    return await url_controller.semantic_search_urls(q)

@router.get("/api/url/{code}/summary", dependencies=[Depends(limiter)])
async def get_url_ai_summary(code: str):
    """
    Retrieve the AI summarization status, summary text, and tags for a given short code.
    """
    url_doc = await url_controller.Url.find_one(url_controller.Url.shortCode == code)
    if not url_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shortened URL not found"
        )
    return {
        "shortCode": url_doc.shortCode,
        "aiStatus": url_doc.aiStatus,
        "summary": url_doc.summary,
        "tags": url_doc.tags
    }
