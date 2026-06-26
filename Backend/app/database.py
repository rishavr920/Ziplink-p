from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
import redis.asyncio as aioredis
import chromadb
from app.config import settings
from app.utils.logger import logger

# Global clients
mongo_client: Optional[AsyncIOMotorClient] = None
redis_client: Optional[aioredis.Redis] = None
chroma_client: Optional[chromadb.PersistentClient] = None

def get_chroma_collection():
    """
    Returns a fresh ChromaDB collection reference to force SQLite connection reload.
    Ensures container node vector DB synchronization.
    """
    client = chromadb.PersistentClient(path=settings.CHROMADB_DIR)
    return client.get_or_create_collection(name="urls")

async def init_db():
    """
    Initialize database connections.
    Connects to MongoDB (registers Beanie models) and Redis client.
    """
    global mongo_client, redis_client, chroma_client
    
    # 1. Connect and initialize MongoDB/Beanie
    try:
        logger.info("Connecting to MongoDB...")
        mongo_client = AsyncIOMotorClient(settings.MONGO_URI)
        
        # Import models locally to prevent circular dependencies
        from app.models.url import Url
        
        # Monkey-patch append_metadata on AsyncIOMotorClient to bypass Beanie/Motor wrapper bug
        if not hasattr(AsyncIOMotorClient, "append_metadata"):
            AsyncIOMotorClient.append_metadata = lambda self, *args, **kwargs: None

        # Dynamically retrieve DB name from URI (fallback to default 'ziplink' if not specified)
        db_name = mongo_client.get_default_database().name or "ziplink"
        
        await init_beanie(database=mongo_client[db_name], document_models=[Url])
        logger.info(f"MongoDB connected to database '{db_name}'. Beanie ODM initialized.")
    except Exception as err:
        logger.critical(f"MongoDB connection failed: {err}")
        raise err

    # 2. Connect to Redis
    try:
        logger.info("Connecting to Redis...")
        redis_client = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,  # Decode binary responses to Python strings automatically
            max_connections=20
        )
        # Verify connection works
        await redis_client.ping()
        logger.info("Redis connection established successfully.")
    except Exception as err:
        logger.critical(f"Redis connection failed: {err}")
        raise err

    # 3. Initialize ChromaDB
    try:
        logger.info("Connecting to ChromaDB...")
        chroma_client = chromadb.PersistentClient(path=settings.CHROMADB_DIR)
        chroma_client.get_or_create_collection(name="urls")
        logger.info("ChromaDB persistent collection initialized successfully.")
    except Exception as err:
        logger.critical(f"ChromaDB connection failed: {err}")
        raise err

async def close_db():
    """
    Teardown connections gracefully on app shutdown.
    """
    global mongo_client, redis_client, chroma_client
    if mongo_client:
        mongo_client.close()
        logger.info("MongoDB client connection closed.")
    if redis_client:
        await redis_client.close()
        logger.info("Redis connection pool closed.")
    if chroma_client:
        chroma_client = None
        logger.info("ChromaDB client connection cleared.")
