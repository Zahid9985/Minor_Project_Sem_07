from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/university_papers"
    cors_origins: list[str] = ["http://localhost", "http://localhost:3000"]
    duplicate_similarity_threshold: float = 0.90
    embedding_dimension: int = 768

    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
