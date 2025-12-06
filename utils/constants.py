"""
Constants for Travel Planner MAS.

Contains:
- IATA airport codes
- City mappings
- Popular destinations
- Hotel chains
"""

from typing import Dict, List


# ============== IATA Airport Codes ==============

CITY_TO_IATA: Dict[str, str] = {
    # Asia - Thailand
    "bangkok": "BKK",
    "phuket": "HKT",
    "chiang mai": "CNX",
    "krabi": "KBV",
    "koh samui": "USM",
    
    # Asia - Japan
    "tokyo": "NRT",
    "osaka": "KIX",
    "kyoto": "KIX",  # Uses Osaka airport
    "nagoya": "NGO",
    "fukuoka": "FUK",
    "sapporo": "CTS",
    
    # Asia - Other
    "singapore": "SIN",
    "hong kong": "HKG",
    "seoul": "ICN",
    "taipei": "TPE",
    "beijing": "PEK",
    "shanghai": "PVG",
    "bali": "DPS",
    "kuala lumpur": "KUL",
    "hanoi": "HAN",
    "ho chi minh": "SGN",
    "ho chi minh city": "SGN",
    "da nang": "DAD",
    "manila": "MNL",
    "mumbai": "BOM",
    "delhi": "DEL",
    "dubai": "DXB",
    
    # Europe
    "london": "LHR",
    "paris": "CDG",
    "rome": "FCO",
    "barcelona": "BCN",
    "madrid": "MAD",
    "amsterdam": "AMS",
    "berlin": "BER",
    "munich": "MUC",
    "frankfurt": "FRA",
    "vienna": "VIE",
    "prague": "PRG",
    "zurich": "ZRH",
    "milan": "MXP",
    "florence": "FLR",
    "lisbon": "LIS",
    "athens": "ATH",
    "istanbul": "IST",
    "moscow": "SVO",
    
    # Americas
    "new york": "JFK",
    "los angeles": "LAX",
    "chicago": "ORD",
    "miami": "MIA",
    "san francisco": "SFO",
    "las vegas": "LAS",
    "seattle": "SEA",
    "boston": "BOS",
    "washington": "IAD",
    "toronto": "YYZ",
    "vancouver": "YVR",
    "mexico city": "MEX",
    "cancun": "CUN",
    "sao paulo": "GRU",
    "rio de janeiro": "GIG",
    "buenos aires": "EZE",
    "lima": "LIM",
    
    # Oceania
    "sydney": "SYD",
    "melbourne": "MEL",
    "auckland": "AKL",
    "queenstown": "ZQN",
    
    # Africa
    "cairo": "CAI",
    "cape town": "CPT",
    "johannesburg": "JNB",
    "marrakech": "RAK",
}

# Reverse mapping
IATA_TO_CITY: Dict[str, str] = {v: k.title() for k, v in CITY_TO_IATA.items()}


# ============== Popular Destinations ==============

POPULAR_DESTINATIONS: Dict[str, List[str]] = {
    "asia": [
        "Bangkok", "Tokyo", "Singapore", "Bali", "Hong Kong",
        "Phuket", "Seoul", "Taipei", "Kuala Lumpur", "Osaka"
    ],
    "europe": [
        "Paris", "London", "Rome", "Barcelona", "Amsterdam",
        "Prague", "Vienna", "Berlin", "Lisbon", "Athens"
    ],
    "americas": [
        "New York", "Los Angeles", "Miami", "Cancun", "San Francisco",
        "Las Vegas", "Chicago", "Toronto", "Rio de Janeiro", "Mexico City"
    ],
    "oceania": [
        "Sydney", "Melbourne", "Auckland", "Queenstown"
    ],
    "middle_east": [
        "Dubai", "Istanbul"
    ],
}


# ============== Multi-City Route Suggestions ==============

