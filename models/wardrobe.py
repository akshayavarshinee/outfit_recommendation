from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class WardrobeItemCreate(BaseModel):
    clothing_type: str
    material: Optional[str] = None
    breathability: Optional[str] = None
    colour: Optional[str] = None
    weather_suitability: Optional[str] = None


class WardrobeItemResponse(BaseModel):
    id: int
    user_id: str
    clothing_type: str
    material: Optional[str] = None
    breathability: Optional[str] = None
    colour: Optional[str] = None
    weather_suitability: Optional[str] = None
    image_url: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
