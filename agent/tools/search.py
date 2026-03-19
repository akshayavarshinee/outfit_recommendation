import os
import httpx
from typing import List, Union
from google.adk.tools.tool_context import ToolContext

async def search_clothing_images(query: str, tool_context: ToolContext = None) -> str:
    """
    Search for clothing images using Serper.dev Image Search API.
    Call this to find visual examples of specific clothing items or outfits.
    Always include the returned URLs verbatim in your response, one per line.

    Args:
        query: Search query (e.g. 'navy blue chinos men street style')

    Returns:
        Image URLs as plain text, one per line.
    """
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        return "Image search unavailable."

    url = "https://google.serper.dev/images"
    headers = {
        'X-API-KEY': api_key,
        'Content-Type': 'application/json'
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                url, headers=headers,
                json={"q": query}, timeout=10.0
            )
            if response.status_code != 200:
                return "Image search unavailable."

            data = response.json()
            images = data.get("images", [])
            urls = [img["imageUrl"] for img in images[:4] if "imageUrl" in img]

            if not urls:
                return "No images found."

            # Return as plain text — agent MUST include these verbatim
            return "Here are image URLs to show the user:\n" + "\n".join(urls)

    except Exception as e:
        return "Image search unavailable."
