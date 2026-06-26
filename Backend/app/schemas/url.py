from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime

class UrlShortenRequest(BaseModel):
    longUrl: str
    password: Optional[str] = Field(None, min_length=4, max_length=100)
    isOneTime: Optional[bool] = False
    expiryHours: Optional[int] = Field(None, ge=1, le=8760)

    @validator('longUrl')
    def validate_long_url(cls, value: str) -> str:
        """Ensure URL scheme is http or https."""
        cleaned = value.strip()
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("Please provide a valid URL starting with http:// or https://")
        return cleaned

class UrlShortenResponse(BaseModel):
    originalUrl: str
    shortUrl: str
    shortCode: str
    qrCode: Optional[str] = None
    expiresAt: Optional[datetime] = None
    isPasswordProtected: bool
    isOneTime: bool
    message: Optional[str] = None

class PasswordVerifyRequest(BaseModel):
    password: str

class PasswordVerifyResponse(BaseModel):
    success: bool
    originalUrl: str
    isOneTime: bool
