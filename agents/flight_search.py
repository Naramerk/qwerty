"""
Flight Search Agent - Searches flights via Aviasales and Skyscanner.

Features:
- Dual source search (Aviasales API + Skyscanner Actor)
- Dynamic tool selection based on route type
- Price comparison and best offer selection
- Multi-city flight coordination
- Full ReAct loop implementation
"""

from typing import Any, Dict, List, Optional
import logging
import asyncio

from .base import BaseAgent, AgentContext, ReActStep, ToolCall
from tools.aviasales import AviasalesClient
from tools.skyscanner import SkyscannerClient
from tools.tool_selector import ToolSelector
from config.prompts import FLIGHT_SEARCH_PROMPT
from utils.constants import CITY_TO_IATA


logger = logging.getLogger(__name__)


class FlightSearchAgent(BaseAgent):
    """
    Agent for searching flights from multiple sources.
    
    ReAct Implementation:
    1. Thought: Analyze route characteristics (domestic/international)
    2. Action: Decide tool selection based on priority
    3. Action: Search Aviasales for flights
    4. Observation: Process Aviasales results
    5. Action: Search Skyscanner for alternative flights
    6. Observation: Process Skyscanner results
    7. Thought: Merge and rank results
    8. Return: Best flights from both sources
    """
    
    def __init__(self):
        # Initialize tools
        self.aviasales = AviasalesClient()
        self.skyscanner = SkyscannerClient()
        self.tool_selector = ToolSelector()
        
        super().__init__(
            name="flight_search",
            description="Searches flights using Aviasales and Skyscanner APIs",
            system_prompt=FLIGHT_SEARCH_PROMPT,
            tools=[self.aviasales, self.skyscanner]
        )
        
        # Update tool map with correct names
        self._tool_map = {
            "aviasales": self.aviasales,
            "skyscanner": self.skyscanner,
        }
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Return available flight search tools."""
        return [
            {
                "name": "aviasales",
                "description": "Search flights via Aviasales API (international, real-time prices)",
                "parameters": ["origin", "destination", "departure_date", "return_date", "adults"]
            },
            {
                "name": "skyscanner",
                "description": "Search flights via Skyscanner (alternative source, different airlines)",
                "parameters": ["origin", "destination", "departure_date", "return_date", "adults"]
            }
        ]
    
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """
        Search for flights based on request parameters.
        
        Uses full ReAct loop for intelligent tool selection and result merging.
        """
        params = context.parameters
        is_multi_city = params.get("is_multi_city", False)
        
        if is_multi_city:
            return await self._search_multi_city_flights(context)
        else:
            return await self._search_with_react(context)
    
    async def _search_with_react(self, context: AgentContext) -> Dict[str, Any]:
        """Execute flight search using ReAct loop."""
        params = context.parameters
        
        # Extract search parameters
        origin = self._resolve_iata(params.get("origin", params.get("from_city", "")))
        destination = self._resolve_iata(params.get("destination", params.get("to_city", "")))
        departure_date = params.get("departure_date", "")
        return_date = params.get("return_date")
        adults = params.get("adults", 1)
        budget = params.get("budget")
        flight_priority = params.get("flight_priority", "price")
        
        if not origin or not destination or not departure_date:
            return {
                "agent": self.name,
                "status": "error",
                "error": "Missing required parameters: origin, destination, departure_date"
            }
        
        logger.info(f"[FlightSearch] Starting ReAct search: {origin} → {destination} on {departure_date}")
        
        # ReAct Loop
        all_flights = []
        steps = []
        
        # === Iteration 1: Analyze and plan ===
        step1 = ReActStep(
            iteration=1,
            thought=f"I need to search flights from {origin} to {destination} on {departure_date}. "
                   f"User priority is '{flight_priority}'. "
                   f"I'll use both Aviasales and Skyscanner for comprehensive coverage."
        )
        steps.append(step1)
        logger.info(f"[FlightSearch] Thought: {step1.thought[:100]}...")
        
        # === Iteration 2: Search Aviasales ===
        step2_thought = f"First, searching Aviasales for {origin} → {destination}"
        step2 = ReActStep(
            iteration=2,
            thought=step2_thought,
            action="aviasales",
            action_input={
                "origin": origin,
                "destination": destination,
                "departure_date": departure_date,
                "return_date": return_date,
                "adults": adults
            }
        )
        
        try:
            aviasales_results = await self.aviasales.search_flights(
                origin=origin,
                destination=destination,
                departure_date=departure_date,
                return_date=return_date,
                adults=adults
            )
            step2.observation = f"Found {len(aviasales_results)} flights from Aviasales"
            step2.success = True
            all_flights.extend(self._normalize_flights(aviasales_results, "aviasales"))
            logger.info(f"[FlightSearch] Aviasales: {len(aviasales_results)} flights")
        except Exception as e:
            step2.observation = f"Aviasales error: {str(e)}"
            step2.success = False
            logger.error(f"[FlightSearch] Aviasales error: {e}")
        
        steps.append(step2)
        
        # === Iteration 3: Search Skyscanner ===
        step3_thought = f"Now searching Skyscanner for alternative options"
        step3 = ReActStep(
            iteration=3,
            thought=step3_thought,
            action="skyscanner",
            action_input={
                "origin": origin,
                "destination": destination,
                "departure_date": departure_date,
                "return_date": return_date,
                "adults": adults
            }
        )
        
        try:
            skyscanner_results = await self.skyscanner.search_flights(
                origin=origin,
                destination=destination,
                departure_date=departure_date,
                return_date=return_date,
                adults=adults
            )
            step3.observation = f"Found {len(skyscanner_results)} flights from Skyscanner"
            step3.success = True
            all_flights.extend(self._normalize_flights(skyscanner_results, "skyscanner"))
            logger.info(f"[FlightSearch] Skyscanner: {len(skyscanner_results)} flights")
        except Exception as e:
            step3.observation = f"Skyscanner error: {str(e)}"
            step3.success = False
            logger.error(f"[FlightSearch] Skyscanner error: {e}")
        
        steps.append(step3)
        
        # === Iteration 4: Merge and rank results ===
        step4_thought = f"Merging {len(all_flights)} flights from both sources and ranking by {flight_priority}"
        
        # Deduplicate by airline + departure time
        unique_flights = self._deduplicate_flights(all_flights)
        
        # Sort based on priority
        if flight_priority == "price":
            unique_flights.sort(key=lambda x: x.get("price", float("inf")))
        elif flight_priority == "time":
            unique_flights.sort(key=lambda x: x.get("duration_minutes", float("inf")))
        elif flight_priority == "comfort":
            unique_flights.sort(key=lambda x: (x.get("stops", 99), x.get("price", float("inf"))))
        else:
            unique_flights.sort(key=lambda x: x.get("price", float("inf")))
        
        # Filter by budget if specified
        if budget:
            unique_flights = [f for f in unique_flights if f.get("price", 0) <= budget]
        
        # Select best options
        best_flights = unique_flights[:10]
        
        step4 = ReActStep(
            iteration=4,
            thought=step4_thought,
            action="merge_results",
            observation=f"Selected top {len(best_flights)} flights after deduplication and sorting"
        )
        steps.append(step4)
        
        # Store in context history
        context.history = steps
        
        # Calculate statistics
        sources_used = list(set(f.get("source", "unknown") for f in best_flights))
        avg_price = sum(f.get("price", 0) for f in best_flights) / len(best_flights) if best_flights else 0
        min_price = min((f.get("price", 0) for f in best_flights), default=0)
        
        return {
            "agent": self.name,
            "status": "success",
            "route": f"{origin} → {destination}",
            "departure_date": departure_date,
            "return_date": return_date,
            "flights": best_flights,
            "total_found": len(all_flights),
            "sources_used": sources_used,
            "statistics": {
                "min_price": min_price,
                "avg_price": round(avg_price, 2),
                "cheapest_source": best_flights[0].get("source") if best_flights else None,
            },
            "react_steps": len(steps)
        }
    
    async def _search_multi_city_flights(self, context: AgentContext) -> Dict[str, Any]:
        """
        Search flights for multi-city itinerary.
        
        Searches flights between consecutive cities in PARALLEL for speed.
        Uses only Aviasales (faster API) for multi-city.
        """
        params = context.parameters
        cities = params.get("cities", [])
        dates = params.get("dates", {})  # {city: [arrival_date, departure_date]}
        start_date = params.get("start_date", "")
        
        if len(cities) < 2:
            return {
                "agent": self.name,
                "status": "error",
                "error": "Multi-city requires at least 2 cities"
            }
        
        logger.info(f"[FlightSearch] Multi-city PARALLEL search: {' → '.join(cities)}")
        
        async def search_leg(i: int, from_city: str, to_city: str):
            # Get departure date for this leg
            if dates and from_city in dates:
                leg_date = dates[from_city][1] if len(dates[from_city]) > 1 else dates[from_city][0]
            else:
                from datetime import datetime, timedelta
                try:
                    base_date = datetime.strptime(start_date, "%Y-%m-%d")
                    leg_date = (base_date + timedelta(days=i * 3)).strftime("%Y-%m-%d")
                except ValueError:
                    leg_date = start_date
            
            # Resolve IATA codes
            origin = self._resolve_iata(from_city)
            destination = self._resolve_iata(to_city)
            
            # Search only with Aviasales (fast API)
            try:
                leg_flights = await self.aviasales.search_flights(
                    origin=origin,
                    destination=destination,
                    departure_date=leg_date,
                    adults=params.get("adults", 1)
                )
                leg_flights = self._normalize_flights(leg_flights, "aviasales")
            except Exception as e:
                logger.error(f"[FlightSearch] Error searching {from_city}→{to_city}: {e}")
                leg_flights = []
            
            best_option = leg_flights[0] if leg_flights else None
            
            return {
                "leg": i + 1,
                "from_city": from_city,
                "to_city": to_city,
                "date": leg_date,
                "options": leg_flights[:5],
                "best_option": best_option,
                "min_price": min((f.get("price", 0) for f in leg_flights), default=0),
            }
        
        # Run all leg searches in PARALLEL
        tasks = [
            search_leg(i, cities[i], cities[i + 1])
            for i in range(len(cities) - 1)
        ]
        all_legs = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions
        valid_legs = []
        for leg in all_legs:
            if isinstance(leg, dict):
                valid_legs.append(leg)
            else:
                logger.error(f"[FlightSearch] Leg search failed: {leg}")
        
        total_min_cost = sum(
            leg.get("best_option", {}).get("price", 0) if leg.get("best_option") else 0
            for leg in valid_legs
        )
        
        return {
            "agent": self.name,
            "status": "success",
            "is_multi_city": True,
            "route": " → ".join(cities),
            "flight_legs": valid_legs,
            "total_legs": len(valid_legs),
            "estimated_total_cost": total_min_cost,
            "currency": "USD",
        }
    
    def _normalize_flights(
        self,
        flights: List[Dict[str, Any]],
        source: str
    ) -> List[Dict[str, Any]]:
        """Normalize flight results from different sources."""
        normalized = []
        
        for flight in flights:
            normalized.append({
                "source": source,
                "airline": flight.get("airline", "Unknown"),
                "flight_number": flight.get("flight_number", ""),
                "origin": flight.get("origin", ""),
                "destination": flight.get("destination", ""),
                "departure_time": flight.get("departure_time", ""),
                "arrival_time": flight.get("arrival_time", ""),
                "duration": flight.get("duration", "N/A"),
                "duration_minutes": flight.get("duration_minutes", 0),
                "price": flight.get("price", 0),
                "currency": flight.get("currency", "USD"),
                "stops": flight.get("stops", 0),
                "booking_url": flight.get("url", ""),
            })
        
        return normalized
    
    def _deduplicate_flights(
        self,
        flights: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Remove duplicate flights, keeping the cheapest option."""
        seen = {}
        
        for flight in flights:
            # Create a unique key based on airline + departure time
            key = f"{flight.get('airline', '')}_{flight.get('departure_time', '')}"
            
            if key not in seen or flight.get("price", float("inf")) < seen[key].get("price", float("inf")):
                seen[key] = flight
        
        return list(seen.values())
    
    def _resolve_iata(self, city_or_code: str) -> str:
        """Convert city name to IATA code if necessary."""
        if not city_or_code:
            return ""
        
        # Already an IATA code (3 uppercase letters)
        if len(city_or_code) == 3 and city_or_code.isalpha():
            return city_or_code.upper()
        
        # Try to find in constants
        return CITY_TO_IATA.get(city_or_code.lower(), city_or_code.upper()[:3])
    
    def _select_tools_for_route(
        self,
        origin: str,
        destination: str,
        priority: str
    ) -> List[str]:
        """
        Select which tools to use based on route characteristics.
        
        Logic:
        - Domestic flights: Aviasales first (better regional coverage)
        - International: Both sources (price comparison)
        - Budget priority: Both (find cheapest)
        - Time priority: Skyscanner first (more scheduling options)
        """
        return self.tool_selector.select_flight_tools(
            origin=origin,
            destination=destination,
            preferences={"flight_priority": priority}
        )
