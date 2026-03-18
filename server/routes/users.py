import asyncpg
from fastapi import APIRouter, Depends, HTTPException

from models.user import UserResponse, UserUpdate
from server.dependencies import get_current_user
from services.database import get_db

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Return the currently authenticated user's profile (no password)."""
    return UserResponse(**current_user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    body: UserUpdate,
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Update one or more of the authenticated user's profile fields.
    Only provided (non-None) fields are written to the database.
    """
    updates = body.model_dump(exclude_none=True)

    if not updates:
        # Nothing to update — return current profile as-is
        return UserResponse(**current_user)

    # Build a parameterised SET clause dynamically
    # e.g. city = $1, country = $2
    set_clauses = []
    values = []
    for idx, (field, value) in enumerate(updates.items(), start=1):
        set_clauses.append(f"{field} = ${idx}")
        values.append(value)

    # user_id goes at the end as the WHERE clause param
    values.append(current_user["id"])
    where_idx = len(values)

    query = (
        f"UPDATE users SET {', '.join(set_clauses)} "
        f"WHERE id = ${where_idx} "
        f"RETURNING id, email, name, age, gender, city, country, created_at"
    )


    row = await db.fetchrow(query, *values)
    if row is None:
        raise HTTPException(status_code=404, detail="User not found.")

    return UserResponse(**dict(row))
