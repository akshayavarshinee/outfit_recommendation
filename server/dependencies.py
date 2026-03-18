from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

import asyncpg

from config import settings
from services.database import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: asyncpg.Connection = Depends(get_db),
) -> dict:
    """
    FastAPI dependency that validates the JWT and returns the authenticated user dict.
    Raises HTTP 401 if the token is invalid, expired, or references a non-existent user.
    """
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = await db.fetchrow(
        "SELECT id, email, name, age, gender, city, country, created_at FROM users WHERE id = $1",
        user_id,
    )
    if user is None:
        raise credentials_exception

    return dict(user)


async def optional_current_user(
    request: Request,
    db: asyncpg.Connection = Depends(get_db),
) -> dict | None:
    """
    FastAPI dependency that attempts to authenticate the request.
    Returns the user dict if authenticated, None for guests.
    Never raises an exception - safe for public endpoints.
    """
    auth_header: str | None = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.removeprefix("Bearer ").strip()
    return await decode_token_optional(token)


async def decode_token_optional(token: str | None) -> dict | None:
    """
    Decodes a JWT token string directly (not from request headers).
    Used by WebSocket endpoints which cannot use Depends(oauth2_scheme).
    Returns user dict if valid, None if missing/invalid/expired.
    Never raises — always returns None on any failure.
    """
    if not token:
        return None
    try:
        from jose import jwt
        from services.database import get_pool
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        user_id = payload.get("sub")
        if not user_id:
            return None
        pool = await get_pool()
        async with pool.acquire() as conn:
            user = await conn.fetchrow(
                "SELECT id, email, name, age, gender, city, country FROM users WHERE id = $1",
                user_id
            )
        return dict(user) if user else None
    except Exception:
        return None

