"""
Short-Term Memory - Agent context and session data.

Provides:
- Recent conversation history
- Current task context
- Temporary results
- Multi-city planning context
"""

from typing import Any, Dict, List, Optional
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
import logging


logger = logging.getLogger(__name__)


@dataclass
class MemoryItem:
    """Single memory item."""
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }


@dataclass
class CityContext:
    """Context for a single city in multi-city planning."""
    city_name: str
    country: str = ""
    order: int = 0
    
    # Planning state
    flights_searched: bool = False
    hotels_searched: bool = False
    weather_fetched: bool = False
    activities_planned: bool = False
    
    # Results
    flight_results: List[Dict[str, Any]] = field(default_factory=list)
    hotel_results: List[Dict[str, Any]] = field(default_factory=list)
    weather_data: Dict[str, Any] = field(default_factory=dict)
    activities: List[Dict[str, Any]] = field(default_factory=list)
    
    # Dates
    arrival_date: Optional[str] = None
    departure_date: Optional[str] = None
    duration_days: int = 0
    
    # Budget
    allocated_budget: float = 0
    spent_budget: float = 0
    
    def is_complete(self) -> bool:
        """Check if all planning for this city is done."""
        return all([
            self.flights_searched,
            self.hotels_searched,
            self.weather_fetched,
            self.activities_planned
        ])
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "city_name": self.city_name,
            "country": self.country,
            "order": self.order,
            "flights_searched": self.flights_searched,
            "hotels_searched": self.hotels_searched,
            "weather_fetched": self.weather_fetched,
            "activities_planned": self.activities_planned,
            "arrival_date": self.arrival_date,
            "departure_date": self.departure_date,
            "duration_days": self.duration_days,
            "allocated_budget": self.allocated_budget,
        }


@dataclass
class MultiCityContext:
    """Context for multi-city trip planning."""
    request_id: str
    cities: List[str] = field(default_factory=list)
    city_contexts: Dict[str, CityContext] = field(default_factory=dict)
    
    # Route planning
    optimized_order: List[str] = field(default_factory=list)
    route_finalized: bool = False
    
    # Dates
    start_date: str = ""
    end_date: str = ""
    total_duration: int = 0
    
    # Budget
    total_budget: float = 0
    budget_per_city: Dict[str, float] = field(default_factory=dict)
    
    # Progress tracking
    current_city_index: int = 0
    planning_phase: str = "initialization"  # initialization, route_planning, city_planning, finalization
    
    # Errors
    errors: List[Dict[str, Any]] = field(default_factory=list)
    
    def get_current_city(self) -> Optional[str]:
        """Get the current city being planned."""
        if self.optimized_order and self.current_city_index < len(self.optimized_order):
            return self.optimized_order[self.current_city_index]
        return None
    
    def advance_to_next_city(self) -> Optional[str]:
        """Move to the next city in planning."""
        self.current_city_index += 1
        return self.get_current_city()
    
    def get_city_context(self, city: str) -> Optional[CityContext]:
        """Get context for a specific city."""
        return self.city_contexts.get(city.lower())
    
    def set_city_context(self, city: str, context: CityContext) -> None:
        """Set context for a specific city."""
        self.city_contexts[city.lower()] = context
    
    def is_all_cities_planned(self) -> bool:
        """Check if all cities have been fully planned."""
        return all(
            ctx.is_complete() 
            for ctx in self.city_contexts.values()
        )
    
    def get_progress(self) -> Dict[str, Any]:
        """Get planning progress summary."""
        total_cities = len(self.cities)
        completed_cities = sum(
            1 for ctx in self.city_contexts.values() 
            if ctx.is_complete()
        )
        
        return {
            "total_cities": total_cities,
            "completed_cities": completed_cities,
            "current_city": self.get_current_city(),
            "current_city_index": self.current_city_index,
            "phase": self.planning_phase,
            "route_finalized": self.route_finalized,
            "progress_percent": (completed_cities / total_cities * 100) if total_cities > 0 else 0,
        }
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "cities": self.cities,
            "optimized_order": self.optimized_order,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "total_duration": self.total_duration,
            "total_budget": self.total_budget,
            "planning_phase": self.planning_phase,
            "progress": self.get_progress(),
            "city_contexts": {k: v.to_dict() for k, v in self.city_contexts.items()},
        }


