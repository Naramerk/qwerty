"""
Skyscanner Tool - Flight search via Apify Actor.

Actor: jupri/skyscanner-flight
Documentation: https://console.apify.com/actors/tiveIS4hgXOMtu3Hf/input

Features:
- Alternative flight source to Aviasales
- Multiple airline comparison
- Different route coverage
"""

from typing import Any, Dict, List, Optional
import logging
from datetime import datetime
import hashlib
import asyncio

from apify_client import ApifyClient

from config.settings import settings


logger = logging.getLogger(__name__)


# Simple in-memory cache
_cache: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 3600  # 1 hour


class SkyscannerClient:
    """
    Client for searching flights via Skyscanner (Apify Actor).
    
    Features:
    - Multiple airline comparison
    - Alternative routes
    - Price alerts
    """
    
    name = "skyscanner"
    description = "Search flights via Skyscanner (Apify) - alternative source with different routes"
    
    ACTOR_ID = "jupri/skyscanner-flight"
    
    def __init__(self, token: Optional[str] = None):
        self.token = token or settings.APIFY_TOKEN
        self.client = ApifyClient(self.token)
    
    def _cache_key(self, *args) -> str:
        """Generate cache key."""
        key_str = "_".join(str(arg) for arg in args)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired."""
        if key in _cache:
            cached = _cache[key]
            if (datetime.now() - cached["timestamp"]).total_seconds() < CACHE_TTL_SECONDS:
                logger.debug(f"[Skyscanner] Cache hit: {key[:16]}")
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
        children: int = 0,
        currency: str = "USD",
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for flights via Skyscanner.
        
        Args:
            origin: Origin IATA code (e.g., 'SVO', 'BKK')
            destination: Destination IATA code
            departure_date: Date in YYYY-MM-DD format
            return_date: Optional return date
            adults: Number of adult passengers
            children: Number of children
            currency: Currency code (default USD)
            max_results: Maximum results to return
            
        Returns:
            List of flight options
        """
        # Check cache
        cache_key = self._cache_key("skyscanner", origin, destination, departure_date, return_date)
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        logger.info(f"[Skyscanner] Searching {origin} → {destination} on {departure_date}")
        
        try:
            # Prepare actor input
            run_input = {
                "origin": origin.upper(),
                "destination": destination.upper(),
                "departureDate": departure_date,
                "adults": adults,
                "children": children,
                "currency": currency,
            }
            
            if return_date:
                run_input["returnDate"] = return_date
            
            # Run the actor (synchronous client, run in executor)
            loop = asyncio.get_event_loop()
            run = await loop.run_in_executor(
                None,
                lambda: self.client.actor(self.ACTOR_ID).call(run_input=run_input)
            )
            
            # Get results
            items = await loop.run_in_executor(
                None,
                lambda: list(self.client.dataset(run["defaultDatasetId"]).iterate_items())
            )
            
            # Format results
            flights = self._format_results(items, origin, destination, currency)
            
            # Sort by price
            flights.sort(key=lambda x: x.get("price", float("inf")))
            
            # Limit results
            flights = flights[:max_results]
            
            # Cache results
            self._set_cache(cache_key, flights)
            
            logger.info(f"[Skyscanner] Found {len(flights)} flights")
            return flights
            
        except Exception as e:
            logger.error(f"[Skyscanner] Error: {e}")
            # Return empty list on error (fallback to other sources)
            return []
    
    def _format_results(
        self,
        items: List[Dict[str, Any]],
        origin: str,
        destination: str,
        currency: str
    ) -> List[Dict[str, Any]]:
        """Format Apify results into standardized flight objects."""
        flights = []
        
        for item in items:
            # Extract flight info from Skyscanner format
            legs = item.get("legs", [])
            if not legs:
                continue
            
            outbound = legs[0] if legs else {}
            
            # Extract airline from carriers
            airline = self._extract_airline(outbound)
            flight_number = self._extract_flight_number(outbound)
            
            # Get duration
            duration_minutes = outbound.get("durationInMinutes", 0)
            duration_str = self._format_duration(duration_minutes)
            
            # Get stops
            stops = len(outbound.get("stops", []))
            if stops == 0:
                stops = outbound.get("stopCount", 0)
            
            # Get price
            price_info = item.get("price", {})
            if isinstance(price_info, dict):
                price = price_info.get("amount", 0)
                currency = price_info.get("currency", currency)
            else:
                price = float(price_info) if price_info else 0
            
            flight = {
                "source": "skyscanner",
                "origin": origin.upper(),
                "destination": destination.upper(),
                "airline": airline,
                "flight_number": flight_number,
                "departure_time": outbound.get("departure", ""),
                "arrival_time": outbound.get("arrival", ""),
                "duration": duration_str,
                "duration_minutes": duration_minutes,
                "price": price,
                "currency": currency,
                "stops": stops,
                "carriers": self._extract_carriers(outbound),
                "url": item.get("deeplink", item.get("url", "")),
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
    
    def _extract_airline(self, leg: Dict[str, Any]) -> str:
        """Extract main airline from leg."""
        # Try different Skyscanner response formats
        carriers = leg.get("carriers", {})
        
        if isinstance(carriers, dict):
            marketing = carriers.get("marketing", [])
            if marketing and isinstance(marketing, list):
                return marketing[0].get("name", "Unknown")
        
        # Alternative format
        if "carrier" in leg:
            return leg["carrier"].get("name", leg["carrier"].get("code", "Unknown"))
        
        # Fallback to segments
        segments = leg.get("segments", [])
        if segments:
            carrier = segments[0].get("marketingCarrier", {})
            return carrier.get("name", carrier.get("code", "Unknown"))
        
        return "Unknown"
    
    def _extract_flight_number(self, leg: Dict[str, Any]) -> str:
        """Extract flight number from leg."""
        segments = leg.get("segments", [])
        if segments:
            first_segment = segments[0]
            carrier_code = first_segment.get("marketingCarrier", {}).get("code", "")
            flight_num = first_segment.get("flightNumber", "")
            if carrier_code and flight_num:
                return f"{carrier_code}{flight_num}"
            return flight_num
        return ""
    
    def _extract_carriers(self, leg: Dict[str, Any]) -> List[str]:
        """Extract all carriers from leg."""
        carriers_info = leg.get("carriers", {})
        
        if isinstance(carriers_info, dict):
            marketing = carriers_info.get("marketing", [])
            if marketing and isinstance(marketing, list):
                return [c.get("name", "") for c in marketing if c.get("name")]
        
        return []


# Alias for backward compatibility
SkyscannerTool = SkyscannerClient
