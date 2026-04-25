"""
Configuration settings for the Parser Service
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Application
    SERVICE_NAME: str = "parser-service"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://sira:sira_dev_password@postgres:5432/sira"
    
    # GROBID
    GROBID_URL: str = "http://grobid:8070"
    GROBID_TIMEOUT: int = 60  # seconds
    
    # MinIO
    MINIO_URL: str = "http://minio:9000"
    MINIO_ACCESS_KEY: str = "sira"
    MINIO_SECRET_KEY: str = "sira_dev_password"
    MINIO_BUCKET_PDFS: str = "papers-pdf"
    MINIO_BUCKET_PARSED: str = "papers-parsed"
    
    class Config:
        env_file = ".env"


settings = Settings()
