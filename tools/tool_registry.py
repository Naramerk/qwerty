"""
Tool Registry - Central registration and management of tools.

Provides:
- Tool registration and discovery
- Agent-to-tool mapping
- Tool metadata management
- LLM tool descriptions
"""

from typing import Any, Dict, List, Optional, Type, Callable
import logging

from config.settings import settings


logger = logging.getLogger(__name__)


# Tool descriptions for LLM
TOOL_DESCRIPTIONS = {
    "search_flights_aviasales": "Search flights using Aviasales API (international flights, real-time prices, wide coverage)",
    "search_flights_skyscanner": "Search flights using Skyscanner (alternative source, different airlines and routes)",
    "search_hotels_airbnb": "Search Airbnb listings (apartments, villas, unique stays, local experience)",
    "search_hotels_booking": "Search Booking.com (hotels, guesthouses, resorts, business-friendly)",
    "get_weather": "Get current weather and 5-day forecast for any city, includes packing recommendations",
    "search_web": "Search the web for travel information, safety tips, cultural guides, and local recommendations",
    "search_places": "Search Google Places for attractions, restaurants, and activities",
}


# Agent to tools mapping
AGENT_TOOLS_MAP = {
    "flight_search": ["aviasales", "skyscanner"],
    "accommodation": ["airbnb", "booking"],
    "weather_advisor": ["openweather"],
    "multi_city_planner": ["openweather"],
    "itinerary_planner": ["tavily", "openweather", "google_places"],
    "safety_advisor": ["tavily"],
    "supervisor": [],  # Supervisor doesn't use tools directly
}


