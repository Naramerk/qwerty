#!/usr/bin/env python3
"""
🌴 ТЕСТ РЕАЛИСТИЧНЫХ ПОЛЬЗОВАТЕЛЬСКИХ ЗАПРОСОВ
Демонстрирует работу системы с естественным языком
"""

import asyncio
import sys
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

# Добавляем путь к проекту
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv(project_root / ".env")


# ============== РЕАЛИСТИЧНЫЕ ЗАПРОСЫ ПОЛЬЗОВАТЕЛЕЙ ==============

REAL_USER_QUERIES = [
    # 🇷🇺 Русские запросы
    {
        "id": "ru_beach_krabi",
        "query": "Найди варианты в Краби на 9 дней с 3 февраля 2026 года, хочу пляжный отдых и шопинг, бюджет 1500$",
        "lang": "ru",
    },
    {
        "id": "ru_thailand_tour", 
        "query": "Хочу объехать Таиланд: Бангкок, Пхукет и Чиангмай. 2 недели в марте 2026, едем вдвоём, бюджет 3000 долларов. Интересуют храмы, пляжи и местная еда",
        "lang": "ru",
    },
    {
        "id": "ru_bali_surf",
        "query": "Мечтаю на Бали! 10 дней с 20 апреля 2026, еду один, хочу сёрфинг и йогу. Могу потратить около 2000$",
        "lang": "ru",
    },
    {
        "id": "ru_vietnam_romance",
        "query": "Планируем романтическое путешествие во Вьетнам с женой. Ханой и Хошимин, 12 дней в мае 2026. Бюджет 2500$ на двоих, интересует история и стрит-фуд",
        "lang": "ru",
    },
    
    # 🇬🇧 English queries
    {
        "id": "en_phuket_solo",
        "query": "Find me options in Phuket for a week from June 1st 2026, beach and nightlife, solo traveler, $1000 budget",
        "lang": "en",
    },
    {
        "id": "en_singapore_family",
        "query": "Family trip to Singapore, 5 days starting August 15 2026, 4 people, budget $3000, looking for attractions and shopping",
        "lang": "en",
    },
]


# ============== ПАРСЕР ЕСТЕСТВЕННОГО ЯЗЫКА ==============

