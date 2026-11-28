import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import ErrorModal from "../components/ErrorModal";
import MetricsCard from "../components/MetricsCard";
import {
  formatCurrency,
  formatDate,
  formatLargeNumber,
  formatNumber,
  formatPercent,
  formatRecommendation,
} from "../utils/format";

function AnalystTargets({ targets, currency }) {
  if (!targets || targets.mean == null) {
    return <p className="muted">No analyst price targets available.</p>;
  }
  const { low, high, mean, current } = targets;
  const span = high - low;
  const pos = (v) => (span > 0 ? Math.min(100, Math.max(0, ((v - low) / span) * 100)) : 50);

  return (
    <>
      <div className="target-headline">
        <span className="big">{formatCurrency(mean, currency)}</span>
        <span className={targets.upsidePercent >= 0 ? "up" : "down"}>
          {formatPercent(targets.upsidePercent)} vs. current
        </span>
      </div>
      {span > 0 && (
        <div className="target-bar" aria-hidden="true">
          <div className="target-marker mean" style={{ left: `${pos(mean)}%` }} title="Mean target" />
          {current != null && (
            <div className="target-marker current" style={{ left: `${pos(current)}%` }} title="Current price" />
          )}
        </div>
      )}
      <dl className="facts">
        <div><dt>Low</dt><dd>{formatCurrency(low, currency)}</dd></div>
        <div><dt>Median</dt><dd>{formatCurrency(targets.median, currency)}</dd></div>
        <div><dt>High</dt><dd>{formatCurrency(high, currency)}</dd></div>
        <div><dt>Consensus</dt><dd>{formatRecommendation(targets.recommendation)}</dd></div>
        <div><dt>Analysts</dt><dd>{targets.analystCount ?? "—"}</dd></div>
      </dl>
    </>
  );
}

export default function StockDetailPage() {
  const { ticker } = useParams();
  const navigate = useNavigate();
  const [stock, setStock] = useState(null);
  const [insights, setInsights] = useState(null);
  const [news, setNews] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setStock(null);
    setInsights(null);
    setNews(null);

    api
      .getStock(ticker)
      .then((data) => {
        if (cancelled) return;
        setStock(data);
        // Only fetch extras once we know the ticker is real.
        api.getInsights(ticker).then((d) => !cancelled && setInsights(d)).catch(() => !cancelled && setInsights({}));
        api.getNews(ticker).then((d) => !cancelled && setNews(d.articles)).catch(() => !cancelled && setNews([]));
      })
      .catch((err) => {
        if (cancelled) return;
        setError({
          title: err.status === 404 ? "Ticker not found" : "Lookup failed",
          message: err.message,
        });
      });
    return () => {
      cancelled = true;
    };
  }, [ticker]);

  if (!stock) {
    return (
      <section className="page">
        {!error && <div className="loader" aria-label="Loading" />}
        <ErrorModal
          title={error?.title}
          message={error?.message}
          onClose={() => {
            setError(null);
            navigate("/");
          }}
        />
      </section>
    );
  }

  const currency = stock.currency;

  return (
    <section className="page">
      <Link to="/" className="back-link">← Back to search</Link>
      <MetricsCard stock={stock} showDetailsLink={false} />

      <div className="detail-grid">
        <article className="card">
          <h3>Analyst price targets</h3>
          {insights ? <AnalystTargets targets={insights.analystTargets} currency={currency} /> : <div className="loader small" />}
        </article>

        <article className="card">
          <h3>Upcoming earnings</h3>
          {insights ? (
            insights.earnings?.nextDate ? (
              <dl className="facts">
                <div><dt>Next report</dt><dd>{formatDate(insights.earnings.nextDate)}</dd></div>
                <div><dt>EPS estimate</dt><dd>{formatNumber(insights.earnings.epsEstimate)}</dd></div>
                <div><dt>Revenue estimate</dt><dd>{formatLargeNumber(insights.earnings.revenueEstimate)}</dd></div>
              </dl>
            ) : (
              <p className="muted">No upcoming earnings date published.</p>
            )
          ) : (
            <div className="loader small" />
          )}
        </article>

        <article className="card">
          <h3>Industry peers</h3>
          {insights ? (
            insights.peers?.length ? (
              <ul className="peer-list">
                {insights.peers.map((p) => (
                  <li key={p.ticker}>
                    <Link to={`/stock/${p.ticker}`}>
                      <strong>{p.ticker}</strong> <span className="muted">{p.name}</span>
                    </Link>
                    {p.rating && <span className="pill">{p.rating}</span>}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">No peer data available.</p>
            )
          ) : (
            <div className="loader small" />
          )}
        </article>
      </div>

      {stock.summary && (
        <article className="card">
          <h3>About {stock.name}</h3>
          <p className="summary">{stock.summary}</p>
          {stock.website && (
            <a href={stock.website} target="_blank" rel="noreferrer">
              {stock.website.replace(/^https?:\/\//, "")}
            </a>
          )}
        </article>
      )}

      <article className="card">
        <h3>Latest news for {stock.ticker}</h3>
        {news === null && <div className="loader small" />}
        {news?.length === 0 && <p className="muted">No recent news found.</p>}
        {news?.length > 0 && (
          <ul className="news-list">
            {news.map((a) => (
              <li key={a.url}>
                {a.thumbnail && <img src={a.thumbnail} alt="" loading="lazy" />}
                <div>
                  <a href={a.url} target="_blank" rel="noreferrer">{a.title}</a>
                  <p className="muted small">
                    {a.publisher}{a.publisher && a.publishedAt ? " · " : ""}{formatDate(a.publishedAt)}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </article>
    </section>
  );
}