SUGGESTED_ROUTES: Dict[str, List[str]] = {
    "thailand_classic": ["Bangkok", "Chiang Mai", "Phuket"],
    "thailand_extended": ["Bangkok", "Chiang Mai", "Krabi", "Phuket", "Koh Samui"],
    "japan_classic": ["Tokyo", "Kyoto", "Osaka"],
    "japan_extended": ["Tokyo", "Hakone", "Kyoto", "Osaka", "Hiroshima"],
    "europe_classic": ["Paris", "Amsterdam", "Berlin"],
    "europe_southern": ["Barcelona", "Rome", "Athens"],
    "southeast_asia": ["Bangkok", "Singapore", "Bali"],
    "east_asia": ["Tokyo", "Seoul", "Hong Kong"],
}


# ============== Duration Recommendations ==============

RECOMMENDED_DURATIONS: Dict[str, int] = {
    # Major cities - more time needed
    "bangkok": 4,
    "tokyo": 5,
    "paris": 4,
    "london": 4,
    "new york": 5,
    "rome": 4,
    
    # Medium cities
    "singapore": 3,
    "hong kong": 3,
    "barcelona": 3,
    "amsterdam": 3,
    "prague": 3,
    "osaka": 3,
    
    # Smaller/Beach destinations
    "phuket": 3,
    "bali": 4,
    "chiang mai": 3,
    "krabi": 2,
    "koh samui": 3,
    "kyoto": 3,
}


# ============== Hotel Chains ==============

HOTEL_CHAINS: Dict[str, Dict[str, str]] = {
    "luxury": {
        "four_seasons": "Four Seasons",
        "ritz_carlton": "Ritz-Carlton",
        "st_regis": "St. Regis",
        "mandarin_oriental": "Mandarin Oriental",
        "peninsula": "The Peninsula",
        "aman": "Aman",
    },
    "upscale": {
        "marriott": "Marriott",
        "hilton": "Hilton",
        "hyatt": "Hyatt",
        "intercontinental": "InterContinental",
        "sofitel": "Sofitel",
        "westin": "Westin",
    },
    "midscale": {
        "holiday_inn": "Holiday Inn",
        "novotel": "Novotel",
        "mercure": "Mercure",
        "crowne_plaza": "Crowne Plaza",
        "doubletree": "DoubleTree",
    },
    "budget": {
        "ibis": "Ibis",
        "hampton_inn": "Hampton Inn",
        "best_western": "Best Western",
        "holiday_inn_express": "Holiday Inn Express",
    },
}


# ============== Activity Categories ==============

ACTIVITY_KEYWORDS: Dict[str, List[str]] = {
    "culture": ["museum", "temple", "palace", "heritage", "historical", "art"],
    "nature": ["park", "garden", "beach", "mountain", "hiking", "wildlife"],
    "food": ["restaurant", "street food", "market", "cooking class", "food tour"],
    "adventure": ["diving", "snorkeling", "trekking", "kayaking", "zip line"],
    "shopping": ["mall", "market", "boutique", "outlet", "souvenir"],
    "nightlife": ["bar", "club", "rooftop", "live music", "show"],
    "relaxation": ["spa", "massage", "yoga", "wellness", "retreat"],
}


# ============== Currency Codes ==============

CURRENCY_CODES: Dict[str, str] = {
    "Thailand": "THB",
    "Japan": "JPY",
    "Singapore": "SGD",
    "Indonesia": "IDR",
    "Malaysia": "MYR",
    "Vietnam": "VND",
    "South Korea": "KRW",
    "China": "CNY",
    "Hong Kong": "HKD",
    "Taiwan": "TWD",
    "India": "INR",
    "UAE": "AED",
    "United Kingdom": "GBP",
    "France": "EUR",
    "Germany": "EUR",
    "Italy": "EUR",
    "Spain": "EUR",
    "Netherlands": "EUR",
    "United States": "USD",
    "Canada": "CAD",
    "Australia": "AUD",
    "New Zealand": "NZD",
}
