from app.core.config import ADMIN_TOKEN
from app.db.database import database
from app.db.models import users
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlalchemy.sql import select

api_key_header = APIKeyHeader(name="Authorization", auto_error=False)


def require_admin_key() -> None:
    if not (ADMIN_TOKEN or "").strip() or ADMIN_TOKEN == "change-me":
        raise RuntimeError("Set ADMIN_KEY to a private key in the root .env file.")


async def check_token(api_key: str | None) -> bool:
    if not (api_key or "").strip() or not (ADMIN_TOKEN or "").strip():
        return False
    if api_key != ADMIN_TOKEN:
        query = select(users).where(users.c.api_key == api_key)
        user = await database.fetch_one(query)
        return user is not None
    return True


async def verify_token(api_key: str = Security(api_key_header)) -> None:
    """
    Verifies the provided API key by checking if it is valid.

    :param api_key: The API key to be verified.
    :type api_key: str
    :raises HTTPException: If the API key is not provided or is invalid.
    """
    if not api_key:
        raise HTTPException(status_code=403, detail="Unauthorized")
    if not await check_token(api_key):
        raise HTTPException(status_code=403, detail="Unauthorized")
