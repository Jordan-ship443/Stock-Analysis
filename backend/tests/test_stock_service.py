from datetime import date

import pytest

from app.stock_service import (
    DataProviderError,
    StockNotFoundError,
    StockService,
    normalize_ticker,
)

from .fakes import CountingTickerFactory, FakeIndustry, FakeTicker


class TestNormalizeTicker:
    def test_uppercases_and_strips(self):
        assert normalize_ticker("  aapl ") == "AAPL"

    def test_allows_dots_and_dashes(self):
        assert normalize_ticker("brk.b") == "BRK.B"
        assert normalize_ticker("BF-B") == "BF-B"

    @pytest.mark.parametrize("bad", ["", "   ", "TOOLONGTICKER", "AA PL", "$AAPL", "../etc"])
    def test_rejects_invalid(self, bad):
        with pytest.raises(StockNotFoundError):
            normalize_ticker(bad)


class TestGetQuote:
    def test_returns_metrics(self, stock_service):
        quote = stock_service.get_quote("aapl")
        assert quote["ticker"] == "AAPL"
        assert quote["name"] == "Apple Inc."
        assert quote["sector"] == "Technology"
        assert quote["industry"] == "Consumer Electronics"
        assert quote["netIncome"]["ending"] == {"year": "2025", "value": 120.0}
        assert quote["netIncome"]["beginning"] == {"year": "2024", "value": 100.0}
        assert quote["metrics"]["growthRate"] == 20.0
        assert quote["metrics"]["peRatio"] == 30.0
        assert quote["metrics"]["peg"] == 1.5
        assert quote["metrics"]["verdict"]["rating"] == "fair"

    def test_lynch_buy_zone(self, stock_service):
        # PFE fake: net income doubled (100% growth), P/E 10 -> PEG 0.1
        quote = stock_service.get_quote("PFE")
        assert quote["metrics"]["growthRate"] == 100.0
        assert quote["metrics"]["peg"] == 0.1
        assert quote["metrics"]["verdict"]["rating"] == "good"

    def test_shrinking_earnings(self, stock_service):
        quote = stock_service.get_quote("NKE")
        assert quote["metrics"]["growthRate"] < 0
        assert quote["metrics"]["peg"] is None

    def test_unknown_ticker_raises_not_found(self, stock_service):
        with pytest.raises(StockNotFoundError):
            stock_service.get_quote("ZZZZZ")

    def test_results_are_cached(self):
        factory = CountingTickerFactory()
        service = StockService(ticker_factory=factory, industry_factory=FakeIndustry)
        service.get_quote("AAPL")
        first = factory.calls["AAPL"]
        service.get_quote("AAPL")
        assert factory.calls["AAPL"] == first

    def test_rate_limit_becomes_provider_error(self):
        class YFRateLimitError(Exception):
            pass

        class Exploding:
            @property
            def info(self):
                raise YFRateLimitError("Too Many Requests")

        service = StockService(ticker_factory=lambda s: Exploding())
        with pytest.raises(DataProviderError, match="rate limiting"):
            service.get_quote("AAPL")

    def test_generic_failure_becomes_provider_error(self):
        class Exploding:
            @property
            def info(self):
                raise ConnectionError("boom")

        service = StockService(ticker_factory=lambda s: Exploding())
        with pytest.raises(DataProviderError):
            service.get_quote("AAPL")

    def test_missing_income_statement_still_returns_quote(self):
        class NoIncome(FakeTicker):
            @property
            def income_stmt(self):
                raise RuntimeError("no data")

            financials = income_stmt

        service = StockService(ticker_factory=NoIncome)
        quote = service.get_quote("AAPL")
        assert quote["metrics"]["growthRate"] is None
        assert quote["metrics"]["peRatio"] == 30.0


class TestInsights:
    def test_analyst_targets(self, stock_service):
        targets = stock_service.get_insights("AAPL")["analystTargets"]
        assert targets["mean"] == 240.0
        assert targets["upsidePercent"] == 20.0
        assert targets["recommendation"] == "buy"

    def test_earnings(self, stock_service):
        earnings = stock_service.get_insights("AAPL")["earnings"]
        assert date.fromisoformat(earnings["nextDate"]) > date.today()
        assert earnings["epsEstimate"] == 1.5

    def test_peers_exclude_self(self, stock_service):
        peers = stock_service.get_insights("AAPL")["peers"]
        tickers = [p["ticker"] for p in peers]
        assert "AAPL" not in tickers
        assert tickers == ["SONY", "XIACY"]

    def test_no_industry_key_means_no_peers(self, stock_service):
        assert stock_service.get_insights("PFE")["peers"] == []


class TestNews:
    def test_parses_both_formats_and_skips_bad_items(self, stock_service):
        articles = stock_service.get_news("AAPL")
        assert len(articles) == 2
        assert articles[0]["title"] == "AAPL beats estimates"
        assert articles[0]["publisher"] == "Example News"
        assert articles[1]["url"] == "https://example.com/b"
        assert articles[1]["publishedAt"].startswith("2023-")

    def test_limit(self, stock_service):
        assert len(stock_service.get_news("AAPL", limit=1)) == 1

    def test_unknown_ticker(self, stock_service):
        with pytest.raises(StockNotFoundError):
            stock_service.get_news("ZZZZZ")
