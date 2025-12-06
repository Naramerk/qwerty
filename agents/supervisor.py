"""
Supervisor Agent - Orchestrates all other agents.

Responsibilities:
- Parse user requests
- Decide which agents to invoke
- Coordinate multi-city planning
- Aggregate results from all agents
"""

from typing import Any, Dict, List, Optional
import asyncio
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from .base import BaseAgent, AgentContext, AgentState
from communication.message import AgentMessage, MessageType
from communication.orchestrator import Orchestrator
from schemas.models import TravelRequest, MultiCityTravelRequest
from config.prompts import SUPERVISOR_PROMPT


logger = logging.getLogger(__name__)


class SupervisorAgent(BaseAgent):
    """
    Supervisor agent that orchestrates the entire travel planning process.
    
    Uses ReAct loop to:
    1. Analyze user request
    2. Determine required agents
    3. Coordinate parallel execution
    4. Aggregate and format results
    """
    
    def __init__(self, orchestrator: Optional[Orchestrator] = None):
        super().__init__(
            name="supervisor",
            description="Orchestrates travel planning by coordinating specialized agents",
            system_prompt=SUPERVISOR_PROMPT,
            tools=[]
        )
        self.orchestrator = orchestrator
        self.agent_registry: Dict[str, BaseAgent] = {}
    
    def register_agent(self, agent: BaseAgent) -> None:
        """Register an agent with the supervisor."""
        self.agent_registry[agent.name] = agent
        logger.info(f"Registered agent: {agent.name}")
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Supervisor doesn't use tools directly, it delegates to agents."""
        return []
    
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """
        Process a travel planning request.
        
        1. Parse and validate request
        2. Determine execution plan
        3. Execute agents in parallel where possible
        4. Aggregate results
        """
        self.state = AgentState.THINKING
        logger.info(f"[Supervisor] Processing request: {context.request_id}")
        
        try:
            # Step 1: Analyze request and create execution plan
            execution_plan = await self._create_execution_plan(context)
            logger.info(f"[Supervisor] Execution plan: {execution_plan}")
            
            # Step 2: Execute plan
            results = await self._execute_plan(execution_plan, context)
            
            # Step 3: Aggregate results
            final_response = await self._aggregate_results(results, context)
            
            self.state = AgentState.FINISHED
            return final_response
            
        except Exception as e:
            logger.error(f"[Supervisor] Error: {e}")
            self.state = AgentState.ERROR
            return {
                "status": "error",
                "error": str(e),
                "request_id": context.request_id
            }
    
    async def _create_execution_plan(
        self,
        context: AgentContext
    ) -> Dict[str, Any]:
        """
        Analyze request and determine which agents to call.
        
        Returns execution plan with:
        - agents: list of agents to invoke
        - parallel: whether agents can run in parallel
        - dependencies: any ordering constraints
        """
        # Use LLM to analyze request
        messages = [
            SystemMessage(content="""
You are planning which agents to invoke for a travel request.

Available agents:
- flight_search: Search flights (Aviasales + Skyscanner)
- accommodation: Search hotels (Airbnb + Booking)
- multi_city_planner: Plan multi-city routes
- weather_advisor: Get weather information
- itinerary_planner: Plan activities
- safety_advisor: Get safety information

Analyze the request and return a JSON execution plan:
{
    "agents": ["agent1", "agent2", ...],
    "is_multi_city": true/false,
    "cities": ["city1", "city2", ...],
    "parallel_groups": [["agent1", "agent2"], ["agent3"]]
}
"""),
            HumanMessage(content=f"""
Request: {context.user_query}
Parameters: {context.parameters}
""")
        ]
        
        response = await self.llm.ainvoke(messages)
        
        # Parse response
        import json
        try:
            # Extract JSON from response
            content = response.content
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                plan = json.loads(content[start:end])
            else:
                # Default plan
                plan = self._default_execution_plan(context)
        except json.JSONDecodeError:
            plan = self._default_execution_plan(context)
        
        return plan
    
    def _default_execution_plan(self, context: AgentContext) -> Dict[str, Any]:
        """Create default execution plan."""
        params = context.parameters
        cities = params.get("cities", [params.get("destination", "")])
        
        return {
            "agents": [
                "flight_search",
                "accommodation",
                "weather_advisor",
                "itinerary_planner",
                "safety_advisor"
            ],
            "is_multi_city": len(cities) > 1,
            "cities": cities,
            "parallel_groups": [
                ["flight_search", "accommodation", "weather_advisor"],
                ["itinerary_planner", "safety_advisor"]
            ]
        }
    
    async def _execute_plan(
        self,
        plan: Dict[str, Any],
        context: AgentContext
    ) -> Dict[str, Any]:
        """Execute the planned agents."""
        results = {}
        
        parallel_groups = plan.get("parallel_groups", [plan.get("agents", [])])
        
        for group in parallel_groups:
            # Execute agents in this group in parallel
            tasks = []
            for agent_name in group:
                if agent_name in self.agent_registry:
                    agent = self.agent_registry[agent_name]
                    task = self._invoke_agent(agent, context, plan)
                    tasks.append((agent_name, task))
            
            # Wait for all tasks in group
            if tasks:
                group_results = await asyncio.gather(
                    *[task for _, task in tasks],
                    return_exceptions=True
                )
                
                for (agent_name, _), result in zip(tasks, group_results):
                    if isinstance(result, Exception):
                        logger.error(f"Agent {agent_name} failed: {result}")
                        results[agent_name] = {"error": str(result)}
                    else:
                        results[agent_name] = result
        
        return results
    
    async def _invoke_agent(
        self,
        agent: BaseAgent,
        context: AgentContext,
        plan: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Invoke a single agent."""
        # Create agent-specific context
        agent_context = AgentContext(
            request_id=context.request_id,
            user_query=context.user_query,
            parameters={
                **context.parameters,
                "cities": plan.get("cities", []),
                "is_multi_city": plan.get("is_multi_city", False)
            }
        )
        
        return await agent.process(agent_context)
    
    async def _aggregate_results(
        self,
        results: Dict[str, Any],
        context: AgentContext
    ) -> Dict[str, Any]:
        """Aggregate results from all agents into final response."""
        # Use LLM to create coherent response
        messages = [
            SystemMessage(content="""
Create a comprehensive travel plan from the agent results.
Format the response as a structured JSON with:
- summary: brief overview
- itinerary: day-by-day plan (or city-by-city for multi-city)
- flights: flight options
- accommodation: hotel options
- weather: weather information
- activities: recommended activities
- safety: safety tips
- budget_breakdown: cost estimates
"""),
            HumanMessage(content=f"""
Original request: {context.user_query}
Parameters: {context.parameters}

Agent results:
{results}
""")
        ]
        
        response = await self.llm.ainvoke(messages)
        
        # Parse response
        import json
        try:
            content = response.content
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                aggregated = json.loads(content[start:end])
            else:
                aggregated = {"raw_response": content}
        except json.JSONDecodeError:
            aggregated = {"raw_response": response.content}
        
        return {
            "status": "success",
            "request_id": context.request_id,
            "plan": aggregated,
            "agent_results": results
        }
    
    async def plan_single_city(self, request: TravelRequest) -> Dict[str, Any]:
        """Plan a single-city trip."""
        context = AgentContext(
            request_id=f"single_{request.destination}",
            user_query=f"Plan a trip to {request.destination}",
            parameters=request.model_dump()
        )
        return await self.process(context)
    
    async def plan_multi_city(
        self,
        request: MultiCityTravelRequest
    ) -> Dict[str, Any]:
        """Plan a multi-city trip."""
        context = AgentContext(
            request_id=f"multi_{'_'.join(request.cities)}",
            user_query=f"Plan a multi-city trip: {' → '.join(request.cities)}",
            parameters=request.model_dump()
        )
        
        # Add multi-city planner to execution
        return await self.process(context)
