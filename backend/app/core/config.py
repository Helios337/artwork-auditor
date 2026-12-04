from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. All values are overridable from the environment."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Artwork Auditor"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    api_prefix: str = "/api"

    database_url: str = "postgresql+psycopg://auditor:auditor@localhost:5432/auditor"
    redis_url: str = "redis://localhost:6379/0"

    storage_backend: Literal["local", "s3"] = "local"
    local_storage_root: Path = Path("var/storage")
    s3_endpoint_url: str | None = None
    s3_bucket: str = "artwork"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"

    max_upload_mb: int = 100
    allowed_artwork_types: str = "application/pdf,image/png,image/jpeg"
    cors_origins: str = "http://localhost:3000"

    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    vlm_model: str = "gpt-4o"

    ocr_engine: Literal["paddle", "fake"] = "paddle"
    ocr_lang: str = "en"
    render_dpi: int = 200

    # Drop logo templates here as <name>.png to enable logo detection.
    logo_asset_root: Path = Path("var/brand_assets/logos")

    @property
    def allowed_artwork_type_set(self) -> set[str]:
        return {t.strip() for t in self.allowed_artwork_types.split(",") if t.strip()}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
