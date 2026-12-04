"""Application settings, read from environment variables.

Every setting has a working default so the app runs with zero configuration
(see docker-compose.yml). Override any of them with an environment variable.
"""

import logging
import os
import secrets
from dataclasses import dataclass, field

logger = logging.getLogger("stocklookup")


def _bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET")
    if secret:
        return secret
    logger.warning(
        "JWT_SECRET is not set; generated a random secret. "
        "Users will need to log in again after each server restart."
    )
    return secrets.token_urlsafe(48)


@dataclass(frozen=True)
class Settings:
    aws_region: str = field(default_factory=lambda: os.getenv("AWS_REGION", "us-east-1"))
    # Set to http://localhost:8000 (or the docker service URL) for DynamoDB Local.
    # Leave empty to use real AWS DynamoDB with your normal AWS credentials.
    dynamodb_endpoint: str | None = field(
        default_factory=lambda: os.getenv("DYNAMODB_ENDPOINT") or None
    )
    users_table: str = field(default_factory=lambda: os.getenv("USERS_TABLE", "stocklookup-users"))
    favorites_table: str = field(
        default_factory=lambda: os.getenv("FAVORITES_TABLE", "stocklookup-favorites")
    )
    create_tables: bool = field(
        default_factory=lambda: _bool(os.getenv("CREATE_TABLES"), True)
    )
    jwt_secret: str = field(default_factory=_jwt_secret)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = field(
        default_factory=lambda: int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    )
    cache_ttl_seconds: int = field(
        default_factory=lambda: int(os.getenv("CACHE_TTL_SECONDS", "300"))
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"
            ).split(",")
            if o.strip()
        )
    )


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Used by tests to reload settings after changing environment variables."""
    global _settings
    _settings = None
