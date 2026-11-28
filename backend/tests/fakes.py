"""Fake yfinance objects so tests never touch the network."""

from datetime import date, timedelta

import pandas as pd

COMPANIES = {
    "AAPL": {
        "info": {
            "longName": "Apple Inc.",
            "currentPrice": 200.0,
            "currency": "USD",
            "exchange": "NMS",
            "sector": "Technology",
            "industry": "Consumer Electronics",
            "industryKey": "consumer-electronics",
            "trailingPE": 30.0,
            "trailingEps": 6.67,
            "marketCap": 3_000_000_000_000,
            "fiftyTwoWeekHigh": 237.0,
            "fiftyTwoWeekLow": 164.0,
            "targetLowPrice": 180.0,
            "targetHighPrice": 300.0,
            "targetMeanPrice": 240.0,
            "targetMedianPrice": 245.0,
            "recommendationKey": "buy",
            "numberOfAnalystOpinions": 40,
        },
        # newest first, like yfinance
        "net_income": {"2025-09-30": 120.0, "2024-09-30": 100.0, "2023-09-30": 90.0},
    },
    "NKE": {
        "info": {
            "longName": "NIKE, Inc.",
            "currentPrice": 75.0,
            "sector": "Consumer Cyclical",
            "industry": "Footwear & Accessories",
            "trailingPE": 25.0,
        },
        "net_income": {"2025-05-31": 3200.0, "2024-05-31": 5700.0},
    },
    "PFE": {
        "info": {
            "longName": "Pfizer Inc.",
            "currentPrice": 25.0,
            "sector": "Healthcare",
            "industry": "Drug Manufacturers - General",
            "trailingPE": 10.0,
        },
        "net_income": {"2025-12-31": 16.0, "2024-12-31": 8.0},
    },
}


class FakeTicker:
    def __init__(self, symbol: str):
        self.symbol = symbol
        self._data = COMPANIES.get(symbol)

    @property
    def info(self):
        if self._data is None:
            # yfinance returns a near-empty dict for unknown tickers
            return {"trailingPegRatio": None}
        return dict(self._data["info"])

    @property
    def income_stmt(self):
        if self._data is None:
            return pd.DataFrame()
        cols = [pd.Timestamp(d) for d in self._data["net_income"]]
        return pd.DataFrame(
            [list(self._data["net_income"].values()), [1, 2, 3][: len(cols)]],
            index=["Net Income", "Something Else"],
            columns=cols,
        )

    financials = income_stmt

    @property
    def news(self):
        return [
            {
                "id": "1",
                "content": {
                    "title": f"{self.symbol} beats estimates",
                    "canonicalUrl": {"url": "https://example.com/a"},
                    "provider": {"displayName": "Example News"},
                    "pubDate": "2026-11-27T12:00:00Z",
                    "summary": "Strong quarter.",
                },
            },
            {  # legacy flat format
                "title": "Legacy headline",
                "link": "https://example.com/b",
                "publisher": "Old Wire",
                "providerPublishTime": 1_700_000_000,
            },
            {"content": {"title": None}},  # unusable item is skipped
        ]

    @property
    def calendar(self):
        return {
            "Earnings Date": [date.today() + timedelta(days=30)],
            "Earnings Average": 1.5,
            "Revenue Average": 100_000_000,
        }

    @property
    def analyst_price_targets(self):
        return {"current": 1, "low": 1, "high": 1, "mean": 1, "median": 1}


class FakeIndustry:
    def __init__(self, key: str):
        self.key = key

    @property
    def top_companies(self):
        return pd.DataFrame(
            {"name": ["Apple Inc.", "Sony Group", "Xiaomi"], "rating": ["Buy", "Hold", "Buy"]},
            index=pd.Index(["AAPL", "SONY", "XIACY"], name="symbol"),
        )


class CountingTickerFactory:
    """Records how many times each symbol was constructed (for cache tests)."""

    def __init__(self):
        self.calls: dict[str, int] = {}

    def __call__(self, symbol: str) -> FakeTicker:
        self.calls[symbol] = self.calls.get(symbol, 0) + 1
        return FakeTicker(symbol)
