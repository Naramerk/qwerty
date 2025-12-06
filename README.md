# Travel Planner Multi-Agent System v2.1

## Цель проекта

Создать intelligent travel planning system для **multi-city trips** с:
- Поиском рейсов через 2 источника (Aviasales + Skyscanner)
- Поиском жилья через 2 источника (Airbnb + Booking.com)
- Планированием маршрута через несколько городов
- Рекомендациями по продолжительности пребывания
- Информацией о погоде для каждого города

## NEW v2.1 Features

### ✅ Dual Flight Search
- Aviasales API: международные рейсы, низкие цены
- Skyscanner Actor: альтернативный источник, другие маршруты
- Agent выбирает лучшие предложения от обоих

### ✅ Dual Hotel Search
- Airbnb: квартиры, виллы, уникальные места
- Booking.com: отели, апартаменты, гостевые дома
- Фильтр по типу жилья, цене, рейтингу

### ✅ Multi-City Planning
- Пользователь указывает: [Bangkok, Phuket, Chiang Mai]
- System планирует: когда вылетать из каждого города
- Оптимизирует маршрут (минимум пересадок, логичный порядок)
- Рекомендует дни в каждом городе

### ✅ Smart Duration Recommendations
- AI анализирует город: сколько дней нужно?
- Bangkok: 4 дня (столица, много достопримечательностей)
- Phuket: 3 дня (пляжи, расслабление)
- Chiang Mai: 3 дня (храмы, горы, близко к Лаосу)

### ✅ Weather Recommendations
- OpenWeather API для каждого города
- Показывает: температура, осадки, лучшее время для активности
- Адаптирует рекомендации: "В Phuket сейчас сезон дождей, возьми зонт"

## Требования курса - что реализовано

### ✅ Агенты (min 3) - у нас 7
- Supervisor: выбирает какие agents вызывать (ReAct)
- Flight Search: ищет рейсы (Aviasales + Skyscanner, dynamic selection)
- Accommodation: ищет жилье (Airbnb + Booking, dynamic selection)
- Multi-City Planner: планирует маршрут между городами
- Weather Advisor: рекомендации по погоде
- Itinerary Planner: активности в каждом городе
- Safety Advisor: информация о странах + безопасность

### ✅ Tools (min 3) - у нас 6
- Aviasales API: рейсы
- Skyscanner Actor: рейсы (Apify)
- Airbnb Actor: жилье
- Booking.com Actor: жилье
- OpenWeather API: погода
- Tavily: web search

Динамический выбор: агенты выбирают подходящие tools

### ✅ Memory системы
- Short-term: контекст агента
- Long-term: Chroma vector DB для результатов
- Shared: Blackboard для координации

### ✅ Reasoning & Coordination
- ReAct loop в каждом агенте
- Multi-city optimization
- Message passing между агентами

### ✅ Backend & Deployment
- FastAPI + Swagger UI
- Docker + docker-compose
- Pydantic schema validation
- Guardrails для безопасности

## API Tools Used

### 1. Aviasales API (Flight Search #1)
- https://support.travelpayouts.com/hc/ru/articles/203956163
- Endpoint: /v2/prices/latest
- Возвращает: список рейсов с ценами
- Параметры: origin (IATA), destination (IATA), dates

### 2. Skyscanner Actor (Flight Search #2)
- https://console.apify.com/actors/tiveIS4hgXOMtu3Hf/input
- Actor: jupri/skyscanner-flight
- Input: origin, destination, departure_date, return_date
- Output: flights with prices from multiple airlines

### 3. Airbnb Actor (Hotel Search #1)
- https://apify.com/jupri/airbnb
- Input: location, checkIn, checkOut
- Output: listings with prices, ratings, reviews

### 4. Booking.com Actor (Hotel Search #2)
- https://console.apify.com/actors/XqyIZxHDZ5OfyKy6z/input
- Actor: jupri/booking-hotels
- Input: location, checkIn, checkOut
- Output: hotels with prices, ratings, amenities

### 5. OpenWeather API (Weather)
- https://openweathermap.org/api
- Endpoint: /data/2.5/weather, /data/2.5/forecast
- Parameters: latitude, longitude, API key
- Returns: current weather, 5-day forecast, temperature, precipitation

### 6. Tavily API (Web Search)
- https://tavily.com/
- Used for: safety info, cultural facts, local guides

## Multi-City Example

User Input:
```json
{
  "cities": ["Bangkok", "Phuket", "Chiang Mai"],
  "start_date": "2025-12-15",
  "total_duration": 14,
  "interests": ["temples", "beaches", "culture"],
  "budget": 3000
}
```

