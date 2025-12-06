#!/usr/bin/env python3
"""
End-to-End Test Script for Travel Planner MAS v2.1
Tests all 5 scenarios from manual_scenarios.md
"""

import asyncio
import httpx
import json
import time
from datetime import datetime
from typing import Dict, Any, Optional

BASE_URL = "http://localhost:8000"
TIMEOUT = 600  # 10 minutes per request (Apify actors can be slow)

# Test scenarios
SCENARIOS = {
    "scenario_1": {
        "name": "Single City - Bangkok",
        "endpoint": "/api/plan",
        "description": "7 дней в Бангкоке из Москвы, бюджет $1200",
        "request": {
            "destination": "Bangkok",
            "origin": "Moscow",
            "departure_date": "2026-03-10",
            "return_date": "2026-03-17",
            "budget": 1200,
            "guests": 1,
            "interests": ["temples", "street food", "night markets"]
        }
    },
    "scenario_2": {
        "name": "Multi-city Thailand",
        "endpoint": "/api/plan/multi-city",
        "description": "14 дней: Bangkok → Phuket → Chiang Mai, бюджет $3000",
        "request": {
            "cities": ["Bangkok", "Phuket", "Chiang Mai"],
            "start_date": "2026-03-15",
            "total_duration_days": 14,
            "travelers": 2,
            "budget": 3000,
            "interests": ["temples", "beaches", "local food"],
            "flight_priority": "price",
            "hotel_type": "mixed"
        }
    },
    "scenario_3": {
        "name": "Multi-city Europe (Italy)",
        "endpoint": "/api/plan/multi-city",
        "description": "11 дней: Rome → Florence → Milan, бюджет €2000",
        "request": {
            "cities": ["Rome", "Florence", "Milan"],
            "start_date": "2026-04-10",
            "total_duration_days": 11,
            "travelers": 1,
            "budget": 2000,
            "interests": ["museums", "historical sights", "cafes"],
            "flight_priority": "time",
            "hotel_type": "booking"
        }
    },
    "scenario_4": {
        "name": "Beach + Rainy Season",
        "endpoint": "/api/plan/multi-city",
        "description": "9 дней: Phuket → Krabi в сезон дождей",
        "request": {
            "cities": ["Phuket", "Krabi"],
            "start_date": "2026-10-01",
            "total_duration_days": 9,
            "travelers": 2,
            "budget": 1800,
            "interests": ["beaches", "island hopping", "spa"],
            "flight_priority": "price",
            "hotel_type": "airbnb"
        }
    },
    "scenario_5": {
        "name": "Budget Vietnam",
        "endpoint": "/api/plan/multi-city",
        "description": "15 дней по Вьетнаму, бюджет $1500",
        "request": {
            "cities": ["Hanoi", "Da Nang", "Ho Chi Minh City"],
            "start_date": "2026-03-05",
            "total_duration_days": 15,
            "travelers": 1,
            "budget": 1500,
            "interests": ["street food", "history", "nature"],
            "flight_priority": "price",
            "hotel_type": "mixed"
        }
    }
}


def print_header(text: str):
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


def print_section(text: str):
    print(f"\n--- {text} ---")


