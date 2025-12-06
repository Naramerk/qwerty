"""
Accommodation Agent - Searches hotels via Airbnb and Booking.com.

Features:
- Dual source search (Airbnb Actor + Booking.com Actor)
- Dynamic selection based on traveler type
- Filtering by amenities, price, rating
- Support for multi-city stays
- Full ReAct loop implementation
"""

from typing import Any, Dict, List, Optional
import logging
import asyncio

from .base import BaseAgent, AgentContext, ReActStep, ToolCall
from tools.apify import AirbnbClient
from tools.booking import BookingClient
from tools.tool_selector import ToolSelector
from config.prompts import ACCOMMODATION_PROMPT


logger = logging.getLogger(__name__)


class AccommodationAgent(BaseAgent):
    """
    Agent for searching accommodation from multiple sources.
    
    ReAct Implementation:
    1. Thought: Analyze traveler type and preferences
    2. Action: Determine tool selection (Airbnb vs Booking vs Both)
    3. Action: Search first source
    4. Observation: Process results
    5. Action: Search second source (if mixed)
    6. Observation: Process results
    7. Thought: Filter and rank by rating, price, amenities
    8. Return: Best accommodation options
    
    Tool Selection Logic:
    - Budget travelers: Prioritize Airbnb (apartments, shared spaces)
    - Luxury travelers: Prioritize Booking.com (hotels, resorts)
    - Families: Airbnb (apartments with kitchen)
    - Business: Booking.com (hotels with workspace)
    """
    
    def __init__(self):
        # Initialize tools
        self.airbnb = AirbnbClient()
        self.booking = BookingClient()
        self.tool_selector = ToolSelector()
        
        super().__init__(
            name="accommodation",
            description="Searches accommodation using Airbnb and Booking.com",
            system_prompt=ACCOMMODATION_PROMPT,
            tools=[self.airbnb, self.booking]
        )
        
        # Update tool map
        self._tool_map = {
            "airbnb": self.airbnb,
            "booking": self.booking,
        }
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Return available accommodation search tools."""
        return [
            {
                "name": "airbnb",
                "description": "Search apartments, villas, and unique stays on Airbnb",
                "parameters": ["location", "checkin", "checkout", "adults", "min_price", "max_price"]
            },
            {
                "name": "booking",
                "description": "Search hotels, guesthouses, and resorts on Booking.com",
                "parameters": ["location", "checkin", "checkout", "adults", "rooms", "min_rating"]
            }
        ]
    
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """
        Search for accommodation based on request parameters.
        
        Uses full ReAct loop for intelligent tool selection and filtering.
        """
        params = context.parameters
        is_multi_city = params.get("is_multi_city", False)
        
        if is_multi_city:
            return await self._search_multi_city_accommodation(context)
        else:
            return await self._search_with_react(context)
    
    async def _search_with_react(self, context: AgentContext) -> Dict[str, Any]:
        """Execute accommodation search using ReAct loop."""
        params = context.parameters
        
        # Extract search parameters
        location = params.get("city", params.get("destination", params.get("location", "")))
        checkin = params.get("checkin", params.get("check_in", params.get("arrival_date", "")))
        checkout = params.get("checkout", params.get("check_out", params.get("departure_date", "")))
        adults = params.get("adults", params.get("guests", 2))
        rooms = params.get("rooms", 1)
        budget_per_night = params.get("budget_per_night", params.get("budget", None))
        traveler_type = params.get("traveler_type", "standard")
        hotel_type = params.get("hotel_type", "mixed")  # "airbnb", "booking", or "mixed"
        min_rating = params.get("min_rating", 0)
        
        if not location or not checkin or not checkout:
            return {
                "agent": self.name,
                "status": "error",
                "error": "Missing required parameters: location, checkin, checkout"
            }
        
        logger.info(f"[Accommodation] Starting ReAct search in {location}")
        
        # ReAct Loop
        all_options = []
        steps = []
        
        # === Iteration 1: Analyze preferences ===
        step1 = ReActStep(
            iteration=1,
            thought=f"User is looking for accommodation in {location} from {checkin} to {checkout}. "
                   f"Traveler type: {traveler_type}. Preference: {hotel_type}. "
                   f"I'll select appropriate sources based on these preferences."
        )
        steps.append(step1)
        logger.info(f"[Accommodation] Thought: {step1.thought[:100]}...")
        
        # Determine which sources to use
        if hotel_type == "airbnb":
            sources_to_use = ["airbnb"]
        elif hotel_type == "booking":
            sources_to_use = ["booking"]
        else:
            sources_to_use = self.tool_selector.select_accommodation_tools(
                traveler_type=traveler_type,
                preferences={"hotel_type": hotel_type}
            )
        
        # === Iteration 2: Search first source ===
        source1 = sources_to_use[0] if sources_to_use else "airbnb"
        step2_thought = f"Searching {source1.capitalize()} for accommodation in {location}"
        step2 = ReActStep(
            iteration=2,
            thought=step2_thought,
            action=source1,
            action_input={
                "location": location,
                "checkin": checkin,
                "checkout": checkout,
                "adults": adults,
            }
        )
        
        try:
            if source1 == "airbnb":
                results1 = await self.airbnb.search_listings(
                    location=location,
                    checkin=checkin,
                    checkout=checkout,
                    adults=adults,
                    min_price=budget_per_night * 0.5 if budget_per_night else None,
                    max_price=budget_per_night if budget_per_night else None,
                )
            else:
                results1 = await self.booking.search_hotels(
                    location=location,
                    checkin=checkin,
                    checkout=checkout,
                    adults=adults,
                    rooms=rooms,
                    min_rating=min_rating,
                )
            
            step2.observation = f"Found {len(results1)} options from {source1.capitalize()}"
            step2.success = True
            all_options.extend(self._normalize_options(results1, source1))
            logger.info(f"[Accommodation] {source1.capitalize()}: {len(results1)} options")
        except Exception as e:
            step2.observation = f"{source1.capitalize()} error: {str(e)}"
            step2.success = False
            logger.error(f"[Accommodation] {source1.capitalize()} error: {e}")
        
        steps.append(step2)
        
        # === Iteration 3: Search second source (if mixed) ===
        if len(sources_to_use) > 1:
            source2 = sources_to_use[1]
            step3_thought = f"Now searching {source2.capitalize()} for alternative options"
            step3 = ReActStep(
                iteration=3,
                thought=step3_thought,
                action=source2,
                action_input={
                    "location": location,
                    "checkin": checkin,
                    "checkout": checkout,
                    "adults": adults,
                }
            )
            
            try:
                if source2 == "airbnb":
                    results2 = await self.airbnb.search_listings(
                        location=location,
                        checkin=checkin,
                        checkout=checkout,
                        adults=adults,
                        max_price=budget_per_night if budget_per_night else None,
                    )
                else:
                    results2 = await self.booking.search_hotels(
                        location=location,
                        checkin=checkin,
                        checkout=checkout,
                        adults=adults,
                        rooms=rooms,
                        min_rating=min_rating,
                    )
                
                step3.observation = f"Found {len(results2)} options from {source2.capitalize()}"
                step3.success = True
                all_options.extend(self._normalize_options(results2, source2))
                logger.info(f"[Accommodation] {source2.capitalize()}: {len(results2)} options")
            except Exception as e:
                step3.observation = f"{source2.capitalize()} error: {str(e)}"
                step3.success = False
                logger.error(f"[Accommodation] {source2.capitalize()} error: {e}")
            
            steps.append(step3)
        
        # === Iteration 4: Filter and rank results ===
        step4_thought = f"Filtering {len(all_options)} options by budget and rating, then ranking"
        
        # Filter by budget
        if budget_per_night:
            all_options = [
                opt for opt in all_options
                if opt.get("price_per_night", 0) <= budget_per_night
            ]
        
        # Filter by rating
        if min_rating > 0:
            all_options = [
                opt for opt in all_options
                if opt.get("rating", 0) >= min_rating
            ]
        
        # Sort by rating DESC, price ASC
        all_options.sort(
            key=lambda x: (-x.get("rating", 0), x.get("price_per_night", float("inf")))
        )
        
        # Select best options
        best_options = all_options[:10]
        
        step4 = ReActStep(
            iteration=4 if len(sources_to_use) > 1 else 3,
            thought=step4_thought,
            action="filter_and_rank",
            observation=f"Selected top {len(best_options)} accommodations after filtering"
        )
        steps.append(step4)
        
        # Store in context history
        context.history = steps
        
        # Calculate statistics
        sources_found = list(set(opt.get("source", "unknown") for opt in best_options))
        avg_price = sum(opt.get("price_per_night", 0) for opt in best_options) / len(best_options) if best_options else 0
        avg_rating = sum(opt.get("rating", 0) for opt in best_options) / len(best_options) if best_options else 0
        
        return {
            "agent": self.name,
            "status": "success",
            "location": location,
            "check_in": checkin,
            "check_out": checkout,
            "accommodation": best_options,
            "total_found": len(all_options),
            "sources_used": sources_found,
            "statistics": {
                "avg_price_per_night": round(avg_price, 2),
                "avg_rating": round(avg_rating, 2),
                "min_price": min((opt.get("price_per_night", 0) for opt in best_options), default=0),
            },
            "react_steps": len(steps)
        }
    
    async def _search_multi_city_accommodation(self, context: AgentContext) -> Dict[str, Any]:
        """
        Universal accommodation search for any number of cities.
        
        Searches hotels/apartments for each city in PARALLEL for speed.
        Supports both Airbnb and Booking.com with smart source selection.
        """
        params = context.parameters
        cities = params.get("cities", [])
        dates = params.get("dates", {})  # {city: [checkin, checkout]}
        start_date = params.get("start_date", "")
        hotel_type = params.get("hotel_type", "airbnb")  # "airbnb", "booking", or "mixed"
        adults = params.get("adults", 2)
        budget_per_night = params.get("budget_per_night")
        
        if not cities:
            return {
                "agent": self.name,
                "status": "error",
                "error": "No cities specified"
            }
        
        logger.info(f"[Accommodation] Universal search for {len(cities)} cities, type={hotel_type}")
        
        async def search_single_city(i: int, city: str) -> Dict[str, Any]:
            """Search accommodation for a single city using specified source(s)."""
            from datetime import datetime, timedelta
        
            # Get dates for this city
            if dates and city in dates:
                checkin = dates[city][0]
                checkout = dates[city][1] if len(dates[city]) > 1 else dates[city][0]
            else:
                # Calculate dates based on position in route
                try:
                    base_date = datetime.strptime(start_date, "%Y-%m-%d")
                    days_per_city = max(3, params.get("total_days", 7) // max(len(cities), 1))
                    checkin = (base_date + timedelta(days=i * days_per_city)).strftime("%Y-%m-%d")
                    checkout = (base_date + timedelta(days=(i + 1) * days_per_city)).strftime("%Y-%m-%d")
                except (ValueError, TypeError):
                    # Fallback dates
                    checkin = start_date or "2026-03-01"
                    checkout = start_date or "2026-03-07"
            
            logger.info(f"[Accommodation] Searching {city}: {checkin} → {checkout}, adults={adults}")
            
            all_options = []
            
            # Determine which sources to search
            if hotel_type == "mixed":
                sources_to_search = ["airbnb", "booking"]
            elif hotel_type == "booking":
                sources_to_search = ["booking"]
            else:  # Default to airbnb
                sources_to_search = ["airbnb"]
            
            # Search each source
            for source in sources_to_search:
                try:
                    if source == "airbnb":
                        options = await self.airbnb.search_listings(
                            location=city,
                            checkin=checkin,
                            checkout=checkout,
                            adults=adults,
                            max_price=budget_per_night if budget_per_night else None,
                            max_results=10
                        )
                        all_options.extend(self._normalize_options(options, "airbnb"))
                        logger.info(f"[Accommodation] {city} Airbnb: {len(options)} options")
                    else:
                        options = await self.booking.search_hotels(
                            location=city,
                            checkin=checkin,
                            checkout=checkout,
                            adults=adults,
                            max_results=10
                        )
                        all_options.extend(self._normalize_options(options, "booking"))
                        logger.info(f"[Accommodation] {city} Booking: {len(options)} options")
                except Exception as e:
                    logger.error(f"[Accommodation] {source} error for {city}: {e}")
            
            # Sort by rating DESC, then price ASC
            all_options.sort(
                key=lambda x: (-x.get("rating", 0), x.get("price_per_night", float("inf")))
            )
            
            # Filter by price if budget specified
            if budget_per_night:
                all_options = [
                    opt for opt in all_options
                    if opt.get("price_per_night", 0) <= budget_per_night * 1.2  # Allow 20% over
                ]
            
            best_option = all_options[0] if all_options else None
            
            # Calculate nights
            try:
                dt_in = datetime.strptime(checkin, "%Y-%m-%d")
                dt_out = datetime.strptime(checkout, "%Y-%m-%d")
                nights = max(1, (dt_out - dt_in).days)
            except (ValueError, TypeError):
                nights = 3
            
            estimated_cost = best_option.get("price_per_night", 0) * nights if best_option else 0
            
            return {
                "city": city,
                "check_in": checkin,
                "check_out": checkout,
                "nights": nights,
                "options": all_options[:5],  # Top 5 options
                "best_option": best_option,
                "estimated_cost": round(estimated_cost, 2),
                "sources_searched": sources_to_search,
                "total_found": len(all_options),
            }
        
        # Run all searches in PARALLEL for speed
        tasks = [search_single_city(i, city) for i, city in enumerate(cities)]
        all_city_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions and log errors
        valid_results = []
        for i, result in enumerate(all_city_results):
            if isinstance(result, dict):
                valid_results.append(result)
            else:
                logger.error(f"[Accommodation] City {cities[i]} search failed: {result}")
                # Add empty result for failed city
                valid_results.append({
                    "city": cities[i],
                    "options": [],
                    "best_option": None,
                    "estimated_cost": 0,
                    "error": str(result),
                })
        
        total_estimated_cost = sum(r.get("estimated_cost", 0) for r in valid_results)
        
        return {
            "agent": self.name,
            "status": "success",
            "is_multi_city": True,
            "accommodation_by_city": valid_results,
            "total_cities": len(cities),
            "estimated_total_cost": round(total_estimated_cost, 2),
            "currency": "USD",
            "hotel_type_used": hotel_type,
        }
    
    def _normalize_options(
        self,
        options: List[Dict[str, Any]],
        source: str
    ) -> List[Dict[str, Any]]:
        """Normalize accommodation options from different sources."""
        normalized = []
        
        for opt in options:
            normalized.append({
                "source": source,
                "id": opt.get("id", ""),
                "name": opt.get("name", "Unknown"),
                "type": opt.get("type", "accommodation"),
                "address": opt.get("address", ""),
                "rating": float(opt.get("rating", 0)),
                "review_count": int(opt.get("review_count", 0)),
                "price_per_night": float(opt.get("price_per_night", 0)),
                "currency": opt.get("currency", "USD"),
                "amenities": opt.get("amenities", []),
                "image_url": opt.get("image_url", ""),
                "booking_url": opt.get("url", ""),
                "bedrooms": opt.get("bedrooms", 1),
                "bathrooms": opt.get("bathrooms", 1),
                "max_guests": opt.get("max_guests", 2),
                "free_cancellation": opt.get("free_cancellation", False),
                "breakfast_included": opt.get("breakfast_included", False),
            })
        
        return normalized
    
    def _select_tools_for_traveler(
        self,
        traveler_type: str,
        budget: Optional[float]
    ) -> List[str]:
        """
        Select which tools to use based on traveler preferences.
        
        Logic:
        - Budget: Airbnb first (apartments, hostels)
        - Luxury: Booking first (5-star hotels)
        - Family: Airbnb (apartments with kitchen)
        - Business: Booking (business hotels)
        """
        return self.tool_selector.select_accommodation_tools(
            traveler_type=traveler_type,
            preferences={"budget_per_night": budget}
        )
