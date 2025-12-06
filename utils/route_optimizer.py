"""
Route Optimizer for multi-city trips.

Optimizes city visit order based on:
- Geographic proximity (Haversine distance)
- Flight availability
- Logical routing (TSP-like optimization)

Features:
- Nearest neighbor algorithm
- 2-opt improvement
- Duration estimation
- Travel time estimation
"""

from typing import Any, Dict, List, Optional, Tuple
import logging
from math import radians, sin, cos, sqrt, atan2
from itertools import permutations

try:
    from geopy.geocoders import Nominatim
    from geopy.distance import geodesic
    GEOPY_AVAILABLE = True
except ImportError:
    GEOPY_AVAILABLE = False


logger = logging.getLogger(__name__)


# Pre-defined city coordinates for common destinations
CITY_COORDINATES: Dict[str, Tuple[float, float]] = {
    # Thailand
    "bangkok": (13.7563, 100.5018),
    "phuket": (7.8804, 98.3923),
    "chiang mai": (18.7883, 98.9853),
    "krabi": (8.0863, 98.9063),
    "koh samui": (9.5120, 100.0136),
    "pattaya": (12.9236, 100.8825),
    "hua hin": (12.5686, 99.9578),
    
    # Japan
    "tokyo": (35.6762, 139.6503),
    "osaka": (34.6937, 135.5023),
    "kyoto": (35.0116, 135.7681),
    "nagoya": (35.1815, 136.9066),
    "fukuoka": (33.5904, 130.4017),
    "sapporo": (43.0618, 141.3545),
    "hiroshima": (34.3853, 132.4553),
    "nara": (34.6851, 135.8048),
    
    # Southeast Asia
    "singapore": (1.3521, 103.8198),
    "hong kong": (22.3193, 114.1694),
    "bali": (-8.3405, 115.0920),
    "kuala lumpur": (3.1390, 101.6869),
    "hanoi": (21.0285, 105.8542),
    "da nang": (16.0544, 108.2022),
    "ho chi minh": (10.8231, 106.6297),
    "ho chi minh city": (10.8231, 106.6297),
    "manila": (14.5995, 120.9842),
    "jakarta": (-6.2088, 106.8456),
    "phnom penh": (11.5564, 104.9282),
    "siem reap": (13.3671, 103.8448),
    
    # Europe
    "paris": (48.8566, 2.3522),
    "london": (51.5074, -0.1278),
    "rome": (41.9028, 12.4964),
    "barcelona": (41.3851, 2.1734),
    "amsterdam": (52.3676, 4.9041),
    "berlin": (52.5200, 13.4050),
    "prague": (50.0755, 14.4378),
    "vienna": (48.2082, 16.3738),
    "munich": (48.1351, 11.5820),
    "milan": (45.4642, 9.1900),
    "florence": (43.7696, 11.2558),
    "venice": (45.4408, 12.3155),
    "budapest": (47.4979, 19.0402),
    "athens": (37.9838, 23.7275),
    "lisbon": (38.7223, -9.1393),
    "madrid": (40.4168, -3.7038),
    
    # Americas
    "new york": (40.7128, -74.0060),
    "los angeles": (34.0522, -118.2437),
    "miami": (25.7617, -80.1918),
    "san francisco": (37.7749, -122.4194),
    "chicago": (41.8781, -87.6298),
    "las vegas": (36.1699, -115.1398),
    "mexico city": (19.4326, -99.1332),
    "cancun": (21.1619, -86.8515),
    
    # Australia & Pacific
    "sydney": (-33.8688, 151.2093),
    "melbourne": (-37.8136, 144.9631),
    "auckland": (-36.8509, 174.7645),
    
    # Middle East
    "dubai": (25.2048, 55.2708),
    "istanbul": (41.0082, 28.9784),
}

