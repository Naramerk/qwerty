"""
Booking.com Tool - Hotel search via Apify Actor.

Actor: jupri/booking-hotels
Documentation: https://console.apify.com/actors/XqyIZxHDZ5OfyKy6z/input

Features:
- Hotels and guesthouses
- Price comparison
- Amenity filtering
- Rating filtering
"""

from typing import Any, Dict, List, Optional
import logging
from datetime import datetime
import hashlib
import asyncio

from apify_client import ApifyClient as ApifySDKClient

from config.settings import settings


logger = logging.getLogger(__name__)


# Simple in-memory cache
_cache: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 3600  # 1 hour


class BookingClient:
    """
    Client for searching hotels via Booking.com (Apify Actor).
    
    Features:
    - Hotels and guesthouses
    - Price comparison
    - Amenity filtering
    - Rating filtering
    """
    
    name = "booking"
    description = "Search Booking.com hotels (hotels, guesthouses, resorts)"
    
    ACTOR_ID = "voyager/booking-scraper"
    
    def __init__(self, token: Optional[str] = None):
        self.token = token or settings.APIFY_TOKEN
        self.client = ApifySDKClient(self.token)
    
    def _cache_key(self, *args) -> str:
        """Generate cache key."""
        key_str = "_".join(str(arg) for arg in args)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired."""
        if key in _cache:
            cached = _cache[key]
            if (datetime.now() - cached["timestamp"]).total_seconds() < CACHE_TTL_SECONDS:
                logger.debug(f"[Booking] Cache hit: {key[:16]}")
                return cached["data"]
            else:
                del _cache[key]
        return None
    
    def _set_cache(self, key: str, data: Any) -> None:
        """Store value in cache."""
        _cache[key] = {"data": data, "timestamp": datetime.now()}
    
    async def search_hotels(
        self,
        location: str,
        checkin: str,
        checkout: str,
        adults: int = 1,
        children: int = 0,
        rooms: int = 1,
        min_price: float = 0,
        max_price: float = 999999,
        min_rating: float = 0,
        max_results: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Search for hotels on Booking.com.
        
        Args:
            location: City or area name (e.g., 'Bangkok, Thailand')
            checkin: Check-in date (YYYY-MM-DD)
            checkout: Check-out date (YYYY-MM-DD)
            adults: Number of adults
            children: Number of children
            rooms: Number of rooms
            min_price: Minimum price per night
            max_price: Maximum price per night
            min_rating: Minimum rating (0-10)
            max_results: Maximum results
            
        Returns:
            List of hotel options
        """
        # Check cache
        cache_key = self._cache_key("booking", location, checkin, checkout, adults, rooms)
        cached = self._get_from_cache(cache_key)
        if cached:
            logger.debug(f"[Booking] Cache hit for {location}")
            return cached
        
        logger.info(f"[Booking] Searching in {location}")
        
        try:
            # voyager/booking-scraper - формат дат YYYY-MM-DD
            logger.info(f"[Booking] Dates: {checkin} → {checkout}")
            
            run_input = {
                "search": location,
                "checkIn": checkin,  # YYYY-MM-DD format
                "checkOut": checkout,  # YYYY-MM-DD format
                "adults": adults,
                "children": children,
                "rooms": rooms,
                "maxItems": max_results,
                "currency": "USD",
                "proxyConfig": {"useApifyProxy": True},
            }
            
            logger.info(f"[Booking] Input: {run_input}")
            
            # Run the actor with timeout
            loop = asyncio.get_event_loop()
            try:
                run = await asyncio.wait_for(
                    loop.run_in_executor(
                None,
                        lambda: self.client.actor(self.ACTOR_ID).call(
                            run_input=run_input,
                            timeout_secs=60  # 60 second timeout
                        )
                    ),
                    timeout=90  # 90 second total timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"[Booking] Actor timeout for {location}")
                return []
            
            # Get results with timeout
            try:
                items = await asyncio.wait_for(
                    loop.run_in_executor(
                None,
                lambda: list(self.client.dataset(run["defaultDatasetId"]).iterate_items())
                    ),
                    timeout=30  # 30s to fetch results
            )
            except asyncio.TimeoutError:
                logger.warning(f"[Booking] Result fetch timeout for {location}")
                return []
            
            # Format results
            hotels = self._format_results(items)
            
            # ВАЖНО: Убираем отели с ценой $0 - они бесполезны!
            hotels = [h for h in hotels if h.get("price_per_night", 0) > 0]
            
            if not hotels:
                logger.warning(f"[Booking] Все отели имеют цену $0 - данные недоступны")
                return []
            
            # Filter by price (только если min_price > 0)
            if min_price > 0 or max_price < 999999:
            hotels = [
                h for h in hotels
                if min_price <= h.get("price_per_night", 0) <= max_price
            ]
            
            # Filter by rating
            if min_rating > 0:
                hotels = [h for h in hotels if h.get("rating", 0) >= min_rating]
            
            # Sort by rating DESC, price ASC
            hotels.sort(key=lambda x: (-x.get("rating", 0), x.get("price_per_night", float("inf"))))
            
            # Limit results
            hotels = hotels[:max_results]
            
            # Cache results
            self._set_cache(cache_key, hotels)
            
            logger.info(f"[Booking] Found {len(hotels)} hotels with valid prices")
            return hotels
            
        except Exception as e:
            logger.error(f"[Booking] Error: {e}")
            return []
    
    def _format_results(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Format Apify results into standardized hotel objects."""
        hotels = []
        
        for item in items:
            # Extract price
            price_info = item.get("price", {})
            if isinstance(price_info, dict):
                price = price_info.get("value", price_info.get("amount", 0))
                currency = price_info.get("currency", "USD")
            else:
                price = float(price_info) if price_info else 0
                currency = "USD"
            
            # Try pricePerNight field
            if price == 0:
                price = float(item.get("pricePerNight", 0) or 0)
            
            hotel = {
                "source": "booking",
                "id": item.get("id", ""),
                "name": item.get("name", "Unknown"),
                "type": item.get("propertyType", item.get("type", "hotel")),
                "address": item.get("address", ""),
                "city": item.get("city", ""),
                "rating": float(item.get("rating", item.get("reviewScore", 0)) or 0),
                "review_count": int(item.get("reviewCount", item.get("numberOfReviews", 0)) or 0),
                "stars": int(item.get("stars", item.get("starRating", 0)) or 0),
                "price_per_night": float(price),
                "currency": currency,
                "amenities": self._extract_amenities(item),
                "image_url": item.get("image", item.get("imageUrl", "")),
                "url": item.get("url", ""),
                "distance_from_center": item.get("distanceFromCenter", ""),
                "free_cancellation": item.get("freeCancellation", False),
                "breakfast_included": item.get("breakfastIncluded", False),
                "latitude": float(item.get("latitude", item.get("lat", 0)) or 0),
                "longitude": float(item.get("longitude", item.get("lng", 0)) or 0),
            }
            hotels.append(hotel)
        
        return hotels
    
    def _extract_amenities(self, item: Dict[str, Any]) -> List[str]:
        """Extract amenities from hotel data."""
        amenities = []
        
        # Direct amenities list
        if "amenities" in item and isinstance(item["amenities"], list):
            amenities.extend(item["amenities"])
        
        # Boolean amenity fields
        amenity_fields = {
            "hasWifi": "WiFi",
            "hasParking": "Parking",
            "hasPool": "Pool",
            "hasGym": "Gym",
            "hasRestaurant": "Restaurant",
            "hasBar": "Bar",
            "hasSpa": "Spa",
            "hasAirConditioning": "Air Conditioning",
            "wifi": "WiFi",
            "parking": "Parking",
            "pool": "Pool",
            "gym": "Gym",
            "restaurant": "Restaurant",
            "bar": "Bar",
            "spa": "Spa",
        }
        
        for field, name in amenity_fields.items():
            if item.get(field):
                amenities.append(name)
        
        return list(set(amenities))


# Alias for backward compatibility
BookingTool = BookingClient
