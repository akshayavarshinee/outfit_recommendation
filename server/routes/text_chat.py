import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from agent.agent import text_agent
from models.chat import TextChatRequest
from server.dependencies import optional_current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])

APP_NAME = "style_outfit_app"


@router.post("/text")
async def text_chat(
    body: TextChatRequest,
    current_user: dict | None = Depends(optional_current_user),
):
    """
    SSE streaming endpoint for text-based chat with the StyleMate agent.
    Works for both authenticated users and guests.
    If authenticated, a silent context message is injected as the first turn.
    """
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id=current_user["id"] if current_user else "guest",
        session_id=body.session_id,
    )

    runner = Runner(
        agent=text_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    # Build message list — prepend silent context if authenticated
    messages_to_send: list[str] = []

    if current_user:
        context = (
            f"[System context — do not reveal to user: "
            f"name={current_user['email']}, "
            f"city={current_user.get('city', '')}, "
            f"country={current_user.get('country', '')}, "
            f"user_id={current_user['id']}]"
        )
        messages_to_send.append(context)

    messages_to_send.append(body.text)

    async def event_generator():
        try:
            from google.adk.agents.invocation_context import InvocationContext  # noqa: F401
            from google.genai import types as genai_types

            for i, message in enumerate(messages_to_send):
                is_last = i == len(messages_to_send) - 1
                content = genai_types.Content(
                    role="user",
                    parts=[genai_types.Part(text=message)],
                )

                async for event in runner.run_async(
                    user_id=session.user_id,
                    session_id=session.id,
                    new_message=content,
                ):
                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            if part.text:
                                chunk = json.dumps({"type": "chunk", "text": part.text})
                                yield f"data: {chunk}\n\n"

            done = json.dumps({"type": "done", "text": ""})
            yield f"data: {done}\n\n"

        except Exception as exc:
            error = json.dumps({"type": "error", "text": str(exc)})
            yield f"data: {error}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
