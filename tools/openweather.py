"""
OpenWeather API Tool - Weather data and forecasts.

Documentation: https://openweathermap.org/api

Endpoints:
- /data/2.5/weather - Current weather
- /data/2.5/forecast - 5-day forecast
- /geo/1.0/direct - Geocoding (city to coordinates)

Features:
- Current weather by city name or coordinates
- 5-day forecast with 3-hour intervals
- Packing recommendations
- Activity suitability scoring
"""

from typing import Any, Dict, List, Optional, Tuple
import httpx
import logging
from datetime import datetime, timedelta
import hashlib

from config.settings import settings


logger = logging.getLogger(__name__)


# Simple in-memory cache
_cache: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 21600  # 6 hours for weather data


# City to coordinates mapping (common destinations)
CITY_COORDINATES: Dict[str, Tuple[float, float]] = {
    "bangkok": (13.7563, 100.5018),
    "phuket": (7.8804, 98.3923),
    "chiang mai": (18.7883, 98.9853),
    "tokyo": (35.6762, 139.6503),
    "osaka": (34.6937, 135.5023),
    "singapore": (1.3521, 103.8198),
    "paris": (48.8566, 2.3522),
    "london": (51.5074, -0.1278),
    "new york": (40.7128, -74.0060),
    "bali": (-8.3405, 115.0920),
}


