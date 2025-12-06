"""
Memory module for Travel Planner MAS.

Contains memory systems:
- Short-term: Agent context and session data
- Long-term: ChromaDB for persistent storage
- Shared: Blackboard pattern for agent coordination

Multi-city support:
- CityContext: Per-city planning context
- MultiCityContext: Full multi-city planning state
- MultiCityPlanState: Shared state for multi-city coordination
"""

from .short_term import (
    ShortTermMemory,
    ConversationMemory,
    MemoryItem,
    CityContext,
    MultiCityContext,
)
from .long_term import (
    LongTermMemory,
    TravelResultsMemory,
)
from .shared_memory import (
    SharedMemory,
    SharedState,
    CityPlanState,
    MultiCityPlanState,
)

__all__ = [
    # Short-term
    "ShortTermMemory",
    "ConversationMemory",
    "MemoryItem",
    "CityContext",
    "MultiCityContext",
    # Long-term
    "LongTermMemory",
    "TravelResultsMemory",
    # Shared
    "SharedMemory",
    "SharedState",
    "CityPlanState",
    "MultiCityPlanState",
]
