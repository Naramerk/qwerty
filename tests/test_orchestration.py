"""
Tests for orchestration and communication.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime


class TestAgentMessage:
    """Tests for AgentMessage."""
    
    def test_create_message(self):
        """Test creating a message."""
        from communication.message import AgentMessage, MessageType
        
        message = AgentMessage(
            sender="supervisor",
            receiver="flight_search",
            message_type=MessageType.REQUEST,
            content={"query": "Search flights"}
        )
        
        assert message.sender == "supervisor"
        assert message.receiver == "flight_search"
        assert message.message_type == MessageType.REQUEST
        assert message.message_id is not None
        assert message.correlation_id == message.message_id
    
    def test_message_to_dict(self):
        """Test converting message to dictionary."""
        from communication.message import AgentMessage, MessageType
        
        message = AgentMessage(
            sender="test",
            receiver="test2",
            message_type=MessageType.REQUEST,
            content={"data": "test"}
        )
        
        d = message.to_dict()
        
        assert d["sender"] == "test"
        assert d["receiver"] == "test2"
        assert d["message_type"] == "request"
    
    def test_create_reply(self):
        """Test creating a reply message."""
        from communication.message import AgentMessage, MessageType
        
        original = AgentMessage(
            sender="supervisor",
            receiver="flight_search",
            message_type=MessageType.REQUEST,
            content={"query": "Search flights"}
        )
        
        reply = original.create_reply(
            sender="flight_search",
            content={"flights": []}
        )
        
        assert reply.sender == "flight_search"
        assert reply.receiver == "supervisor"
        assert reply.correlation_id == original.correlation_id
        assert reply.reply_to == original.message_id
    
    def test_create_error_reply(self):
        """Test creating an error reply."""
        from communication.message import AgentMessage, MessageType
        
        original = AgentMessage(
            sender="supervisor",
            receiver="flight_search",
            message_type=MessageType.REQUEST,
            content={}
        )
        
        error_reply = original.create_error_reply(
            sender="flight_search",
            error="API timeout"
        )
        
        assert error_reply.message_type == MessageType.ERROR
        assert error_reply.content["error"] == "API timeout"


class TestMessageHelpers:
    """Tests for message helper functions."""
    
    def test_create_user_request(self):
        """Test creating a user request message."""
        from communication.message import create_user_request
        
        message = create_user_request(
            query="Plan a trip to Bangkok",
            parameters={"destination": "Bangkok"}
        )
        
        assert message.sender == "user"
        assert message.receiver == "supervisor"
        assert message.content["query"] == "Plan a trip to Bangkok"
    
    def test_create_agent_query(self):
        """Test creating an agent query message."""
        from communication.message import create_agent_query
        
        message = create_agent_query(
            sender="supervisor",
            receiver="flight_search",
            query="Search flights",
            parameters={"origin": "SIN", "destination": "BKK"}
        )
        
        assert message.sender == "supervisor"
        assert message.receiver == "flight_search"
    
    def test_create_broadcast(self):
        """Test creating a broadcast message."""
        from communication.message import create_broadcast, MessagePriority
        
        message = create_broadcast(
            sender="supervisor",
            content={"announcement": "New request"},
            priority=MessagePriority.HIGH
        )
        
        assert message.receiver == "broadcast"
        assert message.priority == MessagePriority.HIGH


class TestOrchestrator:
    """Tests for Orchestrator."""
    
    def test_register_agent(self):
        """Test registering an agent."""
        from communication.orchestrator import Orchestrator
        
        orchestrator = Orchestrator()
        mock_agent = MagicMock()
        mock_agent.handle_message = AsyncMock()
        
        orchestrator.register_agent("test_agent", mock_agent)
        
        assert "test_agent" in orchestrator.list_agents()
        assert orchestrator.get_agent("test_agent") is mock_agent
    
    def test_unregister_agent(self):
        """Test unregistering an agent."""
        from communication.orchestrator import Orchestrator
        
        orchestrator = Orchestrator()
        mock_agent = MagicMock()
        
        orchestrator.register_agent("test_agent", mock_agent)
        orchestrator.unregister_agent("test_agent")
        
        assert "test_agent" not in orchestrator.list_agents()
    
    @pytest.mark.asyncio
    async def test_send_message(self):
        """Test sending a message."""
        from communication.orchestrator import Orchestrator
        from communication.message import AgentMessage, MessageType
        
        orchestrator = Orchestrator()
        mock_agent = MagicMock()
        orchestrator.register_agent("receiver", mock_agent)
        
        message = AgentMessage(
            sender="sender",
            receiver="receiver",
            message_type=MessageType.REQUEST,
            content={}
        )
        
        await orchestrator.send(message)
        
        # Check message was added to history
        history = orchestrator.get_message_history()
        assert len(history) == 1
    
    def test_get_message_history(self):
        """Test getting message history."""
        from communication.orchestrator import Orchestrator
        
        orchestrator = Orchestrator()
        
        # Initially empty
        history = orchestrator.get_message_history()
        assert len(history) == 0


class TestRouteOptimizer:
    """Tests for RouteOptimizer."""
    
    def test_optimize_route(self):
        """Test route optimization."""
        from utils.route_optimizer import RouteOptimizer
        
        optimizer = RouteOptimizer()
        
        cities = ["Bangkok", "Phuket", "Chiang Mai"]
        optimized = optimizer.optimize(cities)
        
        # Should return all cities
        assert len(optimized) == 3
        assert set(c.lower() for c in optimized) == set(c.lower() for c in cities)
    
    def test_optimize_with_start_city(self):
        """Test optimization with fixed start city."""
        from utils.route_optimizer import RouteOptimizer
        
        optimizer = RouteOptimizer()
        
        cities = ["Bangkok", "Phuket", "Chiang Mai"]
        optimized = optimizer.optimize(cities, start_city="Phuket")
        
        assert optimized[0].lower() == "phuket"
    
    def test_haversine_distance(self):
        """Test distance calculation."""
        from utils.route_optimizer import RouteOptimizer
        
        optimizer = RouteOptimizer()
        
        # Bangkok to Phuket coordinates
        bangkok = (13.7563, 100.5018)
        phuket = (7.8804, 98.3923)
        
        distance = optimizer._haversine_distance(bangkok, phuket)
        
        # Distance should be approximately 690 km
        assert 650 < distance < 730
    
    def test_suggest_duration(self):
        """Test duration suggestions."""
        from utils.route_optimizer import RouteOptimizer
        
        optimizer = RouteOptimizer()
        
        # Major city
        duration = optimizer.suggest_duration("Bangkok")
        assert duration >= 3
        
        # With interests
        duration = optimizer.suggest_duration("Bangkok", ["culture", "history"])
        assert duration >= 4  # Should add time for culture/history
