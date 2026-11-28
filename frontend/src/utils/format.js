// Display helpers. Every function returns "—" for missing values so the UI
// never shows "null", "NaN" or "undefined".

export const DASH = "—";

const isNum = (v) => typeof v === "number" && Number.isFinite(v);

export function formatNumber(value, digits = 2) {
  if (!isNum(value)) return DASH;
  return value.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatCurrency(value, currency = "USD") {
  if (!isNum(value)) return DASH;
  try {
    return value.toLocaleString("en-US", { style: "currency", currency });
  } catch {
    return `$${formatNumber(value)}`;
  }
}

export function formatPercent(value, { sign = true } = {}) {
  if (!isNum(value)) return DASH;
  const prefix = sign && value > 0 ? "+" : "";
  return `${prefix}${formatNumber(value)}%`;
}

export function formatLargeNumber(value, currency = true) {
  if (!isNum(value)) return DASH;
  const abs = Math.abs(value);
  const units = [
    [1e12, "T"],
    [1e9, "B"],
    [1e6, "M"],
    [1e3, "K"],
  ];
  const prefix = (value < 0 ? "-" : "") + (currency ? "$" : "");
  for (const [size, label] of units) {
    if (abs >= size) return `${prefix}${(abs / size).toFixed(2)}${label}`;
  }
  return `${prefix}${abs.toFixed(0)}`;
}

export function formatDate(value) {
  if (!value) return DASH;
  // Plain YYYY-MM-DD strings are dates, not instants: avoid a timezone shift.
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? new Date(`${value}T12:00:00`)
    : new Date(value);
  if (Number.isNaN(date.getTime())) return DASH;
  return date.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });
}

export function ratingClass(rating) {
  return { good: "rating-good", fair: "rating-fair", poor: "rating-poor" }[rating] || "rating-unknown";
}

export function formatRecommendation(key) {
  if (!key) return DASH;
  return key
    .split(/[_\s]+/)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}
