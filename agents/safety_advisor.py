"""
Safety Advisor Agent - Provides safety information.

Features:
- Travel advisories and warnings
- Health information (vaccinations, etc.)
- Local laws and customs
- Emergency contacts
"""

from typing import Any, Dict, List, Optional
import logging

from .base import BaseAgent, AgentContext
from tools.tavily import TavilyTool
from config.prompts import SAFETY_ADVISOR_PROMPT


logger = logging.getLogger(__name__)


class SafetyAdvisorAgent(BaseAgent):
    """
    Agent for providing safety and travel advisory information.
    
    Responsibilities:
    - Research travel advisories
    - Provide health recommendations
    - Inform about local laws/customs
    - List emergency contacts
    """
    
    def __init__(self):
        self.tavily_tool = TavilyTool()
        
        super().__init__(
            name="safety_advisor",
            description="Provides travel safety information and advisories",
            system_prompt=SAFETY_ADVISOR_PROMPT,
            tools=[self.tavily_tool]
        )
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Return available safety research tools."""
        return [
            {
                "name": "tavily_search",
                "description": "Search for safety and travel advisory information",
                "parameters": ["query"]
            }
        ]
    
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """
        Get safety information for destinations.
        
        For multi-city: gets safety info for each city/country.
        """
        params = context.parameters
        is_multi_city = params.get("is_multi_city", False)
        
        if is_multi_city:
            return await self._get_multi_city_safety(context)
        else:
            return await self._get_single_destination_safety(context)
    
    async def _get_single_destination_safety(
        self,
        context: AgentContext
    ) -> Dict[str, Any]:
        """Get safety information for a single destination."""
        params = context.parameters
        destination = params.get("destination", params.get("city", ""))
        country = params.get("country", "")
        
        # If no country provided, try to infer from city
        if not country:
            country = await self._get_country_from_city(destination)
        
        logger.info(f"[SafetyAdvisor] Getting safety info for {destination}, {country}")
        
        # Get various safety information
        travel_advisory = await self._get_travel_advisory(country)
        health_info = await self._get_health_info(country)
        local_customs = await self._get_local_customs(country)
        emergency_contacts = await self._get_emergency_contacts(country)
        
        # Generate safety summary
        summary = await self._generate_safety_summary(
            destination,
            country,
            travel_advisory,
            health_info
        )
        
        return {
            "agent": self.name,
            "status": "success",
            "destination": destination,
            "country": country,
            "travel_advisory": travel_advisory,
            "health_info": health_info,
            "local_customs": local_customs,
            "emergency_contacts": emergency_contacts,
            "summary": summary
        }
    
    async def _get_multi_city_safety(self, context: AgentContext) -> Dict[str, Any]:
        """Get safety information for multiple destinations."""
        params = context.parameters
        cities = params.get("cities", [])
        
        if not cities:
            return {
                "agent": self.name,
                "status": "error",
                "error": "No cities specified"
            }
        
        # Get unique countries
        countries_info = {}
        safety_by_city = []
        
        for city in cities:
            country = await self._get_country_from_city(city)
            
            # Only fetch country info once
            if country not in countries_info:
                city_result = await self._get_single_destination_safety(
                    AgentContext(
                        request_id=f"{context.request_id}_{city}",
                        user_query=f"Safety info for {city}",
                        parameters={
                            "city": city,
                            "country": country
                        }
                    )
                )
                countries_info[country] = city_result
            
            safety_by_city.append({
                "city": city,
                "country": country,
                "safety_info": countries_info[country]
            })
        
        return {
            "agent": self.name,
            "status": "success",
            "is_multi_city": True,
            "safety_by_city": safety_by_city,
            "unique_countries": list(countries_info.keys()),
            "total_cities": len(cities)
        }
    
    async def _get_country_from_city(self, city: str) -> str:
        """Infer country from city name."""
        # Common city to country mapping
        city_country_map = {
            "bangkok": "Thailand",
            "phuket": "Thailand",
            "chiang mai": "Thailand",
            "tokyo": "Japan",
            "osaka": "Japan",
            "paris": "France",
            "london": "United Kingdom",
            "new york": "United States",
            "bali": "Indonesia",
            "singapore": "Singapore",
            "hong kong": "Hong Kong",
            "dubai": "UAE",
        }
        
        country = city_country_map.get(city.lower())
        
        if country:
            return country
        
        # Use LLM to determine country
        from langchain_core.messages import HumanMessage, SystemMessage
        
        messages = [
            SystemMessage(content="What country is this city in? Reply with just the country name."),
            HumanMessage(content=city)
        ]
        
        response = await self.llm.ainvoke(messages)
        return response.content.strip()
    
    async def _get_travel_advisory(self, country: str) -> Dict[str, Any]:
        """Get travel advisory for a country."""
        query = f"travel advisory warnings {country} 2024"
        
        try:
            results = await self.tavily_tool.search(query=query)
            
            # Extract advisory information
            advisory = {
                "level": "standard",
                "warnings": [],
                "last_updated": "Unknown"
            }
            
            for result in results.get("results", [])[:3]:
                content = result.get("content", "")
                if "warning" in content.lower() or "advisory" in content.lower():
                    advisory["warnings"].append(content[:200])
            
            return advisory
            
        except Exception as e:
            logger.error(f"[SafetyAdvisor] Advisory search error: {e}")
            return {"level": "unknown", "warnings": [], "error": str(e)}
    
    async def _get_health_info(self, country: str) -> Dict[str, Any]:
        """Get health information for a country."""
        query = f"health vaccinations travel {country}"
        
        try:
            results = await self.tavily_tool.search(query=query)
            
            health_info = {
                "vaccinations": [],
                "health_risks": [],
                "medical_facilities": "Available in major cities"
            }
            
            for result in results.get("results", [])[:3]:
                content = result.get("content", "")
                if "vaccin" in content.lower():
                    health_info["vaccinations"].append(content[:150])
            
            return health_info
            
        except Exception as e:
            logger.error(f"[SafetyAdvisor] Health search error: {e}")
            return {"vaccinations": [], "health_risks": [], "error": str(e)}
    
    async def _get_local_customs(self, country: str) -> List[str]:
        """Get local customs and laws information."""
        query = f"local customs laws tourists {country}"
        
        try:
            results = await self.tavily_tool.search(query=query)
            
            customs = []
            for result in results.get("results", [])[:5]:
                content = result.get("content", "")
                if content:
                    customs.append(content[:150])
            
            return customs if customs else ["Respect local traditions", "Dress modestly at religious sites"]
            
        except Exception as e:
            logger.error(f"[SafetyAdvisor] Customs search error: {e}")
            return ["Respect local traditions", "Dress modestly at religious sites"]
    
    async def _get_emergency_contacts(self, country: str) -> Dict[str, str]:
        """Get emergency contacts for a country."""
        # Common emergency numbers
        emergency_map = {
            "Thailand": {"police": "191", "ambulance": "1669", "tourist_police": "1155"},
            "Japan": {"police": "110", "ambulance": "119", "general": "119"},
            "France": {"police": "17", "ambulance": "15", "general": "112"},
            "United Kingdom": {"police": "999", "ambulance": "999", "general": "999"},
            "United States": {"police": "911", "ambulance": "911", "general": "911"},
            "Indonesia": {"police": "110", "ambulance": "118", "general": "112"},
            "Singapore": {"police": "999", "ambulance": "995", "general": "999"},
        }
        
        return emergency_map.get(country, {
            "police": "Check local listings",
            "ambulance": "Check local listings",
            "general": "112 (International)"
        })
    
    async def _generate_safety_summary(
        self,
        destination: str,
        country: str,
        travel_advisory: Dict[str, Any],
        health_info: Dict[str, Any]
    ) -> str:
        """Generate a safety summary."""
        from langchain_core.messages import HumanMessage, SystemMessage
        
        messages = [
            SystemMessage(content="""
Create a brief, practical safety summary for travelers.
Include:
- Overall safety level
- Key things to be aware of
- Health precautions
- One practical tip

Keep it under 150 words.
"""),
            HumanMessage(content=f"""
Destination: {destination}, {country}
Travel advisory: {travel_advisory}
Health info: {health_info}
""")
        ]
        
        response = await self.llm.ainvoke(messages)
        return response.content
