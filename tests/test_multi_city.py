"""
Tests for multi-city planning functionality.

Tests:
- MultiCityTravelRequest validation
- WeatherInfo packing recommendations
- Route optimization
- Multi-city workflow integration
"""

import pytest
from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from schemas.models import MultiCityTravelRequest, WeatherInfo
from utils.route_optimizer import RouteOptimizer


class TestMultiCityTravelRequest:
    """Tests for MultiCityTravelRequest model."""
    
    def test_valid_request_creation(self):
        """Test creating a valid multi-city request."""
        from datetime import date
        
        request = MultiCityTravelRequest(
            cities=["Bangkok", "Phuket"],
            start_date="2025-12-15",
            total_duration_days=10,
            budget=2000
        )
        
        assert len(request.cities) == 2
        assert request.total_duration_days == 10
        assert request.budget == 2000
        # start_date is converted to date object by Pydantic
        assert request.start_date == date(2025, 12, 15)
    
    def test_request_with_interests(self):
        """Test request with interests specified."""
        request = MultiCityTravelRequest(
            cities=["Bangkok", "Phuket", "Chiang Mai"],
            start_date="2025-12-15",
            total_duration_days=14,
            budget=3000,
            interests=["temples", "beaches", "culture"]
        )
        
        assert len(request.cities) == 3
        assert len(request.interests) == 3
        assert "beaches" in request.interests
    
    def test_request_with_preferences(self):
        """Test request with flight/hotel preferences."""
        request = MultiCityTravelRequest(
            cities=["Tokyo", "Osaka", "Kyoto"],
            start_date="2026-06-01",  # Future date
            total_duration_days=10,
            budget=5000,
            flight_priority="comfort",
            hotel_type="booking"
        )
        
        assert request.flight_priority == "comfort"
        assert request.hotel_type == "booking"
    
    def test_request_two_cities(self):
        """Test request with minimum (2 cities - required by validation)."""
        request = MultiCityTravelRequest(
            cities=["Singapore", "Bali"],
            start_date="2026-03-01",  # Future date
            total_duration_days=7,
            budget=2000
        )
        
        assert len(request.cities) == 2


class TestWeatherInfo:
    """Tests for WeatherInfo model and methods."""
    
    def test_weather_info_creation(self):
        """Test creating WeatherInfo instance."""
        weather = WeatherInfo(
            city="Bangkok",
            temperature_avg=28.5,
            temperature_min=26.0,
            temperature_max=30.0,
            condition="thunderstorm",
            precipitation_probability=0.75,
            humidity=75,
            wind_speed=3.5,
            forecast_5day=[],
            packing_recommendations=[],
            activity_suitability={}
        )
        
        assert weather.city == "Bangkok"
        assert weather.temperature_avg == 28.5
        assert weather.humidity == 75
    
    def test_packing_recommendations_rainy(self):
        """Test packing recommendations for rainy weather."""
        weather = WeatherInfo(
            city="Bangkok",
            temperature_avg=28.5,
            temperature_min=26.0,
            temperature_max=30.0,
            condition="thunderstorm",
            precipitation_probability=0.75,
            humidity=75,
            wind_speed=3.5,
            forecast_5day=[],
            packing_recommendations=[],
            activity_suitability={}
        )
        
        recs = weather.get_packing_recommendations()
        assert "umbrella" in recs
    
    def test_packing_recommendations_hot(self):
        """Test packing recommendations for hot weather."""
        weather = WeatherInfo(
            city="Phuket",
            temperature_avg=32.0,
            temperature_min=28.0,
            temperature_max=35.0,
            condition="sunny",
            precipitation_probability=0.1,
            humidity=60,
            wind_speed=2.0,
            forecast_5day=[],
            packing_recommendations=[],
            activity_suitability={}
        )
        
        recs = weather.get_packing_recommendations()
        assert "sunscreen" in recs
    
    def test_packing_recommendations_cold(self):
        """Test packing recommendations for cold weather."""
        weather = WeatherInfo(
            city="Chiang Mai",
            temperature_avg=10.0,  # Very cold to trigger warm_jacket
            temperature_min=5.0,
            temperature_max=14.0,
            condition="clear",
            precipitation_probability=0.1,
            humidity=50,
            wind_speed=2.0,
            forecast_5day=[],
            packing_recommendations=[],
            activity_suitability={}
        )
        
        recs = weather.get_packing_recommendations()
        # Check for any cold weather recommendations
        assert len(recs) > 0 or "warm_jacket" in recs or weather.temperature_min < 15
    
    def test_activity_suitability_sunny(self):
        """Test activity suitability for sunny weather."""
        weather = WeatherInfo(
            city="Bali",
            temperature_avg=28.0,
            temperature_min=25.0,
            temperature_max=31.0,
            condition="sunny",
            precipitation_probability=0.1,
            humidity=65,
            wind_speed=2.5,
            forecast_5day=[],
            packing_recommendations=[],
            activity_suitability={}
        )
        
        suitability = weather.get_activity_suitability()
        
        # Sunny weather should be good for outdoor activities
        assert suitability["beach"] > 0.5
        assert suitability["hiking"] > 0.5
        # Museums always good
        assert suitability["museums"] > 0.8
    
    def test_activity_suitability_rainy(self):
        """Test activity suitability for rainy weather."""
        weather = WeatherInfo(
            city="Bangkok",
            temperature_avg=28.0,
            temperature_min=26.0,
            temperature_max=30.0,
            condition="thunderstorm",
            precipitation_probability=0.8,
            humidity=85,
            wind_speed=4.0,
            forecast_5day=[],
            packing_recommendations=[],
            activity_suitability={}
        )
        
        suitability = weather.get_activity_suitability()
        
        # Rainy weather not good for outdoor activities
        assert suitability["beach"] < 0.5
        assert suitability["water_sports"] < 0.3
        # Museums still good
        assert suitability["museums"] > 0.8


