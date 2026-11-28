from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import create_access_token, hash_password, verify_password
from ..config import Settings, get_settings
from ..db import Database, UserAlreadyExistsError
from ..dependencies import get_current_user, get_db
from ..schemas import Credentials

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    body: Credentials,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    try:
        db.create_user(body.username, hash_password(body.password))
    except UserAlreadyExistsError:
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.")
    return {"token": create_access_token(body.username, settings), "username": body.username}


@router.post("/login")
def login(
    body: Credentials,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user = db.get_user(body.username)
    if user is None or not verify_password(body.password, user["passwordHash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect username or password.")
    return {"token": create_access_token(body.username, settings), "username": body.username}


@router.get("/me")
def me(username: str = Depends(get_current_user)):
    return {"username": username}
