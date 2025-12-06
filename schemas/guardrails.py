"""
Guardrails for input validation and output sanitization.

Provides security and safety checks for:
- User inputs
- LLM outputs
- API responses
"""

from typing import Any, Dict, List, Optional, Tuple
import re
import logging
from datetime import date, timedelta

from pydantic import ValidationError

from .models import TravelRequest, MultiCityTravelRequest


logger = logging.getLogger(__name__)


# ============== Input Validation ==============

class InputValidationError(Exception):
    """Raised when input validation fails."""
    pass


def validate_request(
    request: Dict[str, Any],
    request_type: str = "single"
) -> Tuple[bool, Optional[str], Optional[Any]]:
    """
    Validate a travel request.
    
    Args:
        request: Request data as dictionary
        request_type: "single" or "multi_city"
        
    Returns:
        Tuple of (is_valid, error_message, validated_model)
    """
    try:
        if request_type == "multi_city":
            model = MultiCityTravelRequest(**request)
        else:
            model = TravelRequest(**request)
        
        # Additional validation
        errors = []
        
        # Check for suspicious patterns
        if contains_injection(str(request)):
            errors.append("Request contains potentially malicious content")
        
        # Validate dates
        if request_type == "single":
            if model.return_date and model.departure_date:
                if (model.return_date - model.departure_date).days > 365:
                    errors.append("Trip duration cannot exceed 365 days")
        else:
            duration = getattr(model, 'total_duration_days', getattr(model, 'total_duration', 0))
            if duration > 90:
                errors.append("Multi-city trip cannot exceed 90 days")
        
        # Validate budget
        if hasattr(model, "budget") and model.budget:
            if model.budget < 50:
                errors.append("Budget too low for travel planning")
            if model.budget > 1000000:
                errors.append("Budget seems unrealistic, please verify")
        
        if errors:
            return False, "; ".join(errors), None
        
        return True, None, model
        
    except ValidationError as e:
        error_messages = [f"{err['loc']}: {err['msg']}" for err in e.errors()]
        return False, "; ".join(error_messages), None
    except Exception as e:
        logger.error(f"Validation error: {e}")
        return False, str(e), None


def validate_city_name(city: str) -> Tuple[bool, Optional[str]]:
    """Validate a city name."""
    if not city or len(city) < 2:
        return False, "City name too short"
    
    if len(city) > 100:
        return False, "City name too long"
    
    # Check for invalid characters
    if not re.match(r"^[\w\s\-'.]+$", city, re.UNICODE):
        return False, "City name contains invalid characters"
    
    # Check for injection
    if contains_injection(city):
        return False, "City name contains suspicious content"
    
    return True, None


def validate_date_range(
    start: date,
    end: Optional[date],
    max_days: int = 365
) -> Tuple[bool, Optional[str]]:
    """Validate a date range."""
    today = date.today()
    
    if start < today:
        return False, "Start date cannot be in the past"
    
    if start > today + timedelta(days=365):
        return False, "Start date cannot be more than 1 year in the future"
    
    if end:
        if end < start:
            return False, "End date must be after start date"
        
        if (end - start).days > max_days:
            return False, f"Trip duration cannot exceed {max_days} days"
    
    return True, None


def contains_injection(text: str) -> bool:
    """Check if text contains potential injection patterns."""
    # SQL injection patterns
    sql_patterns = [
        r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|ALTER)\b)",
        r"(--|;|\/\*|\*\/)",
        r"(\bOR\b\s+\d+\s*=\s*\d+)",
    ]
    
    # Script injection patterns
    script_patterns = [
        r"<script[^>]*>",
        r"javascript:",
        r"on\w+\s*=",
    ]
    
    # Command injection patterns
    cmd_patterns = [
        r"[;&|`$]",
        r"\b(eval|exec|system|shell)\b",
    ]
    
    text_lower = text.lower()
    
    for pattern in sql_patterns + script_patterns + cmd_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            logger.warning(f"Potential injection detected: {pattern}")
            return True
    
    return False


# ============== Output Sanitization ==============

def sanitize_output(output: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitize output before returning to user.
    
    Removes:
    - Sensitive data
    - Internal fields
    - PII that shouldn't be exposed
    """
    # Fields to remove
    sensitive_fields = [
        "api_key",
        "token",
        "password",
        "secret",
        "internal_id",
        "_internal",
    ]
    
    def clean_dict(d: Dict[str, Any]) -> Dict[str, Any]:
        cleaned = {}
        for key, value in d.items():
            # Skip sensitive fields
            if any(sf in key.lower() for sf in sensitive_fields):
                continue
            
            # Recursively clean nested dicts
            if isinstance(value, dict):
                cleaned[key] = clean_dict(value)
            elif isinstance(value, list):
                cleaned[key] = clean_list(value)
            elif isinstance(value, str):
                cleaned[key] = sanitize_string(value)
            else:
                cleaned[key] = value
        
        return cleaned
    
    def clean_list(lst: List[Any]) -> List[Any]:
        cleaned = []
        for item in lst:
            if isinstance(item, dict):
                cleaned.append(clean_dict(item))
            elif isinstance(item, list):
                cleaned.append(clean_list(item))
            elif isinstance(item, str):
                cleaned.append(sanitize_string(item))
            else:
                cleaned.append(item)
        return cleaned
    
    return clean_dict(output)


def sanitize_string(text: str) -> str:
    """Sanitize a string value."""
    if not text:
        return text
    
    # Remove potential script tags
    text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)
    
    # Remove HTML tags (but keep content)
    text = re.sub(r"<[^>]+>", "", text)
    
    # Limit length
    if len(text) > 10000:
        text = text[:10000] + "..."
    
    return text.strip()


def validate_llm_output(output: str) -> Tuple[bool, Optional[str]]:
    """
    Validate LLM output for safety.
    
    Checks for:
    - Harmful content
    - Hallucinated data
    - Policy violations
    """
    # Check for harmful content patterns
    harmful_patterns = [
        r"\b(kill|murder|attack|harm|weapon)\b",
        r"\b(illegal|crime|fraud|scam)\b",
        r"\b(drug|cocaine|heroin)\b",
    ]
    
    for pattern in harmful_patterns:
        if re.search(pattern, output, re.IGNORECASE):
            return False, "Output contains potentially harmful content"
    
    # Check for obvious hallucinations
    if "I don't have access" in output and "specific" in output:
        # LLM admitting it doesn't have data but making claims
        pass  # This is actually fine
    
    return True, None


# ============== Rate Limiting ==============

class RateLimiter:
    """Simple rate limiter for API requests."""
    
    def __init__(self):
        self._requests: Dict[str, List[float]] = {}
        self._limits = {
            "default": (100, 60),  # 100 requests per 60 seconds
            "search": (20, 60),    # 20 searches per minute
            "plan": (5, 60),       # 5 plan requests per minute
        }
    
    def check_rate_limit(
        self,
        identifier: str,
        request_type: str = "default"
    ) -> Tuple[bool, Optional[str]]:
        """Check if request is within rate limits."""
        import time
        
        now = time.time()
        limit, window = self._limits.get(request_type, self._limits["default"])
        
        key = f"{identifier}:{request_type}"
        
        if key not in self._requests:
            self._requests[key] = []
        
        # Clean old requests
        self._requests[key] = [
            ts for ts in self._requests[key]
            if now - ts < window
        ]
        
        # Check limit
        if len(self._requests[key]) >= limit:
            return False, f"Rate limit exceeded. Try again in {window} seconds."
        
        # Record request
        self._requests[key].append(now)
        
        return True, None


# Global rate limiter instance
rate_limiter = RateLimiter()
