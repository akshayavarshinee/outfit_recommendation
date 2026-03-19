from typing import Optional

_OUTFIT_CONTEXT: dict[str, dict[str, str]] = {
    "hot": {
        "fabrics": "lightweight linen, cotton, or moisture-wicking fabrics",
        "layers": "minimal layering — single breathable layer is ideal",
        "colours": "light colours (white, pastels, beige) to reflect heat",
        "accessories": "wide-brim hat, UV-protection sunglasses, open sandals",
        "avoid": "dark colours, synthetic heavy fabrics, tight fits",
    },
    "cold": {
        "fabrics": "wool, fleece, thermal knit, down",
        "layers": "layering is key — base thermal, mid fleece/wool, outer windproof shell",
        "colours": "rich jewel tones (navy, burgundy, forest green) or classic neutrals",
        "accessories": "scarf, beanie, insulated gloves, ankle boots or winter boots",
        "avoid": "single thin layers, open-toe shoes, lightweight fabrics",
    },
    "humid": {
        "fabrics": "highly breathable: linen, bamboo, moisture-wicking cotton blends",
        "layers": "minimal layers — one breathable piece per zone",
        "colours": "light neutrals, soft whites, natural tones",
        "accessories": "light cap or bandana to manage sweat, open sandals",
        "avoid": "polyester, tight synthetic fabrics, dark heavy colours",
    },
    "rainy": {
        "fabrics": "water-resistant or quick-dry fabrics, waterproof shell",
        "layers": "waterproof outer layer over a comfortable mid-layer",
        "colours": "dark colours or patterns that hide water marks (navy, charcoal, plaid)",
        "accessories": "compact umbrella, waterproof ankle boots or rubber boots, crossbody bag",
        "avoid": "suede, velvet, light fabrics that show water stains, open shoes",
    },
    "mild": {
        "fabrics": "versatile: chinos, cotton, light denim, ponte",
        "layers": "light layering — a jacket or cardigan you can tie around your waist",
        "colours": "any palette works — great day to experiment with bolder looks",
        "accessories": "light sneakers or loafers, minimal accessories",
        "avoid": "heavy coats or flip-flops — just in case the temperature dips",
    },
}

_STYLE_OVERRIDES: dict[str, str] = {
    "casual": "relaxed, comfortable everyday wear — jeans, tees, sneakers",
    "formal": "business or event appropriate — tailored pieces, structured silhouettes",
    "streetwear": "urban, trend-driven — oversized fits, statement sneakers, bold graphics",
    "traditional": "culturally rooted attire appropriate for the region and weather",
}

from google.adk.tools.tool_context import ToolContext


async def suggest_outfit(
    condition: str,
    description: Optional[str] | None,
    temperature: float,
    humidity: int,
    style_preference: str = "casual",
    tool_context: ToolContext = None,
) -> str:
    """
    Returns outfit suggestion context string based on weather conditions.
    condition is one of: hot, cold, humid, rainy, mild.
    style_preference can be: casual, formal, streetwear, traditional.
    Call this after get_weather to ground outfit recommendations.
    The model uses this context to generate specific outfit suggestions.

    Args:
        condition:        Weather condition tag from get_weather output.
        description:      Human-readable weather description, e.g. "light rain".
        temperature:      Current temperature in Celsius.
        humidity:         Current humidity percentage.
        style_preference: User's preferred style; defaults to "casual".

    Returns:
        A structured context string for the agent to base outfit suggestions on.
    """
    ctx = _OUTFIT_CONTEXT.get(condition, _OUTFIT_CONTEXT["mild"])
    style_note = _STYLE_OVERRIDES.get(
        style_preference.lower(), _STYLE_OVERRIDES["casual"]
    )

    return (
        f"WEATHER CONTEXT:\n"
        f"  Condition: {condition} ({description})\n"
        f"  Temperature: {temperature}°C | Humidity: {humidity}%\n\n"
        f"OUTFIT GUIDANCE FOR {condition.upper()} WEATHER:\n"
        f"  Recommended fabrics: {ctx['fabrics']}\n"
        f"  Layering strategy: {ctx['layers']}\n"
        f"  Best colours: {ctx['colours']}\n"
        f"  Key accessories: {ctx['accessories']}\n"
        f"  Avoid: {ctx['avoid']}\n\n"
        f"STYLE PREFERENCE ({style_preference}):\n"
        f"  {style_note}\n\n"
        f"Use this grounding information to suggest 3–4 specific, vivid outfit combinations. "
        f"Be concrete — name garment types, colours, and fabrics. Make it feel personal and exciting."
    )

