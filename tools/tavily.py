"""
Tavily API Tool - AI-optimized web search.

Documentation: https://docs.tavily.com/docs/rest-api/api-reference

Features:
- AI-optimized search results
- Clean content (no HTML)
- Domain filtering
- Answer generation

Used for:
- Safety information
- Cultural facts
- Local guides
- Attraction research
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


class TavilyClient:
    """
    Client for web search via Tavily API.
    
    Features:
    - AI-optimized search results
    - Clean content extraction
    - Domain filtering
    - AI-generated answers
    
    Used for:
    - Travel safety information
    - Cultural insights
    - Local recommendations
    - Attraction research
    """
    
    name = "tavily"
    description = "Search the web for travel information, safety tips, and local guides"
    
    BASE_URL = "https://api.tavily.com"
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.TAVILY_API_KEY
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
                logger.debug(f"[Tavily] Cache hit: {key[:16]}")
                return cached["data"]
            else:
                del _cache[key]
        return None
    
    def _set_cache(self, key: str, data: Any) -> None:
        """Store value in cache."""
        _cache[key] = {"data": data, "timestamp": datetime.now()}
    
    async def search(
        self,
        query: str,
        search_depth: str = "basic",
        max_results: int = 10,
        include_answer: bool = True,
        include_images: bool = False,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Search the web.
        
        Args:
            query: Search query
            search_depth: "basic" (fast) or "advanced" (comprehensive)
            max_results: Maximum number of results (1-20)
            include_answer: Include AI-generated answer
            include_images: Include image results
            include_domains: List of domains to prioritize
            exclude_domains: List of domains to exclude
            
        Returns:
            Search results with snippets and optional AI answer
        """
        # Check cache
        cache_key = self._cache_key("tavily", query, search_depth, max_results)
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        logger.info(f"[Tavily] Searching: {query[:50]}...")
        
        try:
            payload = {
                "api_key": self.api_key,
                "query": query,
                "search_depth": search_depth,
                "max_results": min(max_results, 20),
                "include_answer": include_answer,
                "include_images": include_images,
                "include_raw_content": False,
            }
            
            if include_domains:
                payload["include_domains"] = include_domains
            if exclude_domains:
                payload["exclude_domains"] = exclude_domains
            
            response = await self.client.post(
                f"{self.BASE_URL}/search",
                json=payload
            )
            response.raise_for_status()
            
            data = response.json()
            
            # Format results
            result = self._format_results(data)
            
            # Cache results
            self._set_cache(cache_key, result)
            
            logger.info(f"[Tavily] Found {len(result.get('results', []))} results")
            return result
            
        except httpx.HTTPStatusError as e:
            logger.error(f"[Tavily] HTTP error: {e.response.status_code}")
            raise
        except Exception as e:
            logger.error(f"[Tavily] Error: {e}")
            raise
    
    def _format_results(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Format Tavily response."""
        results = []
        
        for item in data.get("results", []):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "score": item.get("score", 0),
                "published_date": item.get("published_date", ""),
            })
        
        return {
            "query": data.get("query", ""),
            "answer": data.get("answer", ""),
            "results": results,
            "images": data.get("images", []),
            "response_time": data.get("response_time", 0),
        }
    
    async def search_travel_safety(
        self,
        country: str,
        city: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for travel safety information.
        
        Args:
            country: Country name
            city: Optional city name
            
        Returns:
            Safety information search results
        """
        location = f"{city}, {country}" if city else country
        query = f"travel safety advisory warnings {location} {datetime.now().year}"
        
        return await self.search(
            query=query,
            search_depth="advanced",
            max_results=5,
            include_domains=[
                "travel.state.gov",
                "gov.uk",
                "smartraveller.gov.au",
                "canada.ca",
            ],
            include_answer=True,
        )
    
    async def search_cultural_info(
        self,
        destination: str
    ) -> Dict[str, Any]:
        """
        Search for cultural information.
        
        Args:
            destination: City or country name
            
        Returns:
            Cultural etiquette and customs information
        """
        query = f"cultural etiquette customs tips for tourists visiting {destination}"
        
        return await self.search(
            query=query,
            search_depth="basic",
            max_results=5,
            include_answer=True,
        )
    
    async def search_local_tips(
        self,
        destination: str,
        interests: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Search for local tips and hidden gems.
        
        Args:
            destination: City name
            interests: List of interests (e.g., ['food', 'temples'])
            
        Returns:
            Local tips and recommendations
        """
        interest_str = ", ".join(interests) if interests else "sightseeing"
        query = f"local tips hidden gems {destination} for {interest_str} {datetime.now().year}"
        
        return await self.search(
            query=query,
            search_depth="advanced",
            max_results=10,
            include_answer=True,
        )
    
    async def search_attractions(
        self,
        destination: str,
        category: str = "things to do"
    ) -> Dict[str, Any]:
        """
        Search for attractions and activities.
        
        Args:
            destination: City name
            category: Type of attractions (e.g., 'temples', 'beaches', 'museums')
            
        Returns:
            Attraction recommendations
        """
        query = f"best {category} in {destination} top rated must visit"
        
        return await self.search(
            query=query,
            search_depth="basic",
            max_results=10,
            include_images=True,
            include_answer=True,
        )
    
    async def search_restaurants(
        self,
        destination: str,
        cuisine: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for restaurant recommendations.
        
        Args:
            destination: City name
            cuisine: Optional cuisine type
            
        Returns:
            Restaurant recommendations
        """
        cuisine_str = f"{cuisine} " if cuisine else "local "
        query = f"best {cuisine_str}restaurants in {destination} highly rated"
        
        return await self.search(
            query=query,
            search_depth="basic",
            max_results=10,
            include_answer=True,
            include_domains=[
                "tripadvisor.com",
                "yelp.com",
                "timeout.com",
            ],
        )
    
    async def quick_answer(self, question: str) -> str:
        """
        Get a quick AI-generated answer to a question.
        
        Args:
            question: Question to answer
            
        Returns:
            AI-generated answer
        """
        result = await self.search(
            query=question,
            search_depth="basic",
            max_results=3,
            include_answer=True,
        )
        
        return result.get("answer", "No answer available")
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


# Alias for backward compatibility
TavilyTool = TavilyClient
