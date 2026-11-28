import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import ErrorModal from "../components/ErrorModal";
import MetricsCard from "../components/MetricsCard";
import SearchBar from "../components/SearchBar";

export default function HomePage() {
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const [stock, setStock] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const lookup = useCallback(async (ticker) => {
    setLoading(true);
    try {
      setStock(await api.getStock(ticker));
    } catch (err) {
      setStock(null);
      setError({
        title: err.status === 404 ? "Ticker not found" : "Lookup failed",
        message: err.message,
      });
    } finally {
      setLoading(false);
    }
  }, []);

  // The ticker lives in the URL (?q=AAPL) so results survive refresh and back/forward.
  useEffect(() => {
    if (query) lookup(query);
    else setStock(null);
  }, [query, lookup]);

  return (
    <section className="page">
      <div className="hero">
        <h1>Find stocks the Peter Lynch way</h1>
        <p className="muted">
          Look up any US ticker to see its 1-year earnings growth, P/E ratio and PEG. Lynch looked
          for companies whose P/E is lower than their growth rate, which means a PEG below 1.
        </p>
        <SearchBar
          key={query}
          initialValue={query}
          loading={loading}
          onSearch={(t) => (t === query ? lookup(t) : setParams({ q: t }))}
        />
      </div>

      {loading && <div className="loader" aria-label="Loading" />}
      {!loading && stock && <MetricsCard stock={stock} />}

      <ErrorModal
        title={error?.title}
        message={error?.message}
        onClose={() => setError(null)}
      />
    </section>
  );
}
