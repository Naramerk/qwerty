"""
Base Agent class for all agents in the system.

Implements the ReAct (Reasoning + Acting) pattern with:
- Thought generation
- Action execution
- Observation processing
- Memory management
- Multi-city context support
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
import json
import asyncio

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from config.settings import settings
from memory.short_term import ShortTermMemory
from memory.shared_memory import SharedMemory
from communication.message import AgentMessage, MessageType


logger = logging.getLogger(__name__)


class AgentState(Enum):
    """Agent execution states."""
    IDLE = "idle"
    THINKING = "thinking"
    ACTING = "acting"
    OBSERVING = "observing"
    FINISHED = "finished"
    ERROR = "error"


@dataclass
class ReActStep:
    """Single step in the ReAct loop."""
    iteration: int
    thought: str
    action: Optional[str] = None
    action_input: Optional[Dict[str, Any]] = None
    observation: Optional[str] = None
    success: bool = True
    error: Optional[str] = None


@dataclass
class AgentContext:
    """Context for agent execution."""
    request_id: str
    user_query: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    history: List[ReActStep] = field(default_factory=list)
    max_iterations: int = 5
    
    # Multi-city context
    is_multi_city: bool = False
    current_city: Optional[str] = None
    cities: List[str] = field(default_factory=list)
    city_data: Dict[str, Dict[str, Any]] = field(default_factory=dict)


@dataclass
class ToolCall:
    """Represents a tool call with parameters."""
    tool_name: str
    parameters: Dict[str, Any]
    description: str = ""


class BaseAgent(ABC):
    """
    Base class for all agents in the Travel Planner system.
    
    Implements:
    - ReAct reasoning loop
    - Tool management
    - Memory integration
    - Message handling
    - Multi-city context support
    """
    
    def __init__(
        self,
        name: str,
        description: str,
        system_prompt: str,
        tools: Optional[List[Any]] = None
    ):
        self.name = name
        self.description = description
        self.system_prompt = system_prompt
        self.tools = tools or []
        self.state = AgentState.IDLE
        
        # Initialize LLM
        self.llm = ChatOpenAI(
            base_url=settings.LITELLM_BASE_URL,
            api_key=settings.LITELLM_API_KEY,
            model=settings.MODEL_NAME,
            temperature=0.7,
        )
        
        # Initialize memory
        self.short_term_memory = ShortTermMemory()
        self.shared_memory: Optional[SharedMemory] = None
        
        # Tool mapping for quick lookup
        self._tool_map: Dict[str, Any] = {}
        for tool in self.tools:
            if hasattr(tool, 'name'):
                self._tool_map[tool.name] = tool
        
        logger.info(f"Initialized agent: {self.name} with {len(self.tools)} tools")
    
    def set_shared_memory(self, shared_memory: SharedMemory) -> None:
        """Connect agent to shared memory."""
        self.shared_memory = shared_memory
    
    def add_tool(self, tool: Any) -> None:
        """Add a tool to the agent."""
        self.tools.append(tool)
        if hasattr(tool, 'name'):
            self._tool_map[tool.name] = tool
    
    @abstractmethod
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """Return list of tools available to this agent."""
        pass
    
    @abstractmethod
    async def process(self, context: AgentContext) -> Dict[str, Any]:
        """Process a request and return results."""
        pass
    
    async def run_react_loop(
        self,
        context: AgentContext,
        on_step: Optional[Callable[[ReActStep], None]] = None
    ) -> Dict[str, Any]:
        """
        Execute the ReAct loop.
        
        1. Think: Analyze current state
        2. Act: Execute a tool
        3. Observe: Process results
        4. Repeat or Return
        
        Args:
            context: Agent context with parameters
            on_step: Optional callback for each step
            
        Returns:
            Final result dictionary
        """
        self.state = AgentState.THINKING
        logger.info(f"[{self.name}] Starting ReAct loop (max {context.max_iterations} iterations)")
        
        for iteration in range(context.max_iterations):
            logger.info(f"[{self.name}] ReAct iteration {iteration + 1}/{context.max_iterations}")
            
            try:
                # Generate thought
                thought = await self._generate_thought(context, iteration)
                logger.debug(f"[{self.name}] Thought: {thought[:200]}...")
                
                # Check if we should finish
                if self._should_finish(thought, context):
                    step = ReActStep(
                        iteration=iteration + 1,
                        thought=thought,
                        action="FINISH",
                        observation="Task completed"
                    )
                    context.history.append(step)
                    if on_step:
                        on_step(step)
                    
                    self.state = AgentState.FINISHED
                    return self._generate_final_response(context)
                
                # Determine action
                self.state = AgentState.ACTING
                tool_call = await self._determine_action(thought, context)
                
                if tool_call is None:
                    # No action needed, finish
                    step = ReActStep(
                        iteration=iteration + 1,
                        thought=thought,
                        action="FINISH",
                        observation="No action required"
                    )
                    context.history.append(step)
                    if on_step:
                        on_step(step)
                    
                    self.state = AgentState.FINISHED
                    return self._generate_final_response(context)
                
                logger.info(f"[{self.name}] Action: {tool_call.tool_name}")
                
                # Execute action
                observation, success = await self._execute_action(tool_call)
                
                # Record step
                step = ReActStep(
                    iteration=iteration + 1,
                    thought=thought,
                    action=tool_call.tool_name,
                    action_input=tool_call.parameters,
                    observation=observation[:1000] if observation else "",
                    success=success
                )
                context.history.append(step)
                
                if on_step:
                    on_step(step)
                
                # Process observation
                self.state = AgentState.OBSERVING
                self.short_term_memory.add(
                    f"[{self.name}] Action: {tool_call.tool_name}, Success: {success}"
                )
                
                # Update shared memory if available
                if self.shared_memory and success:
                    await self._update_shared_memory(context, tool_call, observation)
                
            except Exception as e:
                logger.error(f"[{self.name}] Error in iteration {iteration + 1}: {e}")
                step = ReActStep(
                    iteration=iteration + 1,
                    thought=f"Error occurred: {str(e)}",
                    success=False,
                    error=str(e)
                )
                context.history.append(step)
                
                if on_step:
                    on_step(step)
        
        # Max iterations reached
        logger.warning(f"[{self.name}] Max iterations reached")
        self.state = AgentState.FINISHED
        return self._generate_final_response(context)
    
    async def execute_multi_city(
        self,
        task: Dict[str, Any],
        cities: List[str],
        shared_memory: SharedMemory
    ) -> Dict[str, Any]:
        """
        Execute a task across multiple cities.
        
        Args:
            task: Task parameters
            cities: List of cities to process
            shared_memory: Shared memory for inter-agent communication
            
        Returns:
            Aggregated results for all cities
        """
        self.shared_memory = shared_memory
        
        results_by_city = {}
        
        for city in cities:
            logger.info(f"[{self.name}] Processing city: {city}")
            
            # Create city-specific context
            context = AgentContext(
                request_id=f"{task.get('request_id', 'req')}_{city}",
                user_query=f"{task.get('query', '')} for {city}",
                parameters={**task.get('parameters', {}), 'city': city, 'destination': city},
                is_multi_city=True,
                current_city=city,
                cities=cities,
            )
            
            # Process for this city
            result = await self.process(context)
            results_by_city[city] = result
            
            # Update shared memory with city results
            if shared_memory:
                session_id = task.get('session_id', context.request_id)
                await shared_memory.update_agent_result(
                    session_id,
                    self.name,
                    {city: result}
                )
        
        return {
            "agent": self.name,
            "is_multi_city": True,
            "results_by_city": results_by_city,
            "cities_processed": cities,
        }
    
    async def _generate_thought(self, context: AgentContext, iteration: int) -> str:
        """Generate a thought about current state."""
        # Build context summary
        history_summary = self._format_history(context.history)
        tools_desc = self._format_tools()
        
        # Multi-city context
        city_context = ""
        if context.is_multi_city and context.current_city:
            city_context = f"\nCurrently processing city: {context.current_city}"
            city_context += f"\nAll cities in trip: {', '.join(context.cities)}"
        
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
Current task: {context.user_query}
Parameters: {json.dumps(context.parameters, indent=2)}
{city_context}

Iteration: {iteration + 1}
Max iterations: {context.max_iterations}

Previous steps:
{history_summary}

Available tools:
{tools_desc}

Think step by step about what to do next. Consider:
1. What information do I already have?
2. What information do I still need?
3. Which tool should I use?
4. Am I ready to provide a final answer?
""")
        ]
        
        response = await self.llm.ainvoke(messages)
        return response.content
    
    async def _determine_action(
        self,
        thought: str,
        context: AgentContext
    ) -> Optional[ToolCall]:
        """Determine which action to take based on thought."""
        if not self.tools:
            return None
        
        tools_desc = self._format_tools_detailed()
        
        messages = [
            SystemMessage(content=f"""
Based on the thought, decide which tool to use.

Available tools:
{tools_desc}

If the task is complete and no more tools are needed, respond with:
ACTION: FINISH

Otherwise, respond in this exact format:
ACTION: <tool_name>
INPUT: <json parameters>
REASON: <why this tool>

Make sure INPUT is valid JSON.
"""),
            HumanMessage(content=f"""
Thought: {thought}

Current parameters: {json.dumps(context.parameters, indent=2)}
""")
        ]
        
        response = await self.llm.ainvoke(messages)
        return self._parse_action(response.content, context)
    
    async def _execute_action(self, tool_call: ToolCall) -> tuple[str, bool]:
        """
        Execute a tool action.
        
        Returns:
            Tuple of (observation_string, success_bool)
        """
        tool = self._tool_map.get(tool_call.tool_name)
        
        if tool is None:
            return f"Unknown tool: {tool_call.tool_name}", False
        
        try:
            # Try different execution methods
            if hasattr(tool, 'search_flights'):
                result = await tool.search_flights(**tool_call.parameters)
            elif hasattr(tool, 'search_hotels'):
                result = await tool.search_hotels(**tool_call.parameters)
            elif hasattr(tool, 'search_listings'):
                result = await tool.search_listings(**tool_call.parameters)
            elif hasattr(tool, 'get_city_weather'):
                result = await tool.get_city_weather(**tool_call.parameters)
            elif hasattr(tool, 'search'):
                result = await tool.search(**tool_call.parameters)
            elif hasattr(tool, 'execute'):
                result = await tool.execute(**tool_call.parameters)
            else:
                return f"Tool {tool_call.tool_name} has no execute method", False
            
            # Format result
            if isinstance(result, list):
                return f"Found {len(result)} results: {json.dumps(result[:3], indent=2)}", True
            elif isinstance(result, dict):
                return f"Result: {json.dumps(result, indent=2)[:1000]}", True
            else:
                return str(result)[:1000], True
                
        except Exception as e:
            logger.error(f"[{self.name}] Tool execution error: {e}")
            return f"Error executing {tool_call.tool_name}: {str(e)}", False
    
    async def _update_shared_memory(
        self,
        context: AgentContext,
        tool_call: ToolCall,
        observation: str
    ) -> None:
        """Update shared memory with action results."""
        if not self.shared_memory:
            return
        
        session_id = context.request_id.split("_")[0]
        
        try:
            # Parse observation to get actual data
            data = {
                "tool": tool_call.tool_name,
                "parameters": tool_call.parameters,
                "observation_preview": observation[:500],
            }
            
            if context.is_multi_city and context.current_city:
                data["city"] = context.current_city
            
            await self.shared_memory.update_agent_result(
                session_id,
                self.name,
                data
            )
        except Exception as e:
            logger.warning(f"Failed to update shared memory: {e}")
    
    def _should_finish(self, thought: str, context: AgentContext) -> bool:
        """Check if agent should finish based on thought."""
        finish_indicators = [
            "have enough information",
            "can now respond",
            "ready to answer",
            "final answer",
            "task complete",
            "completed gathering",
            "have all the data",
            "sufficient information",
            "ready to provide",
        ]
        thought_lower = thought.lower()
        
        # Check explicit finish indicators
        if any(ind in thought_lower for ind in finish_indicators):
            return True
        
        # Check if we have enough data in history
        successful_steps = [s for s in context.history if s.success and s.action != "FINISH"]
        if len(successful_steps) >= 2:
            # If we've had 2+ successful tool calls, check if we should stop
            if "now" in thought_lower and ("combine" in thought_lower or "merge" in thought_lower):
                return True
        
        return False
    
    def _generate_final_response(self, context: AgentContext) -> Dict[str, Any]:
        """Generate final response from context."""
        # Extract all observations
        observations = []
        for step in context.history:
            if step.observation and step.success:
                observations.append({
                    "action": step.action,
                    "data": step.observation
                })
        
        return {
            "agent": self.name,
            "status": "completed",
            "steps": len(context.history),
            "results": self._extract_results(context),
            "observations": observations,
        }
    
    def _extract_results(self, context: AgentContext) -> Any:
        """Extract results from execution history."""
        if not context.history:
            return None
        
        # Collect all successful observations
        results = []
        for step in context.history:
            if step.success and step.observation:
                # Try to parse JSON from observation
                try:
                    if "Found" in step.observation and "results" in step.observation:
                        # Extract the JSON part
                        json_start = step.observation.find("[")
                        json_end = step.observation.rfind("]") + 1
                        if json_start != -1 and json_end > json_start:
                            data = json.loads(step.observation[json_start:json_end])
                            results.extend(data if isinstance(data, list) else [data])
                except json.JSONDecodeError:
                    pass
        
        return results if results else context.history[-1].observation if context.history else None
    
    def _format_history(self, history: List[ReActStep]) -> str:
        """Format execution history for prompt."""
        if not history:
            return "No previous steps."
        
        lines = []
        for step in history:
            lines.append(f"\nIteration {step.iteration}:")
            lines.append(f"  Thought: {step.thought[:150]}...")
            if step.action:
                lines.append(f"  Action: {step.action}")
                if step.action_input:
                    lines.append(f"  Input: {json.dumps(step.action_input)[:100]}")
            if step.observation:
                lines.append(f"  Observation: {step.observation[:200]}...")
            if not step.success:
                lines.append(f"  ⚠️ Failed: {step.error or 'Unknown error'}")
        
        return "\n".join(lines)
    
    def _format_tools(self) -> str:
        """Format available tools for prompt."""
        if not self.tools:
            return "No tools available."
        
        lines = []
        for tool in self.tools:
            name = getattr(tool, 'name', tool.__class__.__name__)
            desc = getattr(tool, 'description', 'No description')
            lines.append(f"- {name}: {desc}")
        
        return "\n".join(lines)
    
    def _format_tools_detailed(self) -> str:
        """Format tools with parameter information."""
        if not self.tools:
            return "No tools available."
        
        lines = []
        for tool in self.tools:
            name = getattr(tool, 'name', tool.__class__.__name__)
            desc = getattr(tool, 'description', 'No description')
            lines.append(f"\n{name}:")
            lines.append(f"  Description: {desc}")
            
            # Add parameter hints based on tool type
            if 'flight' in name.lower() or 'aviasales' in name.lower() or 'skyscanner' in name.lower():
                lines.append("  Parameters: origin (IATA), destination (IATA), departure_date (YYYY-MM-DD)")
            elif 'airbnb' in name.lower():
                lines.append("  Parameters: location (city), checkin (YYYY-MM-DD), checkout (YYYY-MM-DD), adults (int)")
            elif 'booking' in name.lower():
                lines.append("  Parameters: location (city), checkin (YYYY-MM-DD), checkout (YYYY-MM-DD), adults (int)")
            elif 'weather' in name.lower() or 'openweather' in name.lower():
                lines.append("  Parameters: city_name (string), country_code (optional)")
            elif 'tavily' in name.lower():
                lines.append("  Parameters: query (search string)")
        
        return "\n".join(lines)
    
    def _parse_action(
        self,
        response: str,
        context: AgentContext
    ) -> Optional[ToolCall]:
        """Parse action from LLM response."""
        if "ACTION: FINISH" in response.upper():
            return None
        
        action = None
        action_input = {}
        reason = ""
        
        lines = response.strip().split("\n")
        for i, line in enumerate(lines):
            line = line.strip()
            if line.upper().startswith("ACTION:"):
                action = line.split(":", 1)[1].strip()
            elif line.upper().startswith("INPUT:"):
                input_str = line.split(":", 1)[1].strip()
                # Handle multi-line JSON
                if not input_str.startswith("{"):
                    # Look for JSON in subsequent lines
                    for j in range(i + 1, len(lines)):
                        if lines[j].strip().startswith("{"):
                            input_str = lines[j].strip()
                            break
                try:
                    action_input = json.loads(input_str)
                except json.JSONDecodeError:
                    # Try to extract key parameters from context
                    action_input = self._extract_params_from_context(action, context)
            elif line.upper().startswith("REASON:"):
                reason = line.split(":", 1)[1].strip()
        
        if action and action.upper() != "FINISH":
            # Clean action name
            action = action.lower().strip()
            
            # Map common action names to tool names
            action_map = {
                "search_flights_aviasales": "aviasales",
                "search_flights_skyscanner": "skyscanner",
                "search_hotels_airbnb": "airbnb",
                "search_hotels_booking": "booking",
                "get_weather": "openweather",
                "search_web": "tavily",
            }
            action = action_map.get(action, action)
            
            return ToolCall(
                tool_name=action,
                parameters=action_input,
                description=reason
            )
        
        return None
    
    def _extract_params_from_context(
        self,
        action: str,
        context: AgentContext
    ) -> Dict[str, Any]:
        """Extract tool parameters from context when parsing fails."""
        params = context.parameters
        
        if 'flight' in action.lower() or 'aviasales' in action.lower() or 'skyscanner' in action.lower():
            return {
                "origin": params.get("origin", params.get("from_city", "")).upper()[:3],
                "destination": params.get("destination", params.get("to_city", "")).upper()[:3],
                "departure_date": params.get("departure_date", ""),
            }
        elif 'airbnb' in action.lower() or 'booking' in action.lower():
            return {
                "location": params.get("city", params.get("destination", "")),
                "checkin": params.get("check_in", params.get("checkin", "")),
                "checkout": params.get("check_out", params.get("checkout", "")),
                "adults": params.get("adults", params.get("guests", 2)),
            }
        elif 'weather' in action.lower() or 'openweather' in action.lower():
            return {
                "city_name": params.get("city", params.get("destination", "")),
            }
        elif 'tavily' in action.lower():
            return {
                "query": params.get("query", f"travel guide {params.get('city', '')}"),
            }
        
        return params
    
    async def handle_message(self, message: AgentMessage) -> AgentMessage:
        """Handle incoming message and return response."""
        if message.message_type == MessageType.REQUEST:
            context = AgentContext(
                request_id=message.metadata.get("request_id", "unknown"),
                user_query=message.content.get("query", ""),
                parameters=message.content.get("parameters", {}),
                is_multi_city=message.content.get("is_multi_city", False),
                cities=message.content.get("cities", []),
            )
            
            result = await self.process(context)
            
            return AgentMessage(
                sender=self.name,
                receiver=message.sender,
                message_type=MessageType.AGENT_RESULT,
                content=result,
                metadata={"request_id": context.request_id}
            )
        
        return AgentMessage(
            sender=self.name,
            receiver=message.sender,
            message_type=MessageType.ERROR,
            content={"error": f"Unknown message type: {message.message_type}"},
            metadata={}
        )
