from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..db import Database
from ..dependencies import get_current_user, get_db, get_stock_service
from ..schemas import FavoriteRequest
from ..stock_service import (
    DataProviderError,
    StockNotFoundError,
    StockService,
    normalize_ticker,
)

router = APIRouter(prefix="/api/favorites", tags=["favorites"])


def _with_live_metrics(item: dict, service: StockService) -> dict:
    """Attach current price + metrics to a stored favorite. Never raises."""
    try:
        quote = service.get_quote(item["ticker"])
        return {**item, "quote": quote, "error": None}
    except (StockNotFoundError, DataProviderError) as exc:
        return {**item, "quote": None, "error": str(exc)}


@router.get("")
def list_favorites(
    sector: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    username: str = Depends(get_current_user),
    db: Database = Depends(get_db),
    service: StockService = Depends(get_stock_service),
):
    items = db.list_favorites(username, sector=sector or None, industry=industry or None)
    with ThreadPoolExecutor(max_workers=6) as pool:
        enriched = list(pool.map(lambda i: _with_live_metrics(i, service), items))
    return {"favorites": enriched, "filters": db.favorite_categories(username)}


@router.get("/filters")
def favorite_filters(username: str = Depends(get_current_user), db: Database = Depends(get_db)):
    return db.favorite_categories(username)


@router.get("/{ticker}")
def favorite_status(
    ticker: str,
    username: str = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    symbol = ticker.strip().upper()
    return {"ticker": symbol, "isFavorite": db.is_favorite(username, symbol)}


@router.post("", status_code=status.HTTP_201_CREATED)
def add_favorite(
    body: FavoriteRequest,
    username: str = Depends(get_current_user),
    db: Database = Depends(get_db),
    service: StockService = Depends(get_stock_service),
):
    # Look the stock up server-side so sector/industry come from the data
    # provider, not from whatever the client sends.
    try:
        quote = service.get_quote(normalize_ticker(body.ticker))
    except StockNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    except DataProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))

    return db.add_favorite(
        user_id=username,
        ticker=quote["ticker"],
        name=quote["name"],
        sector=quote["sector"],
        industry=quote["industry"],
    )


@router.delete("/{ticker}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite(
    ticker: str,
    username: str = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    if not db.remove_favorite(username, ticker.strip().upper()):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{ticker.upper()} is not in your favorites.")
