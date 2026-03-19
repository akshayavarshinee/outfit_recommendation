import os
import httpx
from typing import List, Union
from google.adk.tools.tool_context import ToolContext

async def search_clothing_images(query: str, tool_context: ToolContext = None) -> Union[List[str], str]:
    """
    Search for clothing images using Serper.dev Image Search API.
    Call this to find visual examples of specific clothing items or outfits.
    
    Args:
        query: Search query for clothing items (e.g. 'navy blue wool overcoat men fashion')
    
    Returns:
        A list of image URLs or an error message.
    """
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        return "Error: SERPER_API_KEY not found in environment. Please configured it."

    url = "https://google.serper.dev/images"
    payload = {"q": query}
    headers = {
        'X-API-KEY': api_key,
        'Content-Type': 'application/json'
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=payload, timeout=10.0)
            if response.status_code != 200:
                return f"Error: Serper API returned status {response.status_code}"
            
            data = response.json()
            images = data.get("images", [])
            # Return top 4 images
            urls = [img["imageUrl"] for img in images[:4] if "imageUrl" in img]
            return urls if urls else "No images found for this query."
    except Exception as e:
        return f"Error: Failed to search images: {str(e)}"
