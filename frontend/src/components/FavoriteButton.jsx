import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../context/AuthContext";

export default function FavoriteButton({ ticker, onChange }) {
  const { isLoggedIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [isFavorite, setIsFavorite] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setError("");
    if (!isLoggedIn) {
      setIsFavorite(false);
      return undefined;
    }
    api
      .favoriteStatus(ticker)
      .then((res) => !cancelled && setIsFavorite(res.isFavorite))
      .catch(() => !cancelled && setIsFavorite(false));
    return () => {
      cancelled = true;
    };
  }, [ticker, isLoggedIn]);

  const toggle = async () => {
    if (!isLoggedIn) {
      navigate("/login", { state: { from: location.pathname + location.search } });
      return;
    }
    setBusy(true);
    setError("");
    try {
      if (isFavorite) {
        await api.removeFavorite(ticker);
        setIsFavorite(false);
        onChange?.(ticker, false);
      } else {
        await api.addFavorite(ticker);
        setIsFavorite(true);
        onChange?.(ticker, true);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="favorite-wrap">
      <button
        type="button"
        className={`btn btn-favorite ${isFavorite ? "active" : ""}`}
        onClick={toggle}
        disabled={busy}
        aria-pressed={isFavorite}
        title={isLoggedIn ? "" : "Log in to save favorites"}
      >
        {isFavorite ? "★ Favorited" : "☆ Favorite"}
      </button>
      {error && <span className="inline-error">{error}</span>}
    </span>
  );
}
