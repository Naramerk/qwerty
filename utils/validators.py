"""
Validators for Travel Planner MAS.

Contains validation functions for:
- IATA codes
- Dates
- Coordinates
- URLs
"""

from typing import Optional, Tuple
from datetime import date, datetime
import re

from .constants import IATA_TO_CITY


def validate_iata_code(code: str) -> Tuple[bool, Optional[str]]:
    """
    Validate an IATA airport code.
    
    Args:
        code: 3-letter airport code
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not code:
        return False, "IATA code cannot be empty"
    
    code = code.upper().strip()
    
    if len(code) != 3:
        return False, "IATA code must be exactly 3 characters"
    
    if not code.isalpha():
        return False, "IATA code must contain only letters"
    
    # Check if it's a known code (optional - might reject valid but unknown codes)
    # if code not in IATA_TO_CITY:
    #     return False, f"Unknown IATA code: {code}"
    
    return True, None


def validate_date_string(
    date_str: str,
    format_str: str = "%Y-%m-%d"
) -> Tuple[bool, Optional[str], Optional[date]]:
    """
    Validate a date string.
    
    Args:
        date_str: Date string to validate
        format_str: Expected format
        
    Returns:
        Tuple of (is_valid, error_message, parsed_date)
    """
    if not date_str:
        return False, "Date cannot be empty", None
    
    try:
        parsed = datetime.strptime(date_str, format_str).date()
        return True, None, parsed
    except ValueError:
        return False, f"Invalid date format. Expected: {format_str}", None


def validate_date_not_past(d: date) -> Tuple[bool, Optional[str]]:
    """Validate that date is not in the past."""
    if d < date.today():
        return False, "Date cannot be in the past"
    return True, None


def validate_date_range(
    start: date,
    end: date,
    max_days: int = 365
) -> Tuple[bool, Optional[str]]:
    """Validate a date range."""
    if end < start:
        return False, "End date must be after start date"
    
    days = (end - start).days
    if days > max_days:
        return False, f"Date range cannot exceed {max_days} days"
    
    return True, None


def validate_coordinates(
    lat: float,
    lon: float
) -> Tuple[bool, Optional[str]]:
    """
    Validate geographic coordinates.
    
    Args:
        lat: Latitude (-90 to 90)
        lon: Longitude (-180 to 180)
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not (-90 <= lat <= 90):
        return False, "Latitude must be between -90 and 90"
    
    if not (-180 <= lon <= 180):
        return False, "Longitude must be between -180 and 180"
    
    return True, None


def validate_url(url: str) -> Tuple[bool, Optional[str]]:
    """
    Validate a URL.
    
    Args:
        url: URL string
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not url:
        return False, "URL cannot be empty"
    
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain
        r'localhost|'  # localhost
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # or IP
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE
    )
    
    if not url_pattern.match(url):
        return False, "Invalid URL format"
    
    return True, None


def validate_email(email: str) -> Tuple[bool, Optional[str]]:
    """Validate an email address."""
    if not email:
        return False, "Email cannot be empty"
    
    email_pattern = re.compile(
        r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )
    
    if not email_pattern.match(email):
        return False, "Invalid email format"
    
    return True, None


def validate_currency_code(code: str) -> Tuple[bool, Optional[str]]:
    """Validate a currency code."""
    if not code:
        return False, "Currency code cannot be empty"
    
    code = code.upper().strip()
    
    if len(code) != 3:
        return False, "Currency code must be exactly 3 characters"
    
    if not code.isalpha():
        return False, "Currency code must contain only letters"
    
    return True, None


def validate_budget(
    budget: float,
    min_budget: float = 50,
    max_budget: float = 1000000
) -> Tuple[bool, Optional[str]]:
    """Validate a budget amount."""
    if budget < min_budget:
        return False, f"Budget must be at least {min_budget}"
    
    if budget > max_budget:
        return False, f"Budget cannot exceed {max_budget}"
    
    return True, None


def validate_guests(
    guests: int,
    min_guests: int = 1,
    max_guests: int = 10
) -> Tuple[bool, Optional[str]]:
    """Validate number of guests."""
    if guests < min_guests:
        return False, f"At least {min_guests} guest required"
    
    if guests > max_guests:
        return False, f"Maximum {max_guests} guests allowed"
    
    return True, None


def validate_city_list(cities: list) -> Tuple[bool, Optional[str]]:
    """Validate a list of cities for multi-city trip."""
    if not cities:
        return False, "City list cannot be empty"
    
    if len(cities) < 2:
        return False, "At least 2 cities required for multi-city trip"
    
    if len(cities) > 10:
        return False, "Maximum 10 cities allowed"
    
    # Check for duplicates
    if len(cities) != len(set(city.lower() for city in cities)):
        return False, "Duplicate cities not allowed"
    
    # Validate each city name
    for city in cities:
        if not city or len(city) < 2:
            return False, f"Invalid city name: {city}"
        
        if len(city) > 100:
            return False, f"City name too long: {city}"
    
    return True, None
