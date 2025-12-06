"""
Shared Memory - Blackboard pattern for agent coordination.

Provides:
- Shared state between agents
- Result aggregation
- Coordination signals
- Multi-city trip state management
"""

from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
import logging
import json

if TYPE_CHECKING:
    from schemas.models import MultiCityTravelPlan, CityStayPlan, WeatherInfo


logger = logging.getLogger(__name__)


@dataclass
class CityPlanState:
    """State for planning a single city in multi-city trip."""
    city_name: str
    country: str = ""
    order_index: int = 0
    
    # Dates
    arrival_date: Optional[str] = None
    departure_date: Optional[str] = None
    duration_days: int = 0
    
    # Search results
    flights_to: List[Dict[str, Any]] = field(default_factory=list)
    flights_from: List[Dict[str, Any]] = field(default_factory=list)
    hotels: List[Dict[str, Any]] = field(default_factory=list)
    activities: List[Dict[str, Any]] = field(default_factory=list)
    
    # Weather
    weather: Optional[Dict[str, Any]] = None
    
    # Selected options
    selected_flight_to: Optional[Dict[str, Any]] = None
    selected_flight_from: Optional[Dict[str, Any]] = None
    selected_hotel: Optional[Dict[str, Any]] = None
    
    # Budget
    allocated_budget: float = 0
    estimated_cost: float = 0
    cost_breakdown: Dict[str, float] = field(default_factory=dict)
    
    # Status
    is_complete: bool = False
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "city_name": self.city_name,
            "country": self.country,
            "order_index": self.order_index,
            "arrival_date": self.arrival_date,
            "departure_date": self.departure_date,
            "duration_days": self.duration_days,
            "flights_to_count": len(self.flights_to),
            "flights_from_count": len(self.flights_from),
            "hotels_count": len(self.hotels),
            "activities_count": len(self.activities),
            "has_weather": self.weather is not None,
            "allocated_budget": self.allocated_budget,
            "estimated_cost": self.estimated_cost,
            "is_complete": self.is_complete,
            "errors": self.errors,
        }


@dataclass
class MultiCityPlanState:
    """Complete state for multi-city trip planning."""
    request_id: str
    
    # Request data
    cities: List[str] = field(default_factory=list)
    start_date: str = ""
    total_duration: int = 0
    total_budget: float = 0
    travelers: int = 1
    interests: List[str] = field(default_factory=list)
    
    # Route
    original_order: List[str] = field(default_factory=list)
    optimized_order: List[str] = field(default_factory=list)
    route_optimization_reason: str = ""
    
    # City plans
    city_plans: Dict[str, CityPlanState] = field(default_factory=dict)
    
    # Overall results
    total_flight_cost: float = 0
    total_hotel_cost: float = 0
    total_activity_cost: float = 0
    total_estimated_cost: float = 0
    
    # Packing & recommendations
    packing_list: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    
    # Status
    planning_phase: str = "initialization"
    completed_cities: Set[str] = field(default_factory=set)
    current_city: Optional[str] = None
    
    # Timing
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def get_progress_percent(self) -> float:
        """Get planning progress as percentage."""
        if not self.cities:
            return 0
        return len(self.completed_cities) / len(self.cities) * 100
    
    def get_city_plan(self, city: str) -> Optional[CityPlanState]:
        """Get plan state for a specific city."""
        return self.city_plans.get(city.lower())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "cities": self.cities,
            "optimized_order": self.optimized_order,
            "start_date": self.start_date,
            "total_duration": self.total_duration,
            "total_budget": self.total_budget,
            "planning_phase": self.planning_phase,
            "progress_percent": self.get_progress_percent(),
            "completed_cities": list(self.completed_cities),
            "current_city": self.current_city,
            "total_estimated_cost": self.total_estimated_cost,
            "city_plans": {k: v.to_dict() for k, v in self.city_plans.items()},
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass
class SharedState:
    """State object for a single request/session."""
    request_id: str
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    # Request data
    user_query: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    # Agent results
    flight_results: List[Dict[str, Any]] = field(default_factory=list)
    hotel_results: List[Dict[str, Any]] = field(default_factory=list)
    weather_data: Dict[str, Any] = field(default_factory=dict)
    itinerary: Dict[str, Any] = field(default_factory=dict)
    safety_info: Dict[str, Any] = field(default_factory=dict)
    
    # Multi-city specific
    is_multi_city: bool = False
    cities: List[str] = field(default_factory=list)
    per_city_data: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    route_optimization: Dict[str, Any] = field(default_factory=dict)
    multi_city_state: Optional[MultiCityPlanState] = None
    
    # Status tracking
    completed_agents: Set[str] = field(default_factory=set)
    pending_agents: Set[str] = field(default_factory=set)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "user_query": self.user_query,
            "parameters": self.parameters,
            "flight_results": self.flight_results,
            "hotel_results": self.hotel_results,
            "weather_data": self.weather_data,
            "itinerary": self.itinerary,
            "safety_info": self.safety_info,
            "is_multi_city": self.is_multi_city,
            "cities": self.cities,
            "per_city_data": self.per_city_data,
            "route_optimization": self.route_optimization,
            "completed_agents": list(self.completed_agents),
            "pending_agents": list(self.pending_agents),
            "errors": self.errors,
        }


