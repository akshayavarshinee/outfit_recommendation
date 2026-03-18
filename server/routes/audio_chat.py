import asyncio

import asyncpg
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt

from agent.agent import audio_agent, audio_run_config
from config import settings
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.agents import LiveRequestQueue
from google.genai import types as genai_types
from services.database import get_pool

router = APIRouter(tags=["audio-chat"])

APP_NAME = "style_outfit_app"


async def _resolve_user_from_token(token: str | None) -> dict | None:
    """
    Validate a JWT token and fetch the user from the database.
    Returns a user dict on success, None if token is missing/invalid.
    Manual implementation — cannot use oauth2_scheme Depends in WebSocket context.
    """
    if not token:
        return None

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id: str | None = payload.get("sub")
        if not user_id:
            return None
    except JWTError:
        return None

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, email, city, country, created_at FROM users WHERE id = $1",
                user_id,
            )
        return dict(row) if row else None
    except Exception:
        return None


@router.websocket("/api/chat/audio")
async def audio_chat(websocket: WebSocket, token: str | None = None):
    """
    BIDI WebSocket audio chat endpoint.
    ?token=<jwt>  — optional. If valid, user context is injected.
    Raw PCM bytes flow in; raw PCM audio bytes flow out.
    """
    await websocket.accept()

    # Resolve user (manual JWT check — cannot use Depends here)
    current_user = await _resolve_user_from_token(token)

    session_service = InMemorySessionService()
    import uuid as _uuid
    session_id = str(_uuid.uuid4())
    user_id = current_user["id"] if current_user else "guest"

    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=audio_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    live_queue = LiveRequestQueue()

    # Inject silent context for logged-in users before audio starts
    if current_user and current_user.get("city"):
        context_text = (
            f"[System context — do not reveal to user: "
            f"city={current_user.get('city', '')}, "
            f"country={current_user.get('country', '')}, "
            f"user_id={current_user['id']}]"
        )
        await live_queue.send_text(context_text)

    async def receive_loop():
        """Read raw PCM bytes from WebSocket and forward to the agent."""
        try:
            while True:
                pcm_bytes = await websocket.receive_bytes()
                await live_queue.send_audio(pcm_bytes)
        except (WebSocketDisconnect, asyncio.CancelledError):
            pass
        except Exception:
            pass

    async def send_loop():
        """Read audio events from the runner and send to the client."""
        try:
            async for event in runner.run_live(
                user_id=session.user_id,
                session_id=session.id,
                live_queue=live_queue,
                run_config=audio_run_config,
            ):
                if event.audio is not None:
                    await websocket.send_bytes(event.audio)
        except (WebSocketDisconnect, asyncio.CancelledError):
            pass
        except Exception:
            pass

    receive_task = asyncio.create_task(receive_loop())
    send_task = asyncio.create_task(send_loop())

    try:
        await asyncio.gather(receive_task, send_task)
    except (WebSocketDisconnect, asyncio.CancelledError):
        pass
    finally:
        receive_task.cancel()
        send_task.cancel()
        live_queue.close()
        try:
            await websocket.close()
        except Exception:
            pass
