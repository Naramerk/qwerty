"""
Enumerations used in the Travel Planner system.
"""

from enum import Enum


class TravelerType(str, Enum):
    """Type of traveler for accommodation/activity preferences."""
    BUDGET = "budget"
    STANDARD = "standard"
    LUXURY = "luxury"
    FAMILY = "family"
    BUSINESS = "business"
    ADVENTURE = "adventure"
    ROMANTIC = "romantic"


class AccommodationType(str, Enum):
    """Types of accommodation."""
    HOTEL = "hotel"
    APARTMENT = "apartment"
    HOSTEL = "hostel"
    VILLA = "villa"
    RESORT = "resort"
    GUESTHOUSE = "guesthouse"
    BNB = "bnb"  # Bed & Breakfast
    UNIQUE = "unique"  # Treehouses, boats, etc.


class CabinClass(str, Enum):
    """Flight cabin classes."""
    ECONOMY = "economy"
    PREMIUM_ECONOMY = "premium_economy"
    BUSINESS = "business"
    FIRST = "first"


class TripType(str, Enum):
    """Type of trip."""
    ONE_WAY = "one_way"
    ROUND_TRIP = "round_trip"
    MULTI_CITY = "multi_city"


class BookingStatus(str, Enum):
    """Status of a booking."""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class AgentStatus(str, Enum):
    """Status of an agent."""
    IDLE = "idle"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"


class WeatherCondition(str, Enum):
    """Weather conditions."""
    CLEAR = "Clear"
    CLOUDS = "Clouds"
    RAIN = "Rain"
    DRIZZLE = "Drizzle"
    THUNDERSTORM = "Thunderstorm"
    SNOW = "Snow"
    MIST = "Mist"
    FOG = "Fog"
    HAZE = "Haze"


class ActivityCategory(str, Enum):
    """Categories of activities."""
    SIGHTSEEING = "sightseeing"
    CULTURE = "culture"
    NATURE = "nature"
    ADVENTURE = "adventure"
    FOOD = "food"
    SHOPPING = "shopping"
    NIGHTLIFE = "nightlife"
    RELAXATION = "relaxation"
    SPORTS = "sports"
    ENTERTAINMENT = "entertainment"


class PriceRange(str, Enum):
    """Price range categories."""
    FREE = "free"
    BUDGET = "$"
    MODERATE = "$$"
    EXPENSIVE = "$$$"
    LUXURY = "$$$$"


class SafetyLevel(str, Enum):
    """Travel safety advisory levels."""
    SAFE = "safe"
    EXERCISE_CAUTION = "exercise_caution"
    RECONSIDER_TRAVEL = "reconsider_travel"
    DO_NOT_TRAVEL = "do_not_travel"
