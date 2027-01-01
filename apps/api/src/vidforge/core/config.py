from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[5]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "vidforge"
    debug: bool = True
    database_url: str = "postgresql+asyncpg://vidforge:vidforge_dev@localhost:5432/vidforge"
    redis_url: str = "redis://localhost:6379/0"
    storage_dir: str = str(ROOT_DIR / "data" / "storage")
    public_base_url: str = "http://localhost:8000"
    use_arq_worker: bool = False

    # Cloud model credentials (can also be overridden via runtime settings table)
    gemini_api_key: str = ""
    volc_api_key: str = ""
    volc_seedance_endpoint: str = ""
    volc_seedance26_endpoint: str = ""
    volc_seedream_endpoint: str = ""
    volc_seedream55_endpoint: str = ""
    kling_access_key: str = ""
    kling_secret_key: str = ""
    openrouter_api_key: str = ""
    open_api_key: str = ""
    comfyui_base_url: str = ""

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir)
        if not path.is_absolute():
            path = (ROOT_DIR / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
