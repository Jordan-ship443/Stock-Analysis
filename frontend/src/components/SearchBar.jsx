import { useState } from "react";

export default function SearchBar({ onSearch, loading = false, initialValue = "" }) {
  const [value, setValue] = useState(initialValue);

  const submit = (e) => {
    e.preventDefault();
    const ticker = value.trim().toUpperCase();
    if (ticker) onSearch(ticker);
  };

  return (
    <form className="search-bar" onSubmit={submit} role="search">
      <label htmlFor="ticker-input" className="visually-hidden">
        Ticker symbol
      </label>
      <input
        id="ticker-input"
        type="text"
        placeholder="Enter a ticker, e.g. AAPL"
        value={value}
        onChange={(e) => setValue(e.target.value.toUpperCase())}
        maxLength={10}
        autoComplete="off"
        spellCheck="false"
      />
      <button className="btn btn-primary" type="submit" disabled={loading || !value.trim()}>
        {loading ? "Searching…" : "Search"}
      </button>
    </form>
  );
}
