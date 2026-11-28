"""Shared FastAPI dependencies. Tests override these via app.dependency_overrides."""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .auth import InvalidTokenError, decode_access_token
from .config import Settings, get_settings
from .db import Database
from .stock_service import StockService

_bearer = HTTPBearer(auto_error=False)


@lru_cache
def _database() -> Database:
    return Database(get_settings())


@lru_cache
def _stock_service() -> StockService:
    return StockService(cache_ttl_seconds=get_settings().cache_ttl_seconds)


def get_db() -> Database:
    return _database()


def get_stock_service() -> StockService:
    return _stock_service()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
    db: Database = Depends(get_db),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please log in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        username = decode_access_token(credentials.credentials, settings)
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if db.get_user(username) is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found. Please log in again.",
        )
    return username
