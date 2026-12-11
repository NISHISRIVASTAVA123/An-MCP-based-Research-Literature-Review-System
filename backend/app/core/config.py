"""Application Configuration Module.

Loads configuration from environment variables or .env file with sensible defaults
for academic research environments.
"""

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with type-checked validation."""

    APP_NAME: str = "MCP Academic Literature Review & Research Gap Assessment"
    APP_VERSION: str = "1.0.0-phase1"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # Persistence
    DATABASE_URL: str = "sqlite:///./literature_review.db"

    # Academic Provider Settings
    POLITE_EMAIL: str = "academic.researcher@example.edu"
    SEMANTIC_SCHOLAR_API_KEY: str = ""
    PROVIDER_TIMEOUT_SECONDS: float = 15.0
    MAX_RETRIES: int = 2
    DEFAULT_MAX_PAPERS: int = 25

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Phase 9 Extension: Optional Live LLM Baseline Evaluation Settings
    LLM_ENABLED: bool = False
    LLM_PROVIDER: str = ""
    LLM_MODEL: str = ""
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""

    LLM_TIMEOUT_SECONDS: float = 60.0
    LLM_MAX_RETRIES: int = 2
    LLM_MAX_CONCURRENT_REQUESTS: int = 1

    LLM_TEMPERATURE: float = 0.0
    LLM_MAX_OUTPUT_TOKENS: int = 1200

    LLM_MAX_REQUESTS_PER_MINUTE: int = 5
    LLM_MAX_REQUESTS_PER_EXPERIMENT: int = 50
    LLM_MAX_REQUESTS_PER_DAY: int = 50

    LLM_MAX_INPUT_TOKENS_PER_REQUEST: int = 12000
    LLM_MAX_TOTAL_TOKENS_PER_EXPERIMENT: int = 300000

    LLM_ALLOW_PAID_USAGE: bool = False
    LLM_ENABLE_CACHE: bool = True
    LLM_EXPERIMENT_DEFAULT_REPETITIONS: int = 1
    LLM_QUOTA_STATE_PATH: str = "./llm_quota_state.json"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

