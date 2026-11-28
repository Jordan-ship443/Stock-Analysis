import pytest

from app.db import UserAlreadyExistsError


def test_create_tables_is_idempotent(db):
    db.create_tables()  # second call must not fail
    names = db.resource.meta.client.list_tables()["TableNames"]
    assert db.settings.users_table in names
    assert db.settings.favorites_table in names


def test_favorites_table_has_gsis(db):
    desc = db.resource.meta.client.describe_table(TableName=db.settings.favorites_table)
    index_names = {i["IndexName"] for i in desc["Table"]["GlobalSecondaryIndexes"]}
    assert index_names == {"UserSectorIndex", "UserIndustryIndex"}


class TestUsers:
    def test_create_and_get(self, db):
        db.create_user("jordan", "hash")
        assert db.get_user("jordan")["passwordHash"] == "hash"

    def test_duplicate_username(self, db):
        db.create_user("jordan", "hash")
        with pytest.raises(UserAlreadyExistsError):
            db.create_user("jordan", "other")

    def test_missing_user(self, db):
        assert db.get_user("nobody") is None


class TestFavorites:
    @pytest.fixture(autouse=True)
    def seed(self, db):
        db.add_favorite("jordan", "AAPL", "Apple", "Technology", "Consumer Electronics")
        db.add_favorite("jordan", "MSFT", "Microsoft", "Technology", "Software - Infrastructure")
        db.add_favorite("jordan", "PFE", "Pfizer", "Healthcare", "Drug Manufacturers - General")
        db.add_favorite("alex", "TSLA", "Tesla", "Consumer Cyclical", "Auto Manufacturers")

    def test_list_is_per_user(self, db):
        assert [f["ticker"] for f in db.list_favorites("jordan")] == ["AAPL", "MSFT", "PFE"]
        assert [f["ticker"] for f in db.list_favorites("alex")] == ["TSLA"]

    def test_filter_by_sector_uses_gsi(self, db):
        tickers = [f["ticker"] for f in db.list_favorites("jordan", sector="Technology")]
        assert tickers == ["AAPL", "MSFT"]

    def test_filter_by_industry_uses_gsi(self, db):
        result = db.list_favorites("jordan", industry="Drug Manufacturers - General")
        assert [f["ticker"] for f in result] == ["PFE"]

    def test_filter_by_both(self, db):
        result = db.list_favorites(
            "jordan", sector="Technology", industry="Consumer Electronics"
        )
        assert [f["ticker"] for f in result] == ["AAPL"]

    def test_filter_does_not_leak_other_users(self, db):
        assert db.list_favorites("jordan", sector="Consumer Cyclical") == []

    def test_is_favorite(self, db):
        assert db.is_favorite("jordan", "AAPL")
        assert not db.is_favorite("alex", "AAPL")

    def test_remove(self, db):
        assert db.remove_favorite("jordan", "AAPL") is True
        assert db.remove_favorite("jordan", "AAPL") is False
        assert not db.is_favorite("jordan", "AAPL")

    def test_adding_twice_overwrites(self, db):
        db.add_favorite("jordan", "AAPL", "Apple", "Technology", "Consumer Electronics")
        assert len(db.list_favorites("jordan")) == 3

    def test_categories(self, db):
        cats = db.favorite_categories("jordan")
        assert cats["sectors"] == ["Healthcare", "Technology"]
        assert "Consumer Electronics" in cats["industries"]
