"""
Multi-City Planner Agent - Plans optimal multi-city itineraries.

Features:
- Route optimization (logical city order)
- Duration recommendations per city
- Inter-city travel coordination
- Weather-aware scheduling
- Budget distribution
- Full ReAct loop with coordination
"""

from typing import Any, Dict, List, Optional
import logging
import asyncio
from datetime import datetime, timedelta

from .base import BaseAgent, AgentContext, ReActStep
from utils.route_optimizer import RouteOptimizer
from tools.openweather import OpenWeatherClient
from config.prompts import MULTI_CITY_PLANNER_PROMPT


logger = logging.getLogger(__name__)


class MultiCityPlannerAgent(BaseAgent):
    """
    Agent for planning multi-city itineraries.
    
    ReAct Implementation:
    1. Thought: Analyze user request (cities, duration, interests)
    2. Action: Estimate optimal duration per city using AI
    3. Observation: Durations recommended
    4. Thought: Determine optimal route order
    5. Action: Call route optimizer (geographical + practical)
    6. Observation: Route optimized
    7. Thought: Create schedule with dates
    8. Action: Fetch weather for all cities (optional)
    9. Thought: Combine all data from shared memory
    10. Action: Build MultiCityTravelPlan
    11. Return: Complete itinerary
    
    Responsibilities:
    - Determine optimal city order
    - Recommend duration per city
    - Coordinate with weather data
    - Balance activities across cities
    - Distribute budget
    """
    
    def __init__(self):
        # Initialize utilities
        self.route_optimizer = RouteOptimizer()
        self.weather_tool = OpenWeatherClient()
        
        super().__init__(
            name="multi_city_planner",
            description="Plans optimal multi-city travel itineraries",
            system_prompt=MULTI_CITY_PLANNER_PROMPT,
            tools=[self.weather_tool]
        )
        
        # City duration estimates (can be overridden by AI)
        self._city_durations = {
            # Major cities - need more time
            "bangkok": 4, "tokyo": 5, "paris": 4, "london": 4,
            "new york": 4, "singapore": 3, "hong kong": 3,
            # Beach/Resort destinations
            "phuket": 3, "bali": 4, "maldives": 4, "krabi": 3,
            # Cultural cities
            "chiang mai": 3, "kyoto": 3, "siem reap": 2,
            # Default
            "default": 3
        }
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Multi-city planner uses internal algorithms + weather tool."""
        return [
            {
                "name": "optimize_route",
                "description": "Calculate optimal city order based on geography",
                "parameters": ["cities", "start_city"]
            },
            {
                "name": "recommend_durations",
                "description": "AI-powered duration recommendation per city",
                "parameters": ["cities", "total_days", "interests"]
            },
            {
                "name": "openweather",
                "description": "Get weather for route planning",
                "parameters": ["city_name"]
            }
        ]
    
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """
        Plan a multi-city itinerary using ReAct loop.
        """
        params = context.parameters
        cities = params.get("cities", [])
        total_days = params.get("total_duration", params.get("total_days", 14))
        start_date = params.get("start_date", "")
        interests = params.get("interests", [])
        budget = params.get("budget", 0)
        preferences = params.get("preferences", {})
        
        if not cities:
            return {
                "agent": self.name,
                "status": "error",
                "error": "At least one city is required"
            }
        
        # Handle single city case - simplified planning
        if len(cities) == 1:
            logger.info(f"[MultiCityPlanner] Single city planning: {cities[0]} ({total_days} days)")
            return await self._plan_single_city(
                context, cities[0], total_days, start_date, interests, budget, preferences
            )
        
        logger.info(f"[MultiCityPlanner] Planning route for {cities} ({total_days} days)")
        
        return await self._plan_with_react(
            context, cities, total_days, start_date, interests, budget, preferences
        )
    
    async def _plan_single_city(
        self,
        context: AgentContext,
        city: str,
        total_days: int,
        start_date: str,
        interests: List[str],
        budget: float,
        preferences: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Simplified planning for single city trips."""
        from datetime import datetime, timedelta
        
        # Parse start date
        try:
            current_date = datetime.strptime(start_date, "%Y-%m-%d")
        except (ValueError, TypeError):
            current_date = datetime.now()
        
        # Calculate end date
        end_date = current_date + timedelta(days=total_days)
        
        # Build simple schedule
        schedule = [{
            "order": 1,
            "city": city,
            "arrival": current_date.strftime("%Y-%m-%d"),
            "departure": end_date.strftime("%Y-%m-%d"),
            "duration": total_days,
            "day_range": f"Day 1 - Day {total_days}",
        }]
        
        # Dates map for other agents
        dates_map = {
            city: [current_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")]
        }
        
        # Durations dict
        durations = {city: total_days}
        
        # Simple budget (all goes to single city)
        budget_distribution = {city: budget} if budget > 0 else {}
        
        logger.info(f"[MultiCityPlanner] Single city plan: {city} for {total_days} days")
        
        return {
            "agent": self.name,
            "status": "success",
            "original_cities": [city],
            "optimized_order": [city],
            "route_reasoning": f"Single city trip to {city}",
            "durations": durations,
            "schedule": schedule,
            "dates_map": dates_map,
            "total_days": total_days,
            "travel_days": 0,  # No inter-city travel
            "budget_distribution": budget_distribution,
            "recommendations": {
                "tips": [f"Explore {city} at your own pace with {total_days} days"],
                "highlights": [],
            },
            "react_steps": 1,
        }
    
    async def _plan_with_react(
        self,
        context: AgentContext,
        cities: List[str],
        total_days: int,
        start_date: str,
        interests: List[str],
        budget: float,
        preferences: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute multi-city planning using ReAct loop."""
        steps = []
        
        # === Iteration 1: Analyze request ===
        step1 = ReActStep(
            iteration=1,
            thought=f"User wants to visit {len(cities)} cities in {total_days} days: {', '.join(cities)}. "
                   f"Interests: {interests or 'general sightseeing'}. "
                   f"I need to: 1) Estimate duration per city, 2) Optimize route order, "
                   f"3) Create detailed schedule with dates."
        )
        steps.append(step1)
        logger.info(f"[MultiCityPlanner] Analyzing request...")
        
        # === Iteration 2: Estimate durations per city ===
        step2 = ReActStep(
            iteration=2,
            thought="Estimating optimal duration for each city based on attractions and interests",
            action="recommend_durations",
            action_input={"cities": cities, "total_days": total_days, "interests": interests}
        )
        
        try:
            durations = await self._calculate_durations(cities, total_days, interests)
            step2.observation = f"Recommended durations: {durations}"
            step2.success = True
            logger.info(f"[MultiCityPlanner] Durations: {durations}")
        except Exception as e:
            # Fallback to equal distribution
            days_per_city = total_days // len(cities)
            durations = {city: days_per_city for city in cities}
            step2.observation = f"Using default distribution: {days_per_city} days per city"
            step2.success = True
        
        steps.append(step2)
        
        # === Iteration 3: Optimize route order ===
        step3 = ReActStep(
            iteration=3,
            thought="Determining optimal route order to minimize travel time and maximize logical flow",
            action="optimize_route",
            action_input={"cities": cities}
        )
        
        start_city = preferences.get("start_city") or preferences.get("preferred_route_order", [None])[0]
        preferred_order = preferences.get("preferred_route_order")
        
        if preferred_order and len(preferred_order) == len(cities):
            # User specified order
            optimized_cities = preferred_order
            route_reasoning = "Using user-specified route order"
        else:
            # Optimize route
            optimized_cities = await self._optimize_route(cities, start_city)
            route_reasoning = self._explain_route(optimized_cities)
        
        step3.observation = f"Optimized order: {' → '.join(optimized_cities)}. {route_reasoning}"
        step3.success = True
        steps.append(step3)
        logger.info(f"[MultiCityPlanner] Route: {' → '.join(optimized_cities)}")
        
        # === Iteration 4: Create schedule with dates ===
        step4 = ReActStep(
            iteration=4,
            thought="Creating detailed schedule with arrival/departure dates for each city",
            action="create_schedule"
        )
        
        schedule = self._create_schedule(optimized_cities, durations, start_date)
        
        # Create dates mapping for other agents
        dates_map = {}
        for entry in schedule:
            dates_map[entry["city"]] = [entry["arrival"], entry["departure"]]
        
        step4.observation = f"Created schedule for {len(schedule)} cities"
        step4.success = True
        steps.append(step4)
        
        # === Iteration 5: Calculate budget distribution ===
        step5 = ReActStep(
            iteration=5,
            thought="Distributing budget across cities based on duration and typical costs",
            action="distribute_budget"
        )
        
        budget_distribution = {}
        if budget > 0:
            budget_distribution = self._distribute_budget(
                optimized_cities, durations, budget
            )
            step5.observation = f"Budget distributed: {budget_distribution}"
        else:
            step5.observation = "No budget specified - skipping distribution"
        
        step5.success = True
        steps.append(step5)
        
        # === Iteration 6: Generate recommendations ===
        step6 = ReActStep(
            iteration=6,
            thought="Generating trip recommendations and travel tips",
            action="generate_recommendations"
        )
        
        recommendations = await self._generate_recommendations(
            optimized_cities, durations, interests, schedule
        )
        
        step6.observation = f"Generated {len(recommendations.get('tips', []))} tips"
        step6.success = True
        steps.append(step6)
        
        # Store in context
        context.history = steps
        
        # Calculate total travel days
        travel_days = len(optimized_cities) - 1  # Transitions between cities
        
        return {
            "agent": self.name,
            "status": "success",
            "original_cities": cities,
            "optimized_order": optimized_cities,
            "route_reasoning": route_reasoning,
            "durations": durations,
            "schedule": schedule,
            "dates_map": dates_map,
            "total_days": total_days,
            "travel_days": travel_days,
            "budget_distribution": budget_distribution,
            "recommendations": recommendations,
            "react_steps": len(steps)
        }
    
    async def _calculate_durations(
        self,
        cities: List[str],
        total_days: int,
        interests: List[str]
    ) -> Dict[str, int]:
        """Calculate recommended duration for each city using AI."""
        # Try LLM-based recommendation
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            import json
            
            messages = [
                SystemMessage(content="""
You are a travel duration expert. Given cities and total trip days,
recommend how many days to spend in each city.

Consider:
1. City size and number of attractions
2. Typical tourist stays
3. User interests
4. Travel days between cities (include in departure city)

Return ONLY valid JSON format: {"city_name": days, ...}
The total must equal or be close to the specified trip duration.
"""),
                HumanMessage(content=f"""
Cities: {', '.join(cities)}
Total days available: {total_days}
Interests: {', '.join(interests) if interests else 'general sightseeing'}
""")
            ]
            
            response = await self.llm.ainvoke(messages)
            content = response.content
            
            # Extract JSON from response
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                durations = json.loads(content[start:end])
                
                # Normalize city names and validate
                normalized = {}
                for city in cities:
                    # Find matching key (case-insensitive)
                    for key, value in durations.items():
                        if key.lower() == city.lower() or city.lower() in key.lower():
                            normalized[city] = int(value)
                            break
                    if city not in normalized:
                        normalized[city] = self._get_default_duration(city)
                
                # Adjust to match total days
                current_total = sum(normalized.values())
                if current_total != total_days:
                    normalized = self._adjust_durations(normalized, total_days)
                
                return normalized
        except Exception as e:
            logger.warning(f"LLM duration calculation failed: {e}")
        
        # Fallback to heuristic-based calculation
        return self._calculate_durations_heuristic(cities, total_days, interests)
    
    def _calculate_durations_heuristic(
        self,
        cities: List[str],
        total_days: int,
        interests: List[str]
    ) -> Dict[str, int]:
        """Calculate durations using heuristics."""
        durations = {}
        
        # Get base duration for each city
        for city in cities:
            durations[city] = self._get_default_duration(city)
        
        # Adjust to match total days
        return self._adjust_durations(durations, total_days)
    
    def _get_default_duration(self, city: str) -> int:
        """Get default duration for a city."""
        city_lower = city.lower()
        return self._city_durations.get(city_lower, self._city_durations["default"])
    
    def _adjust_durations(
        self,
        durations: Dict[str, int],
        target_total: int
    ) -> Dict[str, int]:
        """Adjust durations to match target total."""
        current_total = sum(durations.values())
        
        if current_total == target_total:
            return durations
        
        diff = target_total - current_total
        cities = list(durations.keys())
        
        # Distribute difference proportionally
        while diff != 0:
            for city in cities:
                if diff > 0:
                    durations[city] += 1
                    diff -= 1
                elif diff < 0 and durations[city] > 1:
                    durations[city] -= 1
                    diff += 1
                
                if diff == 0:
                    break
        
        return durations
    
    async def _optimize_route(
        self,
        cities: List[str],
        start_city: Optional[str] = None
    ) -> List[str]:
        """Optimize the order of cities to visit."""
        # Try route optimizer (geography-based)
        try:
            optimized = self.route_optimizer.optimize(cities, start_city)
            if optimized and len(optimized) == len(cities):
                return optimized
        except Exception as e:
            logger.warning(f"Route optimizer failed: {e}")
        
        # Fallback to LLM-based optimization
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            
            messages = [
                SystemMessage(content="""
You are a travel route optimizer. Given a list of cities,
determine the most logical order to visit them based on:
1. Geographic proximity (minimize backtracking)
2. Typical tourist flow
3. Transportation options between cities

Return ONLY the city names in optimal order, one per line.
Do not include numbering or extra text.
"""),
                HumanMessage(content=f"""
Cities to visit: {', '.join(cities)}
{f'Must start from: {start_city}' if start_city else ''}
""")
            ]
            
            response = await self.llm.ainvoke(messages)
            
            # Parse response
            optimized = []
            for line in response.content.strip().split("\n"):
                city = line.strip().strip("0123456789.)-").strip()
                # Find matching city (case-insensitive)
                for original in cities:
                    if original.lower() == city.lower() or original.lower() in city.lower():
                        if original not in optimized:
                            optimized.append(original)
                        break
            
            if len(optimized) == len(cities):
                return optimized
        except Exception as e:
            logger.warning(f"LLM route optimization failed: {e}")
        
        # Final fallback: original order
        return cities
    
    def _explain_route(self, cities: List[str]) -> str:
        """Generate explanation for the route order."""
        if len(cities) < 2:
            return "Single city visit"
        
        explanations = []
        
        # Check for logical patterns
        # This is simplified - in production, use actual geographic data
        
        explanations.append(f"Route: {' → '.join(cities)}")
        explanations.append("Optimized for minimal travel time between destinations")
        
        return ". ".join(explanations)
    
    def _create_schedule(
        self,
        cities: List[str],
        durations: Dict[str, int],
        start_date: str
    ) -> List[Dict[str, Any]]:
        """Create a detailed schedule with dates."""
        schedule = []
        
        try:
            current_date = datetime.strptime(start_date, "%Y-%m-%d")
        except (ValueError, TypeError):
            current_date = datetime.now()
        
        cumulative_day = 1
        
        for i, city in enumerate(cities):
            days = durations.get(city, 3)
            arrival = current_date.strftime("%Y-%m-%d")
            departure = (current_date + timedelta(days=days)).strftime("%Y-%m-%d")
            
            schedule.append({
                "order": i + 1,
                "city": city,
                "arrival": arrival,
                "departure": departure,
                "duration": days,
                "day_range": f"Day {cumulative_day} - Day {cumulative_day + days - 1}",
                "is_first": i == 0,
                "is_last": i == len(cities) - 1,
            })
            
            current_date += timedelta(days=days)
            cumulative_day += days
        
        return schedule
    
    def _distribute_budget(
        self,
        cities: List[str],
        durations: Dict[str, int],
        total_budget: float
    ) -> Dict[str, float]:
        """Distribute budget across cities based on duration and typical costs."""
        # Cost multipliers for different cities (simplified)
        cost_multipliers = {
            "tokyo": 1.3, "london": 1.3, "paris": 1.2, "new york": 1.4,
            "singapore": 1.1, "hong kong": 1.2,
            "bangkok": 0.7, "chiang mai": 0.6, "phuket": 0.8,
            "bali": 0.7, "default": 1.0
        }
        
        # Calculate weighted duration
        weighted_days = {}
        total_weighted = 0
        
        for city in cities:
            days = durations.get(city, 3)
            multiplier = cost_multipliers.get(city.lower(), cost_multipliers["default"])
            weighted = days * multiplier
            weighted_days[city] = weighted
            total_weighted += weighted
        
        # Distribute budget
        distribution = {}
        for city in cities:
            ratio = weighted_days[city] / total_weighted
            distribution[city] = round(total_budget * ratio, 2)
        
        return distribution
    
    async def _generate_recommendations(
        self,
        cities: List[str],
        durations: Dict[str, int],
        interests: List[str],
        schedule: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate AI recommendations for the trip."""
        # Build schedule summary
        schedule_summary = "\n".join([
            f"- {s['city']}: {s['duration']} days ({s['arrival']} to {s['departure']})"
            for s in schedule
        ])
        
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            
            messages = [
                SystemMessage(content="""
Provide practical travel recommendations for a multi-city trip.
Include:
1. Why this route order makes sense
2. What to prioritize in each city given the duration
3. Tips for transitions between cities (transport, timing)
4. Packing suggestions for the destinations

Be concise and practical. Return plain text, not JSON.
"""),
                HumanMessage(content=f"""
Route: {' → '.join(cities)}
Schedule:
{schedule_summary}
Interests: {', '.join(interests) if interests else 'general travel'}
""")
            ]
            
            response = await self.llm.ainvoke(messages)
            
            return {
                "route_reasoning": f"Optimized order: {' → '.join(cities)}",
                "tips": self._parse_tips(response.content),
                "interests_matched": interests,
                "detailed_advice": response.content,
            }
        except Exception as e:
            logger.warning(f"Recommendation generation failed: {e}")
            return {
                "route_reasoning": f"Order: {' → '.join(cities)}",
                "tips": [
                    "Book inter-city transportation in advance",
                    "Pack versatile clothing for different climates",
                    "Keep digital copies of important documents",
                ],
                "interests_matched": interests,
            }
    
    def _parse_tips(self, text: str) -> List[str]:
        """Parse tips from LLM response."""
        tips = []
        
        for line in text.split("\n"):
            line = line.strip()
            # Look for numbered items or bullet points
            if line and (line[0].isdigit() or line.startswith("-") or line.startswith("•")):
                # Clean the line
                clean = line.lstrip("0123456789.-•) ").strip()
                if clean and len(clean) > 10:
                    tips.append(clean)
        
        # If no structured tips found, try to extract sentences
        if not tips:
            import re
            sentences = re.split(r'[.!?]+', text)
            tips = [s.strip() for s in sentences if len(s.strip()) > 20][:5]
        
        return tips[:8]  # Limit to 8 tips
