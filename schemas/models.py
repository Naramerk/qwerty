"""
Pydantic models for request/response validation.

Contains all data models used in the Travel Planner system.
Updated with multi-city support v2.1
"""

from typing import Any, Dict, List, Optional, Union
from datetime import date, datetime
from pydantic import BaseModel, Field, field_validator, model_validator
from decimal import Decimal

from .enums import TravelerType, AccommodationType, CabinClass, TripType


# ============== Base Result Models ==============

class Flight(BaseModel):
    """Flight information."""
    airline: str
    flight_number: Optional[str] = None
    price: float
    currency: str = "USD"
    duration: str  # "2h 15m" format
    duration_minutes: int = 0
    stops: int = 0
    departure_time: str
    arrival_time: str
    origin: str
    destination: str
    source: str  # "aviasales" | "skyscanner"
    booking_url: Optional[str] = None
    
    @field_validator("price")
    @classmethod
    def validate_price(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Price cannot be negative")
        return round(v, 2)


class Hotel(BaseModel):
    """Hotel/accommodation information."""
    name: str
    price_per_night: float
    total_price: Optional[float] = None
    currency: str = "USD"
    rating: float = Field(default=0, ge=0, le=10)
    review_count: int = 0
    stars: Optional[int] = Field(None, ge=1, le=5)
    amenities: List[str] = Field(default_factory=list)
    address: Optional[str] = None
    city: str = ""
    type: str = "hotel"  # hotel, apartment, villa, hostel
    source: str  # "airbnb" | "booking"
    booking_url: Optional[str] = None
    image_url: Optional[str] = None
    bedrooms: int = 1
    bathrooms: int = 1
    max_guests: int = 2
    
    @field_validator("price_per_night")
    @classmethod
    def validate_price(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Price cannot be negative")
        return round(v, 2)


class Activity(BaseModel):
    """Activity/attraction information."""
    name: str
    type: str  # museum, temple, beach, nature, food, etc.
    category: str = ""
    description: Optional[str] = None
    rating: float = Field(default=0, ge=0, le=5)
    review_count: int = 0
    address: Optional[str] = None
    price_range: Optional[str] = None  # "$", "$$", "$$$"
    estimated_cost: Optional[float] = None
    duration: Optional[str] = None  # "2-3 hours"
    weather_suitability: float = Field(default=1.0, ge=0, le=1)  # 0-1 based on weather
    url: Optional[str] = None
    image_url: Optional[str] = None
    opening_hours: Optional[str] = None
    best_time: Optional[str] = None  # "morning", "afternoon", "evening"


# ============== Weather Models ==============

class WeatherInfo(BaseModel):
    """Weather information for a location with smart recommendations."""
    
    city: str
    country: Optional[str] = None
    
    # Current/average temperatures
    temperature_avg: float = Field(..., description="Average temperature in Celsius")
    temperature_min: float = Field(default=0, description="Minimum temperature")
    temperature_max: float = Field(default=0, description="Maximum temperature")
    feels_like: Optional[float] = None
    
    # Conditions
    condition: str  # "sunny", "cloudy", "rainy", "stormy", etc.
    description: str = ""
    icon: Optional[str] = None
    
    # Details
    humidity: int = Field(default=50, ge=0, le=100)
    precipitation_probability: float = Field(default=0, ge=0, le=1)  # 0-1
    wind_speed: float = Field(default=0, ge=0)  # m/s
    
    # Forecast
    forecast_5day: List[Dict[str, Any]] = Field(default_factory=list)
    
    # AI-generated recommendations
    packing_recommendations: List[str] = Field(default_factory=list)
    activity_suitability: Dict[str, float] = Field(default_factory=dict)
    
    @field_validator("temperature_avg")
    @classmethod
    def validate_temp(cls, v: float) -> float:
        if v < -50 or v > 60:
            raise ValueError("Temperature out of reasonable range (-50 to 60°C)")
        return round(v, 1)
    
    @field_validator("humidity")
    @classmethod
    def validate_humidity(cls, v: int) -> int:
        if not 0 <= v <= 100:
            raise ValueError("Humidity must be 0-100")
        return v
    
    @field_validator("precipitation_probability")
    @classmethod
    def validate_precipitation(cls, v: float) -> float:
        if not 0 <= v <= 1:
            raise ValueError("Precipitation probability must be 0-1")
        return round(v, 2)
    
    def get_packing_recommendations(self) -> List[str]:
        """Generate packing list based on weather conditions."""
        recs = []
        
        # Rain gear
        if self.precipitation_probability > 0.6:
            recs.append("umbrella")
            recs.append("waterproof_jacket")
        elif self.precipitation_probability > 0.3:
            recs.append("compact_umbrella")
        
        # Sun protection
        if self.temperature_max > 25 and "sun" in self.condition.lower():
            recs.append("sunscreen")
            recs.append("sunglasses")
            recs.append("hat")
        
        # Cold weather
        if self.temperature_min < 10:
            recs.append("warm_jacket")
        if self.temperature_min < 5:
            recs.append("thermal_underwear")
            recs.append("gloves")
        
        # Hot weather
        if self.temperature_max > 30:
            recs.append("light_breathable_clothing")
            recs.append("water_bottle")
        if self.temperature_max > 35:
            recs.append("cooling_towel")
        
        # Wind
        if self.wind_speed > 10:
            recs.append("windproof_jacket")
        
        # Humidity
        if self.humidity > 80:
            recs.append("moisture_wicking_clothes")
        
        return list(set(recs))
    
    def get_activity_suitability(self) -> Dict[str, float]:
        """Score activities by weather suitability (0-1)."""
        condition_lower = self.condition.lower()
        
        suitability = {
            "hiking": 0.5,
            "beach": 0.5,
            "museums": 0.9,  # Indoor - always good
            "temples": 0.7,
            "water_sports": 0.5,
            "shopping": 0.9,  # Indoor - always good
            "photography": 0.6,
            "food_tours": 0.7,
            "city_walks": 0.6,
            "nightlife": 0.9,  # Indoor - always good
        }
        
        # Adjust based on conditions
        is_sunny = "sun" in condition_lower or "clear" in condition_lower
        is_rainy = "rain" in condition_lower or "storm" in condition_lower
        is_cloudy = "cloud" in condition_lower
        
        if is_sunny and self.precipitation_probability < 0.2:
            suitability["hiking"] = 0.9 if self.temperature_max < 35 else 0.6
            suitability["beach"] = 0.95 if self.temperature_avg > 25 else 0.7
            suitability["photography"] = 0.9
            suitability["city_walks"] = 0.8 if self.temperature_max < 35 else 0.5
            suitability["water_sports"] = 0.85
        
        if is_rainy or self.precipitation_probability > 0.6:
            suitability["hiking"] = 0.2
            suitability["beach"] = 0.1
            suitability["water_sports"] = 0.1
            suitability["photography"] = 0.3
            suitability["city_walks"] = 0.3
        
        if is_cloudy and self.precipitation_probability < 0.3:
            suitability["hiking"] = 0.7
            suitability["photography"] = 0.7  # Soft light good for photos
            suitability["city_walks"] = 0.8
        
        # Temperature adjustments
        if self.temperature_max > 35:
            suitability["temples"] = 0.4  # Too hot for outdoor temples
            suitability["hiking"] = min(suitability["hiking"], 0.3)
        
        if self.temperature_min < 15:
            suitability["beach"] = min(suitability["beach"], 0.3)
            suitability["water_sports"] = min(suitability["water_sports"], 0.3)
        
        return {k: round(v, 2) for k, v in suitability.items()}
    
    @model_validator(mode='after')
    def populate_recommendations(self) -> 'WeatherInfo':
        """Auto-populate recommendations if not provided."""
        if not self.packing_recommendations:
            self.packing_recommendations = self.get_packing_recommendations()
        if not self.activity_suitability:
            self.activity_suitability = self.get_activity_suitability()
        return self


# ============== Request Models ==============

class TravelRequest(BaseModel):
    """Single destination travel request."""
    
    destination: str = Field(..., min_length=2, description="Destination city")
    origin: Optional[str] = Field(None, description="Origin city (optional)")
    departure_date: date = Field(..., description="Departure date")
    return_date: Optional[date] = Field(None, description="Return date (optional for one-way)")
    
    guests: int = Field(default=1, ge=1, le=10, description="Number of travelers")
    rooms: int = Field(default=1, ge=1, le=5, description="Number of rooms")
    
    budget: Optional[float] = Field(None, ge=0, description="Total budget in USD")
    traveler_type: TravelerType = Field(default=TravelerType.STANDARD)
    cabin_class: CabinClass = Field(default=CabinClass.ECONOMY)
    
    interests: List[str] = Field(default_factory=list, description="Travel interests")
    
    include_flights: bool = Field(default=True)
    include_hotels: bool = Field(default=True)
    include_activities: bool = Field(default=True)
    
    @field_validator("departure_date")
    @classmethod
    def departure_not_in_past(cls, v: date) -> date:
        if v < date.today():
            raise ValueError("Departure date cannot be in the past")
        return v
    
    @field_validator("return_date")
    @classmethod
    def return_after_departure(cls, v: Optional[date], info) -> Optional[date]:
        if v is not None and "departure_date" in info.data:
            if v < info.data["departure_date"]:
                raise ValueError("Return date must be after departure date")
        return v


class MultiCityTravelRequest(BaseModel):
    """User request for multi-city trip."""
    
    cities: List[str] = Field(..., min_length=2, description="List of cities to visit")
    start_date: date = Field(..., description="Trip start date")
    total_duration_days: int = Field(..., ge=2, le=90, description="Total trip duration in days")
    
    # Travelers
    travelers: int = Field(default=1, ge=1, le=10, description="Number of travelers")
    
    # Budget
    budget: float = Field(default=3000, ge=0, description="Total budget in USD")
    budget_per_city: Optional[Dict[str, float]] = Field(
        None, 
        description="Override budget per city: {'Bangkok': 1000, 'Phuket': 800}"
    )
    
    # Preferences
    interests: List[str] = Field(default_factory=list, description="Travel interests")
    flight_priority: str = Field(
        default="price", 
        description="'price' | 'time' | 'comfort'"
    )
    hotel_type: str = Field(
        default="mixed",
        description="'airbnb' | 'booking' | 'mixed'"
    )
    traveler_type: TravelerType = Field(default=TravelerType.STANDARD)
    
    # Route options
    origin: Optional[str] = Field(None, description="Starting city (if different from first city)")
    return_to_origin: bool = Field(default=True, description="Return to origin at end")
    optimize_route: bool = Field(default=True, description="Optimize city order for efficiency")
    preferred_route_order: Optional[List[str]] = Field(
        None, 
        description="Force specific city order"
    )
    
    # Constraints
    max_travel_days: int = Field(default=14, ge=2, le=90, description="Max days including travel")
    flexible_dates: bool = Field(default=False, description="Allow ±2 days flexibility")
    min_days_per_city: int = Field(default=2, ge=1, description="Minimum days in each city")
    
    @field_validator("cities")
    @classmethod
    def at_least_two_cities(cls, v: List[str]) -> List[str]:
        if len(v) < 2:
            raise ValueError("At least 2 cities required for multi-city trip")
        if len(v) > 10:
            raise ValueError("Maximum 10 cities allowed")
        return v
    
    @field_validator("start_date")
    @classmethod
    def start_not_in_past(cls, v: date) -> date:
        if v < date.today():
            raise ValueError("Start date cannot be in the past")
        return v
    
    @field_validator("flight_priority")
    @classmethod
    def validate_flight_priority(cls, v: str) -> str:
        valid = ["price", "time", "comfort"]
        if v.lower() not in valid:
            raise ValueError(f"flight_priority must be one of: {valid}")
        return v.lower()
    
    @field_validator("hotel_type")
    @classmethod
    def validate_hotel_type(cls, v: str) -> str:
        valid = ["airbnb", "booking", "mixed"]
        if v.lower() not in valid:
            raise ValueError(f"hotel_type must be one of: {valid}")
        return v.lower()


# ============== City Stay Plan ==============

class CityStayPlan(BaseModel):
    """Plan for one city in multi-city trip."""
    
    city_name: str
    country: str = ""
    
    # Dates
    arrival_date: str  # YYYY-MM-DD
    departure_date: str  # YYYY-MM-DD
    duration_days_recommended: int = Field(default=3, ge=1)
    duration_days_actual: int = Field(default=3, ge=1)
    
    # Flights (to and from this city)
    flights_to_city: List[Flight] = Field(default_factory=list)
    flights_from_city: List[Flight] = Field(default_factory=list)
    
    # Accommodation
    hotels: List[Hotel] = Field(default_factory=list)
    selected_hotel: Optional[Hotel] = None
    
    # Activities
    activities: List[Activity] = Field(default_factory=list)
    daily_plans: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Weather
    weather: Optional[WeatherInfo] = None
    
    # Budget
    estimated_budget: float = 0
    budget_breakdown: Dict[str, float] = Field(default_factory=dict)
    
    # Meta
    order_in_trip: int = 0
    is_first_city: bool = False
    is_last_city: bool = False
    
    def calculate_budget_breakdown(self) -> Dict[str, float]:
        """Calculate budget breakdown for this city."""
        breakdown = {
            "flights": 0.0,
            "accommodation": 0.0,
            "activities": 0.0,
            "food": 0.0,
            "transport": 0.0,
            "misc": 0.0,
        }
        
        # Flights
        for flight in self.flights_to_city + self.flights_from_city:
            breakdown["flights"] += flight.price
        
        # Accommodation
        if self.selected_hotel:
            breakdown["accommodation"] = self.selected_hotel.price_per_night * self.duration_days_actual
        elif self.hotels:
            avg_price = sum(h.price_per_night for h in self.hotels[:3]) / min(3, len(self.hotels))
            breakdown["accommodation"] = avg_price * self.duration_days_actual
        
        # Activities (estimate)
        for activity in self.activities:
            if activity.estimated_cost:
                breakdown["activities"] += activity.estimated_cost
        
        # Food estimate (based on duration)
        breakdown["food"] = self.duration_days_actual * 30  # $30/day estimate
        
        # Local transport estimate
        breakdown["transport"] = self.duration_days_actual * 15  # $15/day estimate
        
        # Misc (10% buffer)
        subtotal = sum(breakdown.values())
        breakdown["misc"] = subtotal * 0.1
        
        self.budget_breakdown = {k: round(v, 2) for k, v in breakdown.items()}
        self.estimated_budget = round(sum(self.budget_breakdown.values()), 2)
        
        return self.budget_breakdown


# ============== Multi-City Travel Plan ==============

class MultiCityTravelPlan(BaseModel):
    """Complete multi-city travel plan."""
    
    # Request reference
    request: MultiCityTravelRequest
    
    # City plans
    city_plans: List[CityStayPlan] = Field(default_factory=list)
    
    # Cost summary
    total_flight_cost: float = 0
    total_hotel_cost: float = 0
    total_activity_cost: float = 0
    total_estimated_cost: float = 0
    
    # Route info
    route_optimization: str = ""  # "Logical order: Bangkok → Phuket → Chiang Mai"
    route_reasoning: str = ""
    
    # Recommendations
    recommendations: List[str] = Field(default_factory=list)
    packing_list: List[str] = Field(default_factory=list)
    
    # Meta
    created_at: datetime = Field(default_factory=datetime.now)
    request_id: str = ""
    status: str = "completed"
    
    def calculate_totals(self) -> None:
        """Calculate total costs from city plans."""
        self.total_flight_cost = 0
        self.total_hotel_cost = 0
        self.total_activity_cost = 0
        
        for city_plan in self.city_plans:
            city_plan.calculate_budget_breakdown()
            breakdown = city_plan.budget_breakdown
            
            self.total_flight_cost += breakdown.get("flights", 0)
            self.total_hotel_cost += breakdown.get("accommodation", 0)
            self.total_activity_cost += breakdown.get("activities", 0)
        
        self.total_estimated_cost = sum(cp.estimated_budget for cp in self.city_plans)
    
    def generate_packing_list(self) -> List[str]:
        """Generate combined packing list from all cities."""
        all_items = set()
        
        for city_plan in self.city_plans:
            if city_plan.weather:
                items = city_plan.weather.get_packing_recommendations()
                all_items.update(items)
        
        # Always include essentials
        essentials = [
            "passport",
            "phone_charger",
            "power_adapter",
            "medications",
            "travel_insurance_docs",
            "copies_of_documents",
        ]
        all_items.update(essentials)
        
        self.packing_list = sorted(list(all_items))
        return self.packing_list


# ============== Legacy Result Models (for compatibility) ==============

class FlightResult(BaseModel):
    """Flight search result (legacy compatibility)."""
    
    source: str = Field(..., description="Data source (aviasales, skyscanner)")
    origin: str
    destination: str
    airline: str
    flight_number: Optional[str] = None
    
    departure_time: str
    arrival_time: str
    duration: int = Field(..., description="Duration in minutes")
    
    price: float
    currency: str = "USD"
    stops: int = 0
    
    booking_url: Optional[str] = None
    expires_at: Optional[str] = None


class HotelResult(BaseModel):
    """Hotel/accommodation search result (legacy compatibility)."""
    
    source: str = Field(..., description="Data source (airbnb, booking)")
    name: str
    type: AccommodationType = AccommodationType.HOTEL
    
    address: Optional[str] = None
    city: str
    
    rating: float = Field(default=0, ge=0, le=10)
    reviews_count: int = 0
    stars: Optional[int] = Field(None, ge=1, le=5)
    
    price_per_night: float
    currency: str = "USD"
    
    amenities: List[str] = Field(default_factory=list)
    image_url: Optional[str] = None
    booking_url: Optional[str] = None
    
    bedrooms: int = 1
    bathrooms: int = 1
    max_guests: int = 2


class ActivityResult(BaseModel):
    """Activity/attraction result (legacy compatibility)."""
    
    name: str
    category: str
    description: Optional[str] = None
    
    address: Optional[str] = None
    rating: float = Field(default=0, ge=0, le=5)
    reviews_count: int = 0
    
    price_range: Optional[str] = None
    duration: Optional[str] = None
    
    url: Optional[str] = None
    image_url: Optional[str] = None


class DailyPlan(BaseModel):
    """Single day itinerary."""
    
    day: int
    date: Optional[date] = None
    city: str = ""
    
    morning: Optional[str] = None
    lunch: Optional[str] = None
    afternoon: Optional[str] = None
    evening: Optional[str] = None
    
    activities: List[ActivityResult] = Field(default_factory=list)
    weather_note: Optional[str] = None
    notes: Optional[str] = None


class SafetyInfo(BaseModel):
    """Safety information for a destination."""
    
    country: str
    city: Optional[str] = None
    
    advisory_level: str = "standard"  # safe, caution, avoid
    warnings: List[str] = Field(default_factory=list)
    
    health_info: Dict[str, Any] = Field(default_factory=dict)
    vaccinations: List[str] = Field(default_factory=list)
    local_customs: List[str] = Field(default_factory=list)
    emergency_contacts: Dict[str, str] = Field(default_factory=dict)
    
    summary: Optional[str] = None


# ============== Response Models ==============

class TravelPlan(BaseModel):
    """Complete travel plan for single destination."""
    
    request_id: str
    status: str
    
    destination: str
    departure_date: date
    return_date: Optional[date] = None
    duration: int
    
    flights: List[FlightResult] = Field(default_factory=list)
    hotels: List[HotelResult] = Field(default_factory=list)
    weather: Optional[WeatherInfo] = None
    
    daily_plan: List[DailyPlan] = Field(default_factory=list)
    safety: Optional[SafetyInfo] = None
    
    total_estimated_cost: Optional[float] = None
    budget_breakdown: Dict[str, float] = Field(default_factory=dict)
    
    recommendations: List[str] = Field(default_factory=list)


class CityItinerary(BaseModel):
    """Itinerary for a single city in multi-city trip."""
    
    city: str
    country: str = ""
    arrival: date
    departure: date
    duration: int
    
    flights: List[FlightResult] = Field(default_factory=list)
    hotels: List[HotelResult] = Field(default_factory=list)
    weather: Optional[WeatherInfo] = None
    
    activities: List[ActivityResult] = Field(default_factory=list)
    daily_plan: List[DailyPlan] = Field(default_factory=list)
    
    estimated_cost: Optional[float] = None
    budget_breakdown: Dict[str, float] = Field(default_factory=dict)


class MultiCityItinerary(BaseModel):
    """Complete multi-city travel itinerary (API response format)."""
    
    request_id: str
    status: str
    
    cities: List[str]
    start_date: date
    end_date: date
    total_duration: int
    
    itinerary: List[CityItinerary]
    
    route_optimization: Dict[str, Any] = Field(default_factory=dict)
    safety_info: Dict[str, SafetyInfo] = Field(default_factory=dict)
    
    total_estimated_cost: Optional[float] = None
    budget_breakdown: Dict[str, float] = Field(default_factory=dict)
    
    packing_list: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)


# ============== API Response Models ==============

class APIResponse(BaseModel):
    """Standard API response wrapper."""
    
    success: bool
    message: Optional[str] = None
    data: Optional[Union[TravelPlan, MultiCityItinerary, MultiCityTravelPlan, Dict[str, Any]]] = None
    errors: List[str] = Field(default_factory=list)
    
    request_id: Optional[str] = None
    processing_time_ms: Optional[int] = None


class HealthCheckResponse(BaseModel):
    """Health check response."""
    
    status: str = "ok"
    version: str = "2.1.0"
    timestamp: datetime = Field(default_factory=datetime.now)
    services: Dict[str, str] = Field(default_factory=dict)
