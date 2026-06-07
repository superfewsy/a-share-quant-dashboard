from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AshareScore｜A股数据评分看板"
    app_description: str = "专业 A股数据评分与量化指标看板，仅提供数据展示、指标计算和数值参考，不构成投资建议。"
    app_env: str = "local"
    app_debug: bool = True
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = [
        "https://asharescore.cn",
        "https://www.asharescore.cn",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ]

    database_url: str = Field(
        default="postgresql+psycopg://ashare:ashare_password@localhost:5432/ashare_ai"
    )
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    redeem_max_failures: int = 5
    redeem_lock_hours: int = 24
    free_daily_search_limit: int = 3
    free_watchlist_limit: int = 3

    tushare_token: str = ""
    tushare_timeout_seconds: int = 30

    jwt_secret_key: str = "change-this-to-a-long-random-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    admin_secret: str = "change-this-before-production"
    admin_email: str = ""
    admin_username: str = ""
    admin_password: str = ""
    recharge_code_secret: str = "change-this-to-a-different-long-random-secret"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
