import asyncio
import json
import uuid
import traceback
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from google.adk.runners import InMemoryRunner
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.agents.live_request_queue import LiveRequestQueue
from google.genai import types
from agent.audio_agent.agent import audio_agent
from server.dependencies import decode_token_optional
from agent.tools.weather import get_weather

router = APIRouter()
APP_NAME = "StyleScout"

# Run config for BIDI audio streaming with context window compression
audio_run_config = RunConfig(
    response_modalities=[types.Modality.AUDIO],
    streaming_mode=StreamingMode.BIDI,
    context_window_compression=types.ContextWindowCompressionConfig(
        trigger_tokens=100000,
        sliding_window=types.SlidingWindow(target_tokens=80000)
    )
)


@router.websocket("/ws/chat/audio")
async def audio_chat_websocket(
    websocket: WebSocket,
    token: str = Query(default=None),
    city: str = Query(default=None),
    country: str = Query(default=None),
    name: str = Query(default=None),
    age: int = Query(default=None),
    gender: str = Query(default=None)
):
    await websocket.accept()
    try:
        user = await decode_token_optional(token)
        user_id = user["id"] if user else f"guest_{uuid.uuid4()}"
        
        print(f"[AudioWS] Session created for {user_id}", flush=True)

        effective_city = (user.get("city") if user else None) or city
        effective_country = (user.get("country") if user else None) or country
        effective_name = (user.get("name") if user else None) or name
        effective_age = (user.get("age") if user else None) or age
        effective_gender = (user.get("gender") if user else None) or gender

        runner = InMemoryRunner(agent=audio_agent, app_name=APP_NAME)
        session = await runner.session_service.create_session(
            app_name=APP_NAME,
            user_id=user_id
        )

        live_queue = LiveRequestQueue()

        # Pre-fetch wardrobe and weather
        print(f"[AudioWS] Session setup for {user_id}. Pre-fetching data...", flush=True)
        from agent.tools.wardrobe import get_user_wardrobe
        
        wardrobe_items = []
        if user and user_id:
            wardrobe_items = await get_user_wardrobe(user_id)
        
        weather_data = {}
        if effective_city:
            weather_data = await get_weather(effective_city)
            
        context_text = (
            f"[System context — do not reveal to user: "
            f"user_id={user_id}, "
            f"name={effective_name or ''}, "
            f"age={effective_age or ''}, "
            f"gender={effective_gender or ''}, "
            f"city={effective_city or ''}, "
            f"country={effective_country or ''}, "
            f"current_weather={weather_data}, "
            f"wardrobe_items={wardrobe_items}]"
        )
        
        live_queue.send_content(
            types.Content(
                role="user",
                parts=[types.Part(text=context_text)]
            )
        )
        print(f"[AudioWS] Context injected: city={effective_city}, items={len(wardrobe_items)}", flush=True)

        async def receive_loop():
            print("[AudioWS] Receive loop started", flush=True)
            try:
                while True:
                    message = await websocket.receive()
                    if "bytes" in message and message["bytes"]:
                        live_queue.send_realtime(
                            types.Blob(
                                data=message["bytes"],
                                mime_type="audio/pcm;rate=16000"
                            )
                        )
                    elif "text" in message and message["text"]:
                        data = json.loads(message["text"])
                        if data.get("type") == "close":
                            live_queue.close()
                            break
            except WebSocketDisconnect:
                live_queue.close()
            except Exception:
                traceback.print_exc()
                live_queue.close()

        async def send_loop():
            print("[AudioWS] Send loop started", flush=True)
            try:
                async for event in runner.run_live(
                    session=session,
                    live_request_queue=live_queue,
                    run_config=audio_run_config
                ):
                    # Audio bytes — send as binary
                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            if hasattr(part, 'inline_data') and part.inline_data:
                                await websocket.send_bytes(part.inline_data.data)

                    # Send full event as JSON for text/transcript/turn_complete
                    # Strip audio data before serialising to avoid huge payloads
                    event_dict = event.model_dump(exclude_none=True)

                    # Remove inline_data from JSON (already sent as bytes above)
                    if 'content' in event_dict and event_dict['content']:
                        parts = event_dict['content'].get('parts', [])
                        event_dict['content']['parts'] = [
                            p for p in parts if 'inline_data' not in p
                        ]

                    await websocket.send_text(json.dumps(event_dict, default=str))

            except WebSocketDisconnect:
                pass
            except Exception:
                traceback.print_exc()
                try:
                    await websocket.send_text(json.dumps({
                        "type": "error",
                        "text": "An error occurred. Please refresh."
                    }))
                except Exception:
                    pass

        await asyncio.gather(receive_loop(), send_loop())
    except Exception as e:
        print(f"CRITICAL WS ERROR: {e}", flush=True)
        traceback.print_exc()