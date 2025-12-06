"""
Itinerary Planner Agent - Plans activities and attractions.

Features:
- Activity recommendations based on interests
- Day-by-day itinerary creation
- Weather-aware activity scheduling
- Local tips and hidden gems
- Full ReAct loop implementation
"""

from typing import Any, Dict, List, Optional
import logging

from .base import BaseAgent, AgentContext, ReActStep
from tools.tavily import TavilyClient
from tools.openweather import OpenWeatherClient
from config.prompts import ITINERARY_PLANNER_PROMPT


logger = logging.getLogger(__name__)


class ItineraryPlannerAgent(BaseAgent):
    """
    Agent for planning activities and creating itineraries.
    
    ReAct Implementation:
    1. Thought: Analyze city, duration, and interests
    2. Action: Get weather forecast for the city
    3. Observation: Weather conditions known
    4. Action: Search activities matching interests
    5. Observation: Activities found
    6. Thought: Filter activities by weather suitability
    7. Action: Create day-by-day itinerary
    8. Observation: Itinerary created
    9. Action: Get local tips
    10. Return: Complete daily plan with weather-optimized timing
    
    Responsibilities:
    - Research attractions in each city
    - Create day-by-day activity plans
    - Match activities to user interests
    - Consider weather and timing
    - Provide local tips
    """
    
    def __init__(self):
        # Initialize tools
        self.tavily = TavilyClient()
        self.weather = OpenWeatherClient()
        
        super().__init__(
            name="itinerary_planner",
            description="Plans activities and creates detailed weather-aware itineraries",
            system_prompt=ITINERARY_PLANNER_PROMPT,
            tools=[self.tavily, self.weather]
        )
        
        # Update tool map
        self._tool_map = {
            "tavily": self.tavily,
            "openweather": self.weather,
        }
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Return available itinerary planning tools."""
        return [
            {
                "name": "tavily",
                "description": "Search for attractions, activities, and local tips",
                "parameters": ["query"]
            },
            {
                "name": "openweather",
                "description": "Get weather for activity planning",
                "parameters": ["city_name"]
            }
        ]
    
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """
        Plan activities for the trip.
        
        Uses ReAct loop for weather-aware planning.
        """
        params = context.parameters
        is_multi_city = params.get("is_multi_city", False)
        
        if is_multi_city:
            return await self._plan_multi_city_itinerary(context)
        else:
            return await self._plan_with_react(context)
    
    async def _plan_with_react(self, context: AgentContext) -> Dict[str, Any]:
        """Execute itinerary planning using ReAct loop."""
        params = context.parameters
        
        # Extract parameters
        city = params.get("city", params.get("destination", ""))
        duration = params.get("duration", params.get("duration_days", 3))
        interests = params.get("interests", [])
        weather_info = params.get("weather")  # Pre-fetched weather if available
        arrival_date = params.get("arrival_date", params.get("check_in", ""))
        
        if not city:
            return {
                "agent": self.name,
                "status": "error",
                "error": "City not specified"
            }
        
        logger.info(f"[ItineraryPlanner] Planning {duration} days in {city}")
        
        steps = []
        
        # === Iteration 1: Analyze request ===
        step1 = ReActStep(
            iteration=1,
            thought=f"Planning a {duration}-day itinerary for {city}. "
                   f"User interests: {interests or 'general sightseeing'}. "
                   f"First, I'll check the weather to optimize activity scheduling."
        )
        steps.append(step1)
        
        # === Iteration 2: Get weather (if not provided) ===
        if not weather_info:
            step2 = ReActStep(
                iteration=2,
                thought=f"Fetching weather forecast for {city} to plan outdoor/indoor activities",
                action="openweather",
                action_input={"city_name": city}
            )
            
            try:
                weather_info = await self.weather.get_city_weather(city)
                step2.observation = f"Weather: {weather_info.get('temperature_avg')}°C, {weather_info.get('condition')}"
                step2.success = True
                logger.info(f"[ItineraryPlanner] Weather: {step2.observation}")
            except Exception as e:
                step2.observation = f"Weather fetch failed: {str(e)}. Using default recommendations."
                step2.success = False
                weather_info = {"condition": "Clear", "temperature_avg": 25}
            
            steps.append(step2)
        
        # Get activity suitability from weather
        activity_suitability = weather_info.get("activity_suitability", {})
        precip_prob = weather_info.get("precipitation_probability", 0)
        
        # === Iteration 3: Search activities ===
        step3 = ReActStep(
            iteration=3,
            thought=f"Searching for activities in {city} matching interests: {interests}",
            action="tavily",
            action_input={"query": f"top things to do in {city}"}
        )
        
        activities = []
        try:
            # Search for attractions
            interest_str = ", ".join(interests) if interests else "sightseeing attractions"
            search_result = await self.tavily.search_attractions(city, interest_str)
            
            # Process results
            for result in search_result.get("results", [])[:15]:
                activity = {
                    "name": result.get("title", ""),
                    "description": result.get("content", "")[:200],
                    "url": result.get("url", ""),
                    "type": self._categorize_activity(result.get("title", "")),
                    "is_outdoor": self._is_outdoor_activity(result.get("title", "")),
                }
                # Add weather suitability score
                activity["weather_score"] = self._calculate_weather_score(activity, weather_info)
                activities.append(activity)
            
            step3.observation = f"Found {len(activities)} activities"
            step3.success = True
        except Exception as e:
            step3.observation = f"Activity search failed: {str(e)}"
            step3.success = False
            # Use default activities
            activities = self._get_default_activities(city, interests)
        
        steps.append(step3)
        
        # === Iteration 4: Filter and sort by weather suitability ===
        step4 = ReActStep(
            iteration=4,
            thought=f"Filtering activities based on weather (precip: {precip_prob:.0%}). "
                   f"Prioritizing {'indoor' if precip_prob > 0.5 else 'outdoor'} activities.",
            action="filter_activities"
        )
        
        # Sort activities by weather suitability
        activities.sort(key=lambda x: x.get("weather_score", 0.5), reverse=True)
        
        step4.observation = f"Activities sorted by weather suitability"
        step4.success = True
        steps.append(step4)
        
        # === Iteration 5: Create day-by-day itinerary ===
        step5 = ReActStep(
            iteration=5,
            thought="Creating day-by-day itinerary with weather-optimized timing",
            action="create_daily_plan"
        )
        
        daily_plan = await self._create_daily_plan(
            city, duration, activities, interests, weather_info
        )
        
        step5.observation = f"Created {len(daily_plan)} day itinerary"
        step5.success = True
        steps.append(step5)
        
        # === Iteration 6: Get local tips ===
        step6 = ReActStep(
            iteration=6,
            thought=f"Getting local tips and hidden gems for {city}",
            action="tavily",
            action_input={"query": f"local tips {city}"}
        )
        
        tips = []
        try:
            tips_result = await self.tavily.search_local_tips(city, interests)
            tips = [
                result.get("content", "")[:150]
                for result in tips_result.get("results", [])[:5]
                if result.get("content")
            ]
            step6.observation = f"Found {len(tips)} local tips"
            step6.success = True
        except Exception as e:
            step6.observation = f"Tips search failed: {str(e)}"
            step6.success = False
            tips = self._get_default_tips()
        
        steps.append(step6)
        
        # Store in context
        context.history = steps
        
        return {
            "agent": self.name,
            "status": "success",
            "city": city,
            "duration": duration,
            "weather_summary": f"{weather_info.get('temperature_avg', 25)}°C, {weather_info.get('condition', 'Clear')}",
            "activities": activities[:10],
            "daily_plan": daily_plan,
            "local_tips": tips,
            "weather_notes": self._get_weather_notes(weather_info),
            "react_steps": len(steps)
        }
    
    async def _plan_multi_city_itinerary(self, context: AgentContext) -> Dict[str, Any]:
        """Plan itinerary for multiple cities."""
        params = context.parameters
        cities = params.get("cities", [])
        durations = params.get("durations", {})
        interests = params.get("interests", [])
        weather_by_city = params.get("weather_by_city", {})
        
        if not cities:
            return {
                "agent": self.name,
                "status": "error",
                "error": "No cities specified"
            }
        
        logger.info(f"[ItineraryPlanner] Multi-city planning for {len(cities)} cities")
        
        plans_by_city = []
        
        for city in cities:
            duration = durations.get(city, 3)
            weather = weather_by_city.get(city, {})
            
            city_context = AgentContext(
                request_id=f"{context.request_id}_{city}",
                user_query=f"Activities in {city}",
                parameters={
                    "city": city,
                    "duration": duration,
                    "interests": interests,
                    "weather": weather if weather else None,
                }
            )
            
            city_result = await self._plan_with_react(city_context)
            
            plans_by_city.append({
                "city": city,
                "duration": duration,
                "activities": city_result.get("activities", []),
                "daily_plan": city_result.get("daily_plan", []),
                "local_tips": city_result.get("local_tips", []),
                "weather_notes": city_result.get("weather_notes", []),
            })
        
        return {
            "agent": self.name,
            "status": "success",
            "is_multi_city": True,
            "plans_by_city": plans_by_city,
            "total_cities": len(cities),
        }
    
    async def _create_daily_plan(
        self,
        city: str,
        duration: int,
        activities: List[Dict[str, Any]],
        interests: List[str],
        weather_info: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Create a day-by-day activity plan considering weather."""
        # Determine best times based on weather
        temp = weather_info.get("temperature_avg", 25)
        precip_prob = weather_info.get("precipitation_probability", 0)
        
        # If hot, suggest outdoor activities in morning/evening
        outdoor_best_time = "morning" if temp > 30 else "afternoon"
        # If rainy, suggest indoor activities
        prefer_indoor = precip_prob > 0.5
        
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            import json
            
            # Get activity names
            activity_names = [a.get("name", "")[:50] for a in activities[:10]]
            outdoor_activities = [a.get("name", "") for a in activities if a.get("is_outdoor", True)][:5]
            indoor_activities = [a.get("name", "") for a in activities if not a.get("is_outdoor", True)][:5]
            
            messages = [
                SystemMessage(content=f"""
Create a {duration}-day itinerary for {city}.

Weather: {weather_info.get('temperature_avg', 25)}°C, {weather_info.get('condition', 'Clear')}
Rain probability: {precip_prob:.0%}
{'Prefer indoor activities due to likely rain.' if prefer_indoor else f'Outdoor activities best in {outdoor_best_time}.'}

For each day provide:
- Morning activity
- Lunch recommendation  
- Afternoon activity
- Evening activity/dinner

Return valid JSON array:
[
    {{"day": 1, "morning": "...", "lunch": "...", "afternoon": "...", "evening": "..."}}
]
"""),
                HumanMessage(content=f"""
Interests: {', '.join(interests) if interests else 'general sightseeing'}
Available activities: {', '.join(activity_names)}
Outdoor options: {', '.join(outdoor_activities)}
Indoor options: {', '.join(indoor_activities)}
""")
            ]
            
            response = await self.llm.ainvoke(messages)
            content = response.content
            
            # Extract JSON
            start = content.find("[")
            end = content.rfind("]") + 1
            if start != -1 and end > start:
                daily_plan = json.loads(content[start:end])
                return daily_plan
        except Exception as e:
            logger.warning(f"LLM daily plan generation failed: {e}")
        
        # Fallback to algorithmic generation
        return self._generate_default_daily_plan(city, duration, activities, weather_info)
    
    def _generate_default_daily_plan(
        self,
        city: str,
        duration: int,
        activities: List[Dict[str, Any]],
        weather_info: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generate default daily plan algorithmically."""
        plan = []
        
        precip_prob = weather_info.get("precipitation_probability", 0)
        prefer_indoor = precip_prob > 0.5
        
        # Separate indoor/outdoor activities
        outdoor = [a for a in activities if a.get("is_outdoor", True)]
        indoor = [a for a in activities if not a.get("is_outdoor", True)]
        
        for day in range(1, duration + 1):
            day_activities = {
                "day": day,
                "theme": self._get_day_theme(day, duration),
            }
            
            # Morning activity
            if outdoor and not prefer_indoor:
                day_activities["morning"] = outdoor[(day - 1) % len(outdoor)].get("name", "Sightseeing")
            elif indoor:
                day_activities["morning"] = indoor[(day - 1) % len(indoor)].get("name", "Museum visit")
            else:
                day_activities["morning"] = "City exploration"
            
            # Lunch
            day_activities["lunch"] = f"Local restaurant in {city}"
            
            # Afternoon
            if indoor and (prefer_indoor or day % 2 == 0):
                day_activities["afternoon"] = indoor[day % len(indoor)].get("name", "Shopping")
            elif outdoor:
                day_activities["afternoon"] = outdoor[day % len(outdoor)].get("name", "Park visit")
            else:
                day_activities["afternoon"] = "Exploring local area"
            
            # Evening
            day_activities["evening"] = "Dinner and night market" if day < duration else "Farewell dinner"
            
            plan.append(day_activities)
        
        return plan
    
    def _get_day_theme(self, day: int, total: int) -> str:
        """Get suggested theme for a day."""
        if day == 1:
            return "Orientation & Main Attractions"
        elif day == total:
            return "Relaxation & Last Visits"
        elif day == 2:
            return "Cultural Exploration"
        else:
            return "Discovery Day"
    
    def _categorize_activity(self, title: str) -> str:
        """Categorize activity by title."""
        title_lower = title.lower()
        
        categories = {
            "museum": ["museum", "gallery", "exhibition", "art"],
            "nature": ["park", "garden", "beach", "mountain", "lake", "waterfall"],
            "culture": ["temple", "palace", "church", "mosque", "heritage", "monument"],
            "food": ["restaurant", "food", "market", "cuisine", "eat", "street food"],
            "shopping": ["shopping", "mall", "market", "bazaar", "store"],
            "nightlife": ["bar", "club", "nightlife", "entertainment", "rooftop"],
            "adventure": ["tour", "adventure", "activity", "diving", "hiking", "snorkeling"],
            "relaxation": ["spa", "massage", "wellness", "yoga"],
        }
        
        for category, keywords in categories.items():
            if any(kw in title_lower for kw in keywords):
                return category
        
        return "sightseeing"
    
    def _is_outdoor_activity(self, title: str) -> bool:
        """Determine if activity is outdoor."""
        title_lower = title.lower()
        
        outdoor_keywords = [
            "park", "garden", "beach", "mountain", "lake", "waterfall",
            "temple", "palace", "market", "street", "tour", "walk",
            "hiking", "snorkeling", "diving", "boat", "island",
        ]
        
        indoor_keywords = [
            "museum", "gallery", "mall", "shopping", "spa",
            "restaurant", "bar", "club", "cinema",
        ]
        
        # Check indoor first
        if any(kw in title_lower for kw in indoor_keywords):
            return False
        
        # Then outdoor
        if any(kw in title_lower for kw in outdoor_keywords):
            return True
        
        # Default to outdoor for sightseeing
        return True
    
    def _calculate_weather_score(
        self,
        activity: Dict[str, Any],
        weather_info: Dict[str, Any]
    ) -> float:
        """Calculate activity's weather suitability score (0-1)."""
        precip_prob = weather_info.get("precipitation_probability", 0)
        temp = weather_info.get("temperature_avg", 25)
        is_outdoor = activity.get("is_outdoor", True)
        activity_type = activity.get("type", "sightseeing")
        
        # Base score
        score = 0.5
        
        if is_outdoor:
            # Outdoor activities penalized in bad weather
            if precip_prob > 0.7:
                score = 0.2
            elif precip_prob > 0.4:
                score = 0.4
            else:
                score = 0.8
            
            # Temperature adjustment
            if temp > 35:
                score *= 0.7
            elif temp < 10:
                score *= 0.8
        else:
            # Indoor activities better in bad weather
            if precip_prob > 0.5:
                score = 0.9
            else:
                score = 0.7
        
        # Activity type bonuses
        if activity_type == "museum" and precip_prob > 0.5:
            score = min(score + 0.2, 1.0)
        elif activity_type == "beach" and precip_prob < 0.2 and temp > 25:
            score = min(score + 0.2, 1.0)
        
        return round(score, 2)
    
    def _get_weather_notes(self, weather_info: Dict[str, Any]) -> List[str]:
        """Get weather-related notes for itinerary."""
        notes = []
        
        temp = weather_info.get("temperature_avg", 25)
        precip_prob = weather_info.get("precipitation_probability", 0)
        condition = weather_info.get("condition", "Clear")
        
        if precip_prob > 0.6:
            notes.append(f"🌧️ High chance of rain ({int(precip_prob * 100)}%) - have indoor backup plans")
        
        if temp > 32:
            notes.append("☀️ Very hot - start outdoor activities early, stay hydrated")
        elif temp > 28:
            notes.append("🌡️ Warm weather - sunscreen recommended for outdoor activities")
        elif temp < 15:
            notes.append("🧥 Cool weather - bring layers")
        
        if "storm" in condition.lower():
            notes.append("⛈️ Storms possible - check weather before outdoor activities")
        
        if not notes:
            notes.append("✓ Good weather for most activities!")
        
        return notes
    
    def _get_default_activities(
        self,
        city: str,
        interests: List[str]
    ) -> List[Dict[str, Any]]:
        """Return default activities when search fails."""
        activities = [
            {"name": f"Main attractions of {city}", "type": "sightseeing", "is_outdoor": True, "weather_score": 0.7},
            {"name": "Local markets", "type": "shopping", "is_outdoor": True, "weather_score": 0.6},
            {"name": "Museums and galleries", "type": "museum", "is_outdoor": False, "weather_score": 0.8},
            {"name": "Historic temples/monuments", "type": "culture", "is_outdoor": True, "weather_score": 0.7},
            {"name": "Local food tour", "type": "food", "is_outdoor": True, "weather_score": 0.6},
        ]
        return activities
    
    def _get_default_tips(self) -> List[str]:
        """Return default tips when search fails."""
        return [
            "Visit popular attractions early to avoid crowds",
            "Try local street food for authentic flavors",
            "Use local transportation to save money",
            "Learn a few phrases in the local language",
            "Keep copies of important documents",
        ]
