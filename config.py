from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Google / Gemini
    GOOGLE_API_KEY: str
    GOOGLE_GENAI_USE_VERTEXAI: bool = False
    SERPER_API_KEY: str

    # OpenWeatherMap
    OPENWEATHER_API_KEY: str

    # Azure Blob Storage
    AZURE_STORAGE_CONNECTION_STRING: str
    AZURE_STORAGE_CONTAINER_NAME: str = "wardrobe-images"

    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = 60

    # PostgreSQL (asyncpg DSN)
    DATABASE_URL: str  # postgresql://user:password@host:5432/dbname

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()