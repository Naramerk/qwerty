"""
Travel Planning Orchestrator with LangGraph workflow.

Handles:
- Message routing between agents
- LangGraph state machine for multi-city planning
- Request lifecycle management
- Result aggregation
"""

from typing import Any, Callable, Dict, List, Optional, Set, TypedDict, Annotated
from collections import defaultdict
import asyncio
import logging
import operator
from datetime import datetime

from langgraph.graph import StateGraph, END

from .message import AgentMessage, MessageType, MessagePriority


logger = logging.getLogger(__name__)


# ============== State Definitions ==============

class TravelPlanningState(TypedDict):
    """State for travel planning workflow."""
    # Request info
    request_id: str
    request_type: str  # "single" or "multi_city"
    
    # Input parameters
    cities: List[str]
    start_date: str
    total_days: int
    budget: float
    interests: List[str]
    preferences: Dict[str, Any]
    
    # Planning results
    optimized_route: List[str]
    durations: Dict[str, int]
    dates_map: Dict[str, List[str]]
    
    # Agent results
    weather_data: Dict[str, Any]
    flight_data: Dict[str, Any]
    hotel_data: Dict[str, Any]
    itinerary_data: Dict[str, Any]
    safety_data: Dict[str, Any]
    
    # Processing state
    current_step: str
    errors: List[str]
    completed_steps: List[str]
    
    # Final result
    final_plan: Optional[Dict[str, Any]]


class MessageQueue:
    """Async message queue for an agent."""
    
    def __init__(self):
        self._queue: asyncio.Queue[AgentMessage] = asyncio.Queue()
        self._priority_queue: List[AgentMessage] = []
    
    async def put(self, message: AgentMessage) -> None:
        """Add message to queue."""
        if message.priority == MessagePriority.URGENT:
            self._priority_queue.append(message)
            self._priority_queue.sort(key=lambda m: m.priority.value, reverse=True)
        else:
            await self._queue.put(message)
    
    async def get(self, timeout: Optional[float] = None) -> Optional[AgentMessage]:
        """Get next message from queue."""
        if self._priority_queue:
            return self._priority_queue.pop(0)
        
        try:
            if timeout:
                return await asyncio.wait_for(self._queue.get(), timeout=timeout)
            return await self._queue.get()
        except asyncio.TimeoutError:
            return None
    
    def empty(self) -> bool:
        """Check if queue is empty."""
        return self._queue.empty() and len(self._priority_queue) == 0


