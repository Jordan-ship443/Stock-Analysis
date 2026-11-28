import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import ErrorModal from "../components/ErrorModal";
import MetricsCard from "../components/MetricsCard";

export default function FavoritesPage() {
  const [params, setParams] = useSearchParams();
  const sector = params.get("sector") || "";
  const industry = params.get("industry") || "";

  const [favorites, setFavorites] = useState(null);
  const [filters, setFilters] = useState({ sectors: [], industries: [] });
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    try {
      const data = await api.listFavorites({ sector, industry });
      setFavorites(data.favorites);
      setFilters(data.filters);
    } catch (err) {
      setFavorites([]);
      setError(err.message);
    }
  }, [sector, industry]);

  useEffect(() => {
    setFavorites(null);
    load();
  }, [load]);

  const setFilter = (key, value) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next);
  };

  // Remove a card right away when it is un-favorited, then refresh filter options.
  const handleFavoriteChange = (ticker, isFav) => {
    if (!isFav) {
      setFavorites((prev) => prev?.filter((f) => f.ticker !== ticker) ?? prev);
      api.listFavorites().then((d) => setFilters(d.filters)).catch(() => {});
    }
  };

  const filtered = Boolean(sector || industry);

  return (
    <section className="page">
      <div className="page-header">
        <h1>My favorites</h1>
        <div className="filters">
          <label>
            Sector
            <select value={sector} onChange={(e) => setFilter("sector", e.target.value)}>
              <option value="">All sectors</option>
              {filters.sectors.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </label>
          <label>
            Industry
            <select value={industry} onChange={(e) => setFilter("industry", e.target.value)}>
              <option value="">All industries</option>
              {filters.industries.map((i) => (
                <option key={i} value={i}>{i}</option>
              ))}
            </select>
          </label>
          {filtered && (
            <button className="btn btn-ghost" onClick={() => setParams({})}>
              Clear filters
            </button>
          )}
        </div>
      </div>

      {favorites === null && <div className="loader" aria-label="Loading" />}

      {favorites?.length === 0 && (
        <div className="empty card">
          {filtered ? (
            <p>No favorites match these filters.</p>
          ) : (
            <p>
              You have not saved any stocks yet. <Link to="/">Search for a ticker</Link> and press
              ☆ Favorite.
            </p>
          )}
        </div>
      )}

      <div className="favorites-grid">
        {favorites?.map((fav) =>
          fav.quote ? (
            <MetricsCard
              key={fav.ticker}
              stock={fav.quote}
              compact
              onFavoriteChange={handleFavoriteChange}
            />
          ) : (
            <article key={fav.ticker} className="card metrics-card compact">
              <h2 className="stock-title">
                <span className="ticker">{fav.ticker}</span>
                <span className="company">{fav.name}</span>
              </h2>
              <p className="muted">{fav.sector} · {fav.industry}</p>
              <p className="inline-error">Live data unavailable: {fav.error}</p>
            </article>
          ),
        )}
      </div>

      <ErrorModal message={error} onClose={() => setError(null)} />
    </section>
  );
}
