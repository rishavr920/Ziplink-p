from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Load configuration from .env file if available
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    MONGO_URI: str
    REDIS_URL: str = "redis://127.0.0.1:6379"
    BASE_URL: str = "http://localhost"
    PORT: int = 3000
    WORKER_ID: int = 0
    NODE_ENV: str = "development"

    # AI settings (Ollama and ChromaDB)
    OLLAMA_HOST: str = "http://host.docker.internal:11434"
    OLLAMA_MODEL: str = "phi3"
    CHROMADB_DIR: str = "./chroma_db"

settings = Settings()
