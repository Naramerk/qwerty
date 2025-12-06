"""
Apify Tools - Airbnb and Google Places search via Apify Actors.

Actors:
- jupri/airbnb - Airbnb listings
- apify/google-maps-scraper - Google Places

Documentation: https://docs.apify.com/api/v2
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


class ApifyClient:
    """
    Base client for Apify API.
    
    Used for running various Apify actors for:
    - Airbnb listings
    - Booking.com hotels
    - Google Places
    """
    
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
                return cached["data"]
            else:
                del _cache[key]
        return None
    
    def _set_cache(self, key: str, data: Any) -> None:
        """Store value in cache."""
        _cache[key] = {"data": data, "timestamp": datetime.now()}
    
    async def run_actor(
        self,
        actor_id: str,
        run_input: Dict[str, Any],
        timeout_secs: int = 60
    ) -> List[Dict[str, Any]]:
        """
        Run an Apify actor and return results.
        
        Args:
            actor_id: Actor ID (e.g., 'jupri/airbnb')
            run_input: Actor input configuration
            timeout_secs: Timeout in seconds
            
        Returns:
            List of items from the dataset
        """
        loop = asyncio.get_event_loop()
        
        try:
            # Run the actor with timeout
            run = await asyncio.wait_for(
                loop.run_in_executor(
            None,
            lambda: self.client.actor(actor_id).call(
                run_input=run_input,
                timeout_secs=timeout_secs
            )
                ),
                timeout=timeout_secs + 30  # Give extra 30s buffer
        )
        
        # Get results from dataset
            dataset_id = run.get("defaultDatasetId")
            logger.info(f"[Apify] Dataset ID: {dataset_id}")
            
            items = await asyncio.wait_for(
                loop.run_in_executor(
            None,
                    lambda: list(self.client.dataset(dataset_id).iterate_items())
                ),
                timeout=30  # 30s to fetch results
        )
        
            logger.info(f"[Apify] Получено items: {len(items)}")
            if items:
                logger.info(f"[Apify] Первый item: {list(items[0].keys())[:10]}")
            
        return items
            
        except asyncio.TimeoutError:
            logger.warning(f"[Apify] Actor {actor_id} timed out")
            return []
        except Exception as e:
            logger.error(f"[Apify] Actor {actor_id} error: {e}")
            return []


class AirbnbClient(ApifyClient):
    """
    Client for searching Airbnb listings via Apify Actor.
    
    Actor: jupri/airbnb (Airbnb Explorer)
    Features:
    - Apartments and unique stays
    - REAL prices
    - Amenity search
    """
    
    name = "airbnb"
    description = "Search Airbnb listings (apartments, villas, unique stays)"
    
    # jupri/airbnb - Airbnb Explorer
    ACTOR_ID = "jupri/airbnb"
    
    async def search_listings(
        self,
        location: str,
        checkin: str,
        checkout: str,
        adults: int = 2,
        children: int = 0,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        room_type: Optional[str] = None,
        max_results: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Search for Airbnb listings.
        """
        # Check cache
        cache_key = self._cache_key("airbnb", location, checkin, checkout, adults)
        cached = self._get_from_cache(cache_key)
        if cached:
            logger.debug(f"[Airbnb] Cache hit for {location}")
            return cached
        
        logger.info(f"[Airbnb] Searching in {location}")
        
        try:
            # jupri/airbnb (viXne7lpALg8viFdh) - правильный формат!
            run_input = {
                "location": [location],  # массив локаций
                "limit": max_results,
                "check_in": checkin,  # YYYY-MM-DD
                "check_out": checkout,  # YYYY-MM-DD
                "adults": adults,
                "children": children,
                "currency": "USD",
                # Включаем нужные данные
                "includes.pricing": True,
                "includes.rating": True,
                "includes.images": True,
                "includes.location": True,
            }
            
            # Добавляем фильтр по цене если указан
            if min_price:
                run_input["min_price"] = int(min_price)
            if max_price:
                run_input["max_price"] = int(max_price)
            
            logger.info(f"[Airbnb] Using jupri/airbnb for {location}")
            
            # Run actor with longer timeout
            items = await self.run_actor(self.ACTOR_ID, run_input, timeout_secs=120)
            
            # Format results
            listings = self._format_results(items)
            
            # Фильтруем листинги с ценой $0
            listings = [l for l in listings if l.get("price_per_night", 0) > 0]
            
            if not listings:
                logger.warning(f"[Airbnb] Нет листингов с ценами для {location}")
                return []
            
            # Sort by rating DESC, price ASC
            listings.sort(key=lambda x: (-x.get("rating", 0), x.get("price_per_night", float("inf"))))
            
            # Limit results
            listings = listings[:max_results]
            
            # Cache results
            self._set_cache(cache_key, listings)
            
            logger.info(f"[Airbnb] Found {len(listings)} listings with valid prices")
            return listings
            
        except Exception as e:
            logger.error(f"[Airbnb] Error: {e}")
            return []
    
    def _format_results(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Format Apify results into standardized listing objects."""
        listings = []
        
        # DEBUG: показываем первый item чтобы понять структуру
        if items:
            logger.info(f"[Airbnb] Получено {len(items)} items")
            logger.info(f"[Airbnb] Первый item keys: {list(items[0].keys()) if items else 'empty'}")
            # Показываем несколько ключевых полей
            first = items[0]
            for key in ["name", "title", "price", "pricing", "rate", "pricePerNight", "avg_price", "total_price"]:
                if key in first:
                    logger.info(f"[Airbnb] {key}: {first[key]}")
        
        for item in items:
            import re
            price = 0
                currency = "USD"
            
            # jupri/airbnb формат: pricing.quote.primary.price (общая сумма за все ночи)
            # или pricing.quote.details[0].price (цена за ночь * ночи)
            pricing = item.get("pricing", {})
            if isinstance(pricing, dict):
                quote = pricing.get("quote", {})
                if isinstance(quote, dict):
                    primary = quote.get("primary", {})
                    if isinstance(primary, dict):
                        # Общая цена за все ночи
                        total_price_str = primary.get("price", "0")
                        try:
                            total_price = float(total_price_str.replace(",", ""))
                            # Извлекаем количество ночей из description
                            desc = primary.get("description", "")
                            nights_match = re.search(r'(\d+)\s*nights?', desc)
                            nights = int(nights_match.group(1)) if nights_match else 5
                            price = total_price / nights if nights > 0 else total_price
                            logger.debug(f"[Airbnb] Total ${total_price} / {nights} nights = ${price}/night")
                        except (ValueError, TypeError):
                            pass
                    
                    # Альтернатива: из details первая строка содержит "X nights x $Y"
                    if price == 0:
                        details = quote.get("details", [])
                        if details and isinstance(details, list):
                            first_detail = details[0]
                            if isinstance(first_detail, dict):
                                desc = first_detail.get("description", "")
                                # "5 nights x $112.95 USD"
                                price_match = re.search(r'[\$€]\s*([\d,.]+)', desc)
                                if price_match:
                                    try:
                                        price = float(price_match.group(1).replace(",", ""))
                                    except:
                                        pass
            
            # Fallback для других форматов
            if price == 0:
                for field in ["pricePerNight", "nightlyPrice", "price", "basePrice"]:
                    val = item.get(field)
                    if val:
                        if isinstance(val, (int, float)):
                            price = float(val)
                            break
                        elif isinstance(val, str):
                            nums = re.findall(r'[\d,]+\.?\d*', val.replace(',', ''))
                            if nums:
                                try:
                                    price = float(nums[0])
                                    break
                                except:
                                    pass
            
            # Извлекаем название
            name = item.get("name", "") or item.get("title", "") or item.get("listingTitle", "")
            if not name:
                # Составляем из типа + локации
                room_type = item.get("roomType", item.get("type", ""))
                loc = item.get("location", item.get("city", ""))
                if room_type and loc:
                    name = f"{room_type} in {loc}"
                elif loc:
                    name = f"Airbnb in {loc}"
                else:
                    name = "Airbnb listing"
            
            # Извлекаем рейтинг
            rating = 0
            rating_val = item.get("rating", item.get("stars", item.get("reviewScore", 0)))
            if rating_val:
                try:
                    rating = float(rating_val)
                except:
                    pass
            
            # Фото
            images = item.get("images", item.get("photos", item.get("pictureUrls", [])))
            first_image = ""
            if images and isinstance(images, list) and len(images) > 0:
                if isinstance(images[0], dict):
                    first_image = images[0].get("url", images[0].get("picture", ""))
                elif isinstance(images[0], str):
                    first_image = images[0]
            
            # Город
            city = item.get("city", "")
            if not city:
                loc = item.get("location", {})
                if isinstance(loc, dict):
                    city = loc.get("city", loc.get("name", ""))
                elif isinstance(loc, str):
                    city = loc
            
            listing = {
                "source": "airbnb",
                "id": str(item.get("id", item.get("listingId", ""))),
                "name": name,
                "type": item.get("roomType", item.get("type", item.get("propertyType", "entire_home"))),
                "address": item.get("address", item.get("publicAddress", "")),
                "city": city,
                "rating": rating,
                "review_count": int(item.get("reviewsCount", item.get("numberOfReviews", item.get("reviews", 0))) or 0),
                "price_per_night": price,
                "currency": currency,
                "amenities": item.get("amenities", []),
                "image_url": first_image,
                "url": item.get("url", ""),
                "bedrooms": int(item.get("bedrooms", item.get("bedroomCount", 1)) or 1),
                "bathrooms": int(item.get("bathrooms", item.get("bathroomCount", 1)) or 1),
                "max_guests": int(item.get("personCapacity", item.get("maxGuests", item.get("guestCapacity", 2))) or 2),
                "host_name": item.get("host", {}).get("name", "") if isinstance(item.get("host"), dict) else "",
                "is_superhost": item.get("host", {}).get("isSuperhost", False) if isinstance(item.get("host"), dict) else False,
                "latitude": float(item.get("lat", item.get("latitude", 0)) or 0),
                "longitude": float(item.get("lng", item.get("longitude", 0)) or 0),
            }
            
            listings.append(listing)
        
        return listings


class GooglePlacesClient(ApifyClient):
    """
    Client for searching Google Places via Apify Actor.
    
    Actor: apify/google-maps-scraper
    Used for: attractions, restaurants, activities
    """
    
    name = "google_places"
    description = "Search Google Places for attractions and activities"
    
    ACTOR_ID = "apify/google-maps-scraper"
    
    async def search_places(
        self,
        query: str,
        location: str,
        max_results: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Search for places.
        
        Args:
            query: Search query (e.g., 'restaurants', 'temples')
            location: City or area
            max_results: Max results
            
        Returns:
            List of places
        """
        # Check cache
        cache_key = self._cache_key("places", query, location)
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        logger.info(f"[GooglePlaces] Searching {query} in {location}")
        
        try:
            run_input = {
                "searchStringsArray": [f"{query} in {location}"],
                "maxCrawledPlacesPerSearch": max_results,
                "language": "en",
            }
            
            items = await self.run_actor(self.ACTOR_ID, run_input)
            places = self._format_results(items)
            
            # Cache results
            self._set_cache(cache_key, places)
            
            logger.info(f"[GooglePlaces] Found {len(places)} places")
            return places
            
        except Exception as e:
            logger.error(f"[GooglePlaces] Error: {e}")
            return []
    
    def _format_results(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Format results into standardized place objects."""
        places = []
        
        for item in items:
            place = {
                "source": "google_places",
                "name": item.get("title", ""),
                "category": item.get("categoryName", ""),
                "address": item.get("address", ""),
                "rating": float(item.get("totalScore", 0) or 0),
                "review_count": int(item.get("reviewsCount", 0) or 0),
                "url": item.get("url", ""),
                "phone": item.get("phone", ""),
                "website": item.get("website", ""),
                "latitude": item.get("location", {}).get("lat", 0),
                "longitude": item.get("location", {}).get("lng", 0),
                "opening_hours": item.get("openingHours", []),
                "price_level": item.get("priceLevel", ""),
            }
            places.append(place)
        
        return places


# Aliases for backward compatibility
AirbnbTool = AirbnbClient
