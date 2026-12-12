from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "ADPULSE — Creative Intelligence"
    environment: str = "development"
    session_cookie_name: str = "adpulse_session"
    session_cookie_secure: bool = False
    session_cookie_samesite: str = "lax"
    session_ttl_hours: int = 12
    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'data' / 'adpulse.db').as_posix()}"
    api_prefix: str = "/api/v1"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.8-flash"
    meta_ad_library_access_token: str | None = None
    meta_graph_api_version: str = "v27.0"
    media_dir: Path = PROJECT_ROOT / "media"
    max_media_bytes: int = 12 * 1024 * 1024
    max_video_bytes: int = 100 * 1024 * 1024
    max_video_duration_seconds: int = 180
    ffprobe_path: str = 'ffprobe'
    ffmpeg_path: str = 'ffmpeg'
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @model_validator(mode="after")
    def validate_production_security(self):
        environment = self.environment.strip().casefold()
        if self.session_cookie_samesite.casefold() not in {"lax", "strict", "none"}:
            raise ValueError("SESSION_COOKIE_SAMESITE must be lax, strict, or none")
        if environment == "production":
            if not self.session_cookie_secure:
                raise ValueError("SESSION_COOKIE_SECURE=true is required in production")
            origins = [item.strip().casefold() for item in self.allowed_origins.split(",") if item.strip()]
            if not origins or any(
                not origin.startswith("https://")
                or "localhost" in origin
                or "127.0.0.1" in origin
                for origin in origins
            ):
                raise ValueError("Production ALLOWED_ORIGINS must contain only explicit HTTPS public origins")
            if self.session_cookie_samesite.casefold() == "none" and not self.session_cookie_secure:
                raise ValueError("SameSite=None cookies require Secure=true")
        return self

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