System Output:
```json
{
  "itinerary": [
    {
      "city": "Bangkok",
      "arrival": "2025-12-15",
      "departure": "2025-12-19",
      "duration_recommended": 4,
      "weather": "24°C, clear, good for walking",
      "flights": ["..."],
      "hotels": ["..."],
      "activities": ["..."]
    },
    {
      "city": "Phuket",
      "arrival": "2025-12-19",
      "departure": "2025-12-22",
      "duration_recommended": 3,
      "weather": "25°C, rain season, take umbrella",
      "flights": ["..."],
      "hotels": ["..."],
      "activities": ["..."]
    },
    {
      "city": "Chiang Mai",
      "arrival": "2025-12-22",
      "departure": "2025-12-29",
      "duration_recommended": 3,
      "weather": "22°C, cool, good for hiking",
      "flights": ["..."],
      "hotels": ["..."],
      "activities": ["..."]
    }
  ],
  "total_budget_breakdown": {},
  "route_optimization": "Logical order: Bangkok → Phuket → Chiang Mai"
}
```

## Архитектура

```
User Request (MultiCityTravelRequest)
  ↓
Supervisor Agent (ReAct)
  ├─→ decides agents needed
  ├─→ extracts parameters
  └─→ coordinates execution
       ↓
    [Parallel Agents]
    ├─ Flight Search (Aviasales + Skyscanner, dynamic)
    ├─ Accommodation (Airbnb + Booking, dynamic)
    ├─ Multi-City Planner (route optimization)
    ├─ Weather Advisor (OpenWeather + recommendations)
    ├─ Itinerary (Google Places + Tavily)
    └─ Safety Advisor (Tavily)
       ↓
    Shared Memory (update with results)
       ↓
    Final Response (per-city travel plan)
```

## Как запустить

1. Clone repo
2. `cp .env.example .env` и заполнить API ключи
3. `docker-compose up --build`
4. Open http://localhost:8000/docs
5. POST /api/plan или /api/plan/multi-city

## Требования
- Python 3.10+
- Docker & docker-compose
- API ключи (см. .env.example)

## Структура проекта

```
travel-planner-mas/
├── README.md
├── ARCHITECTURE.md
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── .gitignore
│
├── agents/                    # AI Agents
│   ├── __init__.py
│   ├── base.py               # Base agent class
│   ├── supervisor.py         # Orchestration agent
│   ├── flight_search.py      # Aviasales + Skyscanner
│   ├── accommodation.py      # Airbnb + Booking
│   ├── multi_city_planner.py # Route optimization
│   ├── weather_advisor.py    # Weather recommendations
│   ├── itinerary_planner.py  # Activity planning
│   └── safety_advisor.py     # Safety information
│
├── tools/                     # External API integrations
│   ├── __init__.py
│   ├── aviasales.py          # Aviasales API
│   ├── skyscanner.py         # Skyscanner Actor (Apify)
│   ├── apify.py              # Airbnb + Google Places
│   ├── booking.py            # Booking.com Actor
│   ├── openweather.py        # Weather API
│   ├── tavily.py             # Web search
│   ├── tool_selector.py      # Dynamic tool selection
│   └── tool_registry.py      # Tool registration
│
├── memory/                    # Memory systems
│   ├── __init__.py
│   ├── short_term.py         # Agent context
│   ├── long_term.py          # ChromaDB storage
│   └── shared_memory.py      # Blackboard pattern
│
├── communication/             # Agent communication
│   ├── __init__.py
│   ├── message.py            # Message types
│   └── orchestrator.py       # Message routing
│
├── schemas/                   # Data models
│   ├── __init__.py
│   ├── models.py             # Pydantic models
│   ├── enums.py              # Enumerations
│   └── guardrails.py         # Input validation
│
├── utils/                     # Utilities
│   ├── __init__.py
│   ├── logger.py             # Logging setup
│   ├── constants.py          # IATA codes, etc.
│   ├── formatters.py         # Output formatting
│   ├── validators.py         # Data validation
│   └── route_optimizer.py    # Route calculations
│
├── config/                    # Configuration
│   ├── __init__.py
│   ├── settings.py           # App settings
│   └── prompts.py            # Agent prompts
│
├── tests/                     # Tests
│   ├── __init__.py
│   ├── test_agents.py
│   ├── test_tools.py
│   ├── test_memory.py
│   ├── test_orchestration.py
│   └── conftest.py
│
└── main.py                    # FastAPI application
```

## Лицензия

MIT License
