# StockLookup

A full-stack stock screener built around Peter Lynch's rule of thumb: **buy companies whose P/E ratio is lower than their earnings growth rate**. Enter a ticker to see its 1-year net income growth, its P/E ratio and its PEG ratio. Save favorites to DynamoDB, filter them by sector or industry, and open an in-depth page with analyst price targets, upcoming earnings, industry peers and the latest news.

| Layer    | Technology                                                       |
| -------- | ---------------------------------------------------------------- |
| Frontend | React 18, React Router 6, Vite, Vitest + Testing Library         |
| Backend  | Python 3.12, FastAPI, yfinance, PyJWT, bcrypt, pytest + moto     |
| Database | Amazon DynamoDB (DynamoDB Local in Docker, or AWS)               |
| Ops      | Docker Compose, nginx, GitHub Actions CI                         |

---

![StockLookup paper prototype](docs/paper-prototype.png)

Paper prototype: [docs/paper-prototype.pdf](docs/paper-prototype.pdf)



1. [Features](#features)
2. [Quick start (Docker)](#quick-start-docker)
3. [Running without Docker](#running-without-docker)
4. [Running the tests](#running-the-tests)
5. [How the metrics are calculated](#how-the-metrics-are-calculated)
6. [Architecture](#architecture)
7. [DynamoDB design](#dynamodb-design)
8. [API reference](#api-reference)
9. [Configuration](#configuration)
10. [Using real AWS DynamoDB](#using-real-aws-dynamodb)
11. [Project structure](#project-structure)
12. [Troubleshooting](#troubleshooting)

---

## Features

**Core**
- Look up any US stock by ticker symbol
- **Growth rate**: computed from the last two annual net income figures
- **P/E ratio**: trailing twelve months
- **PEG ratio** (P/E ÷ growth), with a Lynch verdict: *buy zone* (< 1), *fair* (1–2), *expensive* (> 2)
- A **pop-up error dialog** when a ticker is not found

**Full credit**
- Favorite a stock; favorites are stored in **DynamoDB**
- Favorites page shows every saved stock with live metrics
- The stock's **sector and industry** are stored with each favorite, using **Global Secondary Indexes**
- **Filter favorites** by sector and/or industry; each filter is a GSI query, not a table scan

**Next level**
- **Login and registration** (bcrypt-hashed passwords, JWT sessions)
- **Routing**: `/` search, `/stock/:ticker` in-depth view, `/favorites`, `/login`, `/register`
- Favorites are **private to each user**
- In-depth view with **analyst price targets** (low / mean / median / high, upside %, consensus), **upcoming earnings** (date, EPS and revenue estimates) and **industry peers**
- **Latest news** for the selected ticker

**Production touches**
- In-memory caching of stock data (5 min TTL) to stay under Yahoo's rate limits
- Clear handling of rate limits, provider outages, and companies with losses (no fake numbers)
- Shareable URLs (`/?q=AAPL`, `/favorites?sector=Technology`) that survive a refresh
- 107 automated tests (82 backend, 25 frontend) and CI on every push

---

## Quick start (Docker)

**Requirements:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) (includes Docker Compose). No API keys and no AWS account are needed.

```bash
git clone https://github.com/Jordan-ship443/Stock-Analysis.git
cd Stock-Analysis
docker compose up --build
```

When the logs show `DynamoDB tables are ready`, open:

| URL                          | What                              |
| ---------------------------- | --------------------------------- |
| http://localhost:3000        | The app                           |
| http://localhost:8080/docs   | Interactive API docs (Swagger UI) |

**Try it:**
1. Search `AAPL`. Growth rate, P/E and PEG appear.
2. Search `ZZZZZ`. The *Ticker not found* pop-up appears.
3. Click **Sign up** and create an account.
4. Search a few stocks (`MSFT`, `PFE`, `NKE`, `TSLA`) and press **☆ Favorite** on each.
5. Open **My Favorites** and filter by sector or industry.
6. Click **In-depth view** on any stock for analyst targets, earnings, peers and news.

Stop with `Ctrl+C`. Favorites and accounts are kept in a Docker volume. `docker compose down -v` wipes them.

---

## Running without Docker

You need **Python 3.11+**, **Node 18+**, and a DynamoDB endpoint.

### 1. Start DynamoDB Local

The easiest option is still Docker, just for the database:

```bash
docker run -p 8000:8000 amazon/dynamodb-local
```

Alternatively, [download DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html) (needs Java), or [use real AWS](#using-real-aws-dynamodb).

### 2. Backend (terminal 1)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export DYNAMODB_ENDPOINT=http://localhost:8000   # Windows PowerShell: $env:DYNAMODB_ENDPOINT="http://localhost:8000"
uvicorn app.main:app --reload --port 8080
```

The tables are created automatically on startup.

### 3. Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` requests to `http://localhost:8080`.

---

## Running the tests

The tests never touch the network or real AWS. DynamoDB is mocked with **moto**, and Yahoo Finance is replaced with fake data.

```bash
# Backend: 82 tests
cd backend
pip install -r requirements-dev.txt
pytest --cov=app --cov-report=term-missing

# Frontend: 25 tests
cd frontend
npm install
npm test
```

| Suite                              | Covers                                                                    |
| ---------------------------------- | ------------------------------------------------------------------------- |
| `backend/tests/test_metrics.py`    | Growth rate, P/E, PEG and verdict math, including edge cases (losses, zero, NaN) |
| `backend/tests/test_stock_service.py` | Ticker validation, yfinance parsing, caching, rate-limit handling, insights, news |
| `backend/tests/test_db.py`         | Table and GSI creation, users, favorites CRUD, sector/industry GSI queries, per-user isolation |
| `backend/tests/test_api.py`        | Every endpoint end to end: auth, 404 for bad tickers, favorites flow, filters, privacy |
| `frontend/src/__tests__/format.test.js` | All display formatters                                               |
| `frontend/src/__tests__/components.test.jsx` | Error pop-up, search bar, metrics card, routing, login redirect, not-found flow |

GitHub Actions (`.github/workflows/ci.yml`) runs both suites and a production build on every push and pull request.

---

## How the metrics are calculated

All formulas are in `backend/app/metrics.py`.

**1-year growth rate**
```
Growth Rate = (Ending Net Income − Beginning Net Income) / Beginning Net Income × 100
```
"Ending" is the most recent annual net income and "beginning" is the year before, both from the income statement (`yfinance Ticker.income_stmt`). If the beginning year was a loss or zero, growth is reported as unavailable, because a percentage change off a negative base is meaningless.

**P/E ratio**: Yahoo's trailing P/E. If that is missing, it is computed as `price / trailing EPS`. Companies with negative earnings have no P/E.

**PEG ratio**
```
PEG = P/E ÷ Growth Rate
```

**Lynch's rule.** Lynch targeted companies whose **P/E is lower than their growth rate**. Dividing both sides by growth shows that is exactly **PEG < 1**:

| PEG     | Verdict                         |
| ------- | ------------------------------- |
| < 1     | Lynch buy zone: P/E below growth |
| 1 – 2   | Fairly valued                   |
| > 2     | Expensive relative to growth    |
| n/a     | Shrinking earnings or not enough data |

> The assignment text says "PEG > 1", but when growth is higher than P/E, P/E ÷ growth is *less* than 1. The app uses the mathematically correct PEG < 1 as the target.

---

## Architecture

```
┌──────────────┐   /api/*   ┌──────────────────┐   boto3   ┌─────────────────┐
│ React (Vite) │ ─────────► │ FastAPI backend  │ ────────► │ DynamoDB        │
│ nginx :3000  │            │ :8080            │           │ (Local or AWS)  │
└──────────────┘            │  ├ metrics.py    │           └─────────────────┘
                            │  ├ stock_service │  yfinance ┌─────────────────┐
                            │  │  (TTL cache)  │ ────────► │ Yahoo Finance   │
                            │  └ JWT auth      │           └─────────────────┘
                            └──────────────────┘
```

- **Why yfinance?** It needs no API key and has no daily cap like Alpha Vantage's 25 requests. One library covers quotes, financial statements, analyst targets, earnings calendars, industry peers and news.
- **Caching:** each ticker's data is cached for 5 minutes (`CACHE_TTL_SECONDS`), so the favorites page and repeated demos do not trigger Yahoo's rate limiter.
- **Separation:** the metric math is pure functions, the data provider is injected (so tests swap in fakes), and the DB layer is one class. Each is tested on its own.
- **Security:** passwords are hashed with bcrypt and sessions use signed JWTs. Sector and industry are looked up server-side when favoriting, never taken from the client. Every favorites query is scoped to the logged-in user.

---

## DynamoDB design

**`stocklookup-users`**

| Key          | Type | Notes          |
| ------------ | ---- | -------------- |
| `username` (PK) | S | Lower-cased    |
| `passwordHash`  | S | bcrypt         |
| `createdAt`     | S | ISO timestamp  |

**`stocklookup-favorites`**

| Key            | Type | Notes                                      |
| -------------- | ---- | ------------------------------------------ |
| `userId` (PK)  | S    | Owner's username                           |
| `ticker` (SK)  | S    | e.g. `AAPL`                                |
| `name`         | S    | Company name                               |
| `sector`       | S    | e.g. Technology, Healthcare, Consumer Cyclical |
| `industry`     | S    | e.g. Auto Manufacturers, Apparel Retail    |
| `addedAt`      | S    | ISO timestamp                              |

**Global Secondary Indexes**

| Index               | Partition key | Sort key   | Answers                                  |
| ------------------- | ------------- | ---------- | ---------------------------------------- |
| `UserSectorIndex`   | `userId`      | `sector`   | "My favorites in Healthcare"             |
| `UserIndustryIndex` | `userId`      | `industry` | "My favorites in Auto Manufacturers"     |

Every read belongs to one user, so `userId` is the partition key on the table and on both indexes. Filtering by sector or industry is then a single `Query` on the index, never a `Scan` of everyone's data. Both a broad *sector* (tech, healthcare) and a specific *industry* (auto, clothing/apparel) are stored, so users can filter at either level. Tables use on-demand (`PAY_PER_REQUEST`) billing and are created automatically at startup.

---

## API reference

Full interactive docs: http://localhost:8080/docs

| Method | Path                              | Auth | Description                                   |
| ------ | --------------------------------- | ---- | --------------------------------------------- |
| GET    | `/api/health`                     |      | Health check                                  |
| POST   | `/api/auth/register`              |      | `{username, password}` → `{token, username}`  |
| POST   | `/api/auth/login`                 |      | `{username, password}` → `{token, username}`  |
| GET    | `/api/auth/me`                    | ✓    | Current user                                  |
| GET    | `/api/stocks/{ticker}`            |      | Quote, growth rate, P/E, PEG, verdict. **404** if not found |
| GET    | `/api/stocks/{ticker}/insights`   |      | Analyst targets, upcoming earnings, peers     |
| GET    | `/api/stocks/{ticker}/news?limit=10` |   | Latest news articles                          |
| GET    | `/api/favorites?sector=&industry=` | ✓   | User's favorites with live metrics + filter options |
| GET    | `/api/favorites/filters`          | ✓    | Distinct sectors/industries in user's favorites |
| GET    | `/api/favorites/{ticker}`         | ✓    | `{isFavorite}`                                |
| POST   | `/api/favorites`                  | ✓    | `{ticker}`; sector/industry looked up and stored |
| DELETE | `/api/favorites/{ticker}`         | ✓    | Remove a favorite                             |

Send authenticated requests with `Authorization: Bearer <token>`.

Example response for `GET /api/stocks/AAPL` (abridged):

```json
{
  "ticker": "AAPL",
  "name": "Apple Inc.",
  "price": 200.0,
  "sector": "Technology",
  "industry": "Consumer Electronics",
  "netIncome": {
    "ending":    { "year": "2025", "value": 112010000000 },
    "beginning": { "year": "2024", "value": 93736000000 }
  },
  "metrics": {
    "growthRate": 19.5,
    "peRatio": 30.1,
    "peg": 1.54,
    "verdict": { "label": "Fairly valued (PEG 1-2)", "rating": "fair", "pe_below_growth": false }
  }
}
```

---

## Configuration

Every setting has a working default; nothing has to be set. To override, set environment variables, or copy `.env.example` to `.env` (Docker Compose reads `JWT_SECRET` from it).

| Variable             | Default                                   | Purpose |
| -------------------- | ----------------------------------------- | ------- |
| `DYNAMODB_ENDPOINT`  | *(empty → AWS)*; `http://dynamodb:8000` in Compose | DynamoDB Local URL |
| `AWS_REGION`         | `us-east-1`                               | AWS region |
| `USERS_TABLE`        | `stocklookup-users`                         | Users table name |
| `FAVORITES_TABLE`    | `stocklookup-favorites`                     | Favorites table name |
| `CREATE_TABLES`      | `true`                                    | Create tables on startup |
| `JWT_SECRET`         | *(random each start)*                     | Token signing key; set it so logins survive restarts |
| `JWT_EXPIRE_MINUTES` | `720`                                     | Session length (12 h) |
| `CACHE_TTL_SECONDS`  | `300`                                     | Stock data cache lifetime |
| `CORS_ORIGINS`       | `http://localhost:5173,http://localhost:3000` | Allowed browser origins |

---

## Using real AWS DynamoDB

1. Configure AWS credentials (`aws configure`, or set `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`). The IAM user needs `dynamodb:CreateTable`, `DescribeTable`, `ListTables`, `PutItem`, `GetItem`, `DeleteItem` and `Query`.
2. Leave `DYNAMODB_ENDPOINT` **unset**.
3. Start the backend. Both tables and their GSIs are created in your account.

With Docker Compose, remove the `DYNAMODB_ENDPOINT` line under `backend` and add your AWS variables there.

---

## Project structure

```
stock-analysis/
├── docker-compose.yml          # dynamodb-local + backend + frontend
├── .env.example                # optional overrides
├── .github/workflows/ci.yml    # tests + build on every push
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app, startup table creation
│   │   ├── config.py           # env-based settings
│   │   ├── metrics.py          # growth / P/E / PEG / verdict (pure functions)
│   │   ├── stock_service.py    # yfinance wrapper + TTL cache
│   │   ├── db.py               # DynamoDB tables, GSIs, queries
│   │   ├── auth.py             # bcrypt + JWT
│   │   ├── dependencies.py     # DI: db, stock service, current user
│   │   ├── schemas.py          # request validation
│   │   └── routes/             # auth.py, stocks.py, favorites.py
│   ├── tests/                  # pytest suites + yfinance fakes
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── Dockerfile
└── frontend/
    ├── src/
    │   ├── App.jsx             # routes
    │   ├── api.js              # fetch wrapper + session storage
    │   ├── context/AuthContext.jsx
    │   ├── components/         # NavBar, SearchBar, MetricsCard, FavoriteButton, ErrorModal, ProtectedRoute
    │   ├── pages/              # HomePage, StockDetailPage, FavoritesPage, AuthPage
    │   ├── utils/format.js
    │   └── __tests__/          # Vitest suites
    ├── nginx.conf              # serves the SPA, proxies /api
    ├── vite.config.js
    └── Dockerfile
```

---

## Troubleshooting

| Problem | Fix |
| ------- | --- |
| "Yahoo Finance is rate limiting requests" | Wait about a minute. Results are cached for 5 minutes after the first success. |
| "Could not reach the stock data provider" | Check your internet connection; Yahoo may be briefly down. Run `pip install -U yfinance` (Yahoo changes its site often and yfinance updates to match). |
| A metric shows "—" | The data isn't available or isn't meaningful, e.g. no P/E for a company with losses, or no growth rate when the prior year was a loss. |
| Logged out after restarting Docker | Set `JWT_SECRET` in a `.env` file next to `docker-compose.yml`. |
| Port 3000, 8080 or 8000 already in use | Change the left-hand port in `docker-compose.yml`, e.g. `"3001:80"`. |
| Backend logs "Waiting for DynamoDB" | Normal for a few seconds while DynamoDB Local starts. |

---

*Data from Yahoo Finance via yfinance. For educational use only, not investment advice.*
