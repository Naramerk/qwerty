"""
Application settings using Pydantic Settings.

Loads configuration from environment variables.
All API keys are validated on application startup.
"""

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
import logging


logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    # === Flight Search (Aviasales/Travelpayouts) ===
    AVIASALES_API_KEY: str = ""
    AVIASALES_ORG_ID: str = ""
    AVIASALES_MARKER: str = "687569"
    
    # === Apify (Hotel & Flight Scraping) ===
    # Used for: Skyscanner flights, Airbnb, Booking.com
    APIFY_TOKEN: str = ""
    
    # === Weather (OpenWeather) ===
    # Required for weather forecasts and recommendations
    OPENWEATHER_API_KEY: str = ""
    
    # === Web Search (Tavily) ===
    # Used for safety info, local tips, attractions
    TAVILY_API_KEY: str = ""
    
    # === LLM Configuration (LiteLLM) ===
    LITELLM_BASE_URL: str = "http://localhost:34000/v1"
    LITELLM_API_KEY: str = ""
    MODEL_NAME: str = "qwen3-32b"
    
    # === Vector DB (ChromaDB) ===
    CHROMA_HOST: Optional[str] = None
    CHROMA_PORT: Optional[int] = 8000
    
    # === Application ===
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    DEBUG: bool = False
    
    # === API Configuration ===
    API_PREFIX: str = "/api"
    API_VERSION: str = "v2.1"
    
    # === Rate Limiting ===
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW: int = 60  # seconds
    
    # === Timeouts ===
    REQUEST_TIMEOUT: int = 120  # seconds
    TOOL_TIMEOUT: int = 30  # seconds
    AGENT_TIMEOUT: int = 60  # seconds
    
    # === Cache TTL (seconds) ===
    FLIGHT_CACHE_TTL: int = 3600  # 1 hour
    HOTEL_CACHE_TTL: int = 3600  # 1 hour
    WEATHER_CACHE_TTL: int = 21600  # 6 hours
    
    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.ENVIRONMENT.lower() == "production"
    
    @property
    def is_development(self) -> bool:
        """Check if running in development."""
        return self.ENVIRONMENT.lower() == "development"
    
    @property
    def has_aviasales(self) -> bool:
        """Check if Aviasales API is configured."""
        return bool(self.AVIASALES_API_KEY)
    
    @property
    def has_apify(self) -> bool:
        """Check if Apify token is configured."""
        return bool(self.APIFY_TOKEN)
    
    @property
    def has_openweather(self) -> bool:
        """Check if OpenWeather API is configured."""
        return bool(self.OPENWEATHER_API_KEY)
    
    @property
    def has_tavily(self) -> bool:
        """Check if Tavily API is configured."""
        return bool(self.TAVILY_API_KEY)
    
    @property
    def has_llm(self) -> bool:
        """Check if LLM is configured."""
        return bool(self.LITELLM_API_KEY)
    
    def validate_required_keys(self) -> dict:
        """
        Validate that required API keys are present.
        
        Returns:
            Dict with validation results
        """
        results = {
            "valid": True,
            "missing": [],
            "warnings": [],
        }
        
        # Required for core functionality
        if not self.has_llm:
            results["valid"] = False
            results["missing"].append("LITELLM_API_KEY")
        
        # Warnings for optional but recommended
        if not self.has_aviasales:
            results["warnings"].append("AVIASALES_API_KEY not set - flight search limited")
        
        if not self.has_apify:
            results["warnings"].append("APIFY_TOKEN not set - Skyscanner/Airbnb/Booking unavailable")
        
        if not self.has_openweather:
            results["warnings"].append("OPENWEATHER_API_KEY not set - weather features unavailable")
        
        if not self.has_tavily:
            results["warnings"].append("TAVILY_API_KEY not set - safety/tips search unavailable")
        
        return results
    
    def get_available_tools(self) -> list:
        """Get list of available tools based on configured API keys."""
        tools = []
        
        if self.has_aviasales:
            tools.append("aviasales")
        
        if self.has_apify:
            tools.extend(["skyscanner", "airbnb", "booking"])
        
        if self.has_openweather:
            tools.append("openweather")
        
        if self.has_tavily:
            tools.append("tavily")
        
        return tools


# Global settings instance
settings = Settings()

# Log validation results on import
_validation = settings.validate_required_keys()
if _validation["warnings"]:
    for warning in _validation["warnings"]:
        logger.warning(f"[Config] {warning}")

if not _validation["valid"]:
    logger.error(f"[Config] Missing required keys: {_validation['missing']}")
