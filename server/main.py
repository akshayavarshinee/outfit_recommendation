from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from server.middleware.cors import setup_cors
from server.routes import auth, users, wardrobe, text_chat, audio_chat
from services.database import create_pool, init_db, set_pool
from dotenv import load_dotenv
load_dotenv()  # ← must happen BEFORE any agent or google.genai imports

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage the asyncpg connection pool lifecycle.
    Creates the pool once on startup, stores it in app.state.pool,
    and makes it accessible to agent tools via the module-level set_pool().
    Cleanly closes the pool on shutdown.
    """
    pool = await create_pool()
    await init_db(pool)
    set_pool(pool)           # Make pool available to agent tools
    app.state.pool = pool    # Make pool available to FastAPI per-request deps

    yield

    await pool.close()


app = FastAPI(
    title="StyleMate — Weather-Based Outfit Advisor",
    description=(
        "A multilingual, multimodal outfit recommendation API powered by "
        "Google ADK and Gemini, with real-time weather integration."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow all origins for demo
setup_cors(app)

# Local file storage — mount /uploads when AZURE_STORAGE_CONNECTION_STRING=local
from config import settings as _settings  # noqa: E402
if _settings.AZURE_STORAGE_CONNECTION_STRING.strip().lower() == "local":
    _uploads_dir = Path(__file__).parent.parent / "uploads"
    _uploads_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(_uploads_dir)), name="uploads")

# Routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(wardrobe.router)
app.include_router(text_chat.router)
app.include_router(audio_chat.router)



@app.get("/health", tags=["system"])
async def health_check(request: Request):
    """
    Health check endpoint. Verifies app is running and DB pool is live.
    Returns { status, db } where db is either 'connected' or 'error: <msg>'.
    """
    try:
        async with request.app.state.pool.acquire() as conn:
            await conn.execute("SELECT 1")
        db_status = "connected"
    except Exception as exc:
        db_status = f"error: {exc}"

    return {"status": "ok", "db": db_status}


@app.get("/{full_path:path}")
async def serve_spa(request: Request, full_path: str):
    """
    Catch-all route to serve the SPA (React) frontend.
    Returns the frontend/index.html for any path that isn't matched by
    previous API or static file routes.
    """
    # Skip if the path looks like an API attempt that missed
    if full_path.startswith("api/") or full_path.startswith("ws/"):
        return JSONResponse(status_code=404, content={"detail": "Not Found"})

    index_path = Path(__file__).parent.parent / "frontend" / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    
    return JSONResponse(
        status_code=404,
        content={"detail": "Frontend assets not found. Build the frontend or use the dev server."}
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all 500 handler — never leak internal details to the client."""
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )