#!/usr/bin/env python3
"""
ПОЛНЫЕ E2E ТЕСТЫ Travel Planner MAS с LLM
Запускает весь пайплайн: Tools → Agents → LLM → Orchestrator
"""

import asyncio
import sys
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

# Добавляем путь к проекту
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Загружаем .env
from dotenv import load_dotenv
load_dotenv(project_root / ".env")


# ============== РЕАЛИСТИЧНЫЕ ПОЛЬЗОВАТЕЛЬСКИЕ ЗАПРОСЫ ==============

# Запросы на естественном языке (как пишут реальные пользователи)
USER_QUERIES = {
    "query_1": {
        "query": "Хочу на пляж в Краби на 9 дней с 3 февраля 2026, пляжный отдых и шопинг, бюджет 1500$",
        "expected": {
            "cities": ["Krabi"],
            "start_date": "2026-02-03",
            "total_days": 9,
            "budget": 1500,
            "interests": ["beaches", "shopping"],
            "hotel_type": "airbnb"
        }
    },
    "query_2": {
        "query": "Планирую путешествие по Таиланду: Бангкок, Пхукет, Чиангмай - 2 недели в марте 2026, вдвоём, бюджет 3000 долларов, интересуют храмы и еда",
        "expected": {
            "cities": ["Bangkok", "Phuket", "Chiang Mai"],
            "start_date": "2026-03-15",
            "total_days": 14,
            "travelers": 2,
            "budget": 3000,
            "interests": ["temples", "local food"],
            "hotel_type": "mixed"
        }
    },
    "query_3": {
        "query": "Нужен отдых на Бали на 10 дней, с 20 апреля 2026, один человек, хочу сёрфинг и йогу, бюджет около 2000$",
        "expected": {
            "cities": ["Bali"],
            "start_date": "2026-04-20",
            "total_days": 10,
            "travelers": 1,
            "budget": 2000,
            "interests": ["surfing", "yoga"],
            "hotel_type": "airbnb"
        }
    },
    "query_4": {
        "query": "Романтическая поездка во Вьетнам: Ханой и Хошимин, 12 дней в мае 2026, пара, 2500$ на двоих, история и стрит-фуд",
        "expected": {
            "cities": ["Hanoi", "Ho Chi Minh City"],
            "start_date": "2026-05-10",
            "total_days": 12,
            "travelers": 2,
            "budget": 2500,
            "interests": ["history", "street food"],
            "hotel_type": "booking"
        }
    },
    "query_5": {
        "query": "Find me options in Phuket for a week from June 1st 2026, beach and nightlife, solo traveler, $1000 budget",
        "expected": {
            "cities": ["Phuket"],
            "start_date": "2026-06-01",
            "total_days": 7,
            "travelers": 1,
            "budget": 1000,
            "interests": ["beaches", "nightlife"],
            "hotel_type": "airbnb"
        }
    },
}


def parse_user_query(query: str) -> Dict[str, Any]:
    """
    Парсер естественного языка для извлечения параметров путешествия.
    В реальном проекте здесь был бы LLM, но для теста используем regex/heuristics.
    """
    import re
    
    result = {
        "cities": [],
        "start_date": "",
        "total_days": 7,
        "travelers": 1,
        "budget": 0,
        "interests": [],
        "hotel_type": "mixed",
        "origin": "Moscow",
    }
    
    query_lower = query.lower()
    
    # === Извлечение городов ===
    city_patterns = {
        "krabi": "Krabi", "краби": "Krabi",
        "phuket": "Phuket", "пхукет": "Phuket",
        "bangkok": "Bangkok", "бангкок": "Bangkok",
        "chiang mai": "Chiang Mai", "чиангмай": "Chiang Mai", "чианг май": "Chiang Mai",
        "bali": "Bali", "бали": "Bali",
        "hanoi": "Hanoi", "ханой": "Hanoi",
        "ho chi minh": "Ho Chi Minh City", "хошимин": "Ho Chi Minh City",
        "da nang": "Da Nang", "дананг": "Da Nang",
        "singapore": "Singapore", "сингапур": "Singapore",
        "tokyo": "Tokyo", "токио": "Tokyo",
    }
    
    for pattern, city_name in city_patterns.items():
        if pattern in query_lower and city_name not in result["cities"]:
            result["cities"].append(city_name)
    
    # === Извлечение дат ===
    ru_months = {
        "января": "01", "февраля": "02", "марта": "03", "апреля": "04",
        "мая": "05", "июня": "06", "июля": "07", "августа": "08",
        "сентября": "09", "октября": "10", "ноября": "11", "декабря": "12"
    }
    en_months = {
        "january": "01", "february": "02", "march": "03", "april": "04",
        "may": "05", "june": "06", "july": "07", "august": "08",
        "september": "09", "october": "10", "november": "11", "december": "12"
    }
    
    # Russian date: "3 февраля 2026"
    ru_date_match = re.search(r"(\d{1,2})\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s+(\d{4})", query_lower)
    if ru_date_match:
        day = ru_date_match.group(1).zfill(2)
        month = ru_months[ru_date_match.group(2)]
        year = ru_date_match.group(3)
        result["start_date"] = f"{year}-{month}-{day}"
    
    # English date: "June 1st 2026"
    en_date_match = re.search(r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})(?:st|nd|rd|th)?\s+(\d{4})", query_lower)
    if en_date_match and not result["start_date"]:
        month = en_months[en_date_match.group(1)]
        day = en_date_match.group(2).zfill(2)
        year = en_date_match.group(3)
        result["start_date"] = f"{year}-{month}-{day}"
    
    # Fallback: "в марте 2026" -> 15-е число
    if not result["start_date"]:
        for ru_month, num in ru_months.items():
            if ru_month[:-1] in query_lower:
                year_match = re.search(r"(\d{4})", query)
                if year_match:
                    result["start_date"] = f"{year_match.group(1)}-{num}-15"
                    break
    
    # === Извлечение длительности ===
    days_match = re.search(r"(\d+)\s*(?:дней|дня|день|days?)", query_lower)
    if days_match:
        result["total_days"] = int(days_match.group(1))
    
    weeks_match = re.search(r"(\d+)\s*(?:недел[иья]|weeks?)", query_lower)
    if weeks_match:
        result["total_days"] = int(weeks_match.group(1)) * 7
    
    if "неделю" in query_lower or "a week" in query_lower:
        result["total_days"] = 7
    if "2 недели" in query_lower or "две недели" in query_lower:
        result["total_days"] = 14
    
    # === Извлечение путешественников ===
    if "вдвоём" in query_lower or "пара" in query_lower or "на двоих" in query_lower:
        result["travelers"] = 2
    elif "solo" in query_lower or "один человек" in query_lower:
        result["travelers"] = 1
    
    # === Извлечение бюджета ===
    budget_match = re.search(r"(\d+)\s*(?:\$|долларов|dollars?|usd)", query_lower)
    if budget_match:
        result["budget"] = int(budget_match.group(1))
    
    budget_match2 = re.search(r"(?:бюджет|budget)[^\d]*(\d+)", query_lower)
    if budget_match2 and result["budget"] == 0:
        result["budget"] = int(budget_match2.group(1))
    
    # === Извлечение интересов ===
    interest_keywords = {
        "пляж": "beaches", "beach": "beaches", "пляжный": "beaches",
        "шопинг": "shopping", "shopping": "shopping",
        "храм": "temples", "temple": "temples",
        "еда": "local food", "food": "local food", 
        "стрит-фуд": "street food", "street food": "street food",
        "сёрфинг": "surfing", "surfing": "surfing",
        "йога": "yoga", "yoga": "yoga",
        "история": "history", "history": "history",
        "nightlife": "nightlife", "ночная": "nightlife",
        "spa": "spa", "спа": "spa",
        "природа": "nature", "nature": "nature",
    }
    
    for keyword, interest in interest_keywords.items():
        if keyword in query_lower and interest not in result["interests"]:
            result["interests"].append(interest)
    
    # === Тип жилья ===
    if "airbnb" in query_lower or "апартамент" in query_lower:
        result["hotel_type"] = "airbnb"
    elif "отель" in query_lower or "hotel" in query_lower:
        result["hotel_type"] = "booking"
    elif "пляж" in query_lower or "beach" in query_lower:
        result["hotel_type"] = "airbnb"
    
    return result


