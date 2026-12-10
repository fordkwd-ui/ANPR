from functools import lru_cache
from typing import List, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REJECTED_JWT_SECRETS = {
    "change-this-jwt-secret-in-production",
    "super-secret-key-forest-gate-change-in-prod-2026",
    "forest-gate-jwt-super-secret-key-prod-2026",
    "replace-with-a-long-random-secret",
    "changeme",
    "secret",
    "jwt-secret",
    "your-jwt-secret",
    "your-secret-key",
    "default-secret",
    "test-secret",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PROJECT_NAME: str = "Vehicle Gate Monitoring Cloud"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    DATABASE_URL: str = "sqlite+aiosqlite:///./anpr.db"

    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    DEMO_MODE: bool = False
    DEMO_DATABASE_URL: str = "sqlite+aiosqlite:///./anpr_demo.db"
    DEMO_MEDIA_DIR: str = "./media_storage_demo"

    DEVICE_API_KEY: Optional[str] = None
    CAMERA_RTSP_URL: Optional[str] = None
    CAMERA_ID: str = "cam-a-anpr"

    STORAGE_DRIVER: str = "local"
    STORAGE_LOCAL_DIR: str = "./media_storage"
    S3_ENDPOINT_URL: Optional[str] = None
    S3_ACCESS_KEY: Optional[str] = None
    S3_SECRET_KEY: Optional[str] = None
    S3_BUCKET_NAME: str = "anpr-media"
    S3_REGION: str = "auto"
    S3_PUBLIC_URL: Optional[str] = None
    PRESIGNED_URL_EXPIRE_SECONDS: int = 3600

    CLIP_BASE_URL: Optional[str] = None

    CONF_THRESHOLD_LOAD: float = 0.60
    CONF_THRESHOLD_PLATE: float = 0.85

    MAX_FAILED_LOGINS: int = 5
    LOCKOUT_MINUTES: int = 15

    MEDIA_RETENTION_DAYS: int = 90

    DEFAULT_TIMEZONE: str = "Asia/Kolkata"
    CORS_ORIGINS: List[str] = Field(default_factory=lambda: ["*"])

    @field_validator("JWT_SECRET")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if len(cleaned) < 32:
            raise ValueError("JWT_SECRET must be set to at least 32 characters")
        if cleaned.lower() in _REJECTED_JWT_SECRETS:
            raise ValueError("JWT_SECRET uses a rejected placeholder value")
        if len(set(cleaned)) < 8:
            raise ValueError("JWT_SECRET lacks sufficient character diversity")
        return cleaned

    @property
    def effective_database_url(self) -> str:
        if self.DEMO_MODE:
            return self.DEMO_DATABASE_URL
        return self.DATABASE_URL

    @property
    def effective_storage_local_dir(self) -> str:
        if self.DEMO_MODE:
            return self.DEMO_MEDIA_DIR
        return self.STORAGE_LOCAL_DIR


@lru_cache()
def get_settings() -> Settings:
    return Settings()
