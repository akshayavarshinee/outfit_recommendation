import asyncpg
from fastapi import Request

_pool: asyncpg.Pool | None = None


def set_pool(pool: asyncpg.Pool) -> None:
    """Store the pool at module level so agent tools can access it without FastAPI context."""
    global _pool
    _pool = pool


async def get_pool() -> asyncpg.Pool:
    """Return the module-level pool. Raises if not yet initialised."""
    if _pool is None:
        raise RuntimeError("Database pool not initialised")
    return _pool


async def create_pool() -> asyncpg.Pool:
    """Create and return an asyncpg connection pool."""
    from config import settings

    pool = await asyncpg.create_pool(
        dsn=settings.DATABASE_URL,
        min_size=2,
        max_size=10,
    )
    return pool


async def init_db(pool: asyncpg.Pool) -> None:
    """Run all DDL statements to create tables if they don't exist."""
    async with pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id          TEXT PRIMARY KEY,
                email       TEXT UNIQUE NOT NULL,
                password    TEXT NOT NULL,
                name        TEXT,
                age         INTEGER,
                gender      TEXT,
                city        TEXT,
                country     TEXT,
                created_at  TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )
        # Migrations for existing DBs
        await conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS name TEXT")
        await conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS age INTEGER")
        await conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS gender TEXT")

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wardrobe (
                id                  SERIAL PRIMARY KEY,
                user_id             TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                clothing_type       TEXT NOT NULL,
                material            TEXT,
                breathability       TEXT,
                colour              TEXT,
                weather_suitability TEXT,
                image_url           TEXT,
                created_at          TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )


async def get_db(request: Request):
    """
    FastAPI dependency that acquires a connection from the pool
    and yields it, releasing on exit.
    """
    pool: asyncpg.Pool = request.app.state.pool
    async with pool.acquire() as connection:
        yield connection