class Orchestrator:
    """
    Central orchestrator for agent communication.
    
    Features:
    - Message routing
    - Agent registration
    - Request tracking
    - Broadcast support
    """
    
    def __init__(self):
        self._agents: Dict[str, Any] = {}
        self._queues: Dict[str, MessageQueue] = {}
        self._handlers: Dict[str, Callable] = {}
        self._pending_requests: Dict[str, Dict[str, Any]] = {}
        self._message_history: List[AgentMessage] = []
        
        logger.info("[Orchestrator] Initialized")
    
    def register_agent(
        self,
        name: str,
        agent: Any,
        handler: Optional[Callable] = None
    ) -> None:
        """Register an agent with the orchestrator."""
        self._agents[name] = agent
        self._queues[name] = MessageQueue()
        
        if handler:
            self._handlers[name] = handler
        elif hasattr(agent, "handle_message"):
            self._handlers[name] = agent.handle_message
        
        logger.info(f"[Orchestrator] Registered agent: {name}")
    
    def unregister_agent(self, name: str) -> None:
        """Unregister an agent."""
        if name in self._agents:
            del self._agents[name]
        if name in self._queues:
            del self._queues[name]
        if name in self._handlers:
            del self._handlers[name]
        
        logger.info(f"[Orchestrator] Unregistered agent: {name}")
    
    async def send(self, message: AgentMessage) -> None:
        """Send a message to its destination."""
        self._message_history.append(message)
        receiver = message.receiver
        
        if receiver == "broadcast":
            await self._broadcast(message)
        elif receiver.startswith("tool:"):
            await self._handle_tool_call(message)
        elif receiver in self._queues:
            await self._queues[receiver].put(message)
            logger.debug(f"[Orchestrator] Sent message to {receiver}")
        else:
            logger.warning(f"[Orchestrator] Unknown receiver: {receiver}")
    
    async def _broadcast(self, message: AgentMessage) -> None:
        """Broadcast message to all agents."""
        for name, queue in self._queues.items():
            if name != message.sender:
                await queue.put(message)
        logger.debug(f"[Orchestrator] Broadcast from {message.sender}")
    
    async def _handle_tool_call(self, message: AgentMessage) -> None:
        """Handle a tool call message."""
        tool_name = message.receiver.replace("tool:", "")
        logger.debug(f"[Orchestrator] Tool call: {tool_name}")
    
    async def route_and_wait(
        self,
        message: AgentMessage,
        timeout: float = 60.0
    ) -> Optional[AgentMessage]:
        """Send message and wait for response."""
        request_id = message.correlation_id or message.message_id
        
        self._pending_requests[request_id] = {
            "message": message,
            "sent_at": datetime.now(),
            "response": None,
        }
        
        await self.send(message)
        
        receiver = message.receiver
        if receiver in self._handlers:
            try:
                handler = self._handlers[receiver]
                response = await asyncio.wait_for(handler(message), timeout=timeout)
                self._pending_requests[request_id]["response"] = response
                return response
            except asyncio.TimeoutError:
                logger.error(f"[Orchestrator] Timeout waiting for {receiver}")
                return None
            except Exception as e:
                logger.error(f"[Orchestrator] Error from {receiver}: {e}")
                return None
        
        return None
    
    async def process_request(
        self,
        query: str,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process a user request through the system."""
        from .message import create_user_request
        
        message = create_user_request(query, parameters)
        request_id = message.metadata.get("request_id")
        
        logger.info(f"[Orchestrator] Processing request: {request_id}")
        
        response = await self.route_and_wait(message, timeout=120.0)
        
        if response is None:
            return {
                "status": "error",
                "error": "No response from supervisor",
                "request_id": request_id,
            }
        
        return {
            "status": "success",
            "request_id": request_id,
            "result": response.content,
        }
    
    def get_agent(self, name: str) -> Optional[Any]:
        """Get an agent by name."""
        return self._agents.get(name)
    
    def list_agents(self) -> List[str]:
        """List all registered agents."""
        return list(self._agents.keys())
    
    def get_message_history(
        self,
        limit: int = 100,
        agent: Optional[str] = None
    ) -> List[AgentMessage]:
        """Get message history."""
        history = self._message_history
        
        if agent:
            history = [
                m for m in history
                if m.sender == agent or m.receiver == agent
            ]
        
        return history[-limit:]
    
    def get_pending_requests(self) -> Dict[str, Dict[str, Any]]:
        """Get all pending requests."""
        return self._pending_requests.copy()
    
    def clear_history(self) -> None:
        """Clear message history."""
        self._message_history.clear()
        logger.debug("[Orchestrator] Cleared message history")


class TravelPlanningOrchestrator:
    """
    LangGraph-based orchestrator for travel planning workflows.
    
    Supports both single-city and multi-city planning with
    parallel agent execution and state management.
    """
    
    def __init__(self, orchestrator: Orchestrator):
        self.orchestrator = orchestrator
        self._workflow: Optional[StateGraph] = None
        
        logger.info("[TravelPlanningOrchestrator] Initialized")
    
    def build_workflow(self) -> StateGraph:
        """
        Build the LangGraph workflow for travel planning.
        
        Flow for multi-city:
        1. supervisor_node: Analyze request, plan execution
        2. multi_city_planner_node: Optimize route, calculate durations
        3. Parallel execution:
           - weather_node: Get weather for all cities
           - flight_node: Search inter-city flights
           - accommodation_node: Search hotels per city
        4. itinerary_node: Plan activities per city
        5. safety_node: Get safety info per city
        6. aggregation_node: Combine all results
        """
        workflow = StateGraph(TravelPlanningState)
        
        # Add nodes
        workflow.add_node("supervisor", self._supervisor_node)
        workflow.add_node("multi_city_planner", self._multi_city_planner_node)
        workflow.add_node("weather", self._weather_node)
        workflow.add_node("flights", self._flights_node)
        workflow.add_node("accommodation", self._accommodation_node)
        workflow.add_node("itinerary", self._itinerary_node)
        workflow.add_node("safety", self._safety_node)
        workflow.add_node("aggregation", self._aggregation_node)
        
        # Define edges
        workflow.set_entry_point("supervisor")
        
        # Supervisor decides next step
        # Note: Single city also goes through multi_city_planner for proper duration/dates setup
        workflow.add_conditional_edges(
            "supervisor",
            self._route_after_supervisor,
            {
                "multi_city": "multi_city_planner",
                "single_city": "multi_city_planner",  # Same path - handles both cases
                "error": END,
            }
        )
        
        # Multi-city planner leads to parallel execution
        workflow.add_edge("multi_city_planner", "weather")
        
        # Weather leads to flights
        workflow.add_edge("weather", "flights")
        
        # Flights leads to accommodation
        workflow.add_edge("flights", "accommodation")
        
        # Accommodation leads to itinerary
        workflow.add_edge("accommodation", "itinerary")
        
        # Itinerary leads to safety
        workflow.add_edge("itinerary", "safety")
        
        # Safety leads to aggregation
        workflow.add_edge("safety", "aggregation")
        
        # Aggregation ends the workflow
        workflow.add_edge("aggregation", END)
        
        self._workflow = workflow
        return workflow
    
    def _route_after_supervisor(self, state: TravelPlanningState) -> str:
        """Determine next step after supervisor analysis."""
        if state.get("errors"):
            return "error"
        
        if state.get("request_type") == "multi_city":
            return "multi_city"
        
        return "single_city"
    
    async def _supervisor_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Supervisor analyzes request and sets up execution."""
        logger.info("[Workflow] Supervisor node executing")
        
        state["current_step"] = "supervisor"
        state["completed_steps"] = state.get("completed_steps", [])
        
        # Validate request
        cities = state.get("cities", [])
        if not cities:
            state["errors"] = ["No cities specified"]
            return state
        
        # Determine request type
        state["request_type"] = "multi_city" if len(cities) > 1 else "single_city"
        
        state["completed_steps"].append("supervisor")
        logger.info(f"[Workflow] Request type: {state['request_type']}")
        
        return state
    
    async def _multi_city_planner_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Multi-city planner optimizes route and calculates durations."""
        logger.info("[Workflow] Multi-city planner node executing")
        
        state["current_step"] = "multi_city_planner"
        
        try:
            agent = self.orchestrator.get_agent("multi_city_planner")
            if not agent:
                logger.warning("Multi-city planner agent not found")
                state["errors"] = state.get("errors", []) + ["Agent not available"]
                return state
            
            from agents.base import AgentContext
            
            context = AgentContext(
                request_id=state.get("request_id", ""),
                user_query="Plan multi-city itinerary",
                parameters={
                    "cities": state.get("cities", []),
                    "total_duration": state.get("total_days", 14),
                    "start_date": state.get("start_date", ""),
                    "interests": state.get("interests", []),
                    "budget": state.get("budget", 0),
                    "preferences": state.get("preferences", {}),
                }
            )
            
            result = await agent.process(context)
            
            # Update state with planning results
            state["optimized_route"] = result.get("optimized_order", state.get("cities", []))
            state["durations"] = result.get("durations", {})
            state["dates_map"] = result.get("dates_map", {})
            
            state["completed_steps"].append("multi_city_planner")
            logger.info(f"[Workflow] Route optimized: {' → '.join(state['optimized_route'])}")
            
        except Exception as e:
            logger.error(f"[Workflow] Multi-city planner error: {e}")
            state["errors"] = state.get("errors", []) + [str(e)]
        
        return state
    
    async def _weather_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Weather node fetches weather for all cities."""
        logger.info("[Workflow] Weather node executing")
        
        state["current_step"] = "weather"
        
        try:
            agent = self.orchestrator.get_agent("weather_advisor")
            if not agent:
                logger.warning("Weather advisor agent not found")
                return state
            
            from agents.base import AgentContext
            
            cities = state.get("optimized_route") or state.get("cities", [])
            
            context = AgentContext(
                request_id=state.get("request_id", ""),
                user_query="Get weather for cities",
                parameters={
                    "cities": cities,
                    "dates": state.get("dates_map", {}),
                    "is_multi_city": len(cities) > 1,
                }
            )
            
            result = await agent.process(context)
            state["weather_data"] = result
            
            state["completed_steps"].append("weather")
            logger.info(f"[Workflow] Weather fetched for {len(cities)} cities")
            
        except Exception as e:
            logger.error(f"[Workflow] Weather node error: {e}")
            state["errors"] = state.get("errors", []) + [str(e)]
        
        return state
    
    async def _flights_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Flights node searches inter-city flights."""
        logger.info("[Workflow] Flights node executing")
        
        state["current_step"] = "flights"
        
        try:
            agent = self.orchestrator.get_agent("flight_search")
            if not agent:
                logger.warning("Flight search agent not found")
                return state
            
            from agents.base import AgentContext
            
            cities = state.get("optimized_route") or state.get("cities", [])
            
            context = AgentContext(
                request_id=state.get("request_id", ""),
                user_query="Search flights between cities",
                parameters={
                    "cities": cities,
                    "dates": state.get("dates_map", {}),
                    "start_date": state.get("start_date", ""),
                    "is_multi_city": len(cities) > 1,
                    "flight_priority": state.get("preferences", {}).get("flight_priority", "price"),
                }
            )
            
            result = await agent.process(context)
            state["flight_data"] = result
            
            state["completed_steps"].append("flights")
            logger.info(f"[Workflow] Flights searched for {len(cities)} cities")
            
        except Exception as e:
            logger.error(f"[Workflow] Flights node error: {e}")
            state["errors"] = state.get("errors", []) + [str(e)]
        
        return state
    
    async def _accommodation_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Accommodation node searches hotels in each city."""
        logger.info("[Workflow] Accommodation node executing")
        
        state["current_step"] = "accommodation"
        
        try:
            agent = self.orchestrator.get_agent("accommodation")
            if not agent:
                logger.warning("Accommodation agent not found")
                return state
            
            from agents.base import AgentContext
            
            cities = state.get("optimized_route") or state.get("cities", [])
            
            # Always use multi-city search (works for both single and multi-city)
            # This ensures consistent date mapping from the planner
            context = AgentContext(
                request_id=state.get("request_id", ""),
                user_query="Search accommodation in cities",
                parameters={
                    "cities": cities,
                    "dates": state.get("dates_map", {}),
                    "start_date": state.get("start_date", ""),
                    "is_multi_city": True,  # Always use multi-city search for consistency
                    "budget_per_night": state.get("preferences", {}).get("budget_per_night"),
                    "hotel_type": state.get("preferences", {}).get("hotel_type", "airbnb"),  # Default to airbnb
                    "traveler_type": state.get("preferences", {}).get("traveler_type", "standard"),
                    "adults": state.get("preferences", {}).get("travelers", 2),
                }
            )
            
            result = await agent.process(context)
            state["hotel_data"] = result
            
            state["completed_steps"].append("accommodation")
            logger.info(f"[Workflow] Accommodation searched for {len(cities)} cities")
            
        except Exception as e:
            logger.error(f"[Workflow] Accommodation node error: {e}")
            state["errors"] = state.get("errors", []) + [str(e)]
        
        return state
    
    async def _itinerary_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Itinerary node plans activities for each city."""
        logger.info("[Workflow] Itinerary node executing")
        
        state["current_step"] = "itinerary"
        
        try:
            agent = self.orchestrator.get_agent("itinerary_planner")
            if not agent:
                logger.warning("Itinerary planner agent not found")
                return state
            
            from agents.base import AgentContext
            
            cities = state.get("optimized_route") or state.get("cities", [])
            weather_data = state.get("weather_data", {})
            weather_by_city = weather_data.get("weather_by_city", {})
            
            context = AgentContext(
                request_id=state.get("request_id", ""),
                user_query="Plan activities for cities",
                parameters={
                    "cities": cities,
                    "durations": state.get("durations", {}),
                    "interests": state.get("interests", []),
                    "weather_by_city": weather_by_city,
                    "is_multi_city": len(cities) > 1,
                }
            )
            
            result = await agent.process(context)
            state["itinerary_data"] = result
            
            state["completed_steps"].append("itinerary")
            logger.info(f"[Workflow] Itinerary planned for {len(cities)} cities")
            
        except Exception as e:
            logger.error(f"[Workflow] Itinerary node error: {e}")
            state["errors"] = state.get("errors", []) + [str(e)]
        
        return state
    
    async def _safety_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Safety node gets safety info for each city."""
        logger.info("[Workflow] Safety node executing")
        
        state["current_step"] = "safety"
        
        try:
            agent = self.orchestrator.get_agent("safety_advisor")
            if not agent:
                logger.warning("Safety advisor agent not found")
                return state
            
            from agents.base import AgentContext
            
            cities = state.get("optimized_route") or state.get("cities", [])
            
            context = AgentContext(
                request_id=state.get("request_id", ""),
                user_query="Get safety information for cities",
                parameters={
                    "cities": cities,
                    "is_multi_city": len(cities) > 1,
                }
            )
            
            result = await agent.process(context)
            state["safety_data"] = result
            
            state["completed_steps"].append("safety")
            logger.info(f"[Workflow] Safety info for {len(cities)} cities")
            
        except Exception as e:
            logger.error(f"[Workflow] Safety node error: {e}")
            state["errors"] = state.get("errors", []) + [str(e)]
        
        return state
    
    async def _aggregation_node(self, state: TravelPlanningState) -> TravelPlanningState:
        """Aggregation node combines all results into final plan."""
        logger.info("[Workflow] Aggregation node executing")
        
        state["current_step"] = "aggregation"
        
        try:
            cities = state.get("optimized_route") or state.get("cities", [])
            
            # Build city plans
            city_plans = []
            dates_map = state.get("dates_map", {})
            durations = state.get("durations", {})
            
            # Extract weather data
            weather_data = state.get("weather_data", {})
            weather_by_city = weather_data.get("weather_by_city", {})
            
            # Extract flight data
            flight_data = state.get("flight_data", {})
            flight_legs = flight_data.get("flight_legs", [])
            
            # Extract hotel data
            hotel_data = state.get("hotel_data", {})
            hotels_by_city = hotel_data.get("accommodation_by_city", [])
            
            # Extract itinerary data
            itinerary_data = state.get("itinerary_data", {})
            plans_by_city = itinerary_data.get("plans_by_city", [])
            
            # Extract safety data
            safety_data = state.get("safety_data", {})
            
            for i, city in enumerate(cities):
                city_dates = dates_map.get(city, ["", ""])
                arrival = city_dates[0] if city_dates else ""
                departure = city_dates[1] if len(city_dates) > 1 else ""
                
                # Get city-specific data
                city_weather = weather_by_city.get(city, {})
                
                # Find flights for this leg
                city_flights = []
                for leg in flight_legs:
                    if leg.get("from_city", "").lower() == city.lower():
                        city_flights = leg.get("options", [])
                        break
                
                # Find hotels for this city
                city_hotels = []
                for hotel_entry in hotels_by_city:
                    if isinstance(hotel_entry, dict) and hotel_entry.get("city", "").lower() == city.lower():
                        city_hotels = hotel_entry.get("options", [])
                        break
                
                # Find activities for this city
                city_activities = []
                city_daily_plan = []
                for plan_entry in plans_by_city:
                    if isinstance(plan_entry, dict) and plan_entry.get("city", "").lower() == city.lower():
                        city_activities = plan_entry.get("activities", [])
                        city_daily_plan = plan_entry.get("daily_plan", [])
                        break
                
                city_plan = {
                    "city_name": city,
                    "country": "",
                    "arrival_date": arrival,
                    "departure_date": departure,
                    "duration_days": durations.get(city, 3),
                    "flights_to_city": city_flights[:3] if city_flights else [],
                    "hotels": city_hotels[:5] if city_hotels else [],
                    "weather": city_weather.get("weather_info", {}) if isinstance(city_weather, dict) else {},
                    "activities": city_activities[:10] if city_activities else [],
                    "daily_plan": city_daily_plan,
                    "recommendations": city_weather.get("recommendations", []) if isinstance(city_weather, dict) else [],
                }
                city_plans.append(city_plan)
            
            # Calculate totals
            total_flight_cost = sum(
                leg.get("min_price", 0)
                for leg in flight_legs
            )
            
            total_hotel_cost = sum(
                (entry.get("best_option", {}) or {}).get("price_per_night", 0) * durations.get(entry.get("city", ""), 3)
                for entry in hotels_by_city
                if isinstance(entry, dict)
            )
            
            # Build final plan
            final_plan = {
                "request_id": state.get("request_id", ""),
                "cities": cities,
                "start_date": state.get("start_date", ""),
                "total_days": state.get("total_days", 14),
                "route_optimization": f"Optimal order: {' → '.join(cities)}",
                "city_plans": city_plans,
                "total_flight_cost": total_flight_cost,
                "total_hotel_cost": total_hotel_cost,
                "total_estimated_cost": total_flight_cost + total_hotel_cost,
                "packing_list": weather_data.get("packing_list", []),
                "safety_summary": safety_data.get("summary", ""),
                "recommendations": [],
            }
            
            state["final_plan"] = final_plan
            state["completed_steps"].append("aggregation")
            
            logger.info(f"[Workflow] Final plan aggregated for {len(cities)} cities")
            
        except Exception as e:
            logger.error(f"[Workflow] Aggregation error: {e}")
            state["errors"] = state.get("errors", []) + [str(e)]
        
        return state
    
    async def execute(
        self,
        cities: List[str],
        start_date: str,
        total_days: int,
        budget: float = 0,
        interests: List[str] = None,
        preferences: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Execute the travel planning workflow.
        
        Args:
            cities: List of cities to visit
            start_date: Trip start date (YYYY-MM-DD)
            total_days: Total trip duration
            budget: Total budget
            interests: User interests
            preferences: Additional preferences
            
        Returns:
            Complete travel plan
        """
        # Build workflow if not already built
        if self._workflow is None:
            self.build_workflow()
        
        # Compile the workflow
        app = self._workflow.compile()
        
        # Create initial state
        initial_state: TravelPlanningState = {
            "request_id": f"trip_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "request_type": "multi_city" if len(cities) > 1 else "single",
            "cities": cities,
            "start_date": start_date,
            "total_days": total_days,
            "budget": budget,
            "interests": interests or [],
            "preferences": preferences or {},
            "optimized_route": [],
            "durations": {},
            "dates_map": {},
            "weather_data": {},
            "flight_data": {},
            "hotel_data": {},
            "itinerary_data": {},
            "safety_data": {},
            "current_step": "",
            "errors": [],
            "completed_steps": [],
            "final_plan": None,
        }
        
        logger.info(f"[Workflow] Starting execution for {len(cities)} cities")
        
        # Execute workflow
        try:
            final_state = await app.ainvoke(initial_state)
            
            if final_state.get("errors"):
                return {
                    "status": "error",
                    "errors": final_state["errors"],
                    "completed_steps": final_state.get("completed_steps", []),
                }
            
            return {
                "status": "success",
                "request_id": final_state.get("request_id"),
                "data": final_state.get("final_plan"),
                "completed_steps": final_state.get("completed_steps", []),
            }
            
        except Exception as e:
            logger.error(f"[Workflow] Execution error: {e}")
            return {
                "status": "error",
                "errors": [str(e)],
            }
