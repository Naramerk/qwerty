"""
Tests for agents.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date, timedelta

from agents.base import BaseAgent, AgentContext, AgentState


class TestAgentContext:
    """Tests for AgentContext."""
    
    def test_create_context(self):
        """Test creating an agent context."""
        context = AgentContext(
            request_id="test_123",
            user_query="Plan a trip to Bangkok",
            parameters={"destination": "Bangkok"}
        )
        
        assert context.request_id == "test_123"
        assert context.user_query == "Plan a trip to Bangkok"
        assert context.parameters["destination"] == "Bangkok"
        assert context.history == []
        assert context.max_iterations == 5
    
    def test_context_with_multi_city(self):
        """Test context with multi-city settings."""
        context = AgentContext(
            request_id="test_123",
            user_query="Test query",
            parameters={},
            is_multi_city=True,
            cities=["Bangkok", "Phuket"]
        )
        
        assert context.is_multi_city is True
        assert len(context.cities) == 2


class TestAgentState:
    """Tests for AgentState enum."""
    
    def test_agent_states(self):
        """Test agent state values."""
        assert AgentState.IDLE.value == "idle"
        assert AgentState.THINKING.value == "thinking"
        assert AgentState.ACTING.value == "acting"
        assert AgentState.FINISHED.value == "finished"


class TestBaseAgent:
    """Tests for BaseAgent functionality."""
    
    def test_format_tools(self):
        """Test _format_tools method."""
        class TestAgent(BaseAgent):
            def get_available_tools(self):
                return []
            
            async def process(self, context):
                return {}
        
        mock_tool = MagicMock()
        mock_tool.name = "test_tool"
        mock_tool.description = "A test tool"
        
        with patch("agents.base.ChatOpenAI"):
            agent = TestAgent(
                name="test",
                description="Test agent",
                system_prompt="Test prompt",
                tools=[mock_tool]
            )
        
        formatted = agent._format_tools()
        assert "test_tool" in formatted
        assert "A test tool" in formatted
    
    def test_agent_initialization(self):
        """Test agent initialization."""
        class TestAgent(BaseAgent):
            def get_available_tools(self):
                return []
            
            async def process(self, context):
                return {}
        
        with patch("agents.base.ChatOpenAI"):
            agent = TestAgent(
                name="test",
                description="Test agent",
                system_prompt="Test prompt",
                tools=[]
            )
        
        assert agent.name == "test"
        assert agent.description == "Test agent"


class TestFlightSearchAgent:
    """Tests for FlightSearchAgent."""
    
    def test_agent_initialization(self):
        """Test flight search agent initialization."""
        from agents.flight_search import FlightSearchAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = FlightSearchAgent()
        
        assert agent.name == "flight_search"
        assert hasattr(agent, 'aviasales')
        assert hasattr(agent, 'skyscanner')
    
    def test_agent_has_tools(self):
        """Test that flight agent has access to tools."""
        from agents.flight_search import FlightSearchAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = FlightSearchAgent()
        
        # Should have both flight search tools
        assert agent.aviasales is not None
        assert agent.skyscanner is not None


class TestAccommodationAgent:
    """Tests for AccommodationAgent."""
    
    def test_agent_initialization(self):
        """Test accommodation agent initialization."""
        from agents.accommodation import AccommodationAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = AccommodationAgent()
        
        assert agent.name == "accommodation"
        assert hasattr(agent, 'airbnb')
        assert hasattr(agent, 'booking')
    
    def test_agent_has_tools(self):
        """Test that accommodation agent has access to tools."""
        from agents.accommodation import AccommodationAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = AccommodationAgent()
        
        # Should have both accommodation tools
        assert agent.airbnb is not None
        assert agent.booking is not None


class TestWeatherAdvisorAgent:
    """Tests for WeatherAdvisorAgent."""
    
    def test_agent_initialization(self):
        """Test weather advisor agent initialization."""
        from agents.weather_advisor import WeatherAdvisorAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = WeatherAdvisorAgent()
        
        assert agent.name == "weather_advisor"
        assert hasattr(agent, 'weather_tool')


class TestMultiCityPlannerAgent:
    """Tests for MultiCityPlannerAgent."""
    
    def test_agent_initialization(self):
        """Test multi-city planner agent initialization."""
        from agents.multi_city_planner import MultiCityPlannerAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = MultiCityPlannerAgent()
        
        assert agent.name == "multi_city_planner"
        assert hasattr(agent, 'route_optimizer')


class TestItineraryPlannerAgent:
    """Tests for ItineraryPlannerAgent."""
    
    def test_agent_initialization(self):
        """Test itinerary planner agent initialization."""
        from agents.itinerary_planner import ItineraryPlannerAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = ItineraryPlannerAgent()
        
        assert agent.name == "itinerary_planner"
        assert hasattr(agent, 'tavily')


class TestSafetyAdvisorAgent:
    """Tests for SafetyAdvisorAgent."""
    
    def test_agent_initialization(self):
        """Test safety advisor agent initialization."""
        from agents.safety_advisor import SafetyAdvisorAgent
        
        with patch("agents.base.ChatOpenAI"):
            agent = SafetyAdvisorAgent()
        
        assert agent.name == "safety_advisor"
