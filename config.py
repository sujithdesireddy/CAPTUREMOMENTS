"""Application configuration classes for local and cloud environments."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _normalize_database_url(raw_url: str | None) -> str:
    """Return a SQLAlchemy-compatible database URI, defaulting to local SQLite."""
    if not raw_url:
        instance_dir = BASE_DIR / "instance"
        instance_dir.mkdir(parents=True, exist_ok=True)
        db_path = instance_dir / "capturemoments.db"
        return f"sqlite:///{db_path.as_posix()}"

    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql://", 1)
    return raw_url


class Config:
    """Base configuration shared across environments."""

    BASE_DIR = BASE_DIR
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()

    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Session and Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # CSRF Protection
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Media & Storage Configuration (local filesystem or future AWS S3)
    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local").lower()
    UPLOAD_FOLDER = str(BASE_DIR / os.environ.get("UPLOAD_FOLDER", "static/uploads"))
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH_MB", "5")) * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # AWS Cloud Configuration placeholders (used when deployed to EC2/RDS/S3)
    AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
    AWS_S3_BUCKET = os.environ.get("AWS_S3_BUCKET", "")

    # Platform Constants
    PHOTOGRAPHY_CATEGORIES = [
        "Wedding Photography",
        "Portrait Photography",
        "Event Photography",
        "Fashion Photography",
        "Birthday Photography",
        "Family Photography",
        "Cinematic Photography",
        "Commercial Photography",
    ]
    FILTER_CATEGORIES = [
        "Wedding",
        "Portrait",
        "Events",
        "Fashion",
        "Birthday",
        "Family",
    ]
    BOOKING_TIME_SLOTS = [
        "09:00 AM",
        "11:00 AM",
        "02:00 PM",
        "04:30 PM",
        "06:30 PM",
        "Full Day",
    ]
    BOOKING_STATUSES = ["Pending", "Confirmed", "Completed", "Cancelled"]


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True


class ProductionConfig(Config):
    """Production configuration suitable for AWS EC2 + RDS deployment."""

    DEBUG = False
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "true").lower() == "true"


class TestingConfig(Config):
    """Automated testing configuration with isolated in-memory SQLite."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
