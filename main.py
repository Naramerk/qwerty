"""
Travel Planner Multi-Agent System v2.1

FastAPI application for intelligent travel planning with:
- Dual flight search (Aviasales + Skyscanner)
- Dual hotel search (Airbnb + Booking.com)
- Multi-city itineraries with route optimization
- Weather recommendations
- LangGraph workflow orchestration
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config.settings import settings
from utils.logger import setup_logger
from utils.route_optimizer import RouteOptimizer
from schemas.models import (
    TravelRequest,
    MultiCityTravelRequest,
    TravelPlan,
    MultiCityItinerary,
    APIResponse,
    HealthCheckResponse,
    WeatherInfo,
)
from schemas.guardrails import validate_request, sanitize_output, rate_limiter
from agents.supervisor import SupervisorAgent
from agents.flight_search import FlightSearchAgent
from agents.accommodation import AccommodationAgent
from agents.multi_city_planner import MultiCityPlannerAgent
from agents.weather_advisor import WeatherAdvisorAgent
from agents.itinerary_planner import ItineraryPlannerAgent
from agents.safety_advisor import SafetyAdvisorAgent
from communication.orchestrator import Orchestrator, TravelPlanningOrchestrator
from memory.shared_memory import SharedMemory


# Setup logging
logger = setup_logger(
    name="travel_planner",
    level=settings.LOG_LEVEL,
    log_file="logs/travel_planner.log" if settings.is_production else None
)


# Global instances
orchestrator: Optional[Orchestrator] = None
planning_orchestrator: Optional[TravelPlanningOrchestrator] = None
shared_memory: Optional[SharedMemory] = None
supervisor: Optional[SupervisorAgent] = None
route_optimizer: Optional[RouteOptimizer] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    global orchestrator, planning_orchestrator, shared_memory, supervisor, route_optimizer
    
    logger.info("Starting Travel Planner MAS v2.1...")
    
    # Initialize shared memory
    shared_memory = SharedMemory()
    
    # Initialize orchestrator
    orchestrator = Orchestrator()
    
    # Initialize supervisor agent
    supervisor = SupervisorAgent(orchestrator=orchestrator)
    
    # Initialize and register all agents
    agents = [
        FlightSearchAgent(),
        AccommodationAgent(),
        MultiCityPlannerAgent(),
        WeatherAdvisorAgent(),
        ItineraryPlannerAgent(),
        SafetyAdvisorAgent(),
    ]
    
    for agent in agents:
        agent.set_shared_memory(shared_memory)
        supervisor.register_agent(agent)
        orchestrator.register_agent(agent.name, agent)
    
    # Register supervisor with orchestrator
    orchestrator.register_agent("supervisor", supervisor)
    
    # Initialize planning orchestrator with LangGraph
    planning_orchestrator = TravelPlanningOrchestrator(orchestrator)
    planning_orchestrator.build_workflow()
    
    # Initialize route optimizer
    route_optimizer = RouteOptimizer()
    
    logger.info(f"Registered {len(agents)} agents")
    logger.info("Travel Planner MAS started successfully")
    
    yield
    
    # Cleanup
    logger.info("Shutting down Travel Planner MAS...")


# Create FastAPI app
app = FastAPI(
    title="Travel Planner Multi-Agent System",
    description="""
## Travel Planning with AI Agents

This API provides intelligent travel planning capabilities:

- **Dual Flight Search**: Aviasales + Skyscanner
- **Dual Hotel Search**: Airbnb + Booking.com
- **Multi-City Planning**: Route optimization & duration recommendations
- **Weather Intelligence**: Forecasts, packing lists, activity suggestions
- **Safety Information**: Travel advisories and local tips

### Key Endpoints

- `POST /api/plan` - Single city trip planning
- `POST /api/plan/multi-city` - Multi-city itinerary
- `GET /api/weather/{city}` - City weather info
- `GET /api/multi-city/optimal-route` - Route optimization
- `GET /api/multi-city/estimate-durations` - Duration recommendations
    """,
    version="2.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============== Exception Handlers ==============

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail,
            "errors": [exc.detail],
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": "Internal server error",
            "errors": [str(exc)] if settings.DEBUG else ["An error occurred"],
        }
    )


# ============== Health Endpoints ==============

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint."""
    return {
        "name": "Travel Planner Multi-Agent System",
        "version": "2.1.0",
        "docs": "/docs",
        "features": [
            "Dual flight search (Aviasales + Skyscanner)",
            "Dual hotel search (Airbnb + Booking.com)",
            "Multi-city itinerary planning",
            "Weather recommendations",
            "Route optimization",
        ]
    }


