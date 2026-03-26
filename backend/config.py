"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # RunDeck
    rundeck_url: str = "http://localhost:4440"
    rundeck_api_token: str = ""
    rundeck_api_version: int = 44

    # Database
    database_url: str = "sqlite+aiosqlite:///./rundeck_agent.db"

    # LLM (for Agno Agent)
    llm_provider: str = "openai"   # openai / anthropic / google
    llm_model: str = "gpt-4o"
    openai_api_key: Optional[str] = None

    # WeChat Work
    wechat_webhook_url: Optional[str] = None

    # Email / SMTP
    smtp_host: Optional[str] = None
    smtp_port: int = 465
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    email_recipients: Optional[str] = None  # comma separated

    # Daily Report
    daily_report_hour: int = 21
    daily_report_minute: int = 0

    # CORS
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
