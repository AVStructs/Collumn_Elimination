"""Application configuration from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Load and validate config from env."""

    database_url: str = "sqlite+aiosqlite:///./vrp.db"
    redis_url: str = ""
    google_maps_api_key: str = ""
    geocoding_provider: str = "nominatim"
    secret_key: str = "change-me-in-production"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    solver_time_limit_seconds: int = 60
    solver_max_nodes: int = 50000
    solver_optimality_gap: float = 0.005
    maps_batch_size: int = 10
    upload_dir: str = "uploads"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
