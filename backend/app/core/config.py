import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "DECIDE API"
    API_V1_STR: str = "/v1"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./decide.db")
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "https://decide-frontend.onrender.com"
    ]

    model_config = SettingsConfigDict(case_sensitive=True)

settings = Settings()