async def run_scenario(client: httpx.AsyncClient, scenario_id: str, scenario: Dict[str, Any]) -> Dict[str, Any]:
    """Run a single test scenario."""
    print_header(f"SCENARIO: {scenario['name']}")
    print(f"Description: {scenario['description']}")
    print(f"Endpoint: {scenario['endpoint']}")
    
    start_time = time.time()
    result = {
        "scenario_id": scenario_id,
        "name": scenario["name"],
        "success": False,
        "execution_time": 0,
        "response_size": 0,
        "details": {}
    }
    
    try:
        print_section("Sending Request")
        print(f"Request body: {json.dumps(scenario['request'], indent=2)[:500]}...")
        
        response = await client.post(
            f"{BASE_URL}{scenario['endpoint']}",
            json=scenario["request"],
            timeout=TIMEOUT
        )
        
        end_time = time.time()
        result["execution_time"] = round(end_time - start_time, 2)
        result["status_code"] = response.status_code
        result["response_size"] = len(response.content)
        
        print_section("Response")
        print(f"Status Code: {response.status_code}")
        print(f"Execution Time: {result['execution_time']}s")
        print(f"Response Size: {result['response_size']} bytes")
        
        data = response.json()
        result["success"] = data.get("success", False)
        
        if result["success"]:
            print("\n✅ SUCCESS!")
            analyze_response(data, scenario["endpoint"], result)
        else:
            print(f"\n❌ FAILED: {data.get('message', 'Unknown error')}")
            result["error"] = data.get("message", "Unknown error")
            
    except httpx.TimeoutException:
        result["error"] = "Request timed out"
        print(f"\n❌ TIMEOUT after {TIMEOUT}s")
    except Exception as e:
        result["error"] = str(e)
        print(f"\n❌ ERROR: {e}")
    
    return result


def analyze_response(data: Dict[str, Any], endpoint: str, result: Dict[str, Any]):
    """Analyze and print response details."""
    response_data = data.get("data", {})
    
    if endpoint == "/api/plan":
        # Single city response
        analyze_single_city(response_data, result)
    else:
        # Multi-city response
        analyze_multi_city(response_data, result)


def analyze_single_city(data: Dict[str, Any], result: Dict[str, Any]):
    """Analyze single city response."""
    print_section("Analysis")
    
    # Check for key components
    plan = data.get("plan", data)
    
    flights = plan.get("flights", [])
    hotels = plan.get("accommodation", plan.get("hotels", []))
    weather = plan.get("weather", {})
    activities = plan.get("activities", [])
    
    result["details"] = {
        "flights_count": len(flights) if isinstance(flights, list) else 0,
        "hotels_count": len(hotels) if isinstance(hotels, list) else 0,
        "has_weather": bool(weather),
        "activities_count": len(activities) if isinstance(activities, list) else 0
    }
    
    print(f"Flights found: {result['details']['flights_count']}")
    print(f"Hotels found: {result['details']['hotels_count']}")
    print(f"Weather data: {'Yes' if result['details']['has_weather'] else 'No'}")
    print(f"Activities: {result['details']['activities_count']}")


def analyze_multi_city(data: Dict[str, Any], result: Dict[str, Any]):
    """Analyze multi-city response."""
    print_section("Analysis")
    
    city_plans = data.get("city_plans", [])
    route = data.get("route_optimization", "N/A")
    total_cost = data.get("total_estimated_cost", 0)
    packing = data.get("packing_list", [])
    
    result["details"] = {
        "cities_count": len(city_plans),
        "route": route,
        "total_cost": total_cost,
        "packing_items": len(packing),
        "cities": []
    }
    
    print(f"Route: {route}")
    print(f"Total Estimated Cost: ${total_cost}")
    print(f"Packing List: {len(packing)} items")
    
    if packing:
        print(f"  Items: {', '.join(packing[:5])}{'...' if len(packing) > 5 else ''}")
    
    print_section("City Plans")
    for cp in city_plans:
        city_info = {
            "name": cp.get("city_name", "Unknown"),
            "duration": cp.get("duration_days", 0),
            "arrival": cp.get("arrival_date", "N/A"),
            "departure": cp.get("departure_date", "N/A"),
            "flights": len(cp.get("flights_to_city", [])),
            "hotels": len(cp.get("hotels", [])),
            "weather_condition": cp.get("weather", {}).get("condition", "N/A"),
            "weather_temp": cp.get("weather", {}).get("temperature_avg", "N/A"),
            "activities": len(cp.get("activities", []))
        }
        result["details"]["cities"].append(city_info)
        
        print(f"\n  📍 {city_info['name']}")
        print(f"     Duration: {city_info['duration']} days ({city_info['arrival']} → {city_info['departure']})")
        print(f"     Weather: {city_info['weather_temp']}°C, {city_info['weather_condition']}")
        print(f"     Flights: {city_info['flights']}, Hotels: {city_info['hotels']}, Activities: {city_info['activities']}")


