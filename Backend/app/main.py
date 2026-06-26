from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger

from app.database import init_db, close_db
from app.routers.url import router as url_router
from app.config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages client connection pooling lifecycles using modern ASGI lifespan standard.
    """
    logger.info("Initializing application services...")
    await init_db()
    yield
    logger.info("Tearing down application services...")
    await close_db()

app = FastAPI(
    title="ZipLink-S Distributed URL Shortener Backend",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS Middleware (enables Frontend requests to pass through browser sandboxes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to specific origins in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Custom exception handler to re-format FastAPI 422 Validation Errors into HTTP 400.
    Replicates the format returned by Joi validation in the original JS backend.
    """
    details = []
    for error in exc.errors():
        # Get path (e.g. body.longUrl -> longUrl)
        path = ".".join(str(loc) for loc in error["loc"][1:])
        msg = error["msg"]
        details.append(f"{path}: {msg}" if path else msg)

    logger.warning(f"Request validation failed: {details}")

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "Validation failed",
            "details": details
        }
    )

# Register endpoints router
app.include_router(url_router)

@app.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    """Simple API health probe endpoint."""
    return {"status": "healthy", "service": "ziplink-backend"}
