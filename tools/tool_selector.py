"""
Tool Selector - Dynamic tool selection for agents.

Helps agents choose the right tools based on:
- Task type
- User preferences
- Route characteristics
- Previous results
"""

from typing import Any, Dict, List, Optional
import logging

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from config.settings import settings
from .tool_registry import AGENT_TOOLS_MAP, TOOL_DESCRIPTIONS


logger = logging.getLogger(__name__)


class ToolSelector:
    """
    Dynamic tool selector for agents.
    
    Uses heuristics and optional LLM reasoning to select
    appropriate tools based on:
    - Task type
    - User preferences
    - Available data
    - Previous results
    """
    
    def __init__(self):
        self.llm = None  # Lazy initialization
    
    def _get_llm(self):
        """Lazy initialize LLM."""
        if self.llm is None:
            self.llm = ChatOpenAI(
                base_url=settings.LITELLM_BASE_URL,
                api_key=settings.LITELLM_API_KEY,
                model=settings.MODEL_NAME,
                temperature=0.3,
            )
        return self.llm
    
    def select_flight_tools(
        self,
        origin: str,
        destination: str,
        preferences: Optional[Dict[str, Any]] = None
    ) -> List[str]:
        """
        Select flight search tools based on route.
        
        Logic:
        - Domestic flights: Aviasales first (better coverage for some regions)
        - International: Both sources (price comparison)
        - Budget priority: Both (find cheapest)
        - Time priority: Skyscanner first (more filter options)
        
        Args:
            origin: Origin IATA code
            destination: Destination IATA code
            preferences: User preferences dict
            
        Returns:
            List of tool names in order of priority
        """
        preferences = preferences or {}
        priority = preferences.get("flight_priority", "price")
        
        tools = []
        
        # Default: use both for comparison
        if priority == "price":
            # Aviasales often has better prices for certain routes
            tools = ["aviasales", "skyscanner"]
        elif priority == "time":
            # Skyscanner has more filter options
            tools = ["skyscanner", "aviasales"]
        elif priority == "comfort":
            # Use both, will filter by class later
            tools = ["skyscanner", "aviasales"]
        else:
            # Default order
            tools = ["aviasales", "skyscanner"]
        
        # Check if route is domestic (same country assumption based on IATA)
        if self._is_domestic_route(origin, destination):
            # Aviasales is often better for domestic
            if "aviasales" not in tools[:1]:
                tools.remove("aviasales")
                tools.insert(0, "aviasales")
        
        logger.info(f"[ToolSelector] Selected flight tools: {tools} (priority: {priority})")
        return tools
    
    def select_accommodation_tools(
        self,
        traveler_type: str = "standard",
        preferences: Optional[Dict[str, Any]] = None
    ) -> List[str]:
        """
        Select accommodation search tools based on traveler type.
        
        Logic:
        - Budget: Airbnb first (apartments, shared spaces)
        - Luxury: Booking first (hotels, resorts)
        - Family: Airbnb first (apartments with kitchen)
        - Business: Booking first (hotels with workspace)
        - Mixed: Use both
        
        Args:
            traveler_type: Type of traveler
            preferences: User preferences dict
            
        Returns:
            List of tool names in order of priority
        """
        preferences = preferences or {}
        hotel_type = preferences.get("hotel_type", "mixed")
        
        # If user specified preference
        if hotel_type == "airbnb":
            return ["airbnb"]
        elif hotel_type == "booking":
            return ["booking"]
        
        # Based on traveler type
        if traveler_type == "budget":
            tools = ["airbnb", "booking"]
        elif traveler_type == "luxury":
            tools = ["booking", "airbnb"]
        elif traveler_type == "family":
            tools = ["airbnb", "booking"]  # Apartments with kitchen
        elif traveler_type == "business":
            tools = ["booking", "airbnb"]  # Hotels with workspace
        elif traveler_type == "adventure":
            tools = ["airbnb", "booking"]  # Unique stays
        elif traveler_type == "romantic":
            tools = ["booking", "airbnb"]  # Boutique hotels
        else:
            tools = ["airbnb", "booking"]  # Mixed
        
        logger.info(f"[ToolSelector] Selected accommodation tools: {tools} (type: {traveler_type})")
        return tools
    
    def select_weather_tools(self) -> List[str]:
        """Select weather tools. Currently only OpenWeather."""
        return ["openweather"]
    
    def select_search_tools(
        self,
        search_type: str = "general"
    ) -> List[str]:
        """
        Select search tools based on search type.
        
        Args:
            search_type: Type of search (safety, cultural, attractions, restaurants)
            
        Returns:
            List of tool names
        """
        if search_type in ["safety", "cultural", "general"]:
            return ["tavily"]
        elif search_type in ["attractions", "restaurants", "places"]:
            return ["tavily", "google_places"]
        else:
            return ["tavily"]
    
    def get_tools_for_agent(self, agent_role: str) -> List[str]:
        """
        Get default tools for an agent role.
        
        Args:
            agent_role: Agent role name
            
        Returns:
            List of tool names
        """
        return AGENT_TOOLS_MAP.get(agent_role, [])
    
    async def select_tools_with_llm(
        self,
        task: str,
        available_tools: List[str],
        context: Dict[str, Any]
    ) -> List[str]:
        """
        Use LLM to select appropriate tools for complex decisions.
        
        Args:
            task: Task description
            available_tools: List of available tool names
            context: Context information
            
        Returns:
            List of selected tool names
        """
        # Build tool descriptions
        tools_desc = "\n".join([
            f"- {tool}: {TOOL_DESCRIPTIONS.get(tool, 'No description')}"
            for tool in available_tools
        ])
        
        llm = self._get_llm()
        
        messages = [
            SystemMessage(content=f"""
You are a tool selector for a travel planning system.
Given a task and context, select the most appropriate tools.

Available tools:
{tools_desc}

Return a JSON list of tool names to use, in order of priority.
Example: ["tool1", "tool2"]
Only select tools that are relevant to the task.
"""),
            HumanMessage(content=f"""
Task: {task}
Context: {context}

Which tools should be used? Return only a JSON array of tool names.
""")
        ]
        
        response = await llm.ainvoke(messages)
        
        # Parse response
        import json
        try:
            content = response.content
            start = content.find("[")
            end = content.rfind("]") + 1
            if start != -1 and end > start:
                tools = json.loads(content[start:end])
                # Filter to only available tools
                tools = [t for t in tools if t in available_tools]
            else:
                tools = available_tools[:2]  # Default to first 2
        except json.JSONDecodeError:
            tools = available_tools[:2]
        
        logger.info(f"[ToolSelector] LLM selected tools: {tools}")
        return tools
    
    def _is_domestic_route(self, origin: str, destination: str) -> bool:
        """
        Check if route is domestic (within same country).
        
        Uses simple heuristics based on IATA codes.
        """
        # Common country prefixes for IATA codes
        # This is a simplification - in production use a proper IATA database
        
        # Thailand airports start with various codes
        thailand_codes = {"BKK", "DMK", "CNX", "HKT", "KBV", "USM", "CEI", "HDY"}
        # Japan airports
        japan_codes = {"NRT", "HND", "KIX", "ITM", "NGO", "FUK", "CTS", "OKA"}
        # USA airports typically start with specific letters
        
        origin_upper = origin.upper()
        dest_upper = destination.upper()
        
        # Check if both in same country group
        if origin_upper in thailand_codes and dest_upper in thailand_codes:
            return True
        if origin_upper in japan_codes and dest_upper in japan_codes:
            return True
        
        # Default to international
        return False
    
    def get_fallback_tool(
        self,
        primary_tool: str,
        category: str
    ) -> Optional[str]:
        """
        Get a fallback tool if primary fails.
        
        Args:
            primary_tool: The tool that failed
            category: Tool category (flight, accommodation, etc.)
            
        Returns:
            Fallback tool name or None
        """
        fallback_map = {
            "flight": {
                "aviasales": "skyscanner",
                "skyscanner": "aviasales",
            },
            "accommodation": {
                "airbnb": "booking",
                "booking": "airbnb",
            },
            "weather": {
                "openweather": None,  # No fallback
            },
            "search": {
                "tavily": "google_places",
                "google_places": "tavily",
            },
        }
        
        category_fallbacks = fallback_map.get(category, {})
        return category_fallbacks.get(primary_tool)
    
    def should_use_both_sources(
        self,
        category: str,
        preferences: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Determine if both sources should be used for comparison.
        
        Args:
            category: Tool category
            preferences: User preferences
            
        Returns:
            True if both sources should be used
        """
        preferences = preferences or {}
        
        # Always use both for flights (price comparison important)
        if category == "flight":
            return True
        
        # For accommodation, depends on preference
        if category == "accommodation":
            hotel_type = preferences.get("hotel_type", "mixed")
            return hotel_type == "mixed"
        
        return False
