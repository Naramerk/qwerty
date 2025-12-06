"""
Long-Term Memory - Persistent storage with ChromaDB.

Provides:
- Vector storage for semantic search
- Persistent results storage
- Historical query lookup
- Multi-city plan caching
"""

from typing import Any, Dict, List, Optional, TYPE_CHECKING
import logging
from datetime import datetime, timedelta
import hashlib
import json

try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False

from config.settings import settings

if TYPE_CHECKING:
    from schemas.models import MultiCityTravelPlan


logger = logging.getLogger(__name__)


class LongTermMemory:
    """
    Long-term memory using ChromaDB vector store.
    
    Features:
    - Semantic search across past results
    - Persistent storage
    - Collection management
    - Multi-city plan caching
    """
    
    def __init__(self, collection_name: str = "travel_planner"):
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._cache: Dict[str, Dict[str, Any]] = {}  # In-memory cache
        self._cache_ttl = 3600  # 1 hour TTL for cache
        
        if CHROMADB_AVAILABLE:
            self._initialize_client()
        else:
            logger.warning("[LongTermMemory] ChromaDB not available, using in-memory fallback")
            self._fallback_storage: List[Dict[str, Any]] = []
    
    def _initialize_client(self):
        """Initialize ChromaDB client."""
        try:
            # Try to connect to remote ChromaDB
            if settings.CHROMA_HOST and settings.CHROMA_PORT:
                self._client = chromadb.HttpClient(
                    host=settings.CHROMA_HOST,
                    port=int(settings.CHROMA_PORT)
                )
            else:
                # Use persistent local storage
                self._client = chromadb.PersistentClient(path="./chroma_data")
            
            # Get or create collection
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "Travel Planner memory storage"}
            )
            
            logger.info(f"[LongTermMemory] Connected to ChromaDB, collection: {self.collection_name}")
            
        except Exception as e:
            logger.error(f"[LongTermMemory] Failed to connect to ChromaDB: {e}")
            self._fallback_storage = []
    
    def _generate_key(self, *args) -> str:
        """Generate a unique key from arguments."""
        key_str = "_".join(str(arg) for arg in args)
        return hashlib.md5(key_str.encode()).hexdigest()[:16]
    
    def store(
        self,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        doc_id: Optional[str] = None
    ) -> str:
        """
        Store content in long-term memory.
        
        Args:
            content: Text content to store
            metadata: Additional metadata
            doc_id: Optional document ID (generated if not provided)
            
        Returns:
            Document ID
        """
        # Generate ID if not provided
        if not doc_id:
            doc_id = hashlib.md5(
                f"{content}{datetime.now().isoformat()}".encode()
            ).hexdigest()[:16]
        
        # Prepare metadata
        full_metadata = {
            "stored_at": datetime.now().isoformat(),
            **(metadata or {})
        }
        
        if self._collection is not None:
            try:
                self._collection.add(
                    documents=[content],
                    metadatas=[full_metadata],
                    ids=[doc_id]
                )
                logger.debug(f"[LongTermMemory] Stored document: {doc_id}")
            except Exception as e:
                logger.error(f"[LongTermMemory] Store error: {e}")
        else:
            # Fallback storage
            self._fallback_storage.append({
                "id": doc_id,
                "content": content,
                "metadata": full_metadata,
            })
        
        return doc_id
    
    def search(
        self,
        query: str,
        n_results: int = 10,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar content.
        
        Args:
            query: Search query
            n_results: Maximum number of results
            filter_metadata: Optional metadata filter
            
        Returns:
            List of matching documents with scores
        """
        if self._collection is not None:
            try:
                results = self._collection.query(
                    query_texts=[query],
                    n_results=n_results,
                    where=filter_metadata
                )
                
                # Format results
                documents = []
                if results["documents"] and results["documents"][0]:
                    for i, doc in enumerate(results["documents"][0]):
                        documents.append({
                            "id": results["ids"][0][i] if results["ids"] else "",
                            "content": doc,
                            "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                            "distance": results["distances"][0][i] if results["distances"] else 0,
                        })
                
                return documents
                
            except Exception as e:
                logger.error(f"[LongTermMemory] Search error: {e}")
                return []
        else:
            # Fallback: simple keyword search
            query_lower = query.lower()
            matches = [
                item for item in self._fallback_storage
                if query_lower in item["content"].lower()
            ]
            return matches[:n_results]
    
    def get(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get a document by ID."""
        if self._collection is not None:
            try:
                result = self._collection.get(ids=[doc_id])
                if result["documents"]:
                    return {
                        "id": doc_id,
                        "content": result["documents"][0],
                        "metadata": result["metadatas"][0] if result["metadatas"] else {},
                    }
            except Exception as e:
                logger.error(f"[LongTermMemory] Get error: {e}")
        else:
            for item in self._fallback_storage:
                if item["id"] == doc_id:
                    return item
        
        return None
    
    def get_by_key(self, key: str) -> Optional[Dict[str, Any]]:
        """Get a document by custom key (from cache or storage)."""
        # Check in-memory cache first
        if key in self._cache:
            cached = self._cache[key]
            if datetime.fromisoformat(cached["cached_at"]) > datetime.now() - timedelta(seconds=self._cache_ttl):
                logger.debug(f"[LongTermMemory] Cache hit for key: {key}")
                return cached["data"]
        
        # Search in storage
        results = self.search(key, n_results=1, filter_metadata={"key": key})
        if results:
            return results[0]
        
        return None
    
    def delete(self, doc_id: str) -> bool:
        """Delete a document by ID."""
        if self._collection is not None:
            try:
                self._collection.delete(ids=[doc_id])
                logger.debug(f"[LongTermMemory] Deleted document: {doc_id}")
                return True
            except Exception as e:
                logger.error(f"[LongTermMemory] Delete error: {e}")
                return False
        else:
            self._fallback_storage = [
                item for item in self._fallback_storage
                if item["id"] != doc_id
            ]
            return True
    
    def clear(self) -> None:
        """Clear all documents in the collection."""
        if self._collection is not None:
            try:
                # Delete and recreate collection
                self._client.delete_collection(self.collection_name)
                self._collection = self._client.create_collection(
                    name=self.collection_name,
                    metadata={"description": "Travel Planner memory storage"}
                )
                logger.info("[LongTermMemory] Cleared collection")
            except Exception as e:
                logger.error(f"[LongTermMemory] Clear error: {e}")
        else:
            self._fallback_storage.clear()
        
        self._cache.clear()
    
    def count(self) -> int:
        """Get number of documents in collection."""
        if self._collection is not None:
            try:
                return self._collection.count()
            except Exception as e:
                logger.error(f"[LongTermMemory] Count error: {e}")
                return 0
        else:
            return len(self._fallback_storage)
    
    # ============== Multi-City Methods ==============
    
    async def search_multi_city_cache(
        self,
        cities: List[str],
        start_date: str,
        duration: int
    ) -> Optional[Dict[str, Any]]:
        """
        Check if we have cached multi-city plan.
        
        Args:
            cities: List of city names
            start_date: Start date (YYYY-MM-DD)
            duration: Total duration in days
            
        Returns:
            Cached plan if found and not expired
        """
        # Generate cache key
        sorted_cities = sorted([c.lower() for c in cities])
        key = f"multi_city_{','.join(sorted_cities)}_{start_date}_{duration}"
        
        # Check in-memory cache first
        if key in self._cache:
            cached = self._cache[key]
            cached_at = datetime.fromisoformat(cached["cached_at"])
            
            # Check if cache is still valid (24 hours for travel plans)
            if cached_at > datetime.now() - timedelta(hours=24):
                logger.info(f"[LongTermMemory] Multi-city cache hit: {key}")
                return cached["data"]
            else:
                # Cache expired
                del self._cache[key]
        
        # Search in persistent storage
        result = self.get_by_key(key)
        if result:
            # Check if stored result is recent enough
            stored_at = result.get("metadata", {}).get("stored_at", "")
            if stored_at:
                stored_time = datetime.fromisoformat(stored_at)
                if stored_time > datetime.now() - timedelta(hours=24):
                    logger.info(f"[LongTermMemory] Multi-city storage hit: {key}")
                    return result
        
        return None
    
    async def store_multi_city_plan(
        self,
        plan: "MultiCityTravelPlan"
    ) -> str:
        """
        Store complete multi-city plan.
        
        Args:
            plan: MultiCityTravelPlan object
            
        Returns:
            Storage key
        """
        # Generate key
        city_names = [cp.city_name.lower() for cp in plan.city_plans]
        sorted_cities = sorted(city_names)
        start_date = plan.request.start_date.isoformat() if hasattr(plan.request.start_date, 'isoformat') else str(plan.request.start_date)
        duration = plan.request.total_duration_days
        
        key = f"multi_city_{','.join(sorted_cities)}_{start_date}_{duration}"
        
        # Prepare content for vector search
        content = f"Multi-city travel plan: {' → '.join(city_names)}, starting {start_date}, {duration} days"
        
        # Convert plan to dict for storage
        plan_data = plan.model_dump() if hasattr(plan, 'model_dump') else plan.dict()
        
        # Store in persistent storage
        doc_id = self.store(
            content=content,
            metadata={
                "key": key,
                "agent": "multi_city_planner",
                "plan_type": "multi_city",
                "cities": city_names,
                "city_count": len(city_names),
                "duration": duration,
                "start_date": start_date,
                "total_cost": plan.total_estimated_cost,
            },
            doc_id=key
        )
        
        # Cache in memory
        self._cache[key] = {
            "data": plan_data,
            "cached_at": datetime.now().isoformat(),
        }
        
        logger.info(f"[LongTermMemory] Stored multi-city plan: {key}")
        return doc_id
    
    async def get_similar_multi_city_plans(
        self,
        cities: List[str],
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find similar multi-city plans.
        
        Args:
            cities: List of cities to search for
            n_results: Number of results to return
            
        Returns:
            List of similar plans
        """
        query = f"Multi-city travel plan: {' '.join(cities)}"
        return self.search(
            query=query,
            n_results=n_results,
            filter_metadata={"plan_type": "multi_city"}
        )
    
    async def get_city_recommendations(
        self,
        city: str,
        category: str = "activities"
    ) -> List[Dict[str, Any]]:
        """
        Get cached recommendations for a city.
        
        Args:
            city: City name
            category: Type of recommendations (activities, hotels, restaurants)
            
        Returns:
            List of recommendations
        """
        query = f"{category} recommendations for {city}"
        return self.search(
            query=query,
            n_results=10,
            filter_metadata={"city": city.lower(), "category": category}
        )
    
    async def store_city_recommendations(
        self,
        city: str,
        category: str,
        recommendations: List[Dict[str, Any]]
    ) -> str:
        """Store recommendations for a city."""
        content = f"{category} recommendations for {city}: {len(recommendations)} items"
        
        return self.store(
            content=content,
            metadata={
                "city": city.lower(),
                "category": category,
                "recommendation_count": len(recommendations),
                "recommendations": json.dumps(recommendations[:10]),  # Store summary
            }
        )


class TravelResultsMemory(LongTermMemory):
    """
    Specialized memory for travel search results.
    
    Stores:
    - Flight search results
    - Hotel search results
    - Itinerary plans
    - Multi-city plans
    """
    
    def __init__(self):
        super().__init__(collection_name="travel_results")
    
    def store_flight_results(
        self,
        origin: str,
        destination: str,
        date: str,
        results: List[Dict[str, Any]]
    ) -> str:
        """Store flight search results."""
        content = f"Flights {origin} to {destination} on {date}: {len(results)} options"
        
        return self.store(
            content=content,
            metadata={
                "type": "flight_results",
                "origin": origin.upper(),
                "destination": destination.upper(),
                "date": date,
                "result_count": len(results),
                "min_price": min((r.get("price", 0) for r in results), default=0),
                "results_summary": json.dumps(results[:3]),  # First 3 results
            }
        )
    
    def store_hotel_results(
        self,
        location: str,
        check_in: str,
        check_out: str,
        results: List[Dict[str, Any]]
    ) -> str:
        """Store hotel search results."""
        content = f"Hotels in {location} from {check_in} to {check_out}: {len(results)} options"
        
        return self.store(
            content=content,
            metadata={
                "type": "hotel_results",
                "location": location.lower(),
                "check_in": check_in,
                "check_out": check_out,
                "result_count": len(results),
                "min_price": min((r.get("price_per_night", r.get("price", 0)) for r in results), default=0),
                "results_summary": json.dumps(results[:3]),
            }
        )
    
    def store_weather_data(
        self,
        city: str,
        weather_data: Dict[str, Any]
    ) -> str:
        """Store weather data for a city."""
        content = f"Weather in {city}: {weather_data.get('condition', 'unknown')}, {weather_data.get('temperature_avg', 'N/A')}°C"
        
        return self.store(
            content=content,
            metadata={
                "type": "weather",
                "city": city.lower(),
                "temperature": weather_data.get("temperature_avg", 0),
                "condition": weather_data.get("condition", "unknown"),
            }
        )
    
    def store_itinerary(
        self,
        cities: List[str],
        start_date: str,
        itinerary: Dict[str, Any]
    ) -> str:
        """Store a complete itinerary."""
        content = f"Itinerary for {' → '.join(cities)} starting {start_date}"
        
        return self.store(
            content=content,
            metadata={
                "type": "itinerary",
                "cities": [c.lower() for c in cities],
                "city_route": " → ".join(cities),
                "start_date": start_date,
                "city_count": len(cities),
            }
        )
    
    def find_similar_searches(
        self,
        origin: str,
        destination: str,
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """Find similar past flight searches."""
        query = f"Flights {origin} to {destination}"
        return self.search(
            query=query,
            n_results=n_results,
            filter_metadata={"type": "flight_results"}
        )
    
    def find_hotel_history(
        self,
        location: str,
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """Find past hotel searches for a location."""
        query = f"Hotels in {location}"
        return self.search(
            query=query,
            n_results=n_results,
            filter_metadata={"type": "hotel_results"}
        )
    
    async def get_cached_weather(
        self,
        city: str,
        max_age_hours: int = 6
    ) -> Optional[Dict[str, Any]]:
        """Get cached weather if recent enough."""
        results = self.search(
            query=f"Weather in {city}",
            n_results=1,
            filter_metadata={"type": "weather", "city": city.lower()}
        )
        
        if results:
            stored_at = results[0].get("metadata", {}).get("stored_at", "")
            if stored_at:
                stored_time = datetime.fromisoformat(stored_at)
                if stored_time > datetime.now() - timedelta(hours=max_age_hours):
                    return results[0]
        
        return None
