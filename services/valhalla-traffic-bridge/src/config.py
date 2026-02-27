"""Configuration for Valhalla-Traffic Bridge Service."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Service configuration."""

    # Service info
    service_name: str = "valhalla-traffic-bridge"
    service_version: str = "1.0.0"

    # API configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8805

    # Upstream services
    valhalla_url: str = "http://localhost:8002"
    traffic_plugin_url: str = "http://localhost:8804"

    # Database (for OSM-LTA mapping)
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "traffic_db"
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"

    # Redis (for caching)
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 2  # Use different DB from traffic plugin

    # Traffic adjustment parameters
    incident_buffer_meters: float = 200.0  # Buffer around incidents
    speed_confidence_threshold: float = 0.5  # Min confidence for speed data
    cache_ttl_seconds: int = 120  # Cache route costs for 2 minutes

    # Incident penalties (multipliers for travel time)
    incident_penalty_accident: float = 3.0
    incident_penalty_heavy_traffic: float = 2.0
    incident_penalty_vehicle_breakdown: float = 1.5
    incident_penalty_roadwork: float = 1.8
    incident_penalty_road_block: float = float("inf")  # Avoid entirely

    # Logging
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
