import { describe, expect, it } from "vitest";
import {
  DASH,
  formatCurrency,
  formatDate,
  formatLargeNumber,
  formatNumber,
  formatPercent,
  formatRecommendation,
  ratingClass,
} from "../utils/format";

describe("formatNumber", () => {
  it("formats with two decimals", () => expect(formatNumber(1234.5)).toBe("1,234.50"));
  it("returns a dash for null/NaN", () => {
    expect(formatNumber(null)).toBe(DASH);
    expect(formatNumber(NaN)).toBe(DASH);
    expect(formatNumber(undefined)).toBe(DASH);
  });
});

describe("formatPercent", () => {
  it("adds a plus sign for gains", () => expect(formatPercent(12.3)).toBe("+12.30%"));
  it("keeps the minus sign for losses", () => expect(formatPercent(-4)).toBe("-4.00%"));
  it("handles missing", () => expect(formatPercent(null)).toBe(DASH));
});

describe("formatCurrency", () => {
  it("formats USD", () => expect(formatCurrency(199.5)).toBe("$199.50"));
  it("handles missing", () => expect(formatCurrency(undefined)).toBe(DASH));
});

describe("formatLargeNumber", () => {
  it("uses T/B/M suffixes", () => {
    expect(formatLargeNumber(3.2e12)).toBe("$3.20T");
    expect(formatLargeNumber(4.5e9)).toBe("$4.50B");
    expect(formatLargeNumber(-7.1e6)).toBe("-$7.10M");
  });
  it("can omit the currency symbol", () => expect(formatLargeNumber(2e9, false)).toBe("2.00B"));
});

describe("formatDate", () => {
  it("does not shift plain dates across timezones", () =>
    expect(formatDate("2026-01-29")).toBe("Jan 29, 2026"));
  it("handles bad input", () => {
    expect(formatDate(null)).toBe(DASH);
    expect(formatDate("not a date")).toBe(DASH);
  });
});

describe("ratingClass / formatRecommendation", () => {
  it("maps ratings to classes", () => {
    expect(ratingClass("good")).toBe("rating-good");
    expect(ratingClass("whatever")).toBe("rating-unknown");
  });
  it("title-cases recommendation keys", () => {
    expect(formatRecommendation("strong_buy")).toBe("Strong Buy");
    expect(formatRecommendation(null)).toBe(DASH);
  });
});