async def test_utilities():
    """Test utility endpoints first."""
    print_header("TESTING UTILITY ENDPOINTS")
    
    async with httpx.AsyncClient() as client:
        # Health check
        print_section("Health Check")
        try:
            r = await client.get(f"{BASE_URL}/api/health", timeout=10)
            data = r.json()
            print(f"Status: {data.get('status')}")
            print(f"Version: {data.get('version')}")
            services = data.get('services', {})
            for svc, status in services.items():
                print(f"  - {svc}: {status}")
        except Exception as e:
            print(f"❌ Health check failed: {e}")
            return False
        
        # Weather test
        print_section("Weather API Test")
        try:
            r = await client.get(f"{BASE_URL}/api/weather/Bangkok", timeout=30)
            data = r.json()
            if data.get("success"):
                w = data.get("data", {})
                print(f"Bangkok: {w.get('temperature_avg')}°C, {w.get('condition')}")
            else:
                print(f"Weather failed: {data.get('message')}")
        except Exception as e:
            print(f"❌ Weather test failed: {e}")
        
        # Route optimizer test
        print_section("Route Optimizer Test")
        try:
            r = await client.get(
                f"{BASE_URL}/api/multi-city/optimal-route",
                params={"cities": "Bangkok,Phuket,Chiang Mai"},
                timeout=10
            )
            data = r.json()
            if data.get("success"):
                d = data.get("data", {})
                print(f"Optimized: {' → '.join(d.get('optimized_order', []))}")
                print(f"Total distance: {d.get('total_distance_km')} km")
            else:
                print(f"Route optimizer failed: {data.get('message')}")
        except Exception as e:
            print(f"❌ Route optimizer failed: {e}")
        
        # Flight search test
        print_section("Flight Search Test")
        try:
            r = await client.get(
                f"{BASE_URL}/api/search/flights",
                params={
                    "origin": "BKK",
                    "destination": "HKT",
                    "departure_date": "2025-12-20"
                },
                timeout=60
            )
            data = r.json()
            if data.get("success"):
                flights = data.get("data", {}).get("flights", [])
                print(f"Found {len(flights)} flights")
                for f in flights[:3]:
                    print(f"  - {f.get('airline')}: ${f.get('price')} ({f.get('source')})")
            else:
                print(f"Flight search failed: {data.get('message')}")
        except Exception as e:
            print(f"❌ Flight search failed: {e}")
    
    return True


async def main():
    """Main test runner."""
    print("\n" + "=" * 60)
    print("  TRAVEL PLANNER MAS v2.1 - END-TO-END TESTS")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # Test utilities first
    if not await test_utilities():
        print("\n❌ Utility tests failed. Aborting.")
        return
    
    # Run all scenarios
    results = []
    async with httpx.AsyncClient() as client:
        for scenario_id, scenario in SCENARIOS.items():
            result = await run_scenario(client, scenario_id, scenario)
            results.append(result)
            
            # Small delay between scenarios
            await asyncio.sleep(2)
    
    # Print summary
    print_header("TEST SUMMARY")
    
    passed = sum(1 for r in results if r["success"])
    failed = len(results) - passed
    
    print(f"\nTotal Scenarios: {len(results)}")
    print(f"Passed: {passed} ✅")
    print(f"Failed: {failed} ❌")
    
    print("\n" + "-" * 60)
    for r in results:
        status = "✅" if r["success"] else "❌"
        print(f"{status} {r['name']}: {r['execution_time']}s")
        if not r["success"] and "error" in r:
            print(f"   Error: {r['error'][:100]}")
    
    print("\n" + "=" * 60)
    print(f"  Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # Save results to file
    with open("/Users/nargiza/PycharmProjects/PythonProject13/travel-planner-mas/tests/test_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("\nResults saved to tests/test_results.json")


if __name__ == "__main__":
    asyncio.run(main())
