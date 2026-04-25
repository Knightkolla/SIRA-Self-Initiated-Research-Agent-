"""
Configuration settings for the Scraper Service
"""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    """Application settings"""
    
    # Service Info
    SERVICE_NAME: str = "scraper-service"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # Database
    DATABASE_URL: str = "postgresql://sira:sira_dev_password@postgres:5432/sira"
    
    # Redis
    REDIS_URL: str = "redis://redis:6379"
    CELERY_BROKER_URL: str = "redis://redis:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/2"
    
    # ArXiv Settings
    ARXIV_RATE_LIMIT_SECONDS: int = 3  # ArXiv recommends 3 seconds between requests
    ARXIV_MAX_RESULTS: int = 100
    
    # Semantic Scholar Settings
    SEMANTIC_SCHOLAR_API_URL: str = "https://api.semanticscholar.org/graph/v1"
    SEMANTIC_SCHOLAR_RATE_LIMIT_SECONDS: int = 1  # 1 request per second for free tier
    SEMANTIC_SCHOLAR_MAX_RESULTS: int = 100

    # PubMed E-utilities Settings
    PUBMED_RATE_LIMIT_SECONDS: float = 0.4  # ~3 req/s without API key
    PUBMED_MAX_RESULTS: int = 200

    # OpenReview Settings
    OPENREVIEW_RATE_LIMIT_SECONDS: float = 1.0
    OPENREVIEW_MAX_RESULTS: int = 200

    
    # Retry Settings
    MAX_RETRIES: int = 3
    RETRY_WAIT_SECONDS: int = 2
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


settings = Settings()
