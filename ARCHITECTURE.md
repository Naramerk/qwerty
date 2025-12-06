# System Architecture v2.1

## Overview

Travel Planner MAS (Multi-Agent System) использует архитектуру с несколькими специализированными агентами, координируемыми Supervisor-ом. Каждый агент отвечает за определённую область и может динамически выбирать инструменты.

## New Components

### Multi-City Support
- **MultiCityTravelRequest** schema: list of cities + total duration
- **MultiCityPlanner**: AI-driven route optimization
- **RouteOptimizer**: calculates optimal order, durations per city
- **Per-City State**: stores flights, hotels, weather for each location

### Dual Tool Selection
**Flight Search:**
- Aviasales: international flights, real-time updates
- Skyscanner: alternative source, different routes
- Supervisor decides which to use or combines both

**Hotel Search:**
- Airbnb: apartments, villas, unique stays
- Booking.com: hotels, guesthouses
- Agent filters by type, price, rating

**Weather Integration:**
- OpenWeather API for each city
- Daily forecasts
- Personalized recommendations

## System Components

### 1. Agents Layer

```
┌─────────────────────────────────────────────────────────────┐
│                     SUPERVISOR AGENT                        │
│  - ReAct reasoning loop                                     │
│  - Decides which agents to call                             │
│  - Coordinates multi-city planning                          │
└─────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
        ▼                     ▼                     ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│ Flight Search │   │ Accommodation │   │ Multi-City    │
│    Agent      │   │    Agent      │   │   Planner     │
│               │   │               │   │               │
│ Tools:        │   │ Tools:        │   │ Tools:        │
│ - Aviasales   │   │ - Airbnb      │   │ - Route Opt   │
│ - Skyscanner  │   │ - Booking     │   │ - Duration    │
└───────────────┘   └───────────────┘   └───────────────┘
        │                     │                     │
        ▼                     ▼                     ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│   Weather     │   │  Itinerary    │   │    Safety     │
│   Advisor     │   │   Planner     │   │   Advisor     │
│               │   │               │   │               │
│ Tools:        │   │ Tools:        │   │ Tools:        │
│ - OpenWeather │   │ - Tavily      │   │ - Tavily      │
└───────────────┘   └───────────────┘   └───────────────┘
```

### 2. Memory Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     SHARED MEMORY                           │
│                   (Blackboard Pattern)                      │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │   Flights   │  │   Hotels    │  │   Weather   │        │
│  │   Results   │  │   Results   │  │    Data     │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │  Itinerary  │  │   Safety    │  │   Route     │        │
│  │    Plans    │  │    Info     │  │   State     │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
└─────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│   SHORT-TERM    │  │   LONG-TERM     │  │   AGENT STATE   │
│     MEMORY      │  │     MEMORY      │  │                 │
│                 │  │                 │  │ - Reasoning     │
│ - Current ctx   │  │ - ChromaDB      │  │ - Tool calls    │
│ - Session data  │  │ - Embeddings    │  │ - Observations  │
│ - User prefs    │  │ - Past queries  │  │ - Thoughts      │
└─────────────────┘  └─────────────────┘  └─────────────────┘
```

### 3. Communication Flow

```
┌──────────────┐    Message     ┌──────────────────┐
│    User      │ ─────────────▶ │   Orchestrator   │
│   Request    │                │                  │
└──────────────┘                └────────┬─────────┘
                                         │
                    ┌────────────────────┼────────────────────┐
                    │                    │                    │
                    ▼                    ▼                    ▼
           ┌───────────────┐    ┌───────────────┐    ┌───────────────┐
           │  AgentMessage │    │  AgentMessage │    │  AgentMessage │
           │   (Flight)    │    │   (Hotel)     │    │   (Weather)   │
           └───────────────┘    └───────────────┘    └───────────────┘
                    │                    │                    │
                    └────────────────────┼────────────────────┘
                                         │
                                         ▼
                               ┌──────────────────┐
                               │  Aggregated      │
                               │    Response      │
                               └──────────────────┘
```

## Data Flow - Multi-City

```
User Input
  {"cities": ["Bangkok", "Phuket", "Chiang Mai"], "total_days": 14}
  ↓
Supervisor → validates, estimates durations
  ↓
