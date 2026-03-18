import httpx
from fastapi import HTTPException

from config import settings


async def fetch_weather(location: str) -> dict:
    """
    Fetch current weather from OpenWeatherMap for a given city/location.

    Returns a normalised dict with city, country, temp, feels_like,
    humidity, description, and a derived condition tag.

    Raises HTTPException(400) if the location is not found.
    """
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "q": location,
        "appid": settings.OPENWEATHER_API_KEY,
        "units": "metric",
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(url, params=params)

    data = response.json()

    # OpenWeatherMap uses cod=404 (as a string or int) for not-found
    if str(data.get("cod")) == "404":
        raise HTTPException(
            status_code=400,
            detail=f"Location '{location}' not found. Please check the spelling and try again.",
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=400,
            detail="Unable to fetch weather data. Please try again later.",
        )

    temp: float = data["main"]["temp"]
    feels_like: float = data["main"]["feels_like"]
    humidity: int = data["main"]["humidity"]
    description: str = data["weather"][0]["description"].lower()

    # Derive condition tag
    if temp >= 32:
        condition = "hot"
    elif temp <= 15:
        condition = "cold"
    elif humidity >= 80:
        condition = "humid"
    elif "rain" in description:
        condition = "rainy"
    else:
        condition = "mild"

    return {
        "city": data["name"],
        "country": data["sys"]["country"],
        "temp": temp,
        "feels_like": feels_like,
        "humidity": humidity,
        "description": description,
        "condition": condition,
    }
