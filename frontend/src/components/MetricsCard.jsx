import { Link } from "react-router-dom";
import {
  formatCurrency,
  formatLargeNumber,
  formatNumber,
  formatPercent,
  ratingClass,
} from "../utils/format";
import FavoriteButton from "./FavoriteButton";

// Shows the three required metrics (growth rate, P/E, PEG) for one stock.
export default function MetricsCard({ stock, showDetailsLink = true, compact = false, onFavoriteChange }) {
  const { metrics, netIncome } = stock;
  const verdict = metrics.verdict;

  return (
    <article className={`card metrics-card ${compact ? "compact" : ""}`}>
      <header className="card-header">
        <div>
          <h2 className="stock-title">
            <span className="ticker">{stock.ticker}</span>
            <span className="company">{stock.name}</span>
          </h2>
          <p className="muted">
            {stock.sector} · {stock.industry}
          </p>
        </div>
        <div className="price-block">
          <span className="price">{formatCurrency(stock.price, stock.currency)}</span>
          <FavoriteButton ticker={stock.ticker} onChange={onFavoriteChange} />
        </div>
      </header>

      <div className="metric-grid">
        <div className="metric">
          <span className="metric-label">Growth rate (1 yr)</span>
          <span className="metric-value">{formatPercent(metrics.growthRate)}</span>
          <span className="metric-hint">
            Net income {netIncome?.beginning?.year ?? "—"} → {netIncome?.ending?.year ?? "—"}
          </span>
        </div>
        <div className="metric">
          <span className="metric-label">P/E ratio</span>
          <span className="metric-value">{formatNumber(metrics.peRatio)}</span>
          <span className="metric-hint">
            {verdict.pe_below_growth === true && "Below growth rate ✓"}
            {verdict.pe_below_growth === false && "Above growth rate"}
            {verdict.pe_below_growth == null && "Trailing 12 months"}
          </span>
        </div>
        <div className="metric">
          <span className="metric-label">PEG (P/E ÷ growth)</span>
          <span className="metric-value">{formatNumber(metrics.peg)}</span>
          <span className="metric-hint">Lynch target: below 1</span>
        </div>
      </div>

      <div className={`verdict ${ratingClass(verdict.rating)}`} role="status">
        {verdict.label}
      </div>

      {!compact && (
        <dl className="facts">
          <div>
            <dt>Market cap</dt>
            <dd>{formatLargeNumber(stock.marketCap)}</dd>
          </div>
          <div>
            <dt>52-week range</dt>
            <dd>
              {formatCurrency(stock.fiftyTwoWeekLow, stock.currency)} –{" "}
              {formatCurrency(stock.fiftyTwoWeekHigh, stock.currency)}
            </dd>
          </div>
          <div>
            <dt>Net income ({netIncome?.ending?.year ?? "latest"})</dt>
            <dd>{formatLargeNumber(netIncome?.ending?.value)}</dd>
          </div>
          <div>
            <dt>Net income ({netIncome?.beginning?.year ?? "prior"})</dt>
            <dd>{formatLargeNumber(netIncome?.beginning?.value)}</dd>
          </div>
        </dl>
      )}

      {showDetailsLink && (
        <Link className="details-link" to={`/stock/${stock.ticker}`}>
          In-depth view: analyst targets, earnings, peers, news →
        </Link>
      )}
    </article>
  );
}
