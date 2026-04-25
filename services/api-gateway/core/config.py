"""
Configuration settings for the API Gateway
"""
from pydantic_settings import BaseSettings
from typing import List, Optional


class Settings(BaseSettings):
    # Application
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    ALLOWED_HOSTS: List[str] = ["*"]

    # PostgreSQL
    DATABASE_URL: str

    # Redis
    REDIS_URL: str
    REDIS_MAX_CONNECTIONS: int = 20

    # Qdrant
    QDRANT_URL: str = "http://qdrant:6333"
    QDRANT_API_KEY: Optional[str] = None

    # Neo4j
    NEO4J_URL: str = "bolt://neo4j:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "sira_dev_password"
    NEO4J_MAX_CONNECTION_POOL_SIZE: int = 50

    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 30

    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60  # seconds

    # Service URLs
    SCRAPER_SERVICE_URL: str = "http://scraper-service:8001"
    PARSER_SERVICE_URL: str = "http://parser-service:8002"
    EMBEDDINGS_SERVICE_URL: str = "http://embeddings-service:8003"
    RANKING_SERVICE_URL: str = "http://ranking-engine:8004"
    GAP_ANALYZER_URL: str = "http://gap-analyzer:8005"
    DIALOGUE_SERVICE_URL: str = "http://dialogue-agent:8006"
    REPORTS_SERVICE_URL: str = "http://report-generator:8007"
    USER_PROFILE_URL: str = "http://user-profile:8008"

    model_config = {
        "env_file": ".env",
        "extra": "ignore",
    }


settings = Settings()