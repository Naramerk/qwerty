"""
Formatters for Travel Planner MAS.

Contains functions to format:
- Prices and currencies
- Durations
- Dates and times
- Travel itineraries
"""

from typing import Any, Dict, List, Optional, Union
from datetime import date, datetime, timedelta
from decimal import Decimal


# ============== Price Formatting ==============

def format_price(
    amount: Union[int, float, Decimal],
    currency: str = "USD",
    include_symbol: bool = True
) -> str:
    """
    Format a price with currency.
    
    Args:
        amount: Price amount
        currency: Currency code
        include_symbol: Whether to include currency symbol
        
    Returns:
        Formatted price string
    """
    symbols = {
        "USD": "$",
        "EUR": "€",
        "GBP": "£",
        "JPY": "¥",
        "CNY": "¥",
        "THB": "฿",
        "SGD": "S$",
        "AUD": "A$",
        "CAD": "C$",
    }
    
    # Format number with commas
    if currency == "JPY":
        # No decimals for Yen
        formatted = f"{int(amount):,}"
    else:
        formatted = f"{float(amount):,.2f}"
    
    if include_symbol:
        symbol = symbols.get(currency, currency + " ")
        return f"{symbol}{formatted}"
    else:
        return f"{formatted} {currency}"


def format_price_range(
    min_price: float,
    max_price: float,
    currency: str = "USD"
) -> str:
    """Format a price range."""
    return f"{format_price(min_price, currency)} - {format_price(max_price, currency)}"


# ============== Duration Formatting ==============

def format_duration(minutes: int) -> str:
    """
    Format duration in minutes to human-readable string.
    
    Args:
        minutes: Duration in minutes
        
    Returns:
        Formatted duration (e.g., "2h 30m")
    """
    if minutes < 60:
        return f"{minutes}m"
    
    hours = minutes // 60
    mins = minutes % 60
    
    if mins == 0:
        return f"{hours}h"
    
    return f"{hours}h {mins}m"


def format_duration_long(minutes: int) -> str:
    """
    Format duration to long form.
    
    Args:
        minutes: Duration in minutes
        
    Returns:
        Long form duration (e.g., "2 hours 30 minutes")
    """
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    
    hours = minutes // 60
    mins = minutes % 60
    
    parts = []
    if hours > 0:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    if mins > 0:
        parts.append(f"{mins} minute{'s' if mins != 1 else ''}")
    
    return " ".join(parts)


def format_days(days: int) -> str:
    """Format number of days."""
    if days == 1:
        return "1 day"
    return f"{days} days"


# ============== Date Formatting ==============

def format_date(
    d: Union[date, datetime, str],
    format_str: str = "%b %d, %Y"
) -> str:
    """
    Format a date.
    
    Args:
        d: Date to format
        format_str: strftime format string
        
    Returns:
        Formatted date string
    """
    if isinstance(d, str):
        try:
            d = datetime.fromisoformat(d.replace("Z", "+00:00"))
        except ValueError:
            return d
    
    return d.strftime(format_str)


def format_date_range(start: date, end: date) -> str:
    """Format a date range."""
    if start.year == end.year:
        if start.month == end.month:
            return f"{start.strftime('%b %d')} - {end.strftime('%d, %Y')}"
        return f"{start.strftime('%b %d')} - {end.strftime('%b %d, %Y')}"
    return f"{start.strftime('%b %d, %Y')} - {end.strftime('%b %d, %Y')}"


def format_datetime(
    dt: Union[datetime, str],
    include_time: bool = True
) -> str:
    """Format a datetime."""
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except ValueError:
            return dt
    
    if include_time:
        return dt.strftime("%b %d, %Y at %H:%M")
    return dt.strftime("%b %d, %Y")


# ============== Itinerary Formatting ==============

def format_flight_summary(flight: Dict[str, Any]) -> str:
    """Format a flight summary."""
    origin = flight.get("origin", "")
    destination = flight.get("destination", "")
    airline = flight.get("airline", "Unknown")
    price = flight.get("price", 0)
    currency = flight.get("currency", "USD")
    duration = flight.get("duration", 0)
    stops = flight.get("stops", 0)
    
    stops_str = "direct" if stops == 0 else f"{stops} stop{'s' if stops > 1 else ''}"
    
    return (
        f"{origin} → {destination} | {airline} | "
        f"{format_duration(duration)} ({stops_str}) | "
        f"{format_price(price, currency)}"
    )


def format_hotel_summary(hotel: Dict[str, Any]) -> str:
    """Format a hotel summary."""
    name = hotel.get("name", "Unknown")
    rating = hotel.get("rating", 0)
    price = hotel.get("price_per_night", hotel.get("price", 0))
    currency = hotel.get("currency", "USD")
    
    stars = "★" * int(rating) + "☆" * (5 - int(rating)) if rating else ""
    
    return f"{name} | {stars} ({rating:.1f}) | {format_price(price, currency)}/night"


def format_weather_summary(weather: Dict[str, Any]) -> str:
    """Format a weather summary."""
    temp = weather.get("temperature", 0)
    condition = weather.get("condition", "Unknown")
    humidity = weather.get("humidity", 0)
    
    return f"{temp}°C, {condition}, {humidity}% humidity"


def format_itinerary_day(day: Dict[str, Any]) -> str:
    """Format a single day in the itinerary."""
    lines = [f"Day {day.get('day', '?')}"]
    
    if day.get("date"):
        lines[0] += f" - {format_date(day['date'])}"
    
    if day.get("morning"):
        lines.append(f"  Morning: {day['morning']}")
    if day.get("lunch"):
        lines.append(f"  Lunch: {day['lunch']}")
    if day.get("afternoon"):
        lines.append(f"  Afternoon: {day['afternoon']}")
    if day.get("evening"):
        lines.append(f"  Evening: {day['evening']}")
    
    return "\n".join(lines)


def format_multi_city_route(cities: List[str]) -> str:
    """Format a multi-city route."""
    return " → ".join(cities)


# ============== Text Formatting ==============

def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate text to maximum length."""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def capitalize_words(text: str) -> str:
    """Capitalize first letter of each word."""
    return " ".join(word.capitalize() for word in text.split())


def format_list(items: List[str], conjunction: str = "and") -> str:
    """Format a list with commas and conjunction."""
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} {conjunction} {items[1]}"
    return f"{', '.join(items[:-1])}, {conjunction} {items[-1]}"
