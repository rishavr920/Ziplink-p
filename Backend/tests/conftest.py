import pytest
import os
import asyncio
from httpx import AsyncClient

# Inject test environment variables before app loads
os.environ["MONGO_URI"] = os.environ.get("MONGO_URI", "mongodb://localhost:27017/ziplink_test")
os.environ["REDIS_URL"] = os.environ.get("REDIS_URL", "redis://localhost:6379/1")  # Use DB index 1 for testing
os.environ["NODE_ENV"] = "test"

from app.main import app
from app.database import init_db, close_db
from app.models.url import Url

@pytest.fixture(scope="session")
def event_loop():
    """Create session-wide event loop for running async tests."""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session", autouse=True)
async def setup_db_connections(event_loop):
    """
    Establish database and redis connections for the duration of the test suite.
    Cleans up the database before and after runs.
    """
    try:
        await init_db()
    except Exception as err:
        pytest.skip(f"Skipping integration tests: Database server not reachable: {err}")
        return

    # Clear database collection before tests start
    await Url.delete_all()
    
    yield
    
    # Teardown: clear collections and shut down pools
    await Url.delete_all()
    await close_db()

@pytest.fixture
async def client():
    """Provides an asynchronous HTTP client pointing to the FastAPI application."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