class ToolRegistry:
    """
    Central registry for all tools in the system.
    
    Features:
    - Tool registration and discovery
    - Agent-to-tool mapping
    - Tool instantiation (lazy)
    - Tool metadata management
    """
    
    _instance: Optional["ToolRegistry"] = None
    
    def __new__(cls):
        """Singleton pattern for global registry."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._tools: Dict[str, Any] = {}
        self._tool_classes: Dict[str, Type] = {}
        self._tool_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Register default tools
        self._register_default_tools()
        
        self._initialized = True
        logger.info("[ToolRegistry] Initialized with default tools")
    
    def _register_default_tools(self):
        """Register all default tools."""
        from .aviasales import AviasalesClient
        from .skyscanner import SkyscannerClient
        from .apify import AirbnbClient, GooglePlacesClient
        from .booking import BookingClient
        from .openweather import OpenWeatherClient
        from .tavily import TavilyClient
        
        # Flight search tools
        self.register_tool_class(
            name="aviasales",
            tool_class=AviasalesClient,
            metadata={
                "category": "flight",
                "description": TOOL_DESCRIPTIONS["search_flights_aviasales"],
                "priority": 1,
                "llm_name": "search_flights_aviasales",
            }
        )
        self.register_tool_class(
            name="skyscanner",
            tool_class=SkyscannerClient,
            metadata={
                "category": "flight",
                "description": TOOL_DESCRIPTIONS["search_flights_skyscanner"],
                "priority": 2,
                "llm_name": "search_flights_skyscanner",
            }
        )
        
        # Accommodation tools
        self.register_tool_class(
            name="airbnb",
            tool_class=AirbnbClient,
            metadata={
                "category": "accommodation",
                "description": TOOL_DESCRIPTIONS["search_hotels_airbnb"],
                "priority": 1,
                "llm_name": "search_hotels_airbnb",
                "best_for": ["budget", "family", "unique_stays"],
            }
        )
        self.register_tool_class(
            name="booking",
            tool_class=BookingClient,
            metadata={
                "category": "accommodation",
                "description": TOOL_DESCRIPTIONS["search_hotels_booking"],
                "priority": 2,
                "llm_name": "search_hotels_booking",
                "best_for": ["luxury", "business", "hotels"],
            }
        )
        
        # Weather tool
        self.register_tool_class(
            name="openweather",
            tool_class=OpenWeatherClient,
            metadata={
                "category": "weather",
                "description": TOOL_DESCRIPTIONS["get_weather"],
                "priority": 1,
                "llm_name": "get_weather",
            }
        )
        
        # Search tools
        self.register_tool_class(
            name="tavily",
            tool_class=TavilyClient,
            metadata={
                "category": "search",
                "description": TOOL_DESCRIPTIONS["search_web"],
                "priority": 1,
                "llm_name": "search_web",
            }
        )
        self.register_tool_class(
            name="google_places",
            tool_class=GooglePlacesClient,
            metadata={
                "category": "places",
                "description": TOOL_DESCRIPTIONS["search_places"],
                "priority": 1,
                "llm_name": "search_places",
            }
        )
    
    def register_tool_class(
        self,
        name: str,
        tool_class: Type,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """Register a tool class (lazy instantiation)."""
        self._tool_classes[name] = tool_class
        self._tool_metadata[name] = metadata or {}
        logger.debug(f"[ToolRegistry] Registered tool class: {name}")
    
    def get_tool(self, name: str) -> Optional[Any]:
        """Get a tool instance by name (creates if needed)."""
        if name not in self._tools:
            if name in self._tool_classes:
                try:
                    self._tools[name] = self._tool_classes[name]()
                    logger.debug(f"[ToolRegistry] Instantiated tool: {name}")
                except Exception as e:
                    logger.error(f"[ToolRegistry] Failed to instantiate {name}: {e}")
                    return None
            else:
                logger.warning(f"[ToolRegistry] Unknown tool: {name}")
                return None
        
        return self._tools[name]
    
    def get_tools_for_agent(self, agent_role: str) -> List[Any]:
        """
        Get tools assigned to a specific agent.
        
        Args:
            agent_role: Agent role name (e.g., 'flight_search', 'accommodation')
            
        Returns:
            List of tool instances for the agent
        """
        tool_names = AGENT_TOOLS_MAP.get(agent_role, [])
        tools = []
        
        for name in tool_names:
            tool = self.get_tool(name)
            if tool:
                tools.append(tool)
        
        return tools
    
    def get_tools_by_category(self, category: str) -> List[Any]:
        """Get all tools in a category."""
        tools = []
        
        for name, metadata in self._tool_metadata.items():
            if metadata.get("category") == category:
                tool = self.get_tool(name)
                if tool:
                    tools.append(tool)
        
        # Sort by priority
        tools.sort(
            key=lambda t: self._tool_metadata.get(t.name, {}).get("priority", 99)
        )
        
        return tools
    
    def get_all_tools(self) -> Dict[str, Any]:
        """Get all registered tools."""
        return {name: self.get_tool(name) for name in self._tool_classes}
    
    def get_tool_metadata(self, name: str) -> Dict[str, Any]:
        """Get metadata for a tool."""
        return self._tool_metadata.get(name, {})
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """List all available tools with metadata."""
        return [
            {
                "name": name,
                **self._tool_metadata.get(name, {})
            }
            for name in self._tool_classes
        ]
    
    def list_categories(self) -> List[str]:
        """List all tool categories."""
        categories = set()
        for metadata in self._tool_metadata.values():
            if "category" in metadata:
                categories.add(metadata["category"])
        return sorted(list(categories))
    
    def get_llm_tool_definitions(self, agent_role: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get tool definitions formatted for LLM function calling.
        
        Args:
            agent_role: Optional agent role to filter tools
            
        Returns:
            List of tool definitions in OpenAI function format
        """
        tool_definitions = []
        
        # Get tools based on agent role or all tools
        if agent_role:
            tool_names = AGENT_TOOLS_MAP.get(agent_role, [])
        else:
            tool_names = list(self._tool_classes.keys())
        
        for name in tool_names:
            metadata = self._tool_metadata.get(name, {})
            llm_name = metadata.get("llm_name", name)
            description = metadata.get("description", f"Tool: {name}")
            
            # Build function definition
            tool_def = {
                "type": "function",
                "function": {
                    "name": llm_name,
                    "description": description,
                    "parameters": self._get_tool_parameters(name),
                }
            }
            tool_definitions.append(tool_def)
        
        return tool_definitions
    
    def _get_tool_parameters(self, name: str) -> Dict[str, Any]:
        """Get parameter schema for a tool."""
        # Define parameters for each tool type
        parameters = {
            "aviasales": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin IATA code (e.g., 'BKK')"},
                    "destination": {"type": "string", "description": "Destination IATA code"},
                    "departure_date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                    "return_date": {"type": "string", "description": "Optional return date"},
                },
                "required": ["origin", "destination", "departure_date"],
            },
            "skyscanner": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "Origin IATA code"},
                    "destination": {"type": "string", "description": "Destination IATA code"},
                    "departure_date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                    "return_date": {"type": "string", "description": "Optional return date"},
                },
                "required": ["origin", "destination", "departure_date"],
            },
            "airbnb": {
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "City or area name"},
                    "checkin": {"type": "string", "description": "Check-in date (YYYY-MM-DD)"},
                    "checkout": {"type": "string", "description": "Check-out date (YYYY-MM-DD)"},
                    "adults": {"type": "integer", "description": "Number of adults"},
                },
                "required": ["location", "checkin", "checkout"],
            },
            "booking": {
                "type": "object",
                "properties": {
                    "location": {"type": "string", "description": "City or area name"},
                    "checkin": {"type": "string", "description": "Check-in date (YYYY-MM-DD)"},
                    "checkout": {"type": "string", "description": "Check-out date (YYYY-MM-DD)"},
                    "adults": {"type": "integer", "description": "Number of adults"},
                    "rooms": {"type": "integer", "description": "Number of rooms"},
                },
                "required": ["location", "checkin", "checkout"],
            },
            "openweather": {
                "type": "object",
                "properties": {
                    "city_name": {"type": "string", "description": "City name"},
                    "country_code": {"type": "string", "description": "Optional country code (e.g., 'TH')"},
                },
                "required": ["city_name"],
            },
            "tavily": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "max_results": {"type": "integer", "description": "Maximum results (1-20)"},
                },
                "required": ["query"],
            },
            "google_places": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query (e.g., 'restaurants')"},
                    "location": {"type": "string", "description": "City or area"},
                },
                "required": ["query", "location"],
            },
        }
        
        return parameters.get(name, {"type": "object", "properties": {}})


# Global registry instance
tool_registry = ToolRegistry()
