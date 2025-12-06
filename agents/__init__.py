"""
Agents module for Travel Planner MAS.

Contains all specialized agents for travel planning:
- Supervisor: Orchestrates other agents
- FlightSearch: Searches flights via Aviasales + Skyscanner
- Accommodation: Searches hotels via Airbnb + Booking
- MultiCityPlanner: Plans multi-city itineraries
- WeatherAdvisor: Provides weather recommendations
- ItineraryPlanner: Plans activities and attractions
- SafetyAdvisor: Provides safety information

All agents implement the ReAct (Reasoning + Acting) pattern.
"""

from .base import (
    BaseAgent,
    AgentState,
    AgentContext,
    ReActStep,
    ToolCall,
)
from .supervisor import SupervisorAgent
from .flight_search import FlightSearchAgent
from .accommodation import AccommodationAgent
from .multi_city_planner import MultiCityPlannerAgent
from .weather_advisor import WeatherAdvisorAgent
from .itinerary_planner import ItineraryPlannerAgent
from .safety_advisor import SafetyAdvisorAgent

__all__ = [
    # Base classes
    "BaseAgent",
    "AgentState",
    "AgentContext",
    "ReActStep",
    "ToolCall",
    # Agents
    "SupervisorAgent",
    "FlightSearchAgent",
    "AccommodationAgent",
    "MultiCityPlannerAgent",
    "WeatherAdvisorAgent",
    "ItineraryPlannerAgent",
    "SafetyAdvisorAgent",
]
