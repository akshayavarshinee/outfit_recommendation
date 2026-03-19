from services.openweather import fetch_weather
from google.adk.tools.tool_context import ToolContext
async def get_weather(location: str, tool_context: ToolContext = None) -> dict:
    """
    Fetches current weather for a given city.
    Returns temperature in Celsius, humidity percentage, weather
    description, and a condition tag (hot/cold/humid/rainy/mild).
    Always call this once the user provides their location.

    Args:
        location: City name or "City, Country" string, e.g. "London" or "Mumbai, IN".

    Returns:
        A dict with keys: city, country, temp, feels_like, humidity,
        description, condition.
    """
    return await fetch_weather(location)
