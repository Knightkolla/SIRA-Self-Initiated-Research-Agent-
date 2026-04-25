"""
Configuration settings for the Embeddings Service
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Application
    SERVICE_NAME: str = "embeddings-service"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Model settings
    DEFAULT_MODEL: str = "scibert"
    BATCH_SIZE: int = 32
    MAX_TEXT_LENGTH: int = 512

    # Device: "cuda", "mps", or "cpu"
    DEVICE: str = "cpu"

    # Qdrant
    QDRANT_URL: str = "http://qdrant:6333"
    QDRANT_COLLECTION: str = "papers"

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"
    CACHE_TTL: int = 86400  # 24 hours

    # Model registry: name -> HuggingFace model ID
    SCIBERT_MODEL_ID: str = "allenai/scibert_scivocab_uncased"
    BGE_MODEL_ID: str = "BAAI/bge-base-en-v1.5"
    SBERT_MODEL_ID: str = "sentence-transformers/all-MiniLM-L6-v2"

    class Config:
        env_file = ".env"


settings = Settings()
