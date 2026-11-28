import math

import pytest

from app.metrics import compute_metrics, growth_rate, lynch_verdict, pe_ratio, peg_ratio


class TestGrowthRate:
    def test_positive_growth(self):
        assert growth_rate(100, 120) == 20.0

    def test_negative_growth(self):
        assert growth_rate(100, 80) == -20.0

    def test_rounds_to_two_decimals(self):
        assert growth_rate(3, 4) == 33.33

    def test_beginning_zero_is_undefined(self):
        assert growth_rate(0, 50) is None

    def test_beginning_loss_is_undefined(self):
        assert growth_rate(-50, 100) is None

    @pytest.mark.parametrize("beginning,ending", [(None, 1), (1, None), (math.nan, 1), (1, "abc")])
    def test_missing_or_bad_data(self, beginning, ending):
        assert growth_rate(beginning, ending) is None


class TestPeRatio:
    def test_uses_trailing_pe_when_available(self):
        assert pe_ratio(trailing_pe=25.456) == 25.46

    def test_computes_from_price_and_eps(self):
        assert pe_ratio(price=100, eps=4) == 25.0

    def test_negative_earnings_have_no_pe(self):
        assert pe_ratio(price=100, eps=-2) is None

    def test_negative_trailing_pe_falls_back_to_none(self):
        assert pe_ratio(trailing_pe=-5) is None

    def test_no_data(self):
        assert pe_ratio() is None


class TestPegRatio:
    def test_basic(self):
        assert peg_ratio(20, 40) == 0.5

    def test_zero_growth(self):
        assert peg_ratio(20, 0) is None

    def test_negative_growth(self):
        assert peg_ratio(20, -10) is None

    def test_missing_pe(self):
        assert peg_ratio(None, 10) is None


class TestLynchVerdict:
    def test_pe_below_growth_is_good(self):
        verdict = lynch_verdict(pe=15, growth=30, peg=0.5)
        assert verdict["rating"] == "good"
        assert verdict["pe_below_growth"] is True

    def test_fair(self):
        assert lynch_verdict(pe=30, growth=20, peg=1.5)["rating"] == "fair"

    def test_expensive(self):
        verdict = lynch_verdict(pe=60, growth=20, peg=3)
        assert verdict["rating"] == "poor"
        assert verdict["pe_below_growth"] is False

    def test_shrinking_earnings(self):
        assert lynch_verdict(pe=20, growth=-5, peg=None)["rating"] == "poor"

    def test_unknown(self):
        assert lynch_verdict(pe=None, growth=None, peg=None)["rating"] == "unknown"

    def test_peg_exactly_one_is_fair(self):
        assert lynch_verdict(pe=20, growth=20, peg=1.0)["rating"] == "fair"


def test_compute_metrics_end_to_end():
    result = compute_metrics(100, 125, trailing_pe=20)
    assert result["growthRate"] == 25.0
    assert result["peRatio"] == 20.0
    assert result["peg"] == 0.8
    assert result["verdict"]["rating"] == "good"
