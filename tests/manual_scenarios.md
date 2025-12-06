# Manual Test Scenarios for Travel Planner MAS v2.1

## Описание

Этот документ содержит 5 реалистичных пользовательских сценариев для тестирования всего pipeline multi-agent системы планирования путешествий.

---

## Сценарий 1 — Один город, фиксированные даты

### Описание пользователя:
> «Хочу слетать в Бангкок на 7 дней в декабре из Москвы, один человек, бюджет около 1200 долларов. Нужны перелёт, жильё и примерный план по дням. Можно и отели, и квартиры.»

### Endpoint: `POST /api/plan`

### JSON Request:
```json
{
  "destination": "Bangkok",
  "origin": "Moscow",
  "departure_date": "2025-12-10",
  "return_date": "2025-12-17",
  "budget": 1200,
  "travelers": 1,
  "interests": ["temples", "street food", "night markets"],
  "special_requests": "Both hotels and apartments are ok"
}
```

### Ожидаемый результат:
- ✅ HTTP 200
- ✅ Перелёты из Aviasales и Skyscanner
- ✅ Жильё из Airbnb и Booking.com
- ✅ Погода для Бангкока
- ✅ План активностей на 7 дней

---

## Сценарий 2 — Multi-city, Юго-Восточная Азия (Таиланд)

### Описание пользователя:
> «Хочу 2 недели в Юго-Восточной Азии: Бангкок, Пхукет и Чианг Май. Даты начала поездки фиксированы, 2 человека, общий бюджет 3000 долларов. Пусть система сама предложит, сколько дней в каждом городе, оптимальный порядок и перелёты между городами.»

### Endpoint: `POST /api/plan/multi-city`

### JSON Request:
```json
{
  "cities": ["Bangkok", "Phuket", "Chiang Mai"],
  "start_date": "2025-12-05",
  "total_duration_days": 14,
  "travelers": 2,
  "budget": 3000,
  "interests": ["temples", "beaches", "local food"],
  "flight_priority": "price",
  "hotel_type": "mixed"
}
```

### Ожидаемый результат:
- ✅ HTTP 200
- ✅ Оптимизированный маршрут (географически логичный)
- ✅ Рекомендованное количество дней в каждом городе
- ✅ Перелёты между городами
- ✅ Жильё в каждом городе
- ✅ Погода для всех трёх городов
- ✅ Рекомендации по одежде

---

## Сценарий 3 — Multi-city, Европа, акцент на погоде

### Описание пользователя:
> «Планирую весеннюю поездку: Рим, Флоренция и Милан на 10–12 дней. Хочу, чтобы система учла погоду и подсказала, где больше времени провести, и какие активности выбрать в плохую погоду. Путешествую один, бюджет 2000 евро.»

### Endpoint: `POST /api/plan/multi-city`

### JSON Request:
```json
{
  "cities": ["Rome", "Florence", "Milan"],
  "start_date": "2025-04-10",
  "total_duration_days": 11,
  "travelers": 1,
  "budget": 2000,
  "interests": ["museums", "historical sights", "cafes"],
  "flight_priority": "time",
  "hotel_type": "booking"
}
```

### Ожидаемый результат:
- ✅ HTTP 200
- ✅ Маршрут по Италии (Рим → Флоренция → Милан или оптимизированный)
- ✅ Прогноз погоды на апрель
- ✅ Рекомендации по активностям в зависимости от погоды
- ✅ Больше indoor-активностей при дождливой погоде

---

## Сценарий 4 — Пляжи + сезон дождей

### Описание пользователя:
> «Хочу на 9 дней в Пхукет и Краби в сезон дождей. Важно, чтобы система честно показала погоду, дала рекомендации по одежде и предложила активности на случай сильных дождей.»

### Endpoint: `POST /api/plan/multi-city`

### JSON Request:
```json
{
  "cities": ["Phuket", "Krabi"],
  "start_date": "2025-10-01",
  "total_duration_days": 9,
  "travelers": 2,
  "budget": 1800,
  "interests": ["beaches", "island hopping", "spa"],
  "flight_priority": "price",
  "hotel_type": "airbnb"
}
```

### Ожидаемый результат:
- ✅ HTTP 200
- ✅ Честная информация о сезоне дождей
- ✅ Рекомендации по одежде (зонт, дождевик)
- ✅ Indoor-альтернативы (спа, массаж)
- ✅ Предупреждения о погоде
- ✅ Только Airbnb в результатах жилья

---

## Сценарий 5 — Бюджетная поездка, много городов (Вьетнам)

### Описание пользователя:
> «Бюджетная поездка на 15 дней: Ханой, Дананг, Хойан и Хошимин. Бюджет максимум 1500 долларов, хочу, чтобы система предложила оптимальный маршрут с учётом стоимости перелётов и жилья, и указала, где лучше "сэкономить" дни.»

### Endpoint: `POST /api/plan/multi-city`

### JSON Request:
```json
{
  "cities": ["Hanoi", "Da Nang", "Hoi An", "Ho Chi Minh City"],
  "start_date": "2025-03-05",
  "total_duration_days": 15,
  "travelers": 1,
  "budget": 1500,
  "interests": ["street food", "history", "nature"],
  "flight_priority": "price",
  "hotel_type": "mixed"
}
```

### Ожидаемый результат:
- ✅ HTTP 200
- ✅ Оптимизированный маршрут по Вьетнаму
- ✅ Рекомендации по распределению бюджета
- ✅ Акцент на бюджетных вариантах жилья и перелётов
- ✅ Указание, где можно "сэкономить" дни

---

## Проверка компонентов

Для каждого сценария проверить:

### Агенты:
- [ ] `supervisor` — координация
- [ ] `flight_search` — поиск рейсов
- [ ] `accommodation` — поиск жилья
- [ ] `multi_city_planner` — оптимизация маршрута
- [ ] `weather_advisor` — погода и рекомендации
- [ ] `itinerary_planner` — планирование активностей
- [ ] `safety_advisor` — безопасность

### Tools:
- [ ] Aviasales API
- [ ] Skyscanner (Apify)
- [ ] Airbnb (Apify)
- [ ] Booking.com (Apify)
- [ ] OpenWeather API
- [ ] Tavily Search

### Память:
- [ ] SharedMemory работает
- [ ] LongTermMemory кеширует результаты
- [ ] Повторные запросы быстрее (кеш)

---

## Как запустить тесты

```bash
# 1. Убедиться что сервер запущен
curl http://localhost:8000/api/health

# 2. Запустить сценарий 1 (single city)
curl -X POST http://localhost:8000/api/plan \
  -H "Content-Type: application/json" \
  -d '{"destination":"Bangkok","origin":"Moscow",...}'

# 3. Запустить сценарий 2-5 (multi-city)
curl -X POST http://localhost:8000/api/plan/multi-city \
  -H "Content-Type: application/json" \
  -d '{"cities":["Bangkok","Phuket","Chiang Mai"],...}'
```
