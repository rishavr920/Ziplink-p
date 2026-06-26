from datetime import datetime
from typing import Optional
from beanie import Document, Indexed
from pydantic import Field
from pymongo import IndexModel, ASCENDING

class Url(Document):
    originalUrl: str
    shortCode: Indexed(str, unique=True)
    password: Optional[str] = None
    isOneTime: bool = False
    expiresAt: Optional[datetime] = None
    clicks: int = 0
    qrCode: Optional[str] = None
    summary: Optional[str] = None
    tags: list[str] = []
    aiStatus: str = "pending"  # pending, processing, completed, failed
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "urls"  # Mongoose pluralizes model 'Url' to 'urls'
        indexes = [
            # Match the sparse, unique compound index from mongoose
            IndexModel(
                [
                    ("originalUrl", ASCENDING),
                    ("isOneTime", ASCENDING),
                    ("password", ASCENDING)
                ],
                unique=True,
                sparse=True,
                name="originalUrl_1_isOneTime_1_password_1"
            )
        ]

    async def update_timestamp(self):
        """Update the updatedAt field before saving updates."""
        self.updatedAt = datetime.utcnow()
