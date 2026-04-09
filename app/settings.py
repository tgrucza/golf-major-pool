from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 8000
    pool_path: Path = Path(__file__).resolve().parent.parent / "data" / "pool.json"
    espn_cache_seconds: float = 45.0


settings = Settings()
