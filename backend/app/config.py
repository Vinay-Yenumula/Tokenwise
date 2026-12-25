"""Application settings loaded from environment variables."""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(
        default="postgresql+psycopg://tokenwise:tokenwise@localhost:5432/tokenwise",
        alias="DATABASE_URL",
    )
    billing_month: str = Field(default="2026-11", alias="BILLING_MONTH")
    platform_fee_usd: Decimal = Field(default=Decimal("1200.00"), alias="PLATFORM_FEE_USD")
    days_in_month: int = Field(default=30, alias="DAYS_IN_MONTH")
    cors_origins: str = Field(default="*", alias="CORS_ORIGINS")
    sample_data_dir: str = Field(default="/data", alias="SAMPLE_DATA_DIR")


@lru_cache
def get_settings() -> Settings:
    return Settings()
