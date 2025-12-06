"""
Pytest configuration and fixtures.

Contains fixtures for:
- Request models
- Mock clients for all tools
- Memory instances
- Agent fixtures
"""

import pytest
from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock

from schemas.models import TravelRequest, MultiCityTravelRequest, WeatherInfo


# ============== Request Fixtures ==============

@pytest.fixture
def sample_travel_request():
    """Create a sample single-destination travel request."""
    return TravelRequest(
        destination="Bangkok",
        origin="Singapore",
        departure_date=date.today() + timedelta(days=30),
        return_date=date.today() + timedelta(days=37),
        guests=2,
        budget=2000,
        interests=["culture", "food"]
    )


@pytest.fixture
def sample_multi_city_request():
    """Create a sample multi-city travel request."""
    return MultiCityTravelRequest(
        cities=["Bangkok", "Phuket", "Chiang Mai"],
        start_date=(date.today() + timedelta(days=30)).strftime("%Y-%m-%d"),
        total_duration_days=14,
        budget=3000,
        interests=["temples", "beaches", "culture"]
    )


@pytest.fixture
def multi_city_request():
    """Sample multi-city request (alias)."""
    return MultiCityTravelRequest(
        cities=["Bangkok", "Phuket"],
        start_date="2025-12-15",
        total_duration_days=7,
        budget=2000,
        interests=["beaches", "culture"]
    )


# ============== Weather Fixtures ==============

@pytest.fixture
def sample_weather_info():
    """Create sample weather info."""
    return WeatherInfo(
        city="Bangkok",
        temperature_avg=28.5,
        temperature_min=26.0,
        temperature_max=30.0,
        condition="thunderstorm",
        precipitation_probability=0.75,
        humidity=75,
        wind_speed=3.5,
        forecast_5day=[
            {"date": "2025-12-15", "temp": 28, "condition": "rainy"},
            {"date": "2025-12-16", "temp": 29, "condition": "cloudy"},
        ],
        packing_recommendations=["umbrella", "waterproof_bag"],
        activity_suitability={"hiking": 0.2, "beach": 0.1, "museums": 0.9}
    )


# ============== Mock Client Fixtures ==============

@pytest.fixture
def mock_aviasales_client():
    """Mock Aviasales client."""
    client = AsyncMock()
    client.search_flights = AsyncMock(return_value=[
        {
            "origin": "SVO",
            "destination": "BKK",
            "airline": "Aeroflot",
            "flight_number": "SU270",
            "price": 450,
            "currency": "USD",
            "duration": "10h 30m",
            "stops": 0,
            "departure_time": "14:30",
            "arrival_time": "05:00+1",
            "source": "aviasales",
            "booking_url": "https://aviasales.com/booking"
        }
    ])
    return client


@pytest.fixture
def mock_skyscanner_client():
    """Mock Skyscanner client."""
    client = AsyncMock()
    client.search_flights = AsyncMock(return_value=[
        {
            "origin": "SVO",
            "destination": "BKK",
            "airline": "Thai Airways",
            "flight_number": "TG975",
            "price": 520,
            "currency": "USD",
            "duration": "12h 15m",
            "stops": 1,
            "departure_time": "08:45",
            "arrival_time": "23:00",
            "source": "skyscanner",
            "booking_url": "https://skyscanner.com/booking"
        }
    ])
    return client


@pytest.fixture
def mock_airbnb_client():
    """Mock Airbnb client."""
    client = AsyncMock()
    client.search_listings = AsyncMock(return_value=[
        {
            "name": "Cozy Studio in Sukhumvit",
            "price_per_night": 45,
            "currency": "USD",
            "rating": 4.8,
            "review_count": 120,
            "type": "apartment",
            "amenities": ["WiFi", "Kitchen", "AC", "Pool"],
            "source": "airbnb",
            "url": "https://airbnb.com/listing/123"
        }
    ])
    return client


@pytest.fixture
def mock_booking_client():
    """Mock Booking.com client."""
    client = AsyncMock()
    client.search_hotels = AsyncMock(return_value=[
        {
            "name": "Grand Hyatt Bangkok",
            "price_per_night": 250,
            "currency": "USD",
            "rating": 4.9,
            "review_count": 500,
            "stars": 5,
            "type": "hotel",
            "amenities": ["WiFi", "Pool", "Spa", "Gym", "Restaurant"],
            "source": "booking",
            "url": "https://booking.com/hotel/123"
        }
    ])
    return client


