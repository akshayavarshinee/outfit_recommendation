import uuid
from datetime import datetime, timedelta, timezone

import asyncpg
import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from jose import jwt

from config import settings
from models.user import LoginRequest, TokenResponse, UserCreate, UserResponse
from services.database import get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def _verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def _create_token(user_id: str) -> str:
    expiry = datetime.now(tz=timezone.utc) + timedelta(
        minutes=settings.JWT_EXPIRY_MINUTES
    )
    payload = {"sub": user_id, "exp": expiry}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(
    body: UserCreate,
    db: asyncpg.Connection = Depends(get_db),
):
    """Register a new user. Returns a JWT and user object on success."""
    hashed = _hash_password(body.password)
    user_id = str(uuid.uuid4())

    try:
        row = await db.fetchrow(
            """
            INSERT INTO users (id, email, password, name, age, gender, city, country)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            RETURNING id, email, name, age, gender, city, country, created_at
            """,
            user_id,
            body.email,
            hashed,
            body.name,
            body.age,
            body.gender,
            body.city,
            body.country,
        )
    except asyncpg.UniqueViolationError:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    user_data = dict(row)
    token = _create_token(user_data["id"])

    return TokenResponse(
        access_token=token,
        user=UserResponse(**user_data),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    db: asyncpg.Connection = Depends(get_db),
):
    """Authenticate a user. Returns a JWT and user object on success."""
    # Fetch by email — include password for verification only
    row = await db.fetchrow(
        "SELECT id, email, password, name, age, gender, city, country, created_at FROM users WHERE email = $1",
        body.email,
    )

    # Use same error message for wrong email AND wrong password
    # to avoid user enumeration attacks
    auth_error = HTTPException(
        status_code=401,
        detail="Invalid email or password.",
    )

    if row is None:
        raise auth_error

    if not _verify_password(body.password, row["password"]):
        raise auth_error

    user_data = {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "age": row["age"],
        "gender": row["gender"],
        "city": row["city"],
        "country": row["country"],
        "created_at": row["created_at"],
    }
    token = _create_token(user_data["id"])

    return TokenResponse(
        access_token=token,
        user=UserResponse(**user_data),
    )