def parse_user_query(query: str) -> Dict[str, Any]:
    """
    Извлекает параметры путешествия из запроса на естественном языке.
    В продакшене здесь был бы LLM, сейчас используем regex.
    """
    result = {
        "cities": [],
        "start_date": "",
        "total_days": 7,
        "travelers": 1,
        "budget": 0,
        "interests": [],
        "hotel_type": "mixed",
    }
    
    q = query.lower()
    
    # === ГОРОДА ===
    cities_map = {
        # Таиланд
        "краби": "Krabi", "krabi": "Krabi",
        "пхукет": "Phuket", "phuket": "Phuket",
        "бангкок": "Bangkok", "bangkok": "Bangkok",
        "чиангмай": "Chiang Mai", "чианг май": "Chiang Mai", "chiang mai": "Chiang Mai",
        "паттайя": "Pattaya", "pattaya": "Pattaya",
        # Индонезия
        "бали": "Bali", "bali": "Bali",
        # Вьетнам
        "ханой": "Hanoi", "hanoi": "Hanoi",
        "хошимин": "Ho Chi Minh City", "ho chi minh": "Ho Chi Minh City",
        "дананг": "Da Nang", "da nang": "Da Nang",
        # Другие
        "сингапур": "Singapore", "singapore": "Singapore",
        "токио": "Tokyo", "tokyo": "Tokyo",
        "гонконг": "Hong Kong", "hong kong": "Hong Kong",
    }
    
    for pattern, city in cities_map.items():
        if pattern in q and city not in result["cities"]:
            result["cities"].append(city)
    
    # === ДАТЫ ===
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
    
    # "3 февраля 2026"
    ru_match = re.search(r"(\d{1,2})\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s+(\d{4})", q)
    if ru_match:
        day = ru_match.group(1).zfill(2)
        month = ru_months[ru_match.group(2)]
        year = ru_match.group(3)
        result["start_date"] = f"{year}-{month}-{day}"
    
    # "June 1st 2026" or "August 15 2026"
    en_match = re.search(r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})(?:st|nd|rd|th)?\s+(\d{4})", q)
    if en_match and not result["start_date"]:
        month = en_months[en_match.group(1)]
        day = en_match.group(2).zfill(2)
        year = en_match.group(3)
        result["start_date"] = f"{year}-{month}-{day}"
    
    # "в марте 2026" -> 15-е число
    if not result["start_date"]:
        for month_name, month_num in ru_months.items():
            # "марте" from "в марте"
            if month_name[:-1] in q or month_name[:-2] in q:
                year_match = re.search(r"(\d{4})", query)
                if year_match:
                    result["start_date"] = f"{year_match.group(1)}-{month_num}-15"
                    break
    
    # === ДЛИТЕЛЬНОСТЬ ===
    days_match = re.search(r"(\d+)\s*(?:дней|дня|день|days?)", q)
    if days_match:
        result["total_days"] = int(days_match.group(1))
    
    if "неделю" in q or "a week" in q or "week " in q:
        result["total_days"] = 7
    if "2 недели" in q or "две недели" in q or "two weeks" in q:
        result["total_days"] = 14
    
    # === ПУТЕШЕСТВЕННИКИ ===
    if "вдвоём" in q or "на двоих" in q or "с женой" in q or "с мужем" in q or "пара" in q:
        result["travelers"] = 2
    elif "семь" in q or "family" in q:
        result["travelers"] = 4
    elif "один" in q or "solo" in q or "еду один" in q:
        result["travelers"] = 1
    
    people_match = re.search(r"(\d+)\s*(?:человек|people|travelers?)", q)
    if people_match:
        result["travelers"] = int(people_match.group(1))
    
    # === БЮДЖЕТ ===
    # "$1000" или "1000$" или "1000 долларов"
    budget_match = re.search(r"\$\s*(\d+)|(\d+)\s*(?:\$|долларов|dollars?|usd)", q)
    if budget_match:
        result["budget"] = int(budget_match.group(1) or budget_match.group(2))
    
    budget_match2 = re.search(r"(?:бюджет|budget|потратить)[^\d]*(\d+)", q)
    if budget_match2 and result["budget"] == 0:
        result["budget"] = int(budget_match2.group(1))
    
    # === ИНТЕРЕСЫ ===
    interests_map = {
        "пляж": "beaches", "beach": "beaches", "пляжный": "beaches",
        "шопинг": "shopping", "shopping": "shopping",
        "храм": "temples", "temple": "temples",
        "еда": "local food", "food": "local food",
        "стрит-фуд": "street food", "street food": "street food",
        "сёрфинг": "surfing", "серфинг": "surfing", "surfing": "surfing",
        "йога": "yoga", "yoga": "yoga",
        "история": "history", "history": "history",
        "nightlife": "nightlife", "ночн": "nightlife",
        "attraction": "attractions", "достопримечательност": "attractions",
        "романтич": "romantic", "romantic": "romantic",
    }
    
    for keyword, interest in interests_map.items():
        if keyword in q and interest not in result["interests"]:
            result["interests"].append(interest)
    
    # === ТИП ЖИЛЬЯ ===
    if "пляж" in q or "beach" in q or "airbnb" in q:
        result["hotel_type"] = "airbnb"
    elif "отель" in q or "hotel" in q or "романтич" in q:
        result["hotel_type"] = "booking"
    
    return result


# ============== КРАСИВЫЙ ВЫВОД ==============

def print_box(title: str, content: str = "", emoji: str = "📦"):
    width = 70
    print(f"\n{'═' * width}")
    print(f"  {emoji} {title}")
    print(f"{'═' * width}")
    if content:
        print(content)


def print_query(query_data: Dict[str, Any]):
    """Красиво выводит запрос пользователя."""
    query = query_data["query"]
    lang = "🇷🇺 RU" if query_data["lang"] == "ru" else "🇬🇧 EN"
    
    print(f"\n  💬 Запрос пользователя ({lang}):")
    print(f"  ╔{'═' * 66}╗")
    # Разбиваем длинный текст
    words = query.split()
    line = ""
    for word in words:
        if len(line) + len(word) + 1 <= 64:
            line += (" " if line else "") + word
        else:
            print(f"  ║ {line:<64} ║")
            line = word
    if line:
        print(f"  ║ {line:<64} ║")
    print(f"  ╚{'═' * 66}╝")


