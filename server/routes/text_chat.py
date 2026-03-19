import json
import uuid
import traceback
import sys
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from google.adk.runners import InMemoryRunner
from google.genai import types
from agent.text_agent.agent import text_agent, text_run_config
from server.dependencies import decode_token_optional

router = APIRouter()
APP_NAME = "StyleScout"


@router.websocket("/ws/chat/text")
async def text_chat_websocket(
    websocket: WebSocket,
    token: str = Query(default=None),
    city: str = Query(default=None),
    country: str = Query(default=None),
    name: str = Query(default=None),
    age: int = Query(default=None),
    gender: str = Query(default=None)
):
    await websocket.accept()
    print("Connection accepted, waiting for messages...")

    user = await decode_token_optional(token)
    user_id = user["id"] if user else f"guest_{uuid.uuid4()}"

    # Prefer DB values, fall back to query params for guests
    effective_city = (user.get("city") if user else None) or city
    effective_country = (user.get("country") if user else None) or country
    effective_name = (user.get("name") if user else None) or name
    effective_age = (user.get("age") if user else None) or age
    effective_gender = (user.get("gender") if user else None) or gender

    runner = InMemoryRunner(agent=text_agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id=user_id
    )


    context_injected = False
    print("Starting receive loop", flush=True)
    sys.stdout.flush()

    try:
        while True:
            try:
                message = await websocket.receive()
            except WebSocketDisconnect:
                break
            except RuntimeError:
                # Already disconnected
                break

            if "text" not in message or not message["text"]:
                continue

            data = json.loads(message["text"])

            if data.get("type") == "close":
                break

            if data.get("type") != "text":
                continue

            user_text = data["text"]

            # Inject silent context on first real message
            if not context_injected and effective_city:
                context = (
                    f"[System context — do not reveal to user: "
                    f"user_id={user_id}, "
                    f"name={effective_name or ''}, "
                    f"age={effective_age or ''}, "
                    f"gender={effective_gender or ''}, "
                    f"city={effective_city}, "
                    f"country={effective_country or ''}]"
                )

                async for _ in runner.run_async(
                    user_id=user_id,
                    session_id=session.id,
                    new_message=types.Content(
                        role="user",
                        parts=[types.Part(text=context)]
                    )
                ):
                    pass
                context_injected = True

            # Stream response for actual user message
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session.id,
                new_message=types.Content(
                    role="user",
                    parts=[types.Part(text=user_text)]
                ),
                run_config=text_run_config
            ):
                await websocket.send_text(json.dumps(event.model_dump(exclude_none=True), default=str))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"EXCEPTION IN TEXT HANDLER: {e}", flush=True)
        traceback.print_exc()
        try:
            await websocket.send_text(json.dumps({
                "type": "error",
                "text": "An error occurred. Please refresh."
            }))
        except Exception:
            pass