class SharedMemory:
    """
    Shared memory using Blackboard pattern.
    
    Features:
    - Thread-safe state management
    - Agent result storage
    - Coordination between agents
    - Multi-session support
    - Multi-city trip state management
    """
    
    def __init__(self):
        self._sessions: Dict[str, SharedState] = {}
        self._multi_city_states: Dict[str, MultiCityPlanState] = {}
        self._lock = Lock()
        
        logger.info("[SharedMemory] Initialized")
    
    # ============== Session Management ==============
    
    def create_session(
        self,
        request_id: str,
        user_query: str = "",
        parameters: Optional[Dict[str, Any]] = None
    ) -> SharedState:
        """Create a new session/request state."""
        with self._lock:
            state = SharedState(
                request_id=request_id,
                user_query=user_query,
                parameters=parameters or {}
            )
            
            # Check if this is a multi-city request
            params = parameters or {}
            if "cities" in params and isinstance(params["cities"], list) and len(params["cities"]) > 1:
                state.is_multi_city = True
                state.cities = params["cities"]
            
            self._sessions[request_id] = state
            logger.debug(f"[SharedMemory] Created session: {request_id}")
            return state
    
    def get_session(self, request_id: str) -> Optional[SharedState]:
        """Get session state by request ID."""
        return self._sessions.get(request_id)
    
    def update_session(
        self,
        request_id: str,
        updates: Dict[str, Any]
    ) -> Optional[SharedState]:
        """Update session with new data."""
        with self._lock:
            state = self._sessions.get(request_id)
            if state is None:
                logger.warning(f"[SharedMemory] Session not found: {request_id}")
                return None
            
            for key, value in updates.items():
                if hasattr(state, key):
                    setattr(state, key, value)
            
            state.updated_at = datetime.now()
            logger.debug(f"[SharedMemory] Updated session: {request_id}")
            return state
    
    def store_agent_result(
        self,
        request_id: str,
        agent_name: str,
        result: Dict[str, Any]
    ) -> None:
        """Store result from an agent."""
        with self._lock:
            state = self._sessions.get(request_id)
            if state is None:
                logger.warning(f"[SharedMemory] Session not found: {request_id}")
                return
            
            # Store in appropriate field based on agent
            if agent_name == "flight_search":
                state.flight_results = result.get("flights", result.get("flight_legs", []))
            elif agent_name == "accommodation":
                state.hotel_results = result.get("accommodation", result.get("hotels", []))
            elif agent_name == "weather_advisor":
                state.weather_data = result
            elif agent_name == "itinerary_planner":
                state.itinerary = result
            elif agent_name == "safety_advisor":
                state.safety_info = result
            elif agent_name == "multi_city_planner":
                state.route_optimization = result
            
            # Mark agent as completed
            state.completed_agents.add(agent_name)
            state.pending_agents.discard(agent_name)
            state.updated_at = datetime.now()
            
            logger.debug(f"[SharedMemory] Stored result from {agent_name}")
    
    def store_city_data(
        self,
        request_id: str,
        city: str,
        data_type: str,
        data: Any
    ) -> None:
        """Store data for a specific city (multi-city trips)."""
        with self._lock:
            state = self._sessions.get(request_id)
            if state is None:
                return
            
            city_key = city.lower()
            if city_key not in state.per_city_data:
                state.per_city_data[city_key] = {}
            
            state.per_city_data[city_key][data_type] = data
            state.updated_at = datetime.now()
    
    def get_city_data(
        self,
        request_id: str,
        city: str,
        data_type: Optional[str] = None
    ) -> Any:
        """Get data for a specific city."""
        state = self._sessions.get(request_id)
        if state is None:
            return None
        
        city_data = state.per_city_data.get(city.lower(), {})
        
        if data_type:
            return city_data.get(data_type)
        return city_data
    
    def mark_agent_pending(self, request_id: str, agent_name: str) -> None:
        """Mark an agent as pending execution."""
        with self._lock:
            state = self._sessions.get(request_id)
            if state:
                state.pending_agents.add(agent_name)
    
    def mark_agent_completed(self, request_id: str, agent_name: str) -> None:
        """Mark an agent as completed."""
        with self._lock:
            state = self._sessions.get(request_id)
            if state:
                state.completed_agents.add(agent_name)
                state.pending_agents.discard(agent_name)
    
    def record_error(
        self,
        request_id: str,
        agent_name: str,
        error: str
    ) -> None:
        """Record an error from an agent."""
        with self._lock:
            state = self._sessions.get(request_id)
            if state:
                state.errors.append({
                    "agent": agent_name,
                    "error": error,
                    "timestamp": datetime.now().isoformat(),
                })
                state.pending_agents.discard(agent_name)
    
    def is_complete(self, request_id: str) -> bool:
        """Check if all agents have completed."""
        state = self._sessions.get(request_id)
        if state is None:
            return False
        return len(state.pending_agents) == 0
    
    def get_aggregated_results(self, request_id: str) -> Dict[str, Any]:
        """Get all aggregated results for a session."""
        state = self._sessions.get(request_id)
        if state is None:
            return {}
        
        return {
            "flights": state.flight_results,
            "hotels": state.hotel_results,
            "weather": state.weather_data,
            "itinerary": state.itinerary,
            "safety": state.safety_info,
            "route": state.route_optimization,
            "per_city": state.per_city_data,
            "errors": state.errors,
        }
    
    def delete_session(self, request_id: str) -> None:
        """Delete a session."""
        with self._lock:
            if request_id in self._sessions:
                del self._sessions[request_id]
                logger.debug(f"[SharedMemory] Deleted session: {request_id}")
            if request_id in self._multi_city_states:
                del self._multi_city_states[request_id]
    
    def cleanup_old_sessions(self, max_age_hours: int = 24) -> int:
        """Clean up sessions older than max_age_hours."""
        with self._lock:
            now = datetime.now()
            to_delete = []
            
            for request_id, state in self._sessions.items():
                age = (now - state.created_at).total_seconds() / 3600
                if age > max_age_hours:
                    to_delete.append(request_id)
            
            for request_id in to_delete:
                del self._sessions[request_id]
                if request_id in self._multi_city_states:
                    del self._multi_city_states[request_id]
            
            if to_delete:
                logger.info(f"[SharedMemory] Cleaned up {len(to_delete)} old sessions")
            
            return len(to_delete)
    
    # ============== Multi-City State Management ==============
    
    def init_multi_city_state(
        self,
        request_id: str,
        cities: List[str],
        start_date: str,
        total_duration: int,
        total_budget: float = 0,
        travelers: int = 1,
        interests: Optional[List[str]] = None
    ) -> MultiCityPlanState:
        """Initialize state for multi-city trip planning."""
        with self._lock:
            state = MultiCityPlanState(
                request_id=request_id,
                cities=cities,
                original_order=cities.copy(),
                start_date=start_date,
                total_duration=total_duration,
                total_budget=total_budget,
                travelers=travelers,
                interests=interests or [],
                planning_phase="initialization"
            )
            
            # Initialize city plan states
            for i, city in enumerate(cities):
                state.city_plans[city.lower()] = CityPlanState(
                    city_name=city,
                    order_index=i
                )
            
            self._multi_city_states[request_id] = state
            
            # Also update main session
            session = self._sessions.get(request_id)
            if session:
                session.multi_city_state = state
                session.is_multi_city = True
                session.cities = cities
            
            logger.info(f"[SharedMemory] Initialized multi-city state for {len(cities)} cities")
            return state
    
    def get_multi_city_state(self, request_id: str) -> Optional[MultiCityPlanState]:
        """Get multi-city planning state."""
        return self._multi_city_states.get(request_id)
    
    def update_multi_city_route(
        self,
        request_id: str,
        optimized_order: List[str],
        reason: str = ""
    ) -> None:
        """Update the optimized route for multi-city trip."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                state.optimized_order = optimized_order
                state.route_optimization_reason = reason
                state.planning_phase = "city_planning"
                state.updated_at = datetime.now()
                
                # Update order indices in city plans
                for i, city in enumerate(optimized_order):
                    city_plan = state.city_plans.get(city.lower())
                    if city_plan:
                        city_plan.order_index = i
                
                logger.debug(f"[SharedMemory] Updated route: {' → '.join(optimized_order)}")
    
    def update_city_plan_dates(
        self,
        request_id: str,
        city: str,
        arrival: str,
        departure: str,
        duration: int
    ) -> None:
        """Update dates for a city in multi-city plan."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                city_plan = state.city_plans.get(city.lower())
                if city_plan:
                    city_plan.arrival_date = arrival
                    city_plan.departure_date = departure
                    city_plan.duration_days = duration
                    state.updated_at = datetime.now()
    
    def update_city_plan_flights(
        self,
        request_id: str,
        city: str,
        flights_to: List[Dict[str, Any]],
        flights_from: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """Update flight results for a city."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                city_plan = state.city_plans.get(city.lower())
                if city_plan:
                    city_plan.flights_to = flights_to
                    if flights_from:
                        city_plan.flights_from = flights_from
                    state.updated_at = datetime.now()
    
    def update_city_plan_hotels(
        self,
        request_id: str,
        city: str,
        hotels: List[Dict[str, Any]]
    ) -> None:
        """Update hotel results for a city."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                city_plan = state.city_plans.get(city.lower())
                if city_plan:
                    city_plan.hotels = hotels
                    state.updated_at = datetime.now()
    
    def update_city_plan_weather(
        self,
        request_id: str,
        city: str,
        weather: Dict[str, Any]
    ) -> None:
        """Update weather data for a city."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                city_plan = state.city_plans.get(city.lower())
                if city_plan:
                    city_plan.weather = weather
                    state.updated_at = datetime.now()
    
    def update_city_plan_activities(
        self,
        request_id: str,
        city: str,
        activities: List[Dict[str, Any]]
    ) -> None:
        """Update activities for a city."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                city_plan = state.city_plans.get(city.lower())
                if city_plan:
                    city_plan.activities = activities
                    state.updated_at = datetime.now()
    
    def mark_city_complete(self, request_id: str, city: str) -> None:
        """Mark a city as fully planned."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                city_plan = state.city_plans.get(city.lower())
                if city_plan:
                    city_plan.is_complete = True
                state.completed_cities.add(city.lower())
                state.updated_at = datetime.now()
                
                # Check if all cities complete
                if len(state.completed_cities) == len(state.cities):
                    state.planning_phase = "finalization"
    
    def set_current_city(self, request_id: str, city: str) -> None:
        """Set the current city being planned."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                state.current_city = city
                state.updated_at = datetime.now()
    
    def calculate_multi_city_totals(self, request_id: str) -> Dict[str, float]:
        """Calculate total costs for multi-city trip."""
        state = self._multi_city_states.get(request_id)
        if not state:
            return {}
        
        total_flights = 0
        total_hotels = 0
        total_activities = 0
        
        for city_plan in state.city_plans.values():
            # Sum flight costs
            for flight in city_plan.flights_to + city_plan.flights_from:
                total_flights += flight.get("price", 0)
            
            # Estimate hotel cost (cheapest option * duration)
            if city_plan.hotels:
                min_price = min(h.get("price_per_night", h.get("price", 0)) for h in city_plan.hotels)
                total_hotels += min_price * city_plan.duration_days
            
            # Sum activity costs
            for activity in city_plan.activities:
                total_activities += activity.get("estimated_cost", 0)
        
        state.total_flight_cost = total_flights
        state.total_hotel_cost = total_hotels
        state.total_activity_cost = total_activities
        state.total_estimated_cost = total_flights + total_hotels + total_activities
        
        return {
            "flights": total_flights,
            "hotels": total_hotels,
            "activities": total_activities,
            "total": state.total_estimated_cost,
        }
    
    def get_multi_city_summary(self, request_id: str) -> Dict[str, Any]:
        """Get summary of multi-city planning state."""
        state = self._multi_city_states.get(request_id)
        if not state:
            return {"status": "not_found"}
        
        return state.to_dict()
    
    def finalize_multi_city_plan(
        self,
        request_id: str,
        packing_list: Optional[List[str]] = None,
        recommendations: Optional[List[str]] = None
    ) -> None:
        """Finalize multi-city plan with final details."""
        with self._lock:
            state = self._multi_city_states.get(request_id)
            if state:
                if packing_list:
                    state.packing_list = packing_list
                if recommendations:
                    state.recommendations = recommendations
                state.planning_phase = "completed"
                state.updated_at = datetime.now()
                
                # Calculate final totals
                self.calculate_multi_city_totals(request_id)
