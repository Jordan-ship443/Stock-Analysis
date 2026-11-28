import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import ErrorModal from "../components/ErrorModal";
import MetricsCard from "../components/MetricsCard";
import SearchBar from "../components/SearchBar";
import { AuthProvider } from "../context/AuthContext";

const routerFuture = { v7_startTransition: true, v7_relativeSplatPath: true };

const sampleStock = {
  ticker: "AAPL",
  name: "Apple Inc.",
  price: 200,
  currency: "USD",
  sector: "Technology",
  industry: "Consumer Electronics",
  marketCap: 3e12,
  fiftyTwoWeekHigh: 237,
  fiftyTwoWeekLow: 164,
  netIncome: { ending: { year: "2025", value: 120e9 }, beginning: { year: "2024", value: 100e9 } },
  metrics: {
    growthRate: 20,
    peRatio: 15,
    peg: 0.75,
    verdict: { label: "Lynch buy zone: P/E below growth (PEG < 1)", rating: "good", pe_below_growth: true },
  },
};

function jsonResponse(status, body) {
  return Promise.resolve({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(body),
  });
}

function renderWithProviders(ui, { route = "/" } = {}) {
  return render(
    <MemoryRouter initialEntries={[route]} future={routerFuture}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ErrorModal", () => {
  it("renders nothing without a message", () => {
    const { container } = render(<ErrorModal message={null} onClose={() => {}} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("shows the message and closes on OK", async () => {
    const onClose = vi.fn();
    render(<ErrorModal title="Ticker not found" message="Ticker 'ZZZZ' was not found." onClose={onClose} />);
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(screen.getByText("Ticker 'ZZZZ' was not found.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "OK" }));
    expect(onClose).toHaveBeenCalled();
  });

  it("closes on Escape", async () => {
    const onClose = vi.fn();
    render(<ErrorModal message="Oops" onClose={onClose} />);
    await userEvent.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalled();
  });
});

describe("SearchBar", () => {
  it("upper-cases and submits the ticker", async () => {
    const onSearch = vi.fn();
    render(<SearchBar onSearch={onSearch} />);
    await userEvent.type(screen.getByLabelText("Ticker symbol"), "msft");
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onSearch).toHaveBeenCalledWith("MSFT");
  });

  it("disables search when empty", () => {
    render(<SearchBar onSearch={() => {}} />);
    expect(screen.getByRole("button", { name: "Search" })).toBeDisabled();
  });
});

describe("MetricsCard", () => {
  it("shows growth rate, P/E, PEG and the verdict", () => {
    renderWithProviders(<MetricsCard stock={sampleStock} />);
    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getByText("+20.00%")).toBeInTheDocument();
    expect(screen.getByText("15.00")).toBeInTheDocument();
    expect(screen.getByText("0.75")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("PEG < 1");
    expect(screen.getByText("Below growth rate ✓")).toBeInTheDocument();
  });

  it("shows dashes when metrics are missing", () => {
    const stock = {
      ...sampleStock,
      metrics: { growthRate: null, peRatio: null, peg: null, verdict: { label: "Not enough data", rating: "unknown", pe_below_growth: null } },
    };
    renderWithProviders(<MetricsCard stock={stock} />);
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(3);
  });
});

describe("App routing", () => {
  it("shows the not-found pop-up for an unknown ticker", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() =>
      jsonResponse(404, { detail: "Ticker 'ZZZZZ' was not found." }),
    );
    renderWithProviders(<App />);
    await userEvent.type(screen.getByLabelText("Ticker symbol"), "zzzzz");
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByRole("alertdialog")).toHaveTextContent("Ticker not found");
    expect(screen.getByText("Ticker 'ZZZZZ' was not found.")).toBeInTheDocument();
  });

  it("shows metrics after a successful search", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() => jsonResponse(200, sampleStock));
    renderWithProviders(<App />);
    await userEvent.type(screen.getByLabelText("Ticker symbol"), "aapl");
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("+20.00%")).toBeInTheDocument();
  });

  it("redirects to login when visiting favorites logged out", () => {
    renderWithProviders(<App />, { route: "/favorites" });
    expect(screen.getByRole("heading", { name: "Log in" })).toBeInTheDocument();
  });

  it("logs in and lands on favorites", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      if (url === "/api/auth/login") return jsonResponse(200, { token: "t", username: "jordan" });
      if (url.startsWith("/api/favorites")) {
        return jsonResponse(200, { favorites: [], filters: { sectors: [], industries: [] } });
      }
      return jsonResponse(404, { detail: "nope" });
    });
    renderWithProviders(<App />, { route: "/login" });
    await userEvent.type(screen.getByLabelText("Username"), "jordan");
    await userEvent.type(screen.getByLabelText("Password"), "secret123");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("heading", { name: "My favorites" })).toBeInTheDocument();
    expect(screen.getByText("Hi, jordan")).toBeInTheDocument();
  });

  it("renders a 404 page for unknown routes", () => {
    render(
      <MemoryRouter initialEntries={["/nope"]} future={routerFuture}>
        <AuthProvider>
          <Routes>
            <Route path="*" element={<App />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText("Page not found")).toBeInTheDocument();
  });
});
