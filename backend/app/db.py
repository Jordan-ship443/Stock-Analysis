"""DynamoDB data access.

Tables
------
stocklookup-users
    PK  username (S)
    attributes: passwordHash, createdAt

stocklookup-favorites
    PK  userId (S)     - the username of the owner
    SK  ticker (S)
    attributes: name, sector, industry, addedAt

    GSI UserSectorIndex    PK userId, SK sector
    GSI UserIndustryIndex  PK userId, SK industry

Why these keys: every favorites read is scoped to one user, so userId is the
partition key. The two GSIs let us answer "this user's favorites in sector X"
or "...in industry Y" with a Query instead of a full-table Scan.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from .config import Settings

SECTOR_INDEX = "UserSectorIndex"
INDUSTRY_INDEX = "UserIndustryIndex"


class UserAlreadyExistsError(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, settings: Settings, resource: Any | None = None):
        self.settings = settings
        if resource is None:
            kwargs: dict[str, Any] = {"region_name": settings.aws_region}
            if settings.dynamodb_endpoint:
                kwargs["endpoint_url"] = settings.dynamodb_endpoint
                # DynamoDB Local accepts any credentials; supply dummies so boto3
                # does not go looking for real AWS credentials.
                kwargs.setdefault("aws_access_key_id", "local")
                kwargs.setdefault("aws_secret_access_key", "local")
            resource = boto3.resource("dynamodb", **kwargs)
        self.resource = resource
        self.users = resource.Table(settings.users_table)
        self.favorites = resource.Table(settings.favorites_table)

    # ------------------------------------------------------------------ setup
    def create_tables(self) -> None:
        """Create both tables if they do not exist yet (idempotent)."""
        client = self.resource.meta.client
        existing = set(client.list_tables().get("TableNames", []))

        if self.settings.users_table not in existing:
            self.resource.create_table(
                TableName=self.settings.users_table,
                KeySchema=[{"AttributeName": "username", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "username", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            ).wait_until_exists()

        if self.settings.favorites_table not in existing:
            self.resource.create_table(
                TableName=self.settings.favorites_table,
                KeySchema=[
                    {"AttributeName": "userId", "KeyType": "HASH"},
                    {"AttributeName": "ticker", "KeyType": "RANGE"},
                ],
                AttributeDefinitions=[
                    {"AttributeName": "userId", "AttributeType": "S"},
                    {"AttributeName": "ticker", "AttributeType": "S"},
                    {"AttributeName": "sector", "AttributeType": "S"},
                    {"AttributeName": "industry", "AttributeType": "S"},
                ],
                GlobalSecondaryIndexes=[
                    {
                        "IndexName": SECTOR_INDEX,
                        "KeySchema": [
                            {"AttributeName": "userId", "KeyType": "HASH"},
                            {"AttributeName": "sector", "KeyType": "RANGE"},
                        ],
                        "Projection": {"ProjectionType": "ALL"},
                    },
                    {
                        "IndexName": INDUSTRY_INDEX,
                        "KeySchema": [
                            {"AttributeName": "userId", "KeyType": "HASH"},
                            {"AttributeName": "industry", "KeyType": "RANGE"},
                        ],
                        "Projection": {"ProjectionType": "ALL"},
                    },
                ],
                BillingMode="PAY_PER_REQUEST",
            ).wait_until_exists()

    # ------------------------------------------------------------------ users
    def create_user(self, username: str, password_hash: str) -> dict:
        item = {"username": username, "passwordHash": password_hash, "createdAt": _now()}
        try:
            self.users.put_item(
                Item=item, ConditionExpression="attribute_not_exists(username)"
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise UserAlreadyExistsError(username) from exc
            raise
        return item

    def get_user(self, username: str) -> Optional[dict]:
        return self.users.get_item(Key={"username": username}).get("Item")

    # -------------------------------------------------------------- favorites
    def add_favorite(
        self, user_id: str, ticker: str, name: str, sector: str, industry: str
    ) -> dict:
        item = {
            "userId": user_id,
            "ticker": ticker,
            "name": name or ticker,
            "sector": sector or "Other",
            "industry": industry or "Other",
            "addedAt": _now(),
        }
        self.favorites.put_item(Item=item)
        return item

    def remove_favorite(self, user_id: str, ticker: str) -> bool:
        response = self.favorites.delete_item(
            Key={"userId": user_id, "ticker": ticker}, ReturnValues="ALL_OLD"
        )
        return "Attributes" in response

    def is_favorite(self, user_id: str, ticker: str) -> bool:
        return "Item" in self.favorites.get_item(Key={"userId": user_id, "ticker": ticker})

    def list_favorites(
        self,
        user_id: str,
        sector: Optional[str] = None,
        industry: Optional[str] = None,
    ) -> list[dict]:
        """A user's favorites, optionally filtered by sector and/or industry.

        Filtering uses a GSI Query. If both filters are given we query the
        industry index (the narrower one) and filter the sector in memory.
        """
        if industry:
            items = self._query_all(
                IndexName=INDUSTRY_INDEX,
                KeyConditionExpression=Key("userId").eq(user_id) & Key("industry").eq(industry),
            )
            if sector:
                items = [i for i in items if i.get("sector") == sector]
        elif sector:
            items = self._query_all(
                IndexName=SECTOR_INDEX,
                KeyConditionExpression=Key("userId").eq(user_id) & Key("sector").eq(sector),
            )
        else:
            items = self._query_all(KeyConditionExpression=Key("userId").eq(user_id))
        return sorted(items, key=lambda i: i["ticker"])

    def favorite_categories(self, user_id: str) -> dict:
        """Distinct sectors and industries in a user's favorites (for filter dropdowns)."""
        items = self.list_favorites(user_id)
        return {
            "sectors": sorted({i.get("sector", "Other") for i in items}),
            "industries": sorted({i.get("industry", "Other") for i in items}),
        }

    def _query_all(self, **kwargs) -> list[dict]:
        items: list[dict] = []
        while True:
            response = self.favorites.query(**kwargs)
            items.extend(response.get("Items", []))
            last_key = response.get("LastEvaluatedKey")
            if not last_key:
                return items
            kwargs["ExclusiveStartKey"] = last_key
