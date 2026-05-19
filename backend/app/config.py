"""
Application configuration via environment variables.

Uses pydantic-settings to validate and type-check all config values.
Singleton pattern ensures settings are loaded once.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the DiagramIQ backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "DiagramIQ"
    app_env: Literal["development", "staging", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000

    # --- Database ---
    database_url: str = "sqlite+aiosqlite:///./diagramiq.db"

    # --- File Storage ---
    upload_dir: str = "data/uploads"
    results_dir: str = "data/results"
    max_upload_size_mb: int = 10

    # --- PaddleOCR ---
    ocr_lang: str = "en"
    ocr_use_gpu: bool = False

    # --- YOLOv8 ---
    yolo_model_path: str = "yolov8n.pt"
    yolo_confidence_threshold: float = 0.25
    yolo_use_custom_model: bool = False
    yolo_custom_model_path: str = "weights/heart_detector.pt"

    # --- Qwen2.5-VL ---
    vlm_enabled: bool = False
    vlm_provider: Literal["local", "api"] = "api"
    vlm_local_endpoint: str = "http://localhost:8001/v1"
    vlm_api_key: str = ""
    vlm_api_endpoint: str = "https://openrouter.ai/api/v1"
    vlm_model_name: str = "qwen/qwen2.5-vl-72b-instruct"

    # --- Answer Schemas ---
    schemas_dir: str = "answer_schemas"
    default_schema: str = "human_heart"

    # --- Scoring ---
    fuzzy_match_threshold: int = 80

    @property
    def upload_path(self) -> Path:
        """Resolved upload directory path."""
        path = Path(self.upload_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def results_path(self) -> Path:
        """Resolved results directory path."""
        path = Path(self.results_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def schemas_path(self) -> Path:
        """Resolved answer schemas directory path."""
        return Path(self.schemas_dir)

    @property
    def max_upload_bytes(self) -> int:
        """Max upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache()
def get_settings() -> Settings:
    """
    Return a cached singleton of application settings.

    Uses lru_cache so the .env file is read only once.
    """
    return Settings()