class OpenWeatherClient:
    """
    Client for getting weather data via OpenWeather API.
    
    Features:
    - Current weather conditions
    - 5-day forecast
    - Geocoding (city name to coordinates)
    - Packing recommendations
    - Activity suitability scoring
    """
    
    name = "openweather"
    description = "Get current weather and forecast for any city"
    
    BASE_URL = "https://api.openweathermap.org"
    GEO_URL = "http://api.openweathermap.org/geo/1.0"
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.OPENWEATHER_API_KEY
        self.client = httpx.AsyncClient(timeout=30.0)
    
    def _cache_key(self, *args) -> str:
        """Generate cache key."""
        key_str = "_".join(str(arg) for arg in args)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired."""
        if key in _cache:
            cached = _cache[key]
            if (datetime.now() - cached["timestamp"]).total_seconds() < CACHE_TTL_SECONDS:
                logger.debug(f"[OpenWeather] Cache hit: {key[:16]}")
                return cached["data"]
            else:
                del _cache[key]
        return None
    
    def _set_cache(self, key: str, data: Any) -> None:
        """Store value in cache."""
        _cache[key] = {"data": data, "timestamp": datetime.now()}
    
    async def get_city_weather(
        self,
        city_name: str,
        country_code: Optional[str] = None,
        units: str = "metric"
    ) -> Dict[str, Any]:
        """
        Get weather for a city.
        
        Args:
            city_name: City name (e.g., 'Bangkok', 'Paris')
            country_code: Optional 2-letter country code (e.g., 'TH', 'FR')
            units: 'metric' (Celsius), 'imperial' (Fahrenheit)
            
        Returns:
            WeatherInfo dict with current weather and forecast
        """
        # Check cache
        cache_key = self._cache_key("weather", city_name.lower(), datetime.now().strftime("%Y-%m-%d"))
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        logger.info(f"[OpenWeather] Getting weather for {city_name}")
        
        try:
            # Get coordinates for city
            lat, lon = await self._get_coordinates(city_name, country_code)
            
            # Get current weather
            current = await self._get_current_weather(lat, lon, units)
            
            # Get 5-day forecast
            forecast = await self._get_forecast(lat, lon, units)
            
            # Build weather info
            weather_info = self._build_weather_info(city_name, current, forecast, country_code)
            
            # Cache result
            self._set_cache(cache_key, weather_info)
            
            logger.info(f"[OpenWeather] Got weather for {city_name}: {weather_info['condition']}, {weather_info['temperature_avg']}°C")
            return weather_info
            
        except Exception as e:
            logger.error(f"[OpenWeather] Error: {e}")
            # Return default weather info on error
            return self._default_weather_info(city_name)
    
    async def get_cities_weather(
        self,
        cities: List[str],
        units: str = "metric"
    ) -> Dict[str, Dict[str, Any]]:
        """
        Get weather for multiple cities (parallel).
        
        Args:
            cities: List of city names
            units: Temperature units
            
        Returns:
            Dict mapping city name to WeatherInfo
        """
        import asyncio
        
        tasks = [self.get_city_weather(city, units=units) for city in cities]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        weather_map = {}
        for city, result in zip(cities, results):
            if isinstance(result, Exception):
                logger.error(f"[OpenWeather] Failed for {city}: {result}")
                weather_map[city] = self._default_weather_info(city)
            else:
                weather_map[city] = result
        
        return weather_map
    
    async def _get_coordinates(
        self,
        city_name: str,
        country_code: Optional[str] = None
    ) -> Tuple[float, float]:
        """Get coordinates for a city name."""
        # Check local cache first
        city_key = city_name.lower()
        if city_key in CITY_COORDINATES:
            return CITY_COORDINATES[city_key]
        
        # Use geocoding API
        query = f"{city_name},{country_code}" if country_code else city_name
        
        params = {
            "q": query,
            "limit": 1,
            "appid": self.api_key,
        }
        
        response = await self.client.get(f"{self.GEO_URL}/direct", params=params)
        response.raise_for_status()
        
        data = response.json()
        if data:
            return (data[0]["lat"], data[0]["lon"])
        
        # Fallback to city name search (Bangkok as default)
        logger.warning(f"[OpenWeather] Could not geocode {city_name}, using defaults")
        return (13.7563, 100.5018)  # Bangkok
    
    async def _get_current_weather(
        self,
        lat: float,
        lon: float,
        units: str
    ) -> Dict[str, Any]:
        """Get current weather for coordinates."""
        params = {
            "lat": lat,
            "lon": lon,
            "appid": self.api_key,
            "units": units,
        }
        
        response = await self.client.get(f"{self.BASE_URL}/data/2.5/weather", params=params)
        response.raise_for_status()
        
        return response.json()
    
    async def _get_forecast(
        self,
        lat: float,
        lon: float,
        units: str
    ) -> Dict[str, Any]:
        """Get 5-day forecast for coordinates."""
        params = {
            "lat": lat,
            "lon": lon,
            "appid": self.api_key,
            "units": units,
        }
        
        response = await self.client.get(f"{self.BASE_URL}/data/2.5/forecast", params=params)
        response.raise_for_status()
        
        return response.json()
    
    def _build_weather_info(
        self,
        city_name: str,
        current: Dict[str, Any],
        forecast: Dict[str, Any],
        country_code: Optional[str]
    ) -> Dict[str, Any]:
        """Build WeatherInfo from API responses."""
        main = current.get("main", {})
        weather = current.get("weather", [{}])[0]
        wind = current.get("wind", {})
        
        # Extract current conditions
        temp = main.get("temp", 25)
        temp_min = main.get("temp_min", temp - 2)
        temp_max = main.get("temp_max", temp + 2)
        humidity = main.get("humidity", 50)
        condition = weather.get("main", "Clear")
        description = weather.get("description", "")
        wind_speed = wind.get("speed", 0)
        
        # Check for rain/precipitation
        rain = current.get("rain", {})
        rain_1h = rain.get("1h", 0) if isinstance(rain, dict) else 0
        
        # Calculate precipitation probability from forecast
        precip_prob = self._calculate_precipitation_probability(forecast)
        
        # Process 5-day forecast
        forecast_5day = self._process_forecast(forecast)
        
        # Generate packing recommendations
        packing_recs = self._generate_packing_recommendations(
            temp_max, temp_min, precip_prob, wind_speed, condition
        )
        
        # Calculate activity suitability
        activity_suit = self._calculate_activity_suitability(
            condition, temp, precip_prob, wind_speed
        )
        
        return {
            "city": city_name,
            "country": country_code or current.get("sys", {}).get("country", ""),
            "temperature_avg": round(temp, 1),
            "temperature_min": round(temp_min, 1),
            "temperature_max": round(temp_max, 1),
            "feels_like": round(main.get("feels_like", temp), 1),
            "condition": condition,
            "description": description,
            "icon": weather.get("icon", "01d"),
            "humidity": humidity,
            "precipitation_probability": round(precip_prob, 2),
            "wind_speed": round(wind_speed, 1),
            "clouds": current.get("clouds", {}).get("all", 0),
            "rain_1h": rain_1h,
            "forecast_5day": forecast_5day,
            "packing_recommendations": packing_recs,
            "activity_suitability": activity_suit,
        }
    
    def _process_forecast(self, forecast: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Process 5-day forecast into daily summaries."""
        daily = {}
        
        for item in forecast.get("list", []):
            dt_txt = item.get("dt_txt", "")
            date = dt_txt.split(" ")[0] if dt_txt else ""
            
            if not date:
                continue
            
            if date not in daily:
                daily[date] = {
                    "temps": [],
                    "conditions": [],
                    "precip_probs": [],
                }
            
            daily[date]["temps"].append(item.get("main", {}).get("temp", 25))
            daily[date]["conditions"].append(item.get("weather", [{}])[0].get("main", "Clear"))
            daily[date]["precip_probs"].append(item.get("pop", 0))
        
        # Summarize each day
        result = []
        for date, data in sorted(daily.items())[:5]:
            temps = data["temps"]
            conditions = data["conditions"]
            
            # Most common condition
            condition = max(set(conditions), key=conditions.count) if conditions else "Clear"
            
            result.append({
                "date": date,
                "temp_avg": round(sum(temps) / len(temps), 1) if temps else 25,
                "temp_min": round(min(temps), 1) if temps else 20,
                "temp_max": round(max(temps), 1) if temps else 30,
                "condition": condition,
                "precipitation_probability": round(max(data["precip_probs"]), 2) if data["precip_probs"] else 0,
            })
        
        return result
    
    def _calculate_precipitation_probability(self, forecast: Dict[str, Any]) -> float:
        """Calculate precipitation probability from forecast."""
        pops = [
            item.get("pop", 0)
            for item in forecast.get("list", [])[:8]  # Next 24 hours
        ]
        return max(pops) if pops else 0
    
    def _generate_packing_recommendations(
        self,
        temp_max: float,
        temp_min: float,
        precip_prob: float,
        wind_speed: float,
        condition: str
    ) -> List[str]:
        """Generate packing recommendations based on weather."""
        recs = []
        
        # Rain gear
        if precip_prob > 0.6 or "rain" in condition.lower() or "storm" in condition.lower():
            recs.extend(["umbrella", "waterproof_jacket", "waterproof_bag"])
        elif precip_prob > 0.3:
            recs.append("compact_umbrella")
        
        # Sun protection
        if temp_max > 25 and ("clear" in condition.lower() or "sun" in condition.lower()):
            recs.extend(["sunscreen", "sunglasses", "hat"])
        
        # Cold weather
        if temp_min < 10:
            recs.append("warm_jacket")
        if temp_min < 5:
            recs.extend(["thermal_underwear", "gloves", "scarf"])
        
        # Hot weather
        if temp_max > 30:
            recs.extend(["light_breathable_clothing", "water_bottle"])
        if temp_max > 35:
            recs.append("cooling_towel")
        
        # Wind
        if wind_speed > 10:
            recs.append("windproof_jacket")
        
        return list(set(recs))
    
    def _calculate_activity_suitability(
        self,
        condition: str,
        temp: float,
        precip_prob: float,
        wind_speed: float
    ) -> Dict[str, float]:
        """Calculate activity suitability scores (0-1)."""
        condition_lower = condition.lower()
        is_sunny = "clear" in condition_lower or "sun" in condition_lower
        is_rainy = "rain" in condition_lower or "storm" in condition_lower
        is_cloudy = "cloud" in condition_lower
        
        suitability = {
            "hiking": 0.5,
            "beach": 0.5,
            "museums": 0.9,
            "temples": 0.7,
            "water_sports": 0.5,
            "shopping": 0.9,
            "photography": 0.6,
            "food_tours": 0.7,
            "city_walks": 0.6,
        }
        
        # Sunny conditions
        if is_sunny and precip_prob < 0.2:
            suitability["hiking"] = 0.9 if temp < 35 else 0.5
            suitability["beach"] = 0.95 if temp > 25 else 0.6
            suitability["photography"] = 0.85
            suitability["city_walks"] = 0.8 if temp < 35 else 0.4
            suitability["water_sports"] = 0.85
        
        # Rainy conditions
        if is_rainy or precip_prob > 0.6:
            suitability["hiking"] = 0.2
            suitability["beach"] = 0.1
            suitability["water_sports"] = 0.1
            suitability["photography"] = 0.3
            suitability["city_walks"] = 0.3
        
        # Cloudy (good for some activities)
        if is_cloudy and precip_prob < 0.3:
            suitability["hiking"] = 0.7
            suitability["photography"] = 0.7  # Soft light
            suitability["city_walks"] = 0.8
        
        # Temperature adjustments
        if temp > 35:
            suitability["temples"] = 0.4
            suitability["hiking"] = min(suitability["hiking"], 0.3)
            suitability["city_walks"] = min(suitability["city_walks"], 0.3)
        
        if temp < 15:
            suitability["beach"] = min(suitability["beach"], 0.2)
            suitability["water_sports"] = min(suitability["water_sports"], 0.2)
        
        return {k: round(v, 2) for k, v in suitability.items()}
    
    def _default_weather_info(self, city_name: str) -> Dict[str, Any]:
        """Return default weather info when API fails."""
        return {
            "city": city_name,
            "country": "",
            "temperature_avg": 25,
            "temperature_min": 22,
            "temperature_max": 28,
            "feels_like": 27,
            "condition": "Unknown",
            "description": "Weather data unavailable",
            "icon": "01d",
            "humidity": 50,
            "precipitation_probability": 0,
            "wind_speed": 0,
            "forecast_5day": [],
            "packing_recommendations": ["Check local weather before packing"],
            "activity_suitability": {
                "hiking": 0.5,
                "beach": 0.5,
                "museums": 0.9,
                "temples": 0.7,
                "water_sports": 0.5,
            },
        }
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


# Alias for backward compatibility
OpenWeatherTool = OpenWeatherClient
