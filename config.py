"""Application configuration for College Hospital Management System (CHMS)."""

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"


def _get_or_create_dev_secret() -> str:
    """Return SECRET_KEY from environment or a persisted local instance key."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    key_file = INSTANCE_DIR / ".secret_key"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    return generated


class Config:
    """Base configuration shared across environments."""

    SECRET_KEY = _get_or_create_dev_secret()
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{(INSTANCE_DIR / 'chms.db').as_posix()}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    HEALTH_CENTRE_NAME = os.environ.get(
        "HEALTH_CENTRE_NAME", "Engineering College Health Centre"
    )
    COLLEGE_NAME = os.environ.get(
        "COLLEGE_NAME", "VTU Affiliated Engineering College"
    )
    HEALTH_CENTRE_PHONE = os.environ.get("HEALTH_CENTRE_PHONE", "+91-80-23456789")
    HEALTH_CENTRE_EMAIL = os.environ.get(
        "HEALTH_CENTRE_EMAIL", "healthcentre@college.edu.in"
    )
    HEALTH_CENTRE_ADDRESS = os.environ.get(
        "HEALTH_CENTRE_ADDRESS", "Campus Medical Wing, Academic Block Road, Karnataka"
    )
    ITEMS_PER_PAGE = 12


class DevelopmentConfig(Config):
    """Development configuration."""

    DEBUG = True


class TestingConfig(Config):
    """Testing configuration using isolated in-memory or temp SQLite."""

    TESTING = True
    WTF_CSRF_ENABLED = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SERVER_NAME = "localhost"


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True


config_map = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
