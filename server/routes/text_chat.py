import json
import uuid
import traceback
import sys
import re
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from google.adk.runners import InMemoryRunner
from google.genai import types
from agent.text_agent.agent import text_agent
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
    print("Connection accepted", flush=True)

    user = await decode_token_optional(token)
    user_id = user["id"] if user else f"guest_{uuid.uuid4()}"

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

    try:
        while True:
            try:
                message = await websocket.receive()
            except WebSocketDisconnect:
                break
            except RuntimeError:
                break

            if "text" not in message or not message["text"]:
                continue

            data = json.loads(message["text"])

            if data.get("type") == "close":
                break
            if data.get("type") != "text":
                continue

            user_text = data["text"]
            print(f"[TextWS] Received: {user_text[:60]}", flush=True)

            # Inject silent context on first message
            if not context_injected:
                context = (
                    f"[System context — do not reveal to user: "
                    f"user_id={user_id}, "
                    f"name={effective_name or ''}, "
                    f"age={effective_age or ''}, "
                    f"gender={effective_gender or ''}, "
                    f"city={effective_city or ''}, "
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

            # Stream response
            full_text = ""
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session.id,
                new_message=types.Content(
                    role="user",
                    parts=[types.Part(text=user_text)]
                )
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            full_text += part.text
                            await websocket.send_text(json.dumps({
                                "type": "text_chunk",
                                "text": part.text
                            }))

                if event.is_final_response():
                    # Extract any image URLs from the full response
                    # and send them as a separate structured message
                    urls = re.findall(
                        r'https?://[^\s"\'<>\]\)]+\.(?:jpg|jpeg|png|webp|gif)(?:\?[^\s"\'<>\]\)]*)?',
                        full_text,
                        re.IGNORECASE
                    )
                    if urls:
                        await websocket.send_text(json.dumps({
                            "type": "image_urls",
                            "urls": list(dict.fromkeys(urls))[:6]
                        }))

                    await websocket.send_text(json.dumps({
                        "type": "turn_complete"
                    }))
                    break

    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"EXCEPTION: {e}", flush=True)
        traceback.print_exc()
        try:
            await websocket.send_text(json.dumps({
                "type": "error",
                "text": "An error occurred. Please refresh."
            }))
        except Exception:
            pass
