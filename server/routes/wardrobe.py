import json
import uuid
from pathlib import PurePosixPath

import asyncpg
import google.genai as genai
from google.genai import types as genai_types
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from config import settings
from models.wardrobe import WardrobeItemResponse
from server.dependencies import get_current_user
from services.database import get_db
from services.storage import delete_image, upload_image

router = APIRouter(prefix="/api/wardrobe", tags=["wardrobe"])

_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


async def _analyze_image_with_gemini(image_bytes: bytes, mime_type: str) -> dict:
    """
    Use Gemini Vision to extract clothing attributes from image bytes.
    Returns a dict with colour, material, breathability, weather_suitability.
    Falls back to empty strings on any failure.
    """
    _FALLBACK: dict = {}
    prompt = """
        Analyze this clothing item image and return ONLY a JSON object, no other text.

        Rules for weather_suitability:
        - "hot": Only for very light items like tank tops, shorts, summer dresses, 
        sleeveless tops, linen shirts
        - "cold": Only for heavy items like coats, thick sweaters, winter jackets, 
        thermal wear, heavy wool items
        - "rainy": Only for waterproof items like raincoats, waterproof jackets
        - "all": For versatile items that can be worn in multiple seasons — 
        jeans, chinos, t-shirts, regular shirts, blouses, casual dresses, 
        most trousers, and any item that is not specifically designed for 
        extreme hot or cold weather

        When in doubt, use "all". Most everyday clothing is "all".

        Return this exact JSON:
        {
        "colour": "primary color of the item",
        "material": "fabric type e.g. cotton, denim, polyester",
        "breathability": "breathable or non-breathable",
        "weather_suitability": "hot or cold or rainy or all"
        }
        """

    try:
        client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        response = client.models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=[
                genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                prompt,
            ],
        )
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        return json.loads(raw)
    except Exception:
        return _FALLBACK


@router.get("", response_model=list[WardrobeItemResponse])
async def list_wardrobe(
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    """Return all wardrobe items for the current user, newest first."""
    rows = await db.fetch(
        """
        SELECT id, user_id, clothing_type, material, breathability,
               colour, weather_suitability, image_url, created_at
        FROM wardrobe
        WHERE user_id = $1
        ORDER BY created_at DESC
        """,
        current_user["id"],
    )
    return [WardrobeItemResponse(**dict(r)) for r in rows]


@router.post("", response_model=WardrobeItemResponse, status_code=201)
async def add_wardrobe_item(
    clothing_type: str = Form(...),
    material: str | None = Form(None),
    breathability: str | None = Form(None),
    colour: str | None = Form(None),
    weather_suitability: str | None = Form(None),
    image: UploadFile | None = File(None),
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Add a new wardrobe item. Accepts multipart/form-data.
    If an image is uploaded, Gemini Vision overrides colour/material/
    breathability/weather_suitability with extracted values.
    """
    image_url: str | None = None

    if image is not None and image.filename:
        content_type = image.content_type or "image/jpeg"
        if content_type not in _ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported image type: {content_type}. "
                       f"Accepted: {', '.join(_ALLOWED_CONTENT_TYPES)}",
            )

        file_bytes = await image.read()
        ext = PurePosixPath(image.filename).suffix.lstrip(".")
        blob_name = f"{current_user['id']}/{uuid.uuid4()}.{ext}"

        # Upload to Azure Blob Storage
        image_url = await upload_image(file_bytes, blob_name, content_type)

        # Gemini Vision analysis — overrides form fields
        vision_data = await _analyze_image_with_gemini(file_bytes, content_type)
        colour = vision_data.get("colour") or colour
        material = vision_data.get("material") or material
        breathability = vision_data.get("breathability") or breathability
        weather_suitability = vision_data.get("weather_suitability") or weather_suitability

    row = await db.fetchrow(
        """
        INSERT INTO wardrobe
            (user_id, clothing_type, material, breathability,
             colour, weather_suitability, image_url)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        RETURNING id, user_id, clothing_type, material, breathability,
                  colour, weather_suitability, image_url, created_at
        """,
        current_user["id"],
        clothing_type,
        material,
        breathability,
        colour,
        weather_suitability,
        image_url,
    )

    return WardrobeItemResponse(**dict(row))


@router.delete("/{item_id}", status_code=204)
async def delete_wardrobe_item(
    item_id: int,
    current_user: dict = Depends(get_current_user),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Delete a wardrobe item. Verifies ownership before deleting.
    Also removes the associated blob from Azure if present.
    Returns 204 No Content on success, 404 if not found or not owned.
    """
    row = await db.fetchrow(
        "SELECT id, user_id, image_url FROM wardrobe WHERE id = $1",
        item_id,
    )

    if row is None or row["user_id"] != current_user["id"]:
        raise HTTPException(status_code=404, detail="Wardrobe item not found.")

    # Delete blob if present
    if row["image_url"]:
        # Extract the blob name: everything after the container name segment
        url: str = row["image_url"]
        try:
            # URL format: https://<account>.blob.core.windows.net/<container>/<blob_name>
            container = settings.AZURE_STORAGE_CONTAINER_NAME
            marker = f"/{container}/"
            blob_name = url[url.index(marker) + len(marker):]
            await delete_image(blob_name)
        except (ValueError, Exception):
            # Don't fail the delete if blob cleanup fails
            pass

    await db.execute("DELETE FROM wardrobe WHERE id = $1", item_id)
    return JSONResponse(status_code=204, content=None)
