"""Request bodies validated by FastAPI/Pydantic."""

from pydantic import BaseModel, Field, field_validator


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        value = value.strip().lower()
        if not value.replace("_", "").replace("-", "").replace(".", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, '.', '-' and '_'")
        if len(value) < 3:
            raise ValueError("Username must be at least 3 characters")
        return value


class FavoriteRequest(BaseModel):
    ticker: str = Field(min_length=1, max_length=10)