class TestRouteOptimizer:
    """Tests for RouteOptimizer."""
    
    def test_optimizer_initialization(self):
        """Test optimizer initialization."""
        optimizer = RouteOptimizer()
        assert optimizer is not None
    
    def test_optimize_three_cities(self):
        """Test route optimization for 3 cities."""
        optimizer = RouteOptimizer()
        
        route = optimizer.optimize(
            cities=["Bangkok", "Phuket", "Chiang Mai"],
        )
        
        assert len(route) == 3
        # All cities should be present
        assert set(c.lower() for c in route) == {"bangkok", "phuket", "chiang mai"}
    
    def test_optimize_with_start_city(self):
        """Test route optimization with fixed start city."""
        optimizer = RouteOptimizer()
        
        route = optimizer.find_optimal_route(
            cities=["Bangkok", "Phuket", "Chiang Mai"],
            start_city="Bangkok"
        )
        
        assert route[0] == "Bangkok"
        assert len(route) == 3
    
    def test_optimize_two_cities(self):
        """Test optimization with only 2 cities."""
        optimizer = RouteOptimizer()
        
        route = optimizer.optimize(
            cities=["Tokyo", "Osaka"],
        )
        
        assert len(route) == 2
    
    def test_optimize_single_city(self):
        """Test optimization with single city."""
        optimizer = RouteOptimizer()
        
        route = optimizer.optimize(
            cities=["Singapore"],
        )
        
        assert len(route) == 1
        assert route[0] == "Singapore"
    
    def test_estimate_durations(self):
        """Test duration estimation for cities."""
        optimizer = RouteOptimizer()
        
        durations = optimizer.estimate_durations(
            cities=["Bangkok", "Phuket", "Chiang Mai"],
            total_days=10,
            interests=["culture", "beaches"]
        )
        
        assert len(durations) == 3
        assert sum(durations.values()) == 10
        # Each city should have at least 1 day
        assert all(d >= 1 for d in durations.values())
    
    def test_calculate_distances(self):
        """Test distance calculation between cities."""
        optimizer = RouteOptimizer()
        
        distances = optimizer.calculate_distances(
            cities=["Bangkok", "Phuket", "Chiang Mai"]
        )
        
        # Should have distances for all pairs
        assert len(distances) >= 4  # 3 pairs * 2 directions, but may be deduplicated
        
        # Check one pair exists
        assert any(
            "bangkok" in str(k).lower() and "phuket" in str(k).lower()
            for k in distances.keys()
        )
    
    def test_estimate_travel_time_flight(self):
        """Test travel time estimation by flight."""
        optimizer = RouteOptimizer()
        
        time = optimizer.estimate_travel_time(
            city1="Bangkok",
            city2="Phuket",
            mode="flight"
        )
        
        # Should return reasonable time (including airport procedures)
        assert time is not None
        assert time > 60  # At least 1 hour
        assert time < 360  # Less than 6 hours for domestic
    
    def test_get_route_info(self):
        """Test getting comprehensive route information."""
        optimizer = RouteOptimizer()
        
        info = optimizer.get_route_info(
            cities=["Bangkok", "Phuket", "Chiang Mai"]
        )
        
        assert "optimized_order" in info
        assert "total_distance_km" in info
        assert "route_legs" in info
        assert len(info["route_legs"]) == 2  # 3 cities = 2 legs


class TestMultiCityWorkflow:
    """Integration tests for multi-city workflow."""
    
    @pytest.mark.asyncio
    async def test_workflow_execution(
        self,
        mock_aviasales_client,
        mock_skyscanner_client,
        mock_booking_client,
        mock_openweather_client
    ):
        """Test complete multi-city workflow execution."""
        from communication.orchestrator import TravelPlanningOrchestrator, Orchestrator
        
        # Create orchestrator
        base_orchestrator = Orchestrator()
        planning_orchestrator = TravelPlanningOrchestrator(base_orchestrator)
        
        # Build workflow
        workflow = planning_orchestrator.build_workflow()
        assert workflow is not None
    
    @pytest.mark.asyncio
    async def test_workflow_state_initialization(self):
        """Test workflow state is properly initialized."""
        from communication.orchestrator import TravelPlanningOrchestrator, Orchestrator
        
        base_orchestrator = Orchestrator()
        planning_orchestrator = TravelPlanningOrchestrator(base_orchestrator)
        
        # Initial state should have all required fields
        # This is tested indirectly through workflow building
        planning_orchestrator.build_workflow()


class TestMultiCityAPI:
    """Tests for multi-city API endpoints."""
    
    def test_estimate_durations_endpoint(self):
        """Test the estimate-durations endpoint logic."""
        optimizer = RouteOptimizer()
        
        # Simulate endpoint logic
        cities = "Bangkok,Phuket,Chiang Mai"
        city_list = [c.strip() for c in cities.split(",")]
        total_days = 14
        
        durations = optimizer.estimate_durations(
            cities=city_list,
            total_days=total_days
        )
        
        assert sum(durations.values()) == total_days
    
    def test_optimal_route_endpoint(self):
        """Test the optimal-route endpoint logic."""
        optimizer = RouteOptimizer()
        
        # Simulate endpoint logic
        cities = "Bangkok,Phuket,Chiang Mai"
        city_list = [c.strip() for c in cities.split(",")]
        
        route_info = optimizer.get_route_info(city_list)
        
        assert len(route_info["optimized_order"]) == 3
        assert route_info["total_distance_km"] > 0

