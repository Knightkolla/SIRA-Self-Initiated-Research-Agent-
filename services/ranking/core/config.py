"""
Configuration settings for the Ranking Engine Service
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Application
    SERVICE_NAME: str = "ranking-engine"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://sira:sira@postgres:5432/sira"

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"
    CACHE_TTL: int = 3600  # 1 hour

    # Model storage
    MODEL_PATH: str = "/tmp/ranking_model.json"
    MLFLOW_TRACKING_URI: str = "http://mlflow:5000"
    MLFLOW_EXPERIMENT: str = "ranking-engine"

    # A/B testing
    AB_TEST_ENABLED: bool = True
    AB_TEST_SPLIT: float = 0.5  # fraction assigned to variant B (XGBoost)

    # Ranking parameters
    RECENCY_DECAY_DAYS: float = 365.0  # half-life for recency score
    DEFAULT_VENUE_PRESTIGE: float = 0.5

    # Feedback storage
    FEEDBACK_STORE_PATH: str = "/tmp/ranking_feedback.json"

    class Config:
        env_file = ".env"


settings = Settings()
