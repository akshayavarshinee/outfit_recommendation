import json
import httpx
import google.genai as genai
from google.genai import types as genai_types

from config import settings
from services.database import get_pool


async def get_user_wardrobe(user_id: str) -> list[dict]:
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
    return [dict(row) for row in rows]


async def analyze_wardrobe_image(image_url: str) -> dict:
    """
    Analyzes a clothing item image using Gemini Vision.
    Extracts: colour, material, breathability (breathable/non-breathable),
    weather_suitability (hot/cold/humid/rainy/all).
    Call this when the user uploads or references a clothing image
    during the conversation.

    Args:
        image_url: Public URL of the clothing image to analyze.

    Returns:
        Dict with keys: colour, material, breathability, weather_suitability.
    """
    _FALLBACK = {
        "colour": "unknown",
        "material": "unknown",
        "breathability": "unknown",
        "weather_suitability": "all",
    }

    # Fetch image bytes from the URL
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(image_url)
            response.raise_for_status()
            image_bytes = response.content
            content_type = response.headers.get("content-type", "image/jpeg")
    except Exception:
        return _FALLBACK

    # Determine MIME type
    mime_type = content_type.split(";")[0].strip()

    prompt = (
        "You are a clothing analysis AI. Analyze this clothing item image and return "
        "ONLY a valid JSON object with exactly these four keys:\n"
        "  colour: the primary colour(s) of the garment (string)\n"
        "  material: the fabric material if visible (string, e.g. cotton, linen, denim)\n"
        "  breathability: either 'breathable' or 'non-breathable' (string)\n"
        "  weather_suitability: one of 'hot', 'cold', 'humid', 'rainy', 'all' (string)\n\n"
        "Return ONLY valid JSON. No preamble, no explanation, no markdown."
    )

    try:
        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=[
                genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                prompt,
            ],
        )
        raw_text = response.text.strip()

        # Strip markdown code fences if present
        if raw_text.startswith("```"):
            raw_text = raw_text.split("```")[1]
            if raw_text.startswith("json"):
                raw_text = raw_text[4:]
            raw_text = raw_text.strip()

        result = json.loads(raw_text)

        # Validate and sanitise keys
        return {
            "colour": str(result.get("colour", _FALLBACK["colour"])),
            "material": str(result.get("material", _FALLBACK["material"])),
            "breathability": str(result.get("breathability", _FALLBACK["breathability"])),
            "weather_suitability": str(
                result.get("weather_suitability", _FALLBACK["weather_suitability"])
            ),
        }
    except Exception:
        return _FALLBACK
