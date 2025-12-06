"""
Weather Advisor Agent - Provides weather recommendations.

Features:
- Current weather via OpenWeather API
- 5-day forecasts for each city
- Activity recommendations based on weather
- Packing suggestions (combined for multi-city)
- Weather warnings and alerts
- Full ReAct loop implementation
"""

from typing import Any, Dict, List, Optional
import logging
import asyncio

from .base import BaseAgent, AgentContext, ReActStep
from tools.openweather import OpenWeatherClient
from config.prompts import WEATHER_ADVISOR_PROMPT


logger = logging.getLogger(__name__)


class WeatherAdvisorAgent(BaseAgent):
    """
    Agent for weather information and recommendations.
    
    ReAct Implementation:
    1. Thought: Analyze cities and date ranges
    2. Action: Fetch weather for all cities (parallel)
    3. Observation: Process weather data
    4. Thought: Analyze packing needs across all destinations
    5. Action: Generate activity suitability per city
    6. Thought: Create combined packing list
    7. Return: Weather info + recommendations per city + packing list
    
    Responsibilities:
    - Fetch weather data for destinations
    - Provide activity recommendations based on weather
    - Warn about adverse conditions
    - Suggest what to pack for the entire trip
    """
    
    def __init__(self):
        # Initialize tools
        self.weather_tool = OpenWeatherClient()
        
        super().__init__(
            name="weather_advisor",
            description="Provides weather information and activity recommendations",
            system_prompt=WEATHER_ADVISOR_PROMPT,
            tools=[self.weather_tool]
        )
        
        # Update tool map
        self._tool_map = {
            "openweather": self.weather_tool,
        }
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Return available weather tools."""
        return [
            {
                "name": "openweather",
                "description": "Get current weather and 5-day forecast for any city",
                "parameters": ["city_name", "country_code"]
            }
        ]
    
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """
        Get weather information for destinations.
        
        Uses ReAct loop for intelligent weather analysis.
        """
        params = context.parameters
        is_multi_city = params.get("is_multi_city", False)
        cities = params.get("cities", [])
        
        # Single city case
        if not is_multi_city and not cities:
            city = params.get("city", params.get("destination", ""))
            if city:
                cities = [city]
        
        if not cities:
            return {
                "agent": self.name,
                "status": "error",
                "error": "No cities specified"
            }
        
        # Get dates mapping if provided
        dates = params.get("dates", {})
        
        return await self._get_weather_with_react(context, cities, dates)
    
    async def _get_weather_with_react(
        self,
        context: AgentContext,
        cities: List[str],
        dates: Dict[str, List[str]]
    ) -> Dict[str, Any]:
        """Execute weather retrieval using ReAct loop."""
        logger.info(f"[WeatherAdvisor] Starting ReAct for {len(cities)} cities: {cities}")
        
        steps = []
        weather_by_city = {}
        
        # === Iteration 1: Analyze request ===
        step1 = ReActStep(
            iteration=1,
            thought=f"I need to get weather information for {len(cities)} cities: {', '.join(cities)}. "
                   f"I'll fetch weather data in parallel to be efficient, then analyze packing needs."
        )
        steps.append(step1)
        logger.info(f"[WeatherAdvisor] Thought: {step1.thought[:100]}...")
        
        # === Iteration 2: Fetch weather for all cities (parallel) ===
        step2 = ReActStep(
            iteration=2,
            thought="Fetching current weather and 5-day forecast for all cities in parallel",
            action="openweather_batch",
            action_input={"cities": cities}
        )
        
        try:
            # Parallel weather fetch
            weather_results = await self.weather_tool.get_cities_weather(cities)
            
            successful_cities = []
            for city, weather in weather_results.items():
                if weather and weather.get("city"):
                    weather_by_city[city] = weather
                    successful_cities.append(city)
            
            step2.observation = f"Successfully fetched weather for {len(successful_cities)} cities"
            step2.success = True
            logger.info(f"[WeatherAdvisor] Got weather for {len(successful_cities)} cities")
        except Exception as e:
            step2.observation = f"Error fetching weather: {str(e)}"
            step2.success = False
            logger.error(f"[WeatherAdvisor] Weather fetch error: {e}")
        
        steps.append(step2)
        
        # === Iteration 3: Generate per-city recommendations ===
        step3 = ReActStep(
            iteration=3,
            thought="Analyzing weather conditions to generate activity recommendations for each city",
            action="analyze_weather"
        )
        
        city_recommendations = {}
        for city, weather in weather_by_city.items():
            # Get city-specific dates if available
            city_dates = dates.get(city, [])
            
            # Generate recommendations
            recommendations = self._generate_city_recommendations(city, weather, city_dates)
            
            city_recommendations[city] = {
                "weather_info": weather,
                "summary": self._create_weather_summary(weather),
                "recommendations": recommendations.get("tips", []),
                "best_activities": recommendations.get("activities", []),
                "warnings": recommendations.get("warnings", []),
                "best_time_of_day": recommendations.get("best_time", "morning"),
            }
        
        step3.observation = f"Generated recommendations for {len(city_recommendations)} cities"
        step3.success = True
        steps.append(step3)
        
        # === Iteration 4: Generate combined packing list ===
        step4 = ReActStep(
            iteration=4,
            thought="Combining packing recommendations from all cities into a unified packing list",
            action="generate_packing_list"
        )
        
        packing_list = self._generate_combined_packing_list(weather_by_city)
        
        step4.observation = f"Created packing list with {len(packing_list)} items"
        step4.success = True
        steps.append(step4)
        
        # Store in context
        context.history = steps
        
        # Calculate overall weather summary
        overall_summary = self._create_overall_summary(weather_by_city)
        
        return {
            "agent": self.name,
            "status": "success",
            "is_multi_city": len(cities) > 1,
            "weather_by_city": city_recommendations,
            "packing_list": packing_list,
            "overall_summary": overall_summary,
            "cities_processed": list(weather_by_city.keys()),
            "react_steps": len(steps)
        }
    
    def _generate_city_recommendations(
        self,
        city: str,
        weather: Dict[str, Any],
        dates: List[str]
    ) -> Dict[str, Any]:
        """Generate weather-based recommendations for a city."""
        temp = weather.get("temperature_avg", 25)
        temp_min = weather.get("temperature_min", temp - 3)
        temp_max = weather.get("temperature_max", temp + 3)
        condition = weather.get("condition", "Clear").lower()
        humidity = weather.get("humidity", 50)
        precip_prob = weather.get("precipitation_probability", 0)
        wind_speed = weather.get("wind_speed", 0)
        
        # Get activity suitability from weather data
        activity_suit = weather.get("activity_suitability", {})
        
        # Generate tips
        tips = []
        warnings = []
        activities = []
        best_time = "morning"
        
        # Temperature-based recommendations
        if temp_max > 35:
            warnings.append(f"⚠️ Extreme heat expected ({temp_max}°C). Stay hydrated!")
            tips.append("Start activities early morning (before 10am) or late afternoon")
            tips.append("Take breaks in air-conditioned spaces")
            best_time = "early_morning"
        elif temp_max > 30:
            tips.append("Hot weather - bring water and take shade breaks")
            tips.append("Best for outdoor activities in morning or evening")
            best_time = "morning"
        elif temp_min < 10:
            tips.append("Cool weather - layer your clothing")
        elif temp_min < 5:
            warnings.append("Cold temperatures expected. Bring warm clothing!")
            tips.append("Indoor activities recommended during coldest hours")
        
        # Precipitation-based
        if precip_prob > 0.7 or "rain" in condition or "storm" in condition:
            warnings.append(f"🌧️ High chance of rain ({int(precip_prob * 100)}%)")
            tips.append("Carry umbrella and waterproof bag")
            tips.append("Have backup indoor activities planned")
            activities.extend(["Museums", "Shopping malls", "Indoor attractions"])
        elif precip_prob > 0.4:
            tips.append("Possible rain - pack a compact umbrella")
        
        # Wind-based
        if wind_speed > 15:
            warnings.append("Strong winds expected")
            tips.append("Not ideal for beach activities or boat trips")
        
        # Generate activity recommendations based on suitability
        if activity_suit:
            sorted_activities = sorted(
                activity_suit.items(),
                key=lambda x: x[1],
                reverse=True
            )
            top_activities = [
                self._format_activity_name(act)
                for act, score in sorted_activities[:5]
                if score >= 0.5
            ]
            activities.extend(top_activities)
        
        # Add default activities if none suggested
        if not activities:
            if "sunny" in condition or "clear" in condition:
                activities = ["Outdoor sightseeing", "Walking tours", "Parks"]
            else:
                activities = ["Museums", "Cultural sites", "Local restaurants"]
        
        # Remove duplicates while preserving order
        activities = list(dict.fromkeys(activities))
        
        return {
            "tips": tips,
            "warnings": warnings,
            "activities": activities[:6],
            "best_time": best_time,
        }
    
    def _format_activity_name(self, activity: str) -> str:
        """Format activity name for display."""
        activity_names = {
            "hiking": "Hiking & nature walks",
            "beach": "Beach activities",
            "museums": "Museums & galleries",
            "temples": "Temple visits",
            "water_sports": "Water sports",
            "shopping": "Shopping",
            "photography": "Photography tours",
            "food_tours": "Food & culinary tours",
            "city_walks": "City walking tours",
        }
        return activity_names.get(activity, activity.replace("_", " ").title())
    
    def _create_weather_summary(self, weather: Dict[str, Any]) -> str:
        """Create a brief weather summary."""
        temp = weather.get("temperature_avg", 25)
        condition = weather.get("condition", "Clear")
        precip = weather.get("precipitation_probability", 0)
        
        summary = f"{temp}°C, {condition}"
        if precip > 0.5:
            summary += f", {int(precip * 100)}% rain"
        
        return summary
    
    def _create_overall_summary(self, weather_by_city: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """Create overall weather summary for the trip."""
        if not weather_by_city:
            return {"summary": "No weather data available"}
        
        temps = [w.get("temperature_avg", 25) for w in weather_by_city.values()]
        precips = [w.get("precipitation_probability", 0) for w in weather_by_city.values()]
        
        # Find cities with extreme conditions
        warmest_city = max(weather_by_city.keys(), 
                         key=lambda c: weather_by_city[c].get("temperature_max", 0))
        coolest_city = min(weather_by_city.keys(),
                         key=lambda c: weather_by_city[c].get("temperature_min", 100))
        rainiest_city = max(weather_by_city.keys(),
                          key=lambda c: weather_by_city[c].get("precipitation_probability", 0))
        
        return {
            "temperature_range": f"{min(temps):.0f}°C - {max(temps):.0f}°C",
            "average_temp": f"{sum(temps) / len(temps):.1f}°C",
            "rain_likelihood": "High" if max(precips) > 0.5 else "Low" if max(precips) < 0.2 else "Moderate",
            "warmest_destination": warmest_city,
            "coolest_destination": coolest_city,
            "rainiest_destination": rainiest_city,
            "overall_tip": self._get_overall_tip(temps, precips),
        }
    
    def _get_overall_tip(self, temps: List[float], precips: List[float]) -> str:
        """Generate overall tip based on weather across cities."""
        avg_temp = sum(temps) / len(temps)
        max_precip = max(precips)
        temp_range = max(temps) - min(temps)
        
        if temp_range > 10:
            return "Significant temperature variation - pack layers for different climates"
        elif max_precip > 0.6:
            return "Rain expected during trip - waterproof gear essential"
        elif avg_temp > 30:
            return "Hot conditions throughout - stay hydrated and use sun protection"
        elif avg_temp < 15:
            return "Cool weather expected - bring warm layers"
        else:
            return "Pleasant weather conditions expected - enjoy your trip!"
    
    def _generate_combined_packing_list(
        self,
        weather_by_city: Dict[str, Dict[str, Any]]
    ) -> List[str]:
        """Generate comprehensive packing list for all destinations."""
        all_items = set()
        
        # Collect recommendations from each city's weather data
        for city, weather in weather_by_city.items():
            packing = weather.get("packing_recommendations", [])
            all_items.update(packing)
            
            # Add items based on conditions
            temp_max = weather.get("temperature_max", 25)
            temp_min = weather.get("temperature_min", 20)
            precip = weather.get("precipitation_probability", 0)
            condition = weather.get("condition", "").lower()
            
            if temp_max > 30:
                all_items.update(["sunscreen", "sunglasses", "hat", "light_clothing"])
            if temp_max > 35:
                all_items.add("cooling_towel")
            
            if temp_min < 15:
                all_items.add("light_jacket")
            if temp_min < 10:
                all_items.add("warm_jacket")
            
            if precip > 0.3 or "rain" in condition:
                all_items.update(["umbrella", "waterproof_jacket"])
            if precip > 0.6:
                all_items.add("waterproof_bag")
        
        # Always include essentials
        essentials = [
            "passport/ID",
            "phone_charger",
            "medications",
            "comfortable_walking_shoes",
            "reusable_water_bottle",
        ]
        all_items.update(essentials)
        
        # Format items nicely
        formatted_items = [
            item.replace("_", " ").title()
            for item in sorted(all_items)
        ]
        
        return formatted_items
