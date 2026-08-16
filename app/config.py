from pathlib import Path

from dotenv import load_dotenv
import os

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _sqlalchemy_url(raw: str) -> str:
    url = raw.split("?", 1)[0]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    return url


class Settings:
    port: int = int(os.getenv("PORT", "3040"))
    host: str = os.getenv("HOST", "0.0.0.0")
    database_url: str = _sqlalchemy_url(
        os.getenv(
            "DATABASE_URL",
            "postgresql://streaming:streaming@localhost:5432/video_streaming",
        )
    )
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379")
    jwt_secret: str = os.getenv("JWT_SECRET", "local-dev-jwt-secret-change-in-production")
    jwt_algorithm: str = "HS256"
    storage_root: Path = (PROJECT_ROOT / os.getenv("STORAGE_ROOT", "./storage")).resolve()
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(2 * 1024 * 1024 * 1024)))
    public_dir: Path = PROJECT_ROOT / "public"
    queue_name: str = "video-transcode"


settings = Settings()

PATHS = {
    "uploads": settings.storage_root / "uploads",
    "hls": settings.storage_root / "hls",
    "thumbs": settings.storage_root / "thumbs",
}
