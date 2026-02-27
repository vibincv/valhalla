"""
Configuration management for ERP Plugin
"""

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Flat settings — reads directly from environment variables."""
    model_config = SettingsConfigDict(case_sensitive=False)

    # ── PostgreSQL ────────────────────────────────────────────────────────────
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_database: str = "erp_db"
    postgres_user: str = "erp_user"
    postgres_password: str = "erp_password"

    # ── MongoDB (audit log — GraphHopper pattern) ─────────────────────────────
    mongo_host: str = "mongo-erp"
    mongo_port: int = 27017
    mongo_db: str = "erp_audit"

    # ── Redis L2 Cache (GraphHopper 3-tier pattern) ───────────────────────────
    redis_enabled: bool = False
    redis_host: str = "redis-erp"
    redis_port: int = 6379
    redis_db: int = 0
    redis_timeout: int = 5

    # ── LTA DataMall ─────────────────────────────────────────────────────────
    lta_api_key: Optional[str] = None
    lta_base_url: str = "https://datamall2.mytransport.sg/ltaodataservice"
    lta_timeout: int = 30
    lta_sync_enabled: bool = False  # Enable scheduled LTA ERP rates sync

    # ── Plugin metadata ───────────────────────────────────────────────────────
    plugin_name: str = "erp"
    plugin_version: str = "1.0.0"
    plugin_description: str = "Singapore ERP (Electronic Road Pricing) toll calculation plugin"
    plugin_api_host: str = "0.0.0.0"
    plugin_api_port: int = 8000
    log_level: str = "INFO"

    # ── Toll calculation settings ─────────────────────────────────────────────
    toll_duplicate_threshold_minutes: int = 5

    @property
    def db_connection_string(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_database}"
        )


# Singleton settings instance
settings = Settings()
