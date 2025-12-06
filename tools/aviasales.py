"""
Aviasales API Tool - Flight search via Travelpayouts API.

Documentation: https://support.travelpayouts.com/hc/en-us/articles/203956163
Endpoints:
  - /aviasales/v3/prices_for_dates - Search flights for specific dates
  - /aviasales/v3/grouped_prices - Monthly price calendar
  - /autocomplete.travelpayouts.com/places2 - City/airport autocomplete
"""

from typing import Any, Dict, List, Optional
import httpx
import logging
from datetime import datetime
import hashlib

from config.settings import settings


logger = logging.getLogger(__name__)


# Simple in-memory cache
_cache: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 3600  # 1 hour


class AviasalesClient:
    """
    Client for searching flights via Aviasales/Travelpayouts API.
    
    Features:
    - Real-time flight prices
    - Multiple destinations
    - Price calendar
    - City/airport autocomplete
    """
    
    name = "aviasales"
    description = "Search flights via Aviasales API (international flights, real-time prices)"
    
    BASE_URL = "https://api.travelpayouts.com"
    AUTOCOMPLETE_URL = "https://autocomplete.travelpayouts.com"
    
    def __init__(self, api_key: Optional[str] = None, marker: Optional[str] = None):
        self.api_key = api_key or settings.AVIASALES_API_KEY
        self.marker = marker or getattr(settings, 'AVIASALES_MARKER', '687569')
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
                logger.debug(f"[Aviasales] Cache hit: {key[:16]}")
                return cached["data"]
            else:
                del _cache[key]
        return None
    
    def _set_cache(self, key: str, data: Any) -> None:
        """Store value in cache."""
        _cache[key] = {"data": data, "timestamp": datetime.now()}
    
    async def search_flights(
        self,
        origin: str,
        destination: str,
        departure_date: str,
        return_date: Optional[str] = None,
        adults: int = 1,
        currency: str = "USD",
        direct_only: bool = False,
        limit: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Search for flights.
        
        Args:
            origin: Origin IATA code (e.g., 'BKK', 'MOW')
            destination: Destination IATA code (e.g., 'HKT', 'LED')
            departure_date: Date in YYYY-MM-DD format
            return_date: Optional return date (YYYY-MM-DD)
            adults: Number of adult passengers
            currency: Currency code (default USD)
            direct_only: Only show direct flights
            limit: Max results to return
            
        Returns:
            List of flight options with prices
        """
        # Check cache
        cache_key = self._cache_key("aviasales", origin, destination, departure_date, return_date, currency)
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        logger.info(f"[Aviasales] Searching {origin} → {destination} on {departure_date}")
        
        try:
            # Use v3 API endpoint
            endpoint = f"{self.BASE_URL}/aviasales/v3/prices_for_dates"
            
            params = {
                "origin": origin.upper(),
                "destination": destination.upper(),
                "departure_at": departure_date,
                "currency": currency,
                "limit": limit,
                "sorting": "price",
                "token": self.api_key,
            }
            
            if return_date:
                params["return_at"] = return_date
            
            if direct_only:
                params["direct"] = "true"
            
            response = await self.client.get(endpoint, params=params)
            response.raise_for_status()
            
            result = response.json()
            
            # Format results
            flights = self._format_results(result, origin, destination, currency)
            
            # ВАЖНО: Убираем рейсы с ценой $0 - они бесполезны!
            flights = [f for f in flights if f.get("price", 0) > 0]
            
            if not flights:
                logger.warning(f"[Aviasales] Нет рейсов с ценами для {origin} → {destination}")
                return []
            
            # Sort by price
            flights.sort(key=lambda x: x.get("price", float("inf")))
            
            # Limit results
            flights = flights[:limit]
            
            # Cache results
            self._set_cache(cache_key, flights)
            
            logger.info(f"[Aviasales] Found {len(flights)} flights with valid prices")
            return flights
            
        except httpx.HTTPStatusError as e:
            logger.error(f"[Aviasales] HTTP error: {e.response.status_code}")
            raise
        except Exception as e:
            logger.error(f"[Aviasales] Error: {e}")
            raise
    
    def _format_results(
        self,
        result: Dict[str, Any],
        origin: str,
        destination: str,
        currency: str
    ) -> List[Dict[str, Any]]:
        """Format API response into standardized flight objects."""
        flights = []
        
        if not result.get("success", False):
            logger.warning(f"[Aviasales] API returned success=false")
            return flights
        
        data = result.get("data", [])
        
        for item in data:
            # Calculate duration in minutes
            duration_minutes = item.get("duration", 0)
            duration_str = self._format_duration(duration_minutes)
            
            flight = {
                "source": "aviasales",
                "origin": item.get("origin", origin).upper(),
                "destination": item.get("destination", destination).upper(),
                "origin_airport": item.get("origin_airport", ""),
                "destination_airport": item.get("destination_airport", ""),
                "airline": item.get("airline", "Unknown"),
                "flight_number": item.get("flight_number", ""),
                "departure_time": item.get("departure_at", ""),
                "arrival_time": self._calculate_arrival(item.get("departure_at", ""), duration_minutes),
                "duration": duration_str,
                "duration_minutes": duration_minutes,
                "price": item.get("price", 0),
                "currency": currency,
                "stops": item.get("transfers", 0),
                "url": self._build_booking_url(item, origin, destination),
            }
            flights.append(flight)
        
        return flights
    
    def _format_duration(self, minutes: int) -> str:
        """Format duration in minutes to human-readable string."""
        if minutes <= 0:
            return "N/A"
        hours = minutes // 60
        mins = minutes % 60
        if hours == 0:
            return f"{mins}m"
        if mins == 0:
            return f"{hours}h"
        return f"{hours}h {mins}m"
    
    def _calculate_arrival(self, departure: str, duration_minutes: int) -> str:
        """Calculate arrival time from departure and duration."""
        if not departure or duration_minutes <= 0:
            return ""
        try:
            dt = datetime.fromisoformat(departure.replace("Z", "+00:00"))
            from datetime import timedelta
            arrival = dt + timedelta(minutes=duration_minutes)
            return arrival.isoformat()
        except (ValueError, TypeError):
            return ""
    
    def _build_booking_url(
        self,
        item: Dict[str, Any],
        origin: str,
        destination: str
    ) -> str:
        """Build Aviasales booking URL."""
        departure = item.get("departure_at", "")
        if departure:
            try:
                dt = datetime.fromisoformat(departure.replace("Z", "+00:00"))
                date_str = dt.strftime("%d%m")
            except (ValueError, TypeError):
                date_str = "0101"
        else:
            date_str = "0101"
        
        return f"https://www.aviasales.ru/search/{origin.upper()}{date_str}{destination.upper()}1?marker={self.marker}"
    
    async def get_price_calendar(
        self,
        origin: str,
        destination: str,
        departure_month: str,
        currency: str = "USD"
    ) -> Dict[str, Any]:
        """
        Get monthly price calendar.
        
        Args:
            origin: Origin IATA code
            destination: Destination IATA code
            departure_month: Month in YYYY-MM format
            currency: Currency code
            
        Returns:
            Dict with prices grouped by date
        """
        endpoint = f"{self.BASE_URL}/aviasales/v3/grouped_prices"
        
        params = {
            "origin": origin.upper(),
            "destination": destination.upper(),
            "departure_at": departure_month,
            "currency": currency,
            "group_by": "departure_at",
            "token": self.api_key,
        }
        
        response = await self.client.get(endpoint, params=params)
        response.raise_for_status()
        
        return response.json()
    
    async def autocomplete_city(
        self,
        query: str,
        locale: str = "en"
    ) -> List[Dict[str, Any]]:
        """
        Search for cities/airports by name.
        
        Args:
            query: Search query (e.g., "Moscow", "Bangkok")
            locale: Language (en, ru, de, etc.)
            
        Returns:
            List of matching cities/airports with IATA codes
        """
        endpoint = f"{self.AUTOCOMPLETE_URL}/places2"
        
        params = {
            "term": query,
            "locale": locale,
            "types[]": ["city", "airport"],
        }
        
        response = await self.client.get(endpoint, params=params)
        response.raise_for_status()
        
        results = response.json()
        
        # Format results
        return [
            {
                "code": item.get("code", ""),
                "name": item.get("name", ""),
                "country_code": item.get("country_code", ""),
                "country_name": item.get("country_name", ""),
                "type": item.get("type", "city"),
            }
            for item in results
        ]
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


# Alias for backward compatibility
AviasalesTool = AviasalesClient