@pytest.fixture
def mock_openweather_client():
    """Mock OpenWeather client."""
    client = AsyncMock()
    client.get_city_weather = AsyncMock(return_value={
        "city": "Bangkok",
        "country": "TH",
        "temperature_avg": 28.5,
        "temperature_min": 26.0,
        "temperature_max": 30.0,
        "condition": "thunderstorm",
        "description": "light rain",
        "precipitation_probability": 0.75,
        "humidity": 75,
        "wind_speed": 3.5,
        "forecast_5day": [
            {"date": "2025-12-15", "temp": 28, "condition": "rainy", "pop": 0.8},
            {"date": "2025-12-16", "temp": 29, "condition": "cloudy", "pop": 0.3},
        ],
        "packing_recommendations": ["umbrella", "waterproof_bag"],
        "activity_suitability": {"hiking": 0.2, "beach": 0.1, "museums": 0.9}
    })
    client.get_cities_weather = AsyncMock(return_value={
        "Bangkok": {
            "city": "Bangkok",
            "temperature_avg": 28.5,
            "condition": "thunderstorm"
        },
        "Phuket": {
            "city": "Phuket",
            "temperature_avg": 30.0,
            "condition": "sunny"
        }
    })
    return client


@pytest.fixture
def mock_tavily_client():
    """Mock Tavily client."""
    client = AsyncMock()
    client.search = AsyncMock(return_value={
        "query": "things to do in Bangkok",
        "results": [
            {
                "title": "Top 10 Things to Do in Bangkok",
                "url": "https://example.com/bangkok",
                "content": "Visit the Grand Palace, explore Wat Pho...",
                "score": 0.95
            }
        ],
        "answer": "Bangkok offers many attractions including temples, markets, and cuisine."
    })
    client.search_travel_safety = AsyncMock(return_value={
        "query": "Thailand travel safety",
        "results": [
            {
                "title": "Thailand Travel Advisory",
                "content": "Exercise normal precautions when traveling to Thailand."
            }
        ]
    })
    return client


# ============== Mock Tool Results ==============

@pytest.fixture
def mock_flight_results():
    """Create mock flight search results."""
    return [
        {
            "source": "aviasales",
            "origin": "SIN",
            "destination": "BKK",
            "airline": "Thai Airways",
            "price": 150,
            "currency": "USD",
            "duration": "2h 15m",
            "stops": 0,
        },
        {
            "source": "skyscanner",
            "origin": "SIN",
            "destination": "BKK",
            "airline": "Singapore Airlines",
            "price": 180,
            "currency": "USD",
            "duration": "2h 10m",
            "stops": 0,
        }
    ]


@pytest.fixture
def mock_hotel_results():
    """Create mock hotel search results."""
    return [
        {
            "source": "airbnb",
            "name": "Cozy Studio in Sukhumvit",
            "type": "apartment",
            "price_per_night": 45,
            "currency": "USD",
            "rating": 4.8,
            "review_count": 120,
        },
        {
            "source": "booking",
            "name": "Grand Hyatt Bangkok",
            "type": "hotel",
            "price_per_night": 150,
            "currency": "USD",
            "rating": 4.9,
            "review_count": 500,
            "stars": 5,
        }
    ]


@pytest.fixture
def mock_weather_data():
    """Create mock weather data."""
    return {
        "city": "Bangkok",
        "country": "TH",
        "temperature_avg": 28.5,
        "temperature_min": 26.0,
        "temperature_max": 30.0,
        "condition": "thunderstorm",
        "precipitation_probability": 0.75,
        "humidity": 75,
        "wind_speed": 3.5,
        "forecast_5day": [
            {"date": "2025-12-15", "temp": 28, "condition": "rainy"},
            {"date": "2025-12-16", "temp": 29, "condition": "cloudy"},
        ]
    }


# ============== Mock LLM Fixture ==============

@pytest.fixture
def mock_llm():
    """Create a mock LLM."""
    mock = AsyncMock()
    mock.ainvoke.return_value = MagicMock(
        content='{"agents": ["flight_search", "accommodation"], "cities": ["Bangkok"]}'
    )
    return mock


# ============== Agent Fixtures ==============

@pytest.fixture
def mock_orchestrator():
    """Create a mock orchestrator."""
    mock = MagicMock()
    mock.process_request = AsyncMock(return_value={
        "status": "success",
        "request_id": "test_123",
        "result": {"plan": {}}
    })
    mock.list_agents.return_value = [
        "supervisor", "flight_search", "accommodation",
        "weather_advisor", "itinerary_planner", "safety_advisor"
    ]
    return mock


# ============== Memory Fixtures ==============

@pytest.fixture
def shared_memory():
    """Create a shared memory instance."""
    from memory.shared_memory import SharedMemory
    return SharedMemory()


@pytest.fixture
def short_term_memory():
    """Create a short-term memory instance."""
    from memory.short_term import ShortTermMemory
    return ShortTermMemory()


# ============== Route Optimizer Fixture ==============

@pytest.fixture
def route_optimizer():
    """Create a route optimizer instance."""
    from utils.route_optimizer import RouteOptimizer
    return RouteOptimizer()


# ============== Test Data Fixtures ==============

@pytest.fixture
def thailand_cities():
    """Sample Thailand cities for testing."""
    return ["Bangkok", "Phuket", "Chiang Mai", "Krabi"]


@pytest.fixture
def japan_cities():
    """Sample Japan cities for testing."""
    return ["Tokyo", "Osaka", "Kyoto", "Nagoya"]


@pytest.fixture
def europe_cities():
    """Sample Europe cities for testing."""
    return ["Paris", "London", "Amsterdam", "Berlin"]