For each city (parallel):
  ├─ Fetch weather → OpenWeather API
  ├─ Search flights between cities
  ├─ Search hotels
  ├─ Plan activities
  ├─ Check safety
  └─ Combine results
  ↓
Multi-City Planner:
  - Optimizes route
  - Adjusts durations based on activities
  - Considers weather
  ↓
Final Itinerary (all cities coordinated)
```

## Tool Selection Logic

```
FlightSearchAgent:
  - If domestic (same country) → use Aviasales
  - If international → use both (Aviasales + Skyscanner)
  - Dynamic selection based on price comparison

AccommodationAgent:
  - For luxury travelers → prioritize Booking (hotels)
  - For budget travelers → prioritize Airbnb
  - For families → filter by amenities
  - Dynamic selection by LLM decision

WeatherAdvisor:
  - OpenWeather for each location
  - Shows: temperature, precipitation, wind
  - Recommends activities based on weather
  - Warns about bad weather periods
```

## Key Design Patterns v2.1

### 1. Multi-City Orchestration
- Parallel execution per city
- Sequential inter-city flights
- Shared optimization state

### 2. Dynamic Tool Selection
- Each agent declares available tools
- LLM selects based on context
- Falls back to alternatives on failure

### 3. Weather-Aware Planning
- Integrates weather into recommendations
- Adjusts activities by weather
- Provides packing suggestions

### 4. Duration Optimization
- AI suggests optimal stay duration
- Considers: attractions, distance, flights
- User can override

## Agent Communication Protocol

### Message Types

```python
class MessageType(Enum):
    REQUEST = "request"           # Initial request from user
    AGENT_QUERY = "agent_query"   # Agent asking another agent
    TOOL_CALL = "tool_call"       # Agent calling a tool
    TOOL_RESULT = "tool_result"   # Result from tool
    AGENT_RESULT = "agent_result" # Final result from agent
    ERROR = "error"               # Error message
```

### Message Structure

```python
class AgentMessage:
    sender: str           # Agent name
    receiver: str         # Target agent or "broadcast"
    message_type: MessageType
    content: dict         # Payload
    metadata: dict        # Timestamps, correlation IDs
```

## ReAct Loop Implementation

Each agent follows the ReAct pattern:

```
1. THOUGHT: Analyze the current state and decide next action
   "User wants flights Bangkok → Phuket. I should search both Aviasales and Skyscanner."

2. ACTION: Execute the chosen tool
   tool: "aviasales_search"
   params: {origin: "BKK", destination: "HKT", date: "2025-12-19"}

3. OBSERVATION: Process tool result
   "Found 5 flights. Cheapest: $45 with Thai Airways"

4. REPEAT or RESPOND: Continue loop or return final answer
```

## API Endpoints

```
POST /api/plan
  - Single destination planning
  - Input: TravelRequest
  - Output: TravelPlan

POST /api/plan/multi-city
  - Multi-city itinerary
  - Input: MultiCityTravelRequest
  - Output: MultiCityItinerary

GET /api/weather/{city}
  - Get weather for city
  - Output: WeatherInfo

GET /api/health
  - Health check
  - Output: {status: "ok"}
```

## Error Handling

```
┌──────────────────────────────────────────────────────────┐
│                    ERROR HANDLING                        │
├──────────────────────────────────────────────────────────┤
│ Tool Failure:                                            │
│   1. Log error with context                              │
│   2. Try alternative tool (if available)                 │
│   3. Return partial results with warning                 │
│                                                          │
│ Agent Failure:                                           │
│   1. Supervisor catches exception                        │
│   2. Retry with different parameters                     │
│   3. Skip agent if non-critical                          │
│                                                          │
│ Timeout:                                                 │
│   1. Cancel long-running operations                      │
│   2. Return cached results if available                  │
│   3. Inform user about partial results                   │
└──────────────────────────────────────────────────────────┘
```

## Security Considerations

1. **Input Validation**: Pydantic models + Guardrails
2. **API Key Security**: Environment variables, no hardcoding
3. **Rate Limiting**: Per-user, per-endpoint limits
4. **Output Sanitization**: Filter sensitive data from responses

## Performance Optimizations

1. **Parallel Execution**: Agents run concurrently for different cities
2. **Caching**: Redis for frequent queries
3. **Connection Pooling**: Reuse HTTP connections
4. **Async I/O**: Non-blocking API calls
