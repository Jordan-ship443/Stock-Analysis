"""Stock data provider built on yfinance.

yfinance pulls data from Yahoo Finance and needs no API key. Results are cached
in memory for a few minutes so repeated lookups (and the favorites page, which
fetches several stocks at once) do not hammer Yahoo.

The `ticker_factory` and `industry_factory` arguments let tests swap in fakes
instead of making real network calls.
"""

from __future__ import annotations

import logging
import math
import re
import threading
import time
from datetime import date, datetime, timezone
from typing import Any, Callable, Optional

from . import metrics

logger = logging.getLogger("stocklookup")

TICKER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,9}$")


class StockNotFoundError(Exception):
    """The ticker symbol does not exist (or has no quote data)."""


class DataProviderError(Exception):
    """Yahoo Finance failed, was rate limited, or returned unusable data."""


def normalize_ticker(ticker: str) -> str:
    """Upper-case and validate a ticker symbol. Raises StockNotFoundError if invalid."""
    cleaned = (ticker or "").strip().upper()
    if not TICKER_PATTERN.match(cleaned):
        raise StockNotFoundError(f"'{ticker}' is not a valid ticker symbol.")
    return cleaned


def _clean(value: Any) -> Any:
    """Turn NaN/inf and numpy scalars into JSON-safe Python values."""
    if value is None:
        return None
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            value = value.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


class _TTLCache:
    def __init__(self, ttl_seconds: int):
        self.ttl = ttl_seconds
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Any:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            expires, value = entry
            if expires < time.monotonic():
                del self._data[key]
                return None
            return value

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = (time.monotonic() + self.ttl, value)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


def _default_ticker_factory(symbol: str):
    import yfinance as yf

    return yf.Ticker(symbol)


def _default_industry_factory(key: str):
    import yfinance as yf

    return yf.Industry(key)


