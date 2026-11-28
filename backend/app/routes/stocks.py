from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..dependencies import get_stock_service
from ..stock_service import DataProviderError, StockNotFoundError, StockService

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except StockNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    except DataProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))


@router.get("/{ticker}")
def get_stock(ticker: str, service: StockService = Depends(get_stock_service)):
    """Company info plus growth rate, P/E and PEG."""
    return _call(service.get_quote, ticker)


@router.get("/{ticker}/insights")
def get_insights(ticker: str, service: StockService = Depends(get_stock_service)):
    """Analyst price targets, upcoming earnings and industry peers."""
    return _call(service.get_insights, ticker)


@router.get("/{ticker}/news")
def get_news(
    ticker: str,
    limit: int = Query(10, ge=1, le=25),
    service: StockService = Depends(get_stock_service),
):
    return {"ticker": ticker.upper(), "articles": _call(service.get_news, ticker, limit)}