@app.get("/api/health", response_model=HealthCheckResponse, tags=["Health"])
async def health_check():
    """Health check endpoint."""
    return HealthCheckResponse(
        status="ok",
        version="2.1.0",
        timestamp=datetime.now(),
        services={
            "supervisor": "active" if supervisor else "inactive",
            "orchestrator": "active" if orchestrator else "inactive",
            "planning_orchestrator": "active" if planning_orchestrator else "inactive",
            "memory": "active" if shared_memory else "inactive",
        }
    )


# ============== Travel Planning Endpoints ==============

@app.post("/api/plan", response_model=APIResponse, tags=["Planning"])
async def plan_single_city(request: TravelRequest):
    """
    Plan a single-destination trip.
    
    This endpoint creates a complete travel plan including:
    - Flight options (from Aviasales and Skyscanner)
    - Hotel options (from Airbnb and Booking.com)
    - Weather information
    - Activity recommendations
    - Safety information
    """
    start_time = datetime.now()
    
    # Rate limiting
    is_allowed, error = rate_limiter.check_rate_limit("global", "plan")
    if not is_allowed:
        raise HTTPException(status_code=429, detail=error)
    
    # Validate request
    is_valid, error, _ = validate_request(request.model_dump(), "single")
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    
    try:
        # Process with supervisor
        result = await supervisor.plan_single_city(request)
        
        # Sanitize output
        result = sanitize_output(result)
        
        processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
        
        return APIResponse(
            success=True,
            message="Travel plan created successfully",
            data=result,
            request_id=result.get("request_id"),
            processing_time_ms=processing_time,
        )
        
    except Exception as e:
        logger.error(f"Error planning trip: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create travel plan: {str(e)}"
        )


@app.post("/api/plan/multi-city", response_model=APIResponse, tags=["Planning"])
async def plan_multi_city(request: MultiCityTravelRequest):
    """
    Plan a multi-city trip using LangGraph workflow.
    
    This endpoint creates a complete multi-city itinerary including:
    - Optimized route between cities
    - Recommended duration per city
    - Flights between cities
    - Hotels in each city
    - Weather for each location
    - Activities per city
    - Combined packing list
    
    Example input:
    ```json
    {
        "cities": ["Bangkok", "Phuket", "Chiang Mai"],
        "start_date": "2025-12-15",
        "total_duration_days": 14,
        "interests": ["temples", "beaches", "culture"],
        "budget": 3000
    }
    ```
    """
    start_time = datetime.now()
    
    # Rate limiting
    is_allowed, error = rate_limiter.check_rate_limit("global", "plan")
    if not is_allowed:
        raise HTTPException(status_code=429, detail=error)
    
    # Validate request
    is_valid, error, _ = validate_request(request.model_dump(), "multi_city")
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    
    try:
        # Use LangGraph planning orchestrator
        result = await planning_orchestrator.execute(
            cities=request.cities,
            start_date=request.start_date,
            total_days=request.total_duration_days,
            budget=request.budget or 0,
            interests=request.interests or [],
            preferences={
                "flight_priority": getattr(request, 'flight_priority', 'price'),
                "hotel_type": getattr(request, 'hotel_type', 'mixed'),
                "traveler_type": "standard",
            }
        )
        
        # Sanitize output
        if result.get("data"):
            result["data"] = sanitize_output(result["data"])
        
        processing_time = int((datetime.now() - start_time).total_seconds() * 1000)
        
        if result.get("status") == "error":
            raise HTTPException(
                status_code=500,
                detail=f"Planning failed: {result.get('errors', ['Unknown error'])}"
            )
        
        return APIResponse(
            success=True,
            message="Multi-city itinerary created successfully",
            data=result.get("data"),
            request_id=result.get("request_id"),
            processing_time_ms=processing_time,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error planning multi-city trip: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create multi-city itinerary: {str(e)}"
        )


