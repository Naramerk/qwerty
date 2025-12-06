"""
Schemas module for Travel Planner MAS.

Contains Pydantic models for:
- Request/Response validation
- Data structures
- Guardrails

Multi-city support:
- MultiCityTravelRequest: Extended request with route preferences
- CityStayPlan: Per-city plan with all details
- MultiCityTravelPlan: Complete multi-city itinerary
- WeatherInfo: Smart weather with recommendations
"""

from .models import (
    # Base models
    Flight,
    Hotel,
    Activity,
    WeatherInfo,
    # Request models
    TravelRequest,
    MultiCityTravelRequest,
    # City planning
    CityStayPlan,
    MultiCityTravelPlan,
    # Legacy result models
    FlightResult,
    HotelResult,
    ActivityResult,
    DailyPlan,
    SafetyInfo,
    # Response models
    TravelPlan,
    CityItinerary,
    MultiCityItinerary,
    APIResponse,
    HealthCheckResponse,
)
from .enums import (
    TravelerType,
    AccommodationType,
    CabinClass,
    TripType,
)
from .guardrails import (
    validate_request,
    sanitize_output,
)

__all__ = [
    # Base models
    "Flight",
    "Hotel",
    "Activity",
    "WeatherInfo",
    # Request models
    "TravelRequest",
    "MultiCityTravelRequest",
    # City planning
    "CityStayPlan",
    "MultiCityTravelPlan",
    # Legacy result models
    "FlightResult",
    "HotelResult",
    "ActivityResult",
    "DailyPlan",
    "SafetyInfo",
    # Response models
    "TravelPlan",
    "CityItinerary",
    "MultiCityItinerary",
    "APIResponse",
    "HealthCheckResponse",
    # Enums
    "TravelerType",
    "AccommodationType",
    "CabinClass",
    "TripType",
    # Guardrails
    "validate_request",
    "sanitize_output",
]
