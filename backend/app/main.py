"""StockLookup API entry point.

Run locally:  uvicorn app.main:app --reload --port 8080
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .dependencies import get_db
from .routes import auth, favorites, stocks

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("stocklookup")


def _create_tables_with_retry(attempts: int = 10, delay: float = 2.0) -> None:
    """DynamoDB Local can take a few seconds to start inside docker compose."""
    for attempt in range(1, attempts + 1):
        try:
            get_db().create_tables()
            logger.info("DynamoDB tables are ready")
            return
        except Exception as exc:  # noqa: BLE001
            if attempt == attempts:
                logger.error("Could not create DynamoDB tables: %s", exc)
                raise
            logger.info("Waiting for DynamoDB (%s/%s): %s", attempt, attempts, exc)
            time.sleep(delay)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if get_settings().create_tables:
        _create_tables_with_retry()
    yield


def create_app(run_lifespan: bool = True) -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="StockLookup API",
        description="Peter Lynch style stock screener: growth rate, P/E and PEG.",
        version="1.0.0",
        lifespan=lifespan if run_lifespan else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth.router)
    app.include_router(stocks.router)
    app.include_router(favorites.router)

    @app.get("/api/health", tags=["health"])
    def health():
        return {"status": "ok"}

    return app


app = create_app()
