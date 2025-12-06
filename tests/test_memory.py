"""
Tests for memory systems.
"""

import pytest
from datetime import datetime


class TestShortTermMemory:
    """Tests for ShortTermMemory."""
    
    def test_add_and_retrieve(self, short_term_memory):
        """Test adding and retrieving memory items."""
        short_term_memory.add("First item")
        short_term_memory.add("Second item")
        
        recent = short_term_memory.get_recent(2)
        assert len(recent) == 2
        assert recent[0].content == "First item"
        assert recent[1].content == "Second item"
    
    def test_max_size_limit(self):
        """Test that memory respects max size limit."""
        from memory.short_term import ShortTermMemory
        
        memory = ShortTermMemory(max_size=3)
        
        memory.add("Item 1")
        memory.add("Item 2")
        memory.add("Item 3")
        memory.add("Item 4")  # Should push out Item 1
        
        all_items = memory.get_all()
        assert len(all_items) == 3
        assert all_items[0].content == "Item 2"
    
    def test_context_storage(self, short_term_memory):
        """Test context variable storage."""
        short_term_memory.set_context("user_id", "123")
        short_term_memory.set_context("destination", "Bangkok")
        
        assert short_term_memory.get_context("user_id") == "123"
        assert short_term_memory.get_context("destination") == "Bangkok"
        assert short_term_memory.get_context("missing") is None
        assert short_term_memory.get_context("missing", "default") == "default"
    
    def test_search(self, short_term_memory):
        """Test keyword search in memory."""
        short_term_memory.add("Flight to Bangkok")
        short_term_memory.add("Hotel in Phuket")
        short_term_memory.add("Weather in Bangkok")
        
        results = short_term_memory.search("Bangkok")
        assert len(results) == 2
    
    def test_clear(self, short_term_memory):
        """Test clearing memory."""
        short_term_memory.add("Item 1")
        short_term_memory.set_context("key", "value")
        
        short_term_memory.clear()
        
        assert len(short_term_memory) == 0
        assert short_term_memory.get_context("key") is None


class TestSharedMemory:
    """Tests for SharedMemory."""
    
    def test_create_session(self, shared_memory):
        """Test creating a session."""
        state = shared_memory.create_session(
            request_id="test_123",
            user_query="Plan a trip",
            parameters={"destination": "Bangkok"}
        )
        
        assert state.request_id == "test_123"
        assert state.user_query == "Plan a trip"
        assert state.parameters["destination"] == "Bangkok"
    
    def test_get_session(self, shared_memory):
        """Test retrieving a session."""
        shared_memory.create_session("test_123", "Test query")
        
        state = shared_memory.get_session("test_123")
        assert state is not None
        assert state.request_id == "test_123"
        
        missing = shared_memory.get_session("nonexistent")
        assert missing is None
    
    def test_store_agent_result(self, shared_memory):
        """Test storing agent results."""
        shared_memory.create_session("test_123", "Test query")
        
        shared_memory.store_agent_result(
            "test_123",
            "flight_search",
            {"flights": [{"price": 150}]}
        )
        
        state = shared_memory.get_session("test_123")
        assert len(state.flight_results) == 1
        assert "flight_search" in state.completed_agents
    
    def test_store_city_data(self, shared_memory):
        """Test storing city-specific data."""
        shared_memory.create_session("test_123", "Test query")
        
        shared_memory.store_city_data(
            "test_123",
            "Bangkok",
            "weather",
            {"temperature": 32}
        )
        
        weather = shared_memory.get_city_data("test_123", "Bangkok", "weather")
        assert weather["temperature"] == 32
    
    def test_mark_agents(self, shared_memory):
        """Test marking agents as pending/completed."""
        shared_memory.create_session("test_123", "Test query")
        
        shared_memory.mark_agent_pending("test_123", "flight_search")
        state = shared_memory.get_session("test_123")
        assert "flight_search" in state.pending_agents
        
        shared_memory.mark_agent_completed("test_123", "flight_search")
        state = shared_memory.get_session("test_123")
        assert "flight_search" not in state.pending_agents
        assert "flight_search" in state.completed_agents
    
    def test_record_error(self, shared_memory):
        """Test recording errors."""
        shared_memory.create_session("test_123", "Test query")
        
        shared_memory.record_error(
            "test_123",
            "flight_search",
            "API timeout"
        )
        
        state = shared_memory.get_session("test_123")
        assert len(state.errors) == 1
        assert state.errors[0]["agent"] == "flight_search"
    
    def test_get_aggregated_results(self, shared_memory):
        """Test getting aggregated results."""
        shared_memory.create_session("test_123", "Test query")
        
        shared_memory.store_agent_result(
            "test_123",
            "flight_search",
            {"flights": [{"price": 150}]}
        )
        shared_memory.store_agent_result(
            "test_123",
            "weather_advisor",
            {"temperature": 32}
        )
        
        results = shared_memory.get_aggregated_results("test_123")
        
        assert "flights" in results
        assert "weather" in results


class TestLongTermMemory:
    """Tests for LongTermMemory (without ChromaDB)."""
    
    def test_fallback_storage(self):
        """Test fallback storage when ChromaDB is not available."""
        from memory.long_term import LongTermMemory
        
        # Force fallback mode
        memory = LongTermMemory()
        memory._collection = None
        memory._fallback_storage = []
        
        # Store item
        doc_id = memory.store("Test content", {"type": "test"})
        assert doc_id is not None
        
        # Retrieve item
        doc = memory.get(doc_id)
        assert doc is not None
        assert doc["content"] == "Test content"
    
    def test_search_fallback(self):
        """Test search with fallback storage."""
        from memory.long_term import LongTermMemory
        
        memory = LongTermMemory()
        memory._collection = None
        memory._fallback_storage = []
        
        memory.store("Flight to Bangkok", {"type": "flight"})
        memory.store("Hotel in Phuket", {"type": "hotel"})
        
        results = memory.search("Bangkok")
        assert len(results) == 1
        assert "Bangkok" in results[0]["content"]