# Recommended durations for popular cities
RECOMMENDED_DURATIONS: Dict[str, int] = {
    # Major capitals (4-5 days)
    "bangkok": 4,
    "tokyo": 5,
    "paris": 4,
    "london": 4,
    "new york": 4,
    "rome": 4,
    "barcelona": 3,
    "singapore": 3,
    "hong kong": 3,
    "dubai": 3,
    
    # Beach/Resort (3-4 days)
    "phuket": 3,
    "bali": 4,
    "cancun": 4,
    "koh samui": 3,
    "krabi": 3,
    
    # Cultural/Historical (2-3 days)
    "chiang mai": 3,
    "kyoto": 3,
    "siem reap": 2,
    "da nang": 3,
    "florence": 2,
    "prague": 3,
    "vienna": 3,
    "amsterdam": 3,
    
    # Day trip potential (1-2 days)
    "nara": 1,
    "venice": 2,
    "pattaya": 2,
}


class RouteOptimizer:
    """
    Optimizes multi-city travel routes.
    
    Uses nearest neighbor algorithm with 2-opt improvement
    and optional geographic distance calculations.
    """
    
    def __init__(self):
        self.geocoder = None
        if GEOPY_AVAILABLE:
            try:
                self.geocoder = Nominatim(user_agent="travel_planner_mas")
            except Exception as e:
                logger.warning(f"Could not initialize geocoder: {e}")
    
    def optimize(
        self,
        cities: List[str],
        start_city: Optional[str] = None,
        end_city: Optional[str] = None
    ) -> List[str]:
        """
        Optimize city order using nearest neighbor + 2-opt algorithm.
        
        Args:
            cities: List of cities to visit
            start_city: Fixed starting city (optional)
            end_city: Fixed ending city (optional)
            
        Returns:
            Optimized list of cities
        """
        if len(cities) <= 2:
            return cities
        
        # Get coordinates for all cities
        coords = {}
        for city in cities:
            coord = self._get_coordinates(city)
            if coord:
                coords[city.lower()] = coord
        
        if len(coords) < 2:
            logger.warning("Could not get coordinates for cities, returning original order")
            return cities
        
        # Build route using nearest neighbor
        route = self._nearest_neighbor(cities, coords, start_city, end_city)
        
        # Improve with 2-opt
        if len(route) > 3:
            route = self._two_opt_improve(route, coords)
        
        # Convert back to original case
        city_map = {c.lower(): c for c in cities}
        return [city_map.get(c.lower(), c) for c in route]
    
    def _nearest_neighbor(
        self,
        cities: List[str],
        coords: Dict[str, Tuple[float, float]],
        start_city: Optional[str],
        end_city: Optional[str]
    ) -> List[str]:
        """Build initial route using nearest neighbor algorithm."""
        # Determine starting city
        if start_city and start_city.lower() in coords:
            current = start_city
        else:
            current = cities[0]
        
        visited = {current.lower()}
        route = [current]
        
        # Remove end city from consideration until the end
        remaining = set(c.lower() for c in cities) - visited
        if end_city and end_city.lower() in remaining:
            remaining.remove(end_city.lower())
        
        while remaining:
            nearest = self._find_nearest(current.lower(), remaining, coords)
            if nearest:
                # Find original case
                original = next((c for c in cities if c.lower() == nearest), nearest)
                route.append(original)
                visited.add(nearest)
                remaining.remove(nearest)
                current = original
            else:
                break
        
        # Add end city if specified
        if end_city and end_city.lower() not in visited:
            route.append(end_city)
        
        return route
    
    def _two_opt_improve(
        self,
        route: List[str],
        coords: Dict[str, Tuple[float, float]]
    ) -> List[str]:
        """Improve route using 2-opt swaps."""
        improved = True
        best_route = route[:]
        best_distance = self._total_distance(best_route, coords)
        
        while improved:
            improved = False
            
            for i in range(1, len(best_route) - 1):
                for j in range(i + 1, len(best_route)):
                    # Try reversing segment between i and j
                    new_route = best_route[:i] + best_route[i:j+1][::-1] + best_route[j+1:]
                    new_distance = self._total_distance(new_route, coords)
                    
                    if new_distance < best_distance:
                        best_route = new_route
                        best_distance = new_distance
                        improved = True
        
        return best_route
    
    def _total_distance(
        self,
        route: List[str],
        coords: Dict[str, Tuple[float, float]]
    ) -> float:
        """Calculate total distance of a route."""
        total = 0
        for i in range(len(route) - 1):
            coord1 = coords.get(route[i].lower())
            coord2 = coords.get(route[i + 1].lower())
            if coord1 and coord2:
                total += self._haversine_distance(coord1, coord2)
        return total
    
    def find_optimal_route(
        self,
        cities: List[str],
        start_city: Optional[str] = None
    ) -> List[str]:
        """
        Find optimal route (alias for optimize).
        
        For small number of cities (≤5), tries all permutations.
        For larger, uses nearest neighbor + 2-opt.
        """
        if len(cities) <= 5:
            return self._brute_force_optimal(cities, start_city)
        
        return self.optimize(cities, start_city)
    
    def _brute_force_optimal(
        self,
        cities: List[str],
        start_city: Optional[str] = None
    ) -> List[str]:
        """Find optimal route by trying all permutations (for small lists)."""
        if len(cities) <= 1:
            return cities
        
        coords = {city.lower(): self._get_coordinates(city) for city in cities}
        
        # If start city specified, fix it
        if start_city:
            remaining = [c for c in cities if c.lower() != start_city.lower()]
            perms = [[start_city] + list(p) for p in permutations(remaining)]
        else:
            perms = list(permutations(cities))
        
        best_route = None
        best_distance = float('inf')
        
        for perm in perms:
            route = list(perm)
            dist = self._total_distance(route, coords)
            if dist < best_distance:
                best_distance = dist
                best_route = route
        
        return best_route or cities
    
    def calculate_distances(
        self,
        cities: List[str]
    ) -> Dict[Tuple[str, str], float]:
        """
        Calculate distances between all city pairs.
        
        Returns:
            Dictionary mapping (city1, city2) tuples to distances in km
        """
        distances = {}
        
        for i, city1 in enumerate(cities):
            for city2 in cities[i + 1:]:
                coord1 = self._get_coordinates(city1)
                coord2 = self._get_coordinates(city2)
                
                if coord1 and coord2:
                    dist = self._haversine_distance(coord1, coord2)
                    distances[(city1, city2)] = round(dist, 1)
                    distances[(city2, city1)] = round(dist, 1)
        
        return distances
    
    def get_distances(
        self,
        cities: List[str]
    ) -> Dict[str, Dict[str, float]]:
        """
        Get distances between all city pairs (nested dict format).
        
        Returns:
            Dictionary mapping city to {city: distance}
        """
        distances = {}
        coords = {
            city.lower(): self._get_coordinates(city)
            for city in cities
        }
        
        for i, city1 in enumerate(cities):
            city1_lower = city1.lower()
            distances[city1_lower] = {}
            
            for city2 in cities:
                if city1 != city2:
                    city2_lower = city2.lower()
                    coord1 = coords.get(city1_lower)
                    coord2 = coords.get(city2_lower)
                    
                    if coord1 and coord2:
                        dist = self._haversine_distance(coord1, coord2)
                        distances[city1_lower][city2_lower] = round(dist, 1)
        
        return distances
    
    def _get_coordinates(self, city: str) -> Optional[Tuple[float, float]]:
        """Get coordinates for a city."""
        city_lower = city.lower()
        
        # Check pre-defined coordinates first
        if city_lower in CITY_COORDINATES:
            return CITY_COORDINATES[city_lower]
        
        # Try geocoding
        if self.geocoder:
            try:
                location = self.geocoder.geocode(city)
                if location:
                    return (location.latitude, location.longitude)
            except Exception as e:
                logger.debug(f"Geocoding failed for {city}: {e}")
        
        return None
    
    def _find_nearest(
        self,
        current: str,
        candidates: set,
        coords: Dict[str, Tuple[float, float]]
    ) -> Optional[str]:
        """Find the nearest city from candidates."""
        if not candidates:
            return None
        
        current_coords = coords.get(current)
        if not current_coords:
            return list(candidates)[0]
        
        nearest = None
        min_distance = float('inf')
        
        for city in candidates:
            city_coords = coords.get(city)
            if city_coords:
                distance = self._haversine_distance(current_coords, city_coords)
                if distance < min_distance:
                    min_distance = distance
                    nearest = city
        
        return nearest
    
    def _haversine_distance(
        self,
        coord1: Tuple[float, float],
        coord2: Tuple[float, float]
    ) -> float:
        """
        Calculate distance between two points using Haversine formula.
        
        Returns distance in kilometers.
        """
        R = 6371  # Earth's radius in kilometers
        
        lat1, lon1 = radians(coord1[0]), radians(coord1[1])
        lat2, lon2 = radians(coord2[0]), radians(coord2[1])
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        
        return R * c
    
    def estimate_travel_time(
        self,
        city1: str,
        city2: str,
        mode: str = "flight"
    ) -> Optional[int]:
        """
        Estimate travel time between cities in minutes.
        
        Args:
            city1: Origin city
            city2: Destination city
            mode: Travel mode (flight, train, car)
            
        Returns:
            Estimated travel time in minutes
        """
        coord1 = self._get_coordinates(city1)
        coord2 = self._get_coordinates(city2)
        
        if not coord1 or not coord2:
            return None
        
        distance = self._haversine_distance(coord1, coord2)
        
        # Rough estimates based on mode
        if mode == "flight":
            # Average 800 km/h + 2 hours for airport procedures
            flight_time = distance / 800 * 60
            return int(flight_time + 120)
        elif mode == "train":
            # Average 150 km/h for high-speed, 80 km/h for regular
            return int(distance / 100 * 60)
        elif mode == "car":
            # Average 80 km/h including stops
            return int(distance / 80 * 60)
        
        return None
    
    def estimate_durations(
        self,
        cities: List[str],
        total_days: int,
        interests: Optional[List[str]] = None
    ) -> Dict[str, int]:
        """
        Estimate recommended duration for each city.
        
        Args:
            cities: List of cities
            total_days: Total trip duration
            interests: User interests
            
        Returns:
            Dictionary mapping city to recommended days
        """
        interests = interests or []
        
        # Get base durations
        durations = {}
        for city in cities:
            base = self.suggest_duration(city, interests)
            durations[city] = base
        
        # Adjust to fit total days
        total_suggested = sum(durations.values())
        
        if total_suggested != total_days:
            # Scale proportionally
            ratio = total_days / total_suggested if total_suggested > 0 else 1
            
            for city in durations:
                adjusted = round(durations[city] * ratio)
                # Ensure minimum 1 day
                durations[city] = max(1, adjusted)
            
            # Final adjustment to hit exact total
            diff = total_days - sum(durations.values())
            if diff != 0:
                # Add/remove from largest city
                largest = max(durations, key=durations.get)
                durations[largest] = max(1, durations[largest] + diff)
        
        return durations
    
    def suggest_duration(
        self,
        city: str,
        interests: Optional[List[str]] = None
    ) -> int:
        """
        Suggest duration for a city visit.
        
        Args:
            city: City name
            interests: List of travel interests
            
        Returns:
            Recommended number of days
        """
        city_lower = city.lower()
        base_duration = RECOMMENDED_DURATIONS.get(city_lower, 3)
        
        # Adjust based on interests
        if interests:
            if "culture" in interests or "history" in interests:
                base_duration += 1
            if "relaxation" in interests or "beach" in interests:
                base_duration += 1
            if "adventure" in interests:
                base_duration += 1
        
        return min(base_duration, 7)  # Cap at 7 days per city
    
    def get_route_info(
        self,
        cities: List[str]
    ) -> Dict[str, Any]:
        """
        Get comprehensive route information.
        
        Returns:
            Dict with distances, travel times, and optimized order
        """
        optimized = self.optimize(cities)
        distances = self.calculate_distances(cities)
        
        # Calculate total distance
        total_distance = 0
        route_legs = []
        
        for i in range(len(optimized) - 1):
            dist = distances.get((optimized[i], optimized[i + 1]), 0)
            travel_time = self.estimate_travel_time(optimized[i], optimized[i + 1])
            
            route_legs.append({
                "from": optimized[i],
                "to": optimized[i + 1],
                "distance_km": dist,
                "estimated_travel_time_minutes": travel_time,
            })
            total_distance += dist
        
        return {
            "original_order": cities,
            "optimized_order": optimized,
            "total_distance_km": round(total_distance, 1),
            "route_legs": route_legs,
            "total_cities": len(cities),
        }
