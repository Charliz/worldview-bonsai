from hmac import compare_digest

from app.core.config import ADMIN_TOKEN
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="Authorization", auto_error=False)


def require_admin_key() -> None:
    if not (ADMIN_TOKEN or "").strip() or ADMIN_TOKEN == "change-me":
        raise RuntimeError("Set ADMIN_KEY to a private key in the root .env file.")


def check_token(api_key: str | None) -> bool:
    if not api_key or not ADMIN_TOKEN or not ADMIN_TOKEN.strip():
        return False
    return compare_digest(api_key.encode(), ADMIN_TOKEN.encode())


async def verify_token(api_key: str = Security(api_key_header)) -> None:
    """
    Verifies the provided API key by checking if it is valid.

    :param api_key: The API key to be verified.
    :type api_key: str
    :raises HTTPException: If the API key is not provided or is invalid.
    """
    if not check_token(api_key):
        raise HTTPException(status_code=403, detail="Unauthorized")
