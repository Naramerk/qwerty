"""
Tools module for Travel Planner MAS.

Contains integrations with external APIs:
- Aviasales: Flight search API (Travelpayouts)
- Skyscanner: Flight search via Apify
- Airbnb: Accommodation via Apify
- Booking: Accommodation via Apify (Booking.com)
- OpenWeather: Weather API
- Tavily: Web search API
- Google Places: Attractions via Apify

Usage:
    from tools import tool_registry, clients
    
    # Get specific tool
    aviasales = tool_registry.get_tool("aviasales")
    flights = await aviasales.search_flights("BKK", "HKT", "2025-01-15")
    
    # Get tools for agent
    flight_tools = tool_registry.get_tools_for_agent("flight_search")
    
    # Use pre-initialized clients
    weather = await clients["openweather"].get_city_weather("Bangkok")
"""

from .aviasales import AviasalesClient, AviasalesTool
from .skyscanner import SkyscannerClient, SkyscannerTool
from .apify import ApifyClient, AirbnbClient, AirbnbTool, GooglePlacesClient
from .booking import BookingClient, BookingTool
from .openweather import OpenWeatherClient, OpenWeatherTool
from .tavily import TavilyClient, TavilyTool
from .tool_selector import ToolSelector
from .tool_registry import ToolRegistry, tool_registry, AGENT_TOOLS_MAP, TOOL_DESCRIPTIONS

# Initialize clients dict (lazy initialization)
_clients: dict = {}


def get_clients() -> dict:
    """Get or initialize all tool clients."""
    global _clients
    
    if not _clients:
        _clients = {
            "aviasales": AviasalesClient(),
            "skyscanner": SkyscannerClient(),
            "airbnb": AirbnbClient(),
            "booking": BookingClient(),
            "openweather": OpenWeatherClient(),
            "tavily": TavilyClient(),
            "google_places": GooglePlacesClient(),
        }
    
    return _clients


# Expose clients dict
clients = property(lambda self: get_clients())

__all__ = [
    # Client classes
    "AviasalesClient",
    "AviasalesTool",
    "SkyscannerClient",
    "SkyscannerTool",
    "ApifyClient",
    "AirbnbClient",
    "AirbnbTool",
    "GooglePlacesClient",
    "BookingClient",
    "BookingTool",
    "OpenWeatherClient",
    "OpenWeatherTool",
    "TavilyClient",
    "TavilyTool",
    # Tool management
    "ToolSelector",
    "ToolRegistry",
    "tool_registry",
    "AGENT_TOOLS_MAP",
    "TOOL_DESCRIPTIONS",
    # Helper
    "get_clients",
]