# ============== Weather Endpoint ==============

@app.get("/api/weather/{city}", response_model=APIResponse, tags=["Weather"])
async def get_weather(city: str):
    """
    Get weather information for a city.
    
    Returns current weather and 5-day forecast, plus:
    - Packing recommendations
    - Activity suitability scores
    - Weather warnings
    """
    try:
        from tools.openweather import OpenWeatherClient
        
        weather_tool = OpenWeatherClient()
        result = await weather_tool.get_city_weather(city)
        
        return APIResponse(
            success=True,
            message=f"Weather data for {city}",
            data=result,
        )
        
    except Exception as e:
        logger.error(f"Error getting weather: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get weather: {str(e)}"
        )


# ============== Multi-City Utility Endpoints ==============

@app.get("/api/multi-city/estimate-durations", response_model=APIResponse, tags=["Multi-City"])
async def estimate_durations(
    cities: str = Query(..., description="Comma-separated city names"),
    total_days: int = Query(14, description="Total trip duration in days"),
    interests: Optional[str] = Query(None, description="Comma-separated interests")
):
    """
    Estimate recommended duration for each city.
    
    Example: `/api/multi-city/estimate-durations?cities=Bangkok,Phuket,Chiang Mai&total_days=14`
    
    Returns:
    ```json
    {
        "data": {
            "Bangkok": 4,
            "Phuket": 3,
            "Chiang Mai": 3
        }
    }
    ```
    """
    try:
        city_list = [c.strip() for c in cities.split(",") if c.strip()]
        interest_list = [i.strip() for i in interests.split(",")] if interests else []
        
        if not city_list:
            raise HTTPException(status_code=400, detail="No cities provided")
        
        durations = route_optimizer.estimate_durations(
            cities=city_list,
            total_days=total_days,
            interests=interest_list
        )
        
        return APIResponse(
            success=True,
            message=f"Duration estimates for {len(city_list)} cities",
            data={
                "durations": durations,
                "total_days": total_days,
                "cities": city_list,
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error estimating durations: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to estimate durations: {str(e)}"
        )


@app.get("/api/multi-city/optimal-route", response_model=APIResponse, tags=["Multi-City"])
async def get_optimal_route(
    cities: str = Query(..., description="Comma-separated city names"),
    start_city: Optional[str] = Query(None, description="Fixed starting city")
):
    """
    Get optimal route order for visiting cities.
    
    Example: `/api/multi-city/optimal-route?cities=Bangkok,Phuket,Chiang Mai&start_city=Bangkok`
    
    Returns:
    ```json
    {
        "data": {
            "optimized_order": ["Bangkok", "Phuket", "Chiang Mai"],
            "total_distance_km": 1500
        }
    }
    ```
    """
    try:
        city_list = [c.strip() for c in cities.split(",") if c.strip()]
        
        if not city_list:
            raise HTTPException(status_code=400, detail="No cities provided")
        
        if len(city_list) < 2:
            return APIResponse(
                success=True,
                message="Only one city provided, no optimization needed",
                data={
                    "optimized_order": city_list,
                    "total_distance_km": 0,
                }
            )
        
        route_info = route_optimizer.get_route_info(city_list)
        
        # If start city specified, re-optimize
        if start_city and start_city.strip():
            optimized = route_optimizer.optimize(
                city_list, 
                start_city=start_city.strip()
            )
            route_info["optimized_order"] = optimized
        
        return APIResponse(
            success=True,
            message=f"Optimal route for {len(city_list)} cities",
            data=route_info
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error optimizing route: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to optimize route: {str(e)}"
        )


@app.get("/api/multi-city/distances", response_model=APIResponse, tags=["Multi-City"])
async def get_city_distances(
    cities: str = Query(..., description="Comma-separated city names")
):
    """
    Get distances between all city pairs.
    
    Example: `/api/multi-city/distances?cities=Bangkok,Phuket,Chiang Mai`
    """
    try:
        city_list = [c.strip() for c in cities.split(",") if c.strip()]
        
        if len(city_list) < 2:
            raise HTTPException(status_code=400, detail="Need at least 2 cities")
        
        distances = route_optimizer.calculate_distances(city_list)
        
        # Format for response
        formatted = {}
        for (city1, city2), dist in distances.items():
            if city1 not in formatted:
                formatted[city1] = {}
            formatted[city1][city2] = dist
        
        return APIResponse(
            success=True,
            message=f"Distances between {len(city_list)} cities",
            data={
                "cities": city_list,
                "distances": formatted,
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error calculating distances: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to calculate distances: {str(e)}"
        )


# ============== Search Endpoints ==============

@app.get("/api/search/flights", response_model=APIResponse, tags=["Search"])
async def search_flights(
    origin: str = Query(..., description="Origin city or IATA code"),
    destination: str = Query(..., description="Destination city or IATA code"),
    departure_date: str = Query(..., description="Departure date (YYYY-MM-DD)"),
    return_date: Optional[str] = Query(None, description="Return date (YYYY-MM-DD)")
):
    """
    Search for flights.
    
    Searches both Aviasales and Skyscanner for the best options.
    """
    try:
        from agents.base import AgentContext
        
        agent = FlightSearchAgent()
        context = AgentContext(
            request_id=f"flight_search_{datetime.now().timestamp()}",
            user_query=f"Flights from {origin} to {destination}",
            parameters={
                "origin": origin,
                "destination": destination,
                "departure_date": departure_date,
                "return_date": return_date,
            }
        )
        
        result = await agent.process(context)
        
        return APIResponse(
            success=True,
            message=f"Found {len(result.get('flights', []))} flights",
            data=result,
        )
        
    except Exception as e:
        logger.error(f"Error searching flights: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to search flights: {str(e)}"
        )


@app.get("/api/search/hotels", response_model=APIResponse, tags=["Search"])
async def search_hotels(
    location: str = Query(..., description="City or location"),
    check_in: str = Query(..., description="Check-in date (YYYY-MM-DD)"),
    check_out: str = Query(..., description="Check-out date (YYYY-MM-DD)"),
    guests: int = Query(2, description="Number of guests"),
    hotel_type: str = Query("mixed", description="Type: mixed, airbnb, or booking")
):
    """
    Search for hotels and accommodation.
    
    Searches both Airbnb and Booking.com for the best options.
    """
    try:
        from agents.base import AgentContext
        
        agent = AccommodationAgent()
        context = AgentContext(
            request_id=f"hotel_search_{datetime.now().timestamp()}",
            user_query=f"Hotels in {location}",
            parameters={
                "location": location,
                "checkin": check_in,
                "checkout": check_out,
                "adults": guests,
                "hotel_type": hotel_type,
            }
        )
        
        result = await agent.process(context)
        
        return APIResponse(
            success=True,
            message=f"Found {len(result.get('accommodation', []))} options",
            data=result,
        )
        
    except Exception as e:
        logger.error(f"Error searching hotels: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to search hotels: {str(e)}"
        )


# ============== Utility Endpoints ==============

@app.get("/api/agents", tags=["System"])
async def list_agents():
    """List all registered agents."""
    if orchestrator:
        return {
            "agents": orchestrator.list_agents(),
            "count": len(orchestrator.list_agents()),
        }
    return {"agents": [], "count": 0}


@app.get("/api/tools", tags=["System"])
async def list_tools():
    """List all available tools."""
    from tools.tool_registry import tool_registry
    
    return {
        "tools": tool_registry.list_tools(),
        "categories": tool_registry.list_categories(),
    }


@app.get("/api/cities", tags=["System"])
async def list_supported_cities():
    """List cities with pre-defined coordinates (faster route optimization)."""
    from utils.route_optimizer import CITY_COORDINATES, RECOMMENDED_DURATIONS
    
    cities = []
    for city in sorted(CITY_COORDINATES.keys()):
        cities.append({
            "name": city.title(),
            "recommended_days": RECOMMENDED_DURATIONS.get(city, 3),
            "coordinates": CITY_COORDINATES[city],
        })
    
    return {
        "cities": cities,
        "count": len(cities),
    }


# ============== Run Application ==============

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.BACKEND_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