def print_parsed(parsed: Dict[str, Any]):
    """Красиво выводит распознанные параметры."""
    print(f"\n  🔍 Распознанные параметры:")
    print(f"      📍 Города: {', '.join(parsed['cities']) or 'не определены'}")
    print(f"      📅 Дата начала: {parsed['start_date'] or 'не определена'}")
    print(f"      ⏱️  Длительность: {parsed['total_days']} дней")
    print(f"      👥 Путешественников: {parsed['travelers']}")
    print(f"      💰 Бюджет: ${parsed['budget']}")
    print(f"      ❤️  Интересы: {', '.join(parsed['interests']) or 'не указаны'}")
    print(f"      🏨 Тип жилья: {parsed['hotel_type']}")


def print_result(result: Dict[str, Any]):
    """Красиво выводит результат планирования."""
    if result.get('status') == 'error':
        print(f"\n  ❌ Ошибка: {result.get('errors', ['Unknown'])}")
        return
    
    data = result.get('data', result)
    city_plans = data.get('city_plans', [])
    total_cost = data.get('total_estimated_cost', 0)
    
    print(f"\n  ✅ РЕЗУЛЬТАТ ПЛАНИРОВАНИЯ:")
    print(f"      💵 Общая стоимость: ${total_cost:.0f}")
    print(f"      🗺️  Маршрут: {data.get('route_optimization', 'N/A')}")
    
    for cp in city_plans:
        city = cp.get('city_name', 'Unknown')
        days = cp.get('duration_days', 0)
        hotels = cp.get('hotels', [])
        arrival = cp.get('arrival_date', '')
        departure = cp.get('departure_date', '')
        
        print(f"\n      📍 {city} ({days} дней: {arrival} → {departure})")
        
        if hotels:
            print(f"         🏨 Варианты жилья:")
            for h in hotels[:3]:
                name = h.get('name', 'Unknown')[:40]
                price = h.get('price_per_night', 0)
                rating = h.get('rating', 0)
                print(f"            • {name}... (★{rating}, ${price}/ночь)")


# ============== ТЕСТ ПАРСЕРА ==============

async def test_parser():
    """Тестирует парсер естественного языка."""
    print_box("ТЕСТ ПАРСЕРА ЕСТЕСТВЕННОГО ЯЗЫКА", emoji="🧠")
    
    for query_data in REAL_USER_QUERIES:
        print_query(query_data)
        parsed = parse_user_query(query_data["query"])
        print_parsed(parsed)
        print()


# ============== ПОЛНЫЙ ТЕСТ С ORCHESTRATOR ==============

