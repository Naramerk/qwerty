"""
Configuration module for Travel Planner MAS.

Contains:
- Application settings
- Agent prompts
"""

from .settings import settings, Settings
from .prompts import (
    SUPERVISOR_PROMPT,
    FLIGHT_SEARCH_PROMPT,
    ACCOMMODATION_PROMPT,
    MULTI_CITY_PLANNER_PROMPT,
    WEATHER_ADVISOR_PROMPT,
    ITINERARY_PLANNER_PROMPT,
    SAFETY_ADVISOR_PROMPT,
)

__all__ = [
    "settings",
    "Settings",
    "SUPERVISOR_PROMPT",
    "FLIGHT_SEARCH_PROMPT",
    "ACCOMMODATION_PROMPT",
    "MULTI_CITY_PLANNER_PROMPT",
    "WEATHER_ADVISOR_PROMPT",
    "ITINERARY_PLANNER_PROMPT",
    "SAFETY_ADVISOR_PROMPT",
]