class ShortTermMemory:
    """
    Short-term memory for agents.
    
    Features:
    - Fixed-size buffer (FIFO)
    - Recent context retrieval
    - Temporary data storage
    - Multi-city context support
    """
    
    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self._buffer: deque[MemoryItem] = deque(maxlen=max_size)
        self._context: Dict[str, Any] = {}
        self._multi_city_context: Optional[MultiCityContext] = None
        
        logger.debug(f"[ShortTermMemory] Initialized with max_size={max_size}")
    
    def add(
        self,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Add a new memory item."""
        item = MemoryItem(
            content=content,
            metadata=metadata or {}
        )
        self._buffer.append(item)
        logger.debug(f"[ShortTermMemory] Added item: {content[:50]}...")
    
    def get_recent(self, n: int = 10) -> List[MemoryItem]:
        """Get n most recent memory items."""
        items = list(self._buffer)
        return items[-n:] if len(items) > n else items
    
    def get_all(self) -> List[MemoryItem]:
        """Get all memory items."""
        return list(self._buffer)
    
    def search(self, query: str) -> List[MemoryItem]:
        """Simple keyword search in memory."""
        query_lower = query.lower()
        return [
            item for item in self._buffer
            if query_lower in item.content.lower()
        ]
    
    def set_context(self, key: str, value: Any) -> None:
        """Set a context variable."""
        self._context[key] = value
    
    def get_context(self, key: str, default: Any = None) -> Any:
        """Get a context variable."""
        return self._context.get(key, default)
    
    def update_context(self, updates: Dict[str, Any]) -> None:
        """Update multiple context variables."""
        self._context.update(updates)
    
    def clear_context(self) -> None:
        """Clear all context variables."""
        self._context.clear()
    
    def clear(self) -> None:
        """Clear all memory."""
        self._buffer.clear()
        self._context.clear()
        self._multi_city_context = None
        logger.debug("[ShortTermMemory] Cleared all memory")
    
    def to_string(self, n: int = 10) -> str:
        """Convert recent memory to string for prompts."""
        recent = self.get_recent(n)
        lines = []
        for item in recent:
            time_str = item.timestamp.strftime("%H:%M:%S")
            lines.append(f"[{time_str}] {item.content}")
        return "\n".join(lines)
    
    def __len__(self) -> int:
        return len(self._buffer)
    
    # ============== Multi-City Context Methods ==============
    
    def init_multi_city_context(
        self,
        request_id: str,
        cities: List[str],
        start_date: str,
        total_duration: int,
        total_budget: float = 0
    ) -> MultiCityContext:
        """Initialize multi-city planning context."""
        self._multi_city_context = MultiCityContext(
            request_id=request_id,
            cities=cities,
            start_date=start_date,
            total_duration=total_duration,
            total_budget=total_budget,
            planning_phase="initialization"
        )
        
        # Initialize city contexts
        for i, city in enumerate(cities):
            self._multi_city_context.set_city_context(
                city,
                CityContext(
                    city_name=city,
                    order=i
                )
            )
        
        # Add to memory log
        self.add(
            f"Initialized multi-city planning: {' → '.join(cities)}",
            {"type": "multi_city_init", "request_id": request_id}
        )
        
        logger.info(f"[ShortTermMemory] Initialized multi-city context for {len(cities)} cities")
        return self._multi_city_context
    
    def get_multi_city_context(self) -> Optional[MultiCityContext]:
        """Get current multi-city context."""
        return self._multi_city_context
    
    def update_multi_city_route(self, optimized_order: List[str]) -> None:
        """Update the optimized route order."""
        if self._multi_city_context:
            self._multi_city_context.optimized_order = optimized_order
            self._multi_city_context.route_finalized = True
            self._multi_city_context.planning_phase = "city_planning"
            
            self.add(
                f"Route optimized: {' → '.join(optimized_order)}",
                {"type": "route_update"}
            )
    
    def update_city_dates(
        self,
        city: str,
        arrival: str,
        departure: str,
        duration: int
    ) -> None:
        """Update dates for a specific city."""
        if self._multi_city_context:
            ctx = self._multi_city_context.get_city_context(city)
            if ctx:
                ctx.arrival_date = arrival
                ctx.departure_date = departure
                ctx.duration_days = duration
                
                self.add(
                    f"Dates set for {city}: {arrival} to {departure} ({duration} days)",
                    {"type": "city_dates", "city": city}
                )
    
    def update_city_budget(self, city: str, budget: float) -> None:
        """Update allocated budget for a city."""
        if self._multi_city_context:
            ctx = self._multi_city_context.get_city_context(city)
            if ctx:
                ctx.allocated_budget = budget
                self._multi_city_context.budget_per_city[city] = budget
    
    def mark_city_flights_done(self, city: str, results: List[Dict[str, Any]]) -> None:
        """Mark flight search as complete for a city."""
        if self._multi_city_context:
            ctx = self._multi_city_context.get_city_context(city)
            if ctx:
                ctx.flights_searched = True
                ctx.flight_results = results
                self.add(f"Flights searched for {city}: {len(results)} options", {"type": "flights", "city": city})
    
    def mark_city_hotels_done(self, city: str, results: List[Dict[str, Any]]) -> None:
        """Mark hotel search as complete for a city."""
        if self._multi_city_context:
            ctx = self._multi_city_context.get_city_context(city)
            if ctx:
                ctx.hotels_searched = True
                ctx.hotel_results = results
                self.add(f"Hotels searched for {city}: {len(results)} options", {"type": "hotels", "city": city})
    
    def mark_city_weather_done(self, city: str, weather: Dict[str, Any]) -> None:
        """Mark weather fetch as complete for a city."""
        if self._multi_city_context:
            ctx = self._multi_city_context.get_city_context(city)
            if ctx:
                ctx.weather_fetched = True
                ctx.weather_data = weather
                self.add(f"Weather fetched for {city}", {"type": "weather", "city": city})
    
    def mark_city_activities_done(self, city: str, activities: List[Dict[str, Any]]) -> None:
        """Mark activity planning as complete for a city."""
        if self._multi_city_context:
            ctx = self._multi_city_context.get_city_context(city)
            if ctx:
                ctx.activities_planned = True
                ctx.activities = activities
                self.add(f"Activities planned for {city}: {len(activities)} items", {"type": "activities", "city": city})
    
    def get_planning_summary(self) -> Dict[str, Any]:
        """Get summary of current multi-city planning state."""
        if not self._multi_city_context:
            return {"status": "no_active_planning"}
        
        return {
            "status": "active",
            "request_id": self._multi_city_context.request_id,
            "progress": self._multi_city_context.get_progress(),
            "cities_status": {
                city: ctx.to_dict()
                for city, ctx in self._multi_city_context.city_contexts.items()
            }
        }


class ConversationMemory(ShortTermMemory):
    """
    Specialized memory for conversation history.
    
    Tracks:
    - User messages
    - Agent responses
    - Tool calls and results
    """
    
    def __init__(self, max_size: int = 50):
        super().__init__(max_size)
        self._turns: List[Dict[str, Any]] = []
    
    def add_user_message(self, message: str) -> None:
        """Add a user message."""
        self.add(f"User: {message}", {"role": "user"})
        self._turns.append({
            "role": "user",
            "content": message,
            "timestamp": datetime.now().isoformat(),
        })
    
    def add_agent_message(self, agent: str, message: str) -> None:
        """Add an agent message."""
        self.add(f"{agent}: {message}", {"role": "agent", "agent": agent})
        self._turns.append({
            "role": "agent",
            "agent": agent,
            "content": message,
            "timestamp": datetime.now().isoformat(),
        })
    
    def add_tool_call(
        self,
        agent: str,
        tool: str,
        input_data: Dict[str, Any],
        output: Any
    ) -> None:
        """Add a tool call record."""
        content = f"{agent} called {tool}: {str(output)[:200]}"
        self.add(content, {
            "role": "tool",
            "agent": agent,
            "tool": tool,
            "input": input_data,
        })
        self._turns.append({
            "role": "tool",
            "agent": agent,
            "tool": tool,
            "input": input_data,
            "output_summary": str(output)[:200],
            "timestamp": datetime.now().isoformat(),
        })
    
    def get_turns(self) -> List[Dict[str, Any]]:
        """Get conversation turns."""
        return self._turns.copy()
    
    def get_last_user_message(self) -> Optional[str]:
        """Get the last user message."""
        for turn in reversed(self._turns):
            if turn["role"] == "user":
                return turn["content"]
        return None
    
    def get_agent_responses(self, agent: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get agent responses, optionally filtered by agent name."""
        responses = [t for t in self._turns if t["role"] == "agent"]
        if agent:
            responses = [t for t in responses if t.get("agent") == agent]
        return responses