async def test_full_pipeline(query_id: str = None):
    """Полный тест: парсинг → планирование → результат."""
    
    # Выбираем запросы для теста
    if query_id:
        queries = [q for q in REAL_USER_QUERIES if q["id"] == query_id]
    else:
        # По умолчанию тестируем первые 2 запроса (чтобы не тратить много времени)
        queries = REAL_USER_QUERIES[:2]
    
    print_box("ПОЛНЫЙ ТЕСТ ПАЙПЛАЙНА С РЕАЛЬНЫМИ ЗАПРОСАМИ", emoji="🚀")
    
    # Импортируем компоненты системы
    from communication.orchestrator import TravelPlanningOrchestrator, Orchestrator
    from agents.supervisor import SupervisorAgent
    from agents.flight_search import FlightSearchAgent
    from agents.accommodation import AccommodationAgent
    from agents.multi_city_planner import MultiCityPlannerAgent
    from agents.weather_advisor import WeatherAdvisorAgent
    from agents.itinerary_planner import ItineraryPlannerAgent
    from agents.safety_advisor import SafetyAdvisorAgent
    from memory.shared_memory import SharedMemory
    
    for query_data in queries:
        print_box(f"Сценарий: {query_data['id']}", emoji="🎯")
        print_query(query_data)
        
        # 1. Парсим запрос
        parsed = parse_user_query(query_data["query"])
        print_parsed(parsed)
        
        if not parsed["cities"]:
            print(f"\n  ⚠️  Не удалось определить города, пропускаем...")
            continue
        
        if not parsed["start_date"]:
            print(f"\n  ⚠️  Не удалось определить дату, используем дефолт...")
            parsed["start_date"] = "2026-03-01"
        
        # 2. Инициализируем систему
        print(f"\n  ⚙️  Инициализация агентов...")
        
        shared_memory = SharedMemory()
        base_orchestrator = Orchestrator()
        supervisor = SupervisorAgent(orchestrator=base_orchestrator)
        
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
        
        planning_orchestrator = TravelPlanningOrchestrator(base_orchestrator)
        planning_orchestrator.build_workflow()
        
        # 3. Запускаем планирование
        print(f"  🔄 Запуск планирования...")
        
        try:
            result = await planning_orchestrator.execute(
                cities=parsed["cities"],
                start_date=parsed["start_date"],
                total_days=parsed["total_days"],
                budget=parsed["budget"],
                interests=parsed["interests"],
                preferences={
                    "hotel_type": parsed["hotel_type"],
                    "travelers": parsed["travelers"],
                }
            )
            
            print_result(result)
            
        except Exception as e:
            print(f"\n  ❌ Ошибка при планировании: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"\n{'─' * 70}")


# ============== ИНТЕРАКТИВНЫЙ РЕЖИМ ==============

async def interactive_mode():
    """Интерактивный режим: пользователь вводит запросы."""
    print_box("ИНТЕРАКТИВНЫЙ РЕЖИМ", emoji="💬")
    print("  Введите ваш запрос на естественном языке (или 'exit' для выхода)")
    print("  Примеры:")
    print("    - Хочу на Бали на неделю в апреле 2026, бюджет 1500$")
    print("    - Find me a beach vacation in Phuket, 10 days, June 2026")
    print()
    
    while True:
        try:
            query = input("  📝 Ваш запрос: ").strip()
            
            if query.lower() in ['exit', 'quit', 'q', 'выход']:
                print("\n  👋 До свидания!")
                break
            
            if not query:
                continue
            
            # Парсим
            parsed = parse_user_query(query)
            print_parsed(parsed)
            
            if not parsed["cities"]:
                print("\n  ⚠️  Не смог определить город. Попробуйте указать явно.")
                continue
            
            # Спрашиваем подтверждение
            confirm = input("\n  Запустить планирование? (y/n): ").strip().lower()
            if confirm != 'y':
                continue
            
            # Запускаем
            await test_full_pipeline_single(parsed)
            
        except KeyboardInterrupt:
            print("\n\n  👋 До свидания!")
            break
        except Exception as e:
            print(f"\n  ❌ Ошибка: {e}")


async def test_full_pipeline_single(parsed: Dict[str, Any]):
    """Запуск пайплайна для одного распознанного запроса."""
    from communication.orchestrator import TravelPlanningOrchestrator, Orchestrator
    from agents.supervisor import SupervisorAgent
    from agents.flight_search import FlightSearchAgent
    from agents.accommodation import AccommodationAgent
    from agents.multi_city_planner import MultiCityPlannerAgent
    from agents.weather_advisor import WeatherAdvisorAgent
    from agents.itinerary_planner import ItineraryPlannerAgent
    from agents.safety_advisor import SafetyAdvisorAgent
    from memory.shared_memory import SharedMemory
    
    if not parsed["start_date"]:
        parsed["start_date"] = "2026-03-01"
    
    print(f"\n  ⚙️  Инициализация системы...")
    
    shared_memory = SharedMemory()
    base_orchestrator = Orchestrator()
    supervisor = SupervisorAgent(orchestrator=base_orchestrator)
    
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
    
    planning_orchestrator = TravelPlanningOrchestrator(base_orchestrator)
    planning_orchestrator.build_workflow()
    
    print(f"  🔄 Запуск планирования для {', '.join(parsed['cities'])}...")
    
    result = await planning_orchestrator.execute(
        cities=parsed["cities"],
        start_date=parsed["start_date"],
        total_days=parsed["total_days"],
        budget=parsed["budget"],
        interests=parsed["interests"],
        preferences={
            "hotel_type": parsed["hotel_type"],
            "travelers": parsed["travelers"],
        }
    )
    
    print_result(result)


# ============== MAIN ==============

async def main():
    """Главная функция."""
    print("\n" + "🌴" * 35)
    print("     TRAVEL PLANNER - ТЕСТ РЕАЛЬНЫХ ЗАПРОСОВ")
    print("🌴" * 35)
    
    print("\n  Выберите режим:")
    print("    1. Тест парсера (только парсинг, без API)")
    print("    2. Полный тест (парсинг + планирование)")
    print("    3. Интерактивный режим")
    print()
    
    mode = input("  Ваш выбор (1/2/3): ").strip()
    
    if mode == "1":
        await test_parser()
    elif mode == "2":
        await test_full_pipeline()
    elif mode == "3":
        await interactive_mode()
    else:
        print("  Неверный выбор. Запускаю тест парсера...")
        await test_parser()
    
    print("\n" + "=" * 70)
    print("  🏁 ЗАВЕРШЕНО")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
