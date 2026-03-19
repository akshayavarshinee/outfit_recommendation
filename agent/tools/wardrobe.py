import json
import httpx
import google.genai as genai
from google.genai import types as genai_types

from config import settings
from services.database import get_pool
import traceback

from google.adk.tools.tool_context import ToolContext

async def get_user_wardrobe(user_id: str, tool_context: ToolContext = None) -> list[dict]:
    """
    Fetches all wardrobe items for the given user from the database.
    Returns a list of clothing items with type, material, breathability,
    colour, and weather suitability.
    Call this when the user asks for outfit suggestions from their own
    wardrobe, or when they mention their wardrobe.
    Only call this if user_id is not None (user must be logged in).

    Args:
        user_id: The authenticated user's ID string.

    Returns:
        List of wardrobe item dicts.
    """
    print(f"[Tool] Fetching wardrobe for user_id={user_id}", flush=True)
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, clothing_type, material, breathability,
                       colour, weather_suitability, image_url, created_at
                FROM wardrobe
                WHERE user_id = $1
                ORDER BY created_at DESC
                """,
                user_id,
            )
            print(f"[Tool] Found {len(rows)} items", flush=True)
            return [dict(row) for row in rows]
    except Exception as e:
        print(f"[Tool] Error fetching wardrobe: {e}", flush=True)
        traceback.print_exc()
        return []