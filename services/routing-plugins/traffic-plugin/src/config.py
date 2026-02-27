"""
Traffic Plugin Configuration
"""
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # Plugin
    plugin_name: str = Field("traffic", env="PLUGIN_NAME")
    plugin_version: str = Field("1.0.0", env="PLUGIN_VERSION")
    api_host: str = Field("0.0.0.0", env="API_HOST")
    api_port: int = Field(8000, env="API_PORT")
    log_level: str = Field("INFO", env="LOG_LEVEL")

    # LTA DataMall
    lta_api_key: str = Field(..., env="LTA_API_KEY")
    lta_base_url: str = Field("https://datamall2.mytransport.sg/ltaodataservice", env="LTA_BASE_URL")
    lta_timeout: int = Field(30, env="LTA_TIMEOUT")

    # Redis (L2 Cache)
    redis_host: str = Field("redis-traffic", env="REDIS_HOST")
    redis_port: int = Field(6379, env="REDIS_PORT")
    redis_ttl_seconds: int = Field(300, env="REDIS_TTL_SECONDS")

    # PostgreSQL (Historical Data)
    postgres_host: str = Field("postgres-traffic", env="POSTGRES_HOST")
    postgres_port: int = Field(5432, env="POSTGRES_PORT")
    postgres_database: str = Field("traffic_db", env="POSTGRES_DATABASE")
    postgres_user: str = Field("traffic_user", env="POSTGRES_USER")
    postgres_password: str = Field("traffic_password", env="POSTGRES_PASSWORD")

    # Fetch & detection settings
    fetch_interval_seconds: int = Field(300, env="FETCH_INTERVAL_SECONDS")
    incident_search_radius_meters: float = Field(500.0, env="INCIDENT_SEARCH_RADIUS_METERS")

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