class StockService:
    def __init__(
        self,
        ticker_factory: Callable[[str], Any] = _default_ticker_factory,
        industry_factory: Callable[[str], Any] = _default_industry_factory,
        cache_ttl_seconds: int = 300,
    ):
        self._ticker_factory = ticker_factory
        self._industry_factory = industry_factory
        self._cache = _TTLCache(cache_ttl_seconds)

    # ------------------------------------------------------------------ helpers
    def _cached(self, key: str, loader: Callable[[], Any]) -> Any:
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        value = loader()
        self._cache.set(key, value)
        return value

    def _info(self, symbol: str) -> dict:
        """Fetch Yahoo's quote summary and verify the ticker is real."""

        def load():
            try:
                info = self._ticker_factory(symbol).info or {}
            except Exception as exc:  # yfinance raises many exception types
                name = type(exc).__name__
                if "RateLimit" in name:
                    raise DataProviderError(
                        "Yahoo Finance is rate limiting requests. Wait a minute and try again."
                    ) from exc
                if "404" in str(exc) or "Not Found" in str(exc) or "TickerMissing" in name:
                    raise StockNotFoundError(f"Ticker '{symbol}' was not found.") from exc
                logger.exception("yfinance info lookup failed for %s", symbol)
                raise DataProviderError(
                    "Could not reach the stock data provider. Please try again."
                ) from exc

            has_name = bool(info.get("longName") or info.get("shortName"))
            has_price = any(
                info.get(k) is not None
                for k in ("currentPrice", "regularMarketPrice", "previousClose")
            )
            if not (has_name and has_price):
                raise StockNotFoundError(f"Ticker '{symbol}' was not found.")
            return info

        return self._cached(f"info:{symbol}", load)

    def _net_income_history(self, symbol: str) -> list[dict]:
        """Annual net income, newest first: [{"year": "2025", "value": 1.0}, ...]."""

        def load():
            ticker = self._ticker_factory(symbol)
            frame = None
            for attr in ("income_stmt", "financials"):
                try:
                    candidate = getattr(ticker, attr)
                except Exception:  # noqa: BLE001 - provider failure, try next source
                    logger.warning("Could not load %s for %s", attr, symbol)
                    continue
                if candidate is not None and not getattr(candidate, "empty", True):
                    frame = candidate
                    break
            if frame is None:
                return []

            row_name = next(
                (
                    name
                    for name in ("Net Income", "Net Income Common Stockholders",
                                 "Net Income From Continuing Operation Net Minority Interest")
                    if name in frame.index
                ),
                None,
            )
            if row_name is None:
                return []

            row = frame.loc[row_name]
            history = []
            for column, value in row.items():
                value = _clean(value)
                if value is None:
                    continue
                year = column.year if hasattr(column, "year") else str(column)[:4]
                history.append({"year": str(year), "value": float(value)})
            history.sort(key=lambda item: item["year"], reverse=True)
            return history

        return self._cached(f"income:{symbol}", load)

    # --------------------------------------------------------------- public API
    def get_quote(self, ticker: str) -> dict:
        """Core lookup: company info plus growth rate, P/E and PEG."""
        symbol = normalize_ticker(ticker)
        info = self._info(symbol)
        try:
            history = self._net_income_history(symbol)
        except Exception:  # noqa: BLE001 - metrics degrade gracefully
            logger.exception("Net income lookup failed for %s", symbol)
            history = []

        ending = history[0] if len(history) > 0 else None
        beginning = history[1] if len(history) > 1 else None
        price = _clean(
            info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
        )

        computed = metrics.compute_metrics(
            net_income_beginning=beginning["value"] if beginning else None,
            net_income_ending=ending["value"] if ending else None,
            trailing_pe=_clean(info.get("trailingPE")),
            price=price,
            eps=_clean(info.get("trailingEps")),
        )

        return {
            "ticker": symbol,
            "name": info.get("longName") or info.get("shortName"),
            "price": price,
            "currency": info.get("currency", "USD"),
            "exchange": info.get("exchange"),
            "sector": info.get("sector") or "Other",
            "industry": info.get("industry") or "Other",
            "marketCap": _clean(info.get("marketCap")),
            "fiftyTwoWeekHigh": _clean(info.get("fiftyTwoWeekHigh")),
            "fiftyTwoWeekLow": _clean(info.get("fiftyTwoWeekLow")),
            "website": info.get("website"),
            "summary": info.get("longBusinessSummary"),
            "netIncome": {
                "ending": ending,
                "beginning": beginning,
            },
            "metrics": computed,
        }

    def get_insights(self, ticker: str) -> dict:
        """Extras for the in-depth page: analyst targets, upcoming earnings, peers."""
        symbol = normalize_ticker(ticker)
        info = self._info(symbol)

        def load():
            return {
                "ticker": symbol,
                "analystTargets": self._analyst_targets(symbol, info),
                "earnings": self._earnings(symbol, info),
                "peers": self._peers(symbol, info),
            }

        return self._cached(f"insights:{symbol}", load)

    def get_news(self, ticker: str, limit: int = 10) -> list[dict]:
        symbol = normalize_ticker(ticker)
        self._info(symbol)  # raises StockNotFoundError for bad tickers

        def load():
            try:
                raw = self._ticker_factory(symbol).news or []
            except Exception:  # noqa: BLE001
                logger.exception("News lookup failed for %s", symbol)
                return []
            articles = []
            for item in raw:
                parsed = self._parse_article(item)
                if parsed:
                    articles.append(parsed)
            return articles

        return self._cached(f"news:{symbol}", load)[:limit]

    # ---------------------------------------------------------- insight pieces
    def _analyst_targets(self, symbol: str, info: dict) -> dict:
        targets = {
            "current": _clean(info.get("currentPrice") or info.get("regularMarketPrice")),
            "low": _clean(info.get("targetLowPrice")),
            "high": _clean(info.get("targetHighPrice")),
            "mean": _clean(info.get("targetMeanPrice")),
            "median": _clean(info.get("targetMedianPrice")),
        }
        if targets["mean"] is None:
            try:
                extra = self._ticker_factory(symbol).analyst_price_targets or {}
                for key in ("current", "low", "high", "mean", "median"):
                    if targets[key] is None:
                        targets[key] = _clean(extra.get(key))
            except Exception:  # noqa: BLE001
                logger.warning("Analyst targets unavailable for %s", symbol)

        upside = None
        if targets["mean"] and targets["current"]:
            upside = round((targets["mean"] - targets["current"]) / targets["current"] * 100, 2)

        return {
            **targets,
            "upsidePercent": upside,
            "recommendation": info.get("recommendationKey"),
            "analystCount": _clean(info.get("numberOfAnalystOpinions")),
        }

    def _earnings(self, symbol: str, info: dict) -> dict:
        result: dict[str, Any] = {
            "nextDate": None,
            "epsEstimate": None,
            "revenueEstimate": None,
        }
        try:
            calendar = self._ticker_factory(symbol).calendar or {}
        except Exception:  # noqa: BLE001
            logger.warning("Earnings calendar unavailable for %s", symbol)
            calendar = {}

        if isinstance(calendar, dict):
            dates = calendar.get("Earnings Date") or []
            if not isinstance(dates, (list, tuple)):
                dates = [dates]
            dates = [
                d.date() if isinstance(d, datetime) else d
                for d in dates
                if isinstance(d, date)
            ]
            today = date.today()
            upcoming = sorted(d for d in dates if d >= today)
            chosen = upcoming[0] if upcoming else (dates[0] if dates else None)
            result["nextDate"] = _clean(chosen)
            result["epsEstimate"] = _clean(calendar.get("Earnings Average"))
            result["revenueEstimate"] = _clean(calendar.get("Revenue Average"))

        if result["nextDate"] is None and info.get("earningsTimestamp"):
            try:
                ts = datetime.fromtimestamp(int(info["earningsTimestamp"]), tz=timezone.utc)
                result["nextDate"] = ts.date().isoformat()
            except (TypeError, ValueError, OSError):
                pass
        return result

    def _peers(self, symbol: str, info: dict, limit: int = 5) -> list[dict]:
        key = info.get("industryKey")
        if not key:
            return []
        try:
            frame = self._industry_factory(key).top_companies
        except Exception:  # noqa: BLE001
            logger.warning("Peers unavailable for %s", symbol)
            return []
        if frame is None or getattr(frame, "empty", True):
            return []

        peers = []
        for peer_symbol, row in frame.iterrows():
            peer_symbol = str(peer_symbol).upper()
            if peer_symbol == symbol:
                continue
            peers.append(
                {
                    "ticker": peer_symbol,
                    "name": _clean(row.get("name")) if hasattr(row, "get") else None,
                    "rating": _clean(row.get("rating")) if hasattr(row, "get") else None,
                }
            )
            if len(peers) >= limit:
                break
        return peers

    @staticmethod
    def _parse_article(item: dict) -> Optional[dict]:
        """Handle both the current ({"content": {...}}) and legacy flat news formats."""
        if not isinstance(item, dict):
            return None
        content = item.get("content") if isinstance(item.get("content"), dict) else item

        title = content.get("title")
        url = None
        for key in ("canonicalUrl", "clickThroughUrl"):
            value = content.get(key)
            if isinstance(value, dict) and value.get("url"):
                url = value["url"]
                break
        url = url or content.get("link")
        if not title or not url:
            return None

        provider = content.get("provider") or content.get("publisher")
        if isinstance(provider, dict):
            provider = provider.get("displayName")

        published = content.get("pubDate") or content.get("displayTime")
        if published is None and content.get("providerPublishTime"):
            published = datetime.fromtimestamp(
                int(content["providerPublishTime"]), tz=timezone.utc
            ).isoformat()

        thumbnail = None
        thumb = content.get("thumbnail")
        if isinstance(thumb, dict):
            resolutions = thumb.get("resolutions") or []
            small = next((r for r in resolutions if r.get("tag") == "170x128"), None)
            thumbnail = (small or {}).get("url") or thumb.get("originalUrl")

        return {
            "title": title,
            "url": url,
            "publisher": provider,
            "publishedAt": published,
            "summary": content.get("summary") or content.get("description"),
            "thumbnail": thumbnail,
        }

    def clear_cache(self) -> None:
        self._cache.clear()