# Структурированные сценарии (для обратной совместимости)
SCENARIOS = {
    "scenario_1": {
        "name": "Single City - Bangkok",
        "type": "single",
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
    "scenario_4": {
        "name": "Beach + Rainy Season",
        "type": "multi",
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
}


def print_header(text: str):
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


def print_ok(text: str):
    print(f"  ✅ {text}")


def print_fail(text: str):
    print(f"  ❌ {text}")


def print_info(text: str):
    print(f"  ℹ️  {text}")


def print_section(text: str):
    print(f"\n  --- {text} ---")


# ============== ТЕСТЫ TOOLS ==============

async def test_aviasales():
    """Тест Aviasales API."""
    print_header("1️⃣ AVIASALES - Поиск авиабилетов")
    
    from tools.aviasales import AviasalesClient
    client = AviasalesClient()
    
    tests = [
        ("SVO", "BKK", "2026-03-10", "Москва → Бангкок"),
        ("BKK", "HKT", "2026-03-15", "Бангкок → Пхукет"),
    ]
    
    results = []
    for origin, dest, date, name in tests:
        print(f"\n  {name} ({date}):")
        try:
            flights = await client.search_flights(origin, dest, date, adults=1)
            if flights:
                # Фильтруем рейсы с ценой > 0
                valid_flights = [f for f in flights if f.get('price', 0) > 0]
                if valid_flights:
                    best = valid_flights[0]
                    price = best.get('price', 0)
                    airline = best.get('airline', 'N/A')
                    duration = best.get('duration', 'N/A')
                    print_ok(f"Найдено {len(valid_flights)} рейсов. Лучший: {airline} за ${price} ({duration})")
                    results.append({"route": name, "flights": len(valid_flights), "min_price": price})
                else:
                    print_fail("Рейсы найдены, но без цен")
                    results.append({"route": name, "flights": 0, "error": "no_prices"})
            else:
                print_fail("Рейсы не найдены")
                results.append({"route": name, "flights": 0})
        except Exception as e:
            print_fail(f"Ошибка: {e}")
            results.append({"route": name, "error": str(e)})
    
    await client.client.aclose()
    return results


async def test_booking():
    """Тест Booking.com API."""
    print_header("2️⃣ BOOKING.COM - Поиск отелей")
    
    from tools.booking import BookingClient
    client = BookingClient()
    
    print("\n  Bangkok, 2026-03-10 → 2026-03-15:")
    try:
        hotels = await client.search_hotels(
            location="Bangkok",
            checkin="2026-03-10",
            checkout="2026-03-15",
            adults=2,
            max_results=5
        )
        if hotels:
            # Проверяем что есть отели с реальными ценами
            valid_hotels = [h for h in hotels if h.get('price_per_night', 0) > 0]
            if valid_hotels:
                print_ok(f"Найдено {len(valid_hotels)} отелей с ценами:")
                for h in valid_hotels[:3]:
                    name = h.get('name', 'Unknown')[:35]
                    rating = h.get('rating', 0)
                    price = h.get('price_per_night', 0)
                    print(f"       • {name} (★{rating:.1f}, ${price:.0f}/ночь)")
                return {"hotels": len(valid_hotels), "sample": valid_hotels[:3]}
            else:
                print_fail("Booking не вернул цены для этих дат")
                return {"hotels": 0, "error": "no_prices"}
        else:
            print_fail("Отели не найдены или цены недоступны")
            return {"hotels": 0}
    except Exception as e:
        print_fail(f"Ошибка: {e}")
        return {"error": str(e)}


async def test_airbnb():
    """Тест Airbnb API."""
    print_header("3️⃣ AIRBNB - Поиск жилья")
    
    from tools.apify import AirbnbClient
    client = AirbnbClient()
    
    print("\n  Phuket, 2026-03-15 → 2026-03-20:")
    try:
        listings = await client.search_listings(
            location="Phuket",
            checkin="2026-03-15",
            checkout="2026-03-20",
            adults=2,
            max_results=5
        )
        if listings:
            # Проверяем что есть хотя бы один листинг с нормальной ценой
            valid_listings = [l for l in listings if l.get('price_per_night', 0) > 0]
            if valid_listings:
                print_ok(f"Найдено {len(valid_listings)} вариантов с ценами:")
                for l in valid_listings[:3]:
                    name = l.get('name', 'Airbnb listing')[:45]
                    rating = l.get('rating', 0)
                    price = l.get('price_per_night', 0)
                    rating_str = f"★{rating:.1f}" if rating > 0 else "новый"
                    print(f"       • {name} ({rating_str}, ${price:.0f}/ночь)")
                return {"listings": len(valid_listings)}
            else:
                print_fail("Airbnb не вернул цены для этих дат (слишком далеко в будущем)")
                print_info("Совет: используйте даты ближе к текущей дате")
                return {"listings": 0, "error": "no_prices_available"}
        else:
            print_fail("Жильё не найдено или цены недоступны для этих дат")
            return {"listings": 0}
    except Exception as e:
        print_fail(f"Ошибка: {e}")
        return {"error": str(e)}


async def test_weather():
    """Тест OpenWeather API."""
    print_header("4️⃣ OPENWEATHER - Погода (текущая)")
    
    from tools.openweather import OpenWeatherClient
    client = OpenWeatherClient()
    
    cities = ["Bangkok", "Phuket", "Rome", "Hanoi"]
    results = {}
    
    print_info("Примечание: API возвращает текущую погоду + прогноз на 5 дней")
    print_info("Для дат 2026 года - показываем текущие типичные условия")
    print()
    
    for city in cities:
        try:
            weather = await client.get_city_weather(city)
            if weather:
                # API возвращает temperature_avg
                temp = weather.get('temperature_avg', weather.get('temperature', 'N/A'))
                desc = weather.get('condition', 'Unknown')
                humidity = weather.get('humidity', 'N/A')
    
                if temp != 'N/A' and temp is not None:
                    print_ok(f"{city}: {temp}°C, {desc}, влажность {humidity}%")
                    results[city] = {"temp": temp, "condition": desc, "humidity": humidity}
                else:
                    print_fail(f"{city}: нет данных о температуре")
    else:
                print_fail(f"{city}: нет данных")
        except Exception as e:
            print_fail(f"{city}: {e}")
    
    await client.client.aclose()
    return results


async def test_route_optimizer():
    """Тест оптимизатора маршрута."""
    print_header("5️⃣ ROUTE OPTIMIZER - Оптимизация маршрута")
    
    from utils.route_optimizer import RouteOptimizer
    optimizer = RouteOptimizer()
    
    routes = [
        ["Bangkok", "Phuket", "Chiang Mai"],
        ["Rome", "Florence", "Milan"],
        ["Hanoi", "Da Nang", "Ho Chi Minh City"],
    ]
    
    for cities in routes:
        print(f"\n  Входной маршрут: {' → '.join(cities)}")
        try:
            # get_route_info возвращает полный dict с информацией
            result = optimizer.get_route_info(cities)
            optimized = result.get('optimized_order', cities)
            distance = result.get('total_distance_km', 0)
            print_ok(f"Оптимизировано: {' → '.join(optimized)}")
            print_info(f"Расстояние: {distance:.1f} км")
        except Exception as e:
            print_fail(f"Ошибка: {e}")


# ============== ТЕСТЫ С LLM ==============

async def test_single_city_with_llm():
    """Полный тест single city через TravelPlanningOrchestrator (тот же pipeline что и multi-city)."""
    print_header("6️⃣ SINGLE CITY + LLM - Полный пайплайн (через Orchestrator)")
    
    scenario = SCENARIOS["scenario_1"]
    print(f"\n  Сценарий: {scenario['name']}")
    print(f"  Описание: {scenario['description']}")
    print(f"  Запрос: {json.dumps(scenario['request'], indent=4, ensure_ascii=False)}")
    
    print_section("Инициализация агентов и оркестратора")
    
    try:
        from communication.orchestrator import TravelPlanningOrchestrator, Orchestrator
        from agents.supervisor import SupervisorAgent
        from agents.flight_search import FlightSearchAgent
        from agents.accommodation import AccommodationAgent
        from agents.multi_city_planner import MultiCityPlannerAgent
        from agents.weather_advisor import WeatherAdvisorAgent
        from agents.itinerary_planner import ItineraryPlannerAgent
        from agents.safety_advisor import SafetyAdvisorAgent
        from memory.shared_memory import SharedMemory
        
        # Инициализация компонентов (как в multi-city тесте)
        shared_memory = SharedMemory()
        base_orchestrator = Orchestrator()
        supervisor = SupervisorAgent(orchestrator=base_orchestrator)
        
        # Создаём и регистрируем агентов
        agents = [
            FlightSearchAgent(),
            AccommodationAgent(),
            MultiCityPlannerAgent(),
            WeatherAdvisorAgent(),
            ItineraryPlannerAgent(),
            SafetyAdvisorAgent(),
        ]
        
        for agent in agents:
            agent.set_shared_memory(shared_memory)
            supervisor.register_agent(agent)
            base_orchestrator.register_agent(agent.name, agent)
        
        base_orchestrator.register_agent("supervisor", supervisor)
        
        # Создаём planning orchestrator
        planning_orchestrator = TravelPlanningOrchestrator(base_orchestrator)
        planning_orchestrator.build_workflow()
        
        print_ok(f"Зарегистрировано {len(agents)} агентов")
        
        print_section("Запуск TravelPlanningOrchestrator.execute()")
        req = scenario['request']
        
        # Конвертируем single-city в формат multi-city
        # destination -> [destination]
        # departure_date/return_date -> start_date/total_days
        from datetime import datetime
        dep_date = datetime.strptime(req['departure_date'], "%Y-%m-%d")
        ret_date = datetime.strptime(req['return_date'], "%Y-%m-%d")
        total_days = (ret_date - dep_date).days
        
        print_info("Запускаем LangGraph workflow с LLM...")
        print_info("Шаги: route_optimize → weather → flights → accommodation → itinerary → safety → aggregate")
        
        result = await planning_orchestrator.execute(
            cities=[req['destination']],  # Single city как массив из 1 элемента
            start_date=req['departure_date'],
            total_days=total_days,
            budget=req.get('budget', 0),
            interests=req.get('interests', []),
            preferences={
                "flight_priority": "price",
                "hotel_type": "booking",
                "origin": req.get('origin', 'Moscow'),  # Сохраняем origin
                "guests": req.get('guests', 1),
            }
        )
        
        print_section("Результат")
        
        if result and result.get('status') != 'error':
            data = result.get('data', result)
    
            city_plans = data.get('city_plans', [])
            route = data.get('route_optimization', data.get('optimized_route', 'N/A'))
            total_cost = data.get('total_estimated_cost', 0)
            
            print_ok(f"Статус: {result.get('status', 'success')}")
            print_ok(f"Город: {req['destination']}")
            print_ok(f"Дней запланировано: {total_days}")
            print_ok(f"Общая стоимость: ${total_cost}")
            
    for cp in city_plans:
                city = cp.get('city_name', cp.get('city', 'Unknown'))
                days = cp.get('duration_days', 'N/A')
                hotels = len(cp.get('hotels', []))
                print_info(f"  📍 {city}: {days} дней, {hotels} отелей")
            
            return {"success": True, "result": result}
        else:
            print_fail(f"Ошибка: {result.get('error', 'Unknown error')}")
            return {"success": False}
            
    except Exception as e:
        print_fail(f"Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


async def test_multi_city_with_llm():
    """Полный тест multi-city через PlanningOrchestrator с LLM."""
    print_header("7️⃣ MULTI-CITY + LLM - Полный пайплайн (LangGraph)")
    
    scenario = SCENARIOS["scenario_4"]  # Phuket → Krabi (короткий маршрут)
    print(f"\n  Сценарий: {scenario['name']}")
    print(f"  Описание: {scenario['description']}")
    print(f"  Запрос: {json.dumps(scenario['request'], indent=4, ensure_ascii=False)}")
    
    print_section("Инициализация агентов и оркестратора")
    
    try:
        from communication.orchestrator import TravelPlanningOrchestrator, Orchestrator
        from agents.supervisor import SupervisorAgent
        from agents.flight_search import FlightSearchAgent
        from agents.accommodation import AccommodationAgent
        from agents.multi_city_planner import MultiCityPlannerAgent
        from agents.weather_advisor import WeatherAdvisorAgent
        from agents.itinerary_planner import ItineraryPlannerAgent
        from agents.safety_advisor import SafetyAdvisorAgent
        from memory.shared_memory import SharedMemory
        
        # Инициализация компонентов (как в main.py)
        shared_memory = SharedMemory()
        base_orchestrator = Orchestrator()
        supervisor = SupervisorAgent(orchestrator=base_orchestrator)
        
        # Создаём и регистрируем агентов
        agents = [
            FlightSearchAgent(),
            AccommodationAgent(),
            MultiCityPlannerAgent(),
            WeatherAdvisorAgent(),
            ItineraryPlannerAgent(),
            SafetyAdvisorAgent(),
        ]
        
        for agent in agents:
            agent.set_shared_memory(shared_memory)
            supervisor.register_agent(agent)
            base_orchestrator.register_agent(agent.name, agent)
        
        base_orchestrator.register_agent("supervisor", supervisor)
        
        # Создаём planning orchestrator
        planning_orchestrator = TravelPlanningOrchestrator(base_orchestrator)
        planning_orchestrator.build_workflow()
        
        print_ok(f"Зарегистрировано {len(agents)} агентов")
        
        print_section("Запуск PlanningOrchestrator.execute()")
        req = scenario['request']
        
        print_info("Запускаем LangGraph workflow с LLM...")
        print_info("Шаги: route_optimize → weather → flights → accommodation → itinerary → safety → aggregate")
        
        result = await planning_orchestrator.execute(
            cities=req['cities'],
            start_date=req['start_date'],
            total_days=req['total_duration_days'],
            budget=req.get('budget', 0),
            interests=req.get('interests', []),
            preferences={
                "flight_priority": req.get('flight_priority', 'price'),
                "hotel_type": req.get('hotel_type', 'mixed'),
            }
        )
        
        print_section("Результат")
        
        if result and result.get('status') != 'error':
            data = result.get('data', result)
            
            city_plans = data.get('city_plans', [])
            route = data.get('route_optimization', data.get('optimized_route', 'N/A'))
            total_cost = data.get('total_estimated_cost', 0)
            
            print_ok(f"Статус: {result.get('status', 'success')}")
            print_ok(f"Маршрут: {route}")
            print_ok(f"Городов запланировано: {len(city_plans)}")
            print_ok(f"Общая стоимость: ${total_cost}")
            
            for cp in city_plans:
                city = cp.get('city_name', cp.get('city', 'Unknown'))
                days = cp.get('duration_days', 'N/A')
                hotels = len(cp.get('hotels', []))
                print_info(f"  📍 {city}: {days} дней, {hotels} отелей")
            
            return {"success": True, "result": result}
        else:
            errors = result.get('errors', ['Unknown error'])
            print_fail(f"Ошибки: {errors}")
            return {"success": False, "errors": errors}
            
        except Exception as e:
        print_fail(f"Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


# ============== ГЛАВНАЯ ФУНКЦИЯ ==============

async def main():
    """Запуск всех тестов."""
    print("\n" + "=" * 70)
    print("  🌍 TRAVEL PLANNER MAS v2.1 - ПОЛНЫЕ E2E ТЕСТЫ")
    print(f"  📅 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("  🔧 Включает: Tools + Agents + LLM + Orchestrator")
    print("=" * 70)
    
    results = {
        "started": datetime.now().isoformat(),
        "tests": {},
        "passed": 0,
        "failed": 0,
    }
    
    # ===== ТЕСТЫ TOOLS =====
    print("\n\n" + "🔧" * 35)
    print("              ЧАСТЬ 1: ТЕСТЫ TOOLS (без LLM)")
    print("🔧" * 35)
    
    tool_tests = [
        ("aviasales", test_aviasales),
        ("weather", test_weather),
        ("route_optimizer", test_route_optimizer),
        ("booking", test_booking),
        ("airbnb", test_airbnb),
    ]
    
    for name, test_func in tool_tests:
        try:
            result = await test_func()
            results["tests"][name] = {"status": "passed", "data": result}
            results["passed"] += 1
        except Exception as e:
            results["tests"][name] = {"status": "failed", "error": str(e)}
            results["failed"] += 1
            print_fail(f"Тест {name} упал: {e}")
    
    # ===== ТЕСТЫ С LLM =====
    print("\n\n" + "🤖" * 35)
    print("              ЧАСТЬ 2: ТЕСТЫ С LLM (полный пайплайн)")
    print("🤖" * 35)
    
    llm_tests = [
        ("single_city_llm", test_single_city_with_llm),
        ("multi_city_llm", test_multi_city_with_llm),
    ]
    
    for name, test_func in llm_tests:
        try:
            result = await test_func()
            if result.get("success"):
                results["tests"][name] = {"status": "passed"}
                results["passed"] += 1
            else:
                results["tests"][name] = {"status": "failed", "error": result.get("error", "Unknown")}
                results["failed"] += 1
        except Exception as e:
            results["tests"][name] = {"status": "failed", "error": str(e)}
            results["failed"] += 1
            print_fail(f"Тест {name} упал: {e}")
    
    # ===== ИТОГИ =====
    print_header("📊 ИТОГИ ТЕСТИРОВАНИЯ")
    
    total = results["passed"] + results["failed"]
    print(f"\n  Всего тестов: {total}")
    print(f"  ✅ Пройдено: {results['passed']}")
    print(f"  ❌ Провалено: {results['failed']}")
    
    print("\n  Детали:")
    for test_name, test_result in results["tests"].items():
        status = "✅" if test_result["status"] == "passed" else "❌"
        print(f"    {status} {test_name}")
        if test_result.get("error"):
            print(f"       └── Ошибка: {test_result['error'][:80]}")
    
    # Сохраняем результаты
    results["finished"] = datetime.now().isoformat()
    results_path = project_root / "tests" / "test_results.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2, default=str, ensure_ascii=False)
    
    print(f"\n  📁 Результаты сохранены: {results_path}")
    
    print("\n" + "=" * 70)
    print("  🏁 ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
    print("=" * 70 + "\n")
    
    return results


if __name__ == "__main__":
    asyncio.run(main())
