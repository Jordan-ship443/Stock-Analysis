"""End-to-end API tests using FastAPI's TestClient, a mocked DynamoDB (moto)
and fake stock data."""


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


class TestAuth:
    def test_register_and_me(self, client):
        response = client.post(
            "/api/auth/register", json={"username": "Jordan", "password": "secret123"}
        )
        assert response.status_code == 201
        body = response.json()
        assert body["username"] == "jordan"  # normalised to lower case
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
        assert me.json() == {"username": "jordan"}

    def test_duplicate_register(self, client, auth_headers):
        response = client.post(
            "/api/auth/register", json={"username": "jordan", "password": "secret123"}
        )
        assert response.status_code == 409

    def test_login(self, client, auth_headers):
        response = client.post(
            "/api/auth/login", json={"username": "jordan", "password": "secret123"}
        )
        assert response.status_code == 200
        assert response.json()["token"]

    def test_wrong_password(self, client, auth_headers):
        response = client.post(
            "/api/auth/login", json={"username": "jordan", "password": "wrongpass"}
        )
        assert response.status_code == 401

    def test_short_password_rejected(self, client):
        response = client.post("/api/auth/register", json={"username": "abc", "password": "1"})
        assert response.status_code == 422

    def test_bad_token(self, client):
        response = client.get("/api/auth/me", headers={"Authorization": "Bearer nope"})
        assert response.status_code == 401

    def test_missing_token(self, client):
        assert client.get("/api/auth/me").status_code == 401


class TestStocks:
    def test_lookup(self, client):
        response = client.get("/api/stocks/aapl")
        assert response.status_code == 200
        body = response.json()
        assert body["ticker"] == "AAPL"
        assert body["metrics"]["peg"] == 1.5

    def test_not_found_returns_404_with_message(self, client):
        response = client.get("/api/stocks/ZZZZZ")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]

    def test_invalid_symbol_returns_404(self, client):
        assert client.get("/api/stocks/$$$").status_code == 404

    def test_insights(self, client):
        body = client.get("/api/stocks/AAPL/insights").json()
        assert body["analystTargets"]["mean"] == 240.0
        assert body["peers"]

    def test_news(self, client):
        body = client.get("/api/stocks/AAPL/news?limit=5").json()
        assert body["ticker"] == "AAPL"
        assert len(body["articles"]) == 2

    def test_stock_lookup_does_not_require_login(self, client):
        assert client.get("/api/stocks/AAPL").status_code == 200


class TestFavorites:
    def test_requires_login(self, client):
        assert client.get("/api/favorites").status_code == 401
        assert client.post("/api/favorites", json={"ticker": "AAPL"}).status_code == 401

    def test_add_list_and_remove(self, client, auth_headers):
        response = client.post("/api/favorites", json={"ticker": "aapl"}, headers=auth_headers)
        assert response.status_code == 201
        # sector/industry come from the data provider, not the client
        assert response.json()["sector"] == "Technology"
        assert response.json()["industry"] == "Consumer Electronics"

        listing = client.get("/api/favorites", headers=auth_headers).json()
        assert len(listing["favorites"]) == 1
        fav = listing["favorites"][0]
        assert fav["ticker"] == "AAPL"
        assert fav["quote"]["metrics"]["growthRate"] == 20.0

        status = client.get("/api/favorites/AAPL", headers=auth_headers).json()
        assert status["isFavorite"] is True

        assert client.delete("/api/favorites/AAPL", headers=auth_headers).status_code == 204
        assert client.get("/api/favorites", headers=auth_headers).json()["favorites"] == []

    def test_cannot_favorite_unknown_ticker(self, client, auth_headers):
        response = client.post("/api/favorites", json={"ticker": "ZZZZZ"}, headers=auth_headers)
        assert response.status_code == 404

    def test_remove_missing_favorite(self, client, auth_headers):
        assert client.delete("/api/favorites/AAPL", headers=auth_headers).status_code == 404

    def test_filter_by_sector_and_industry(self, client, auth_headers):
        for ticker in ("AAPL", "PFE", "NKE"):
            client.post("/api/favorites", json={"ticker": ticker}, headers=auth_headers)

        tech = client.get("/api/favorites?sector=Technology", headers=auth_headers).json()
        assert [f["ticker"] for f in tech["favorites"]] == ["AAPL"]
        # filter options always reflect all of the user's favorites
        assert tech["filters"]["sectors"] == ["Consumer Cyclical", "Healthcare", "Technology"]

        shoes = client.get(
            "/api/favorites", params={"industry": "Footwear & Accessories"}, headers=auth_headers
        ).json()
        assert [f["ticker"] for f in shoes["favorites"]] == ["NKE"]

        filters = client.get("/api/favorites/filters", headers=auth_headers).json()
        assert "Healthcare" in filters["sectors"]

    def test_favorites_are_private_per_user(self, client, auth_headers):
        client.post("/api/favorites", json={"ticker": "AAPL"}, headers=auth_headers)
        other = client.post(
            "/api/auth/register", json={"username": "alex", "password": "secret123"}
        ).json()
        other_headers = {"Authorization": f"Bearer {other['token']}"}
        assert client.get("/api/favorites", headers=other_headers).json()["favorites"] == []
