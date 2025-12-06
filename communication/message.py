"""
Message types for agent communication.

Defines the structure of messages passed between agents.
"""

from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid


class MessageType(Enum):
    """Types of messages in the system."""
    REQUEST = "request"           # Initial request from user
    AGENT_QUERY = "agent_query"   # Agent asking another agent
    TOOL_CALL = "tool_call"       # Agent calling a tool
    TOOL_RESULT = "tool_result"   # Result from tool
    AGENT_RESULT = "agent_result" # Final result from agent
    BROADCAST = "broadcast"       # Message to all agents
    ERROR = "error"               # Error message
    STATUS = "status"             # Status update


class MessagePriority(Enum):
    """Priority levels for messages."""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3


@dataclass
class AgentMessage:
    """
    Message structure for agent communication.
    
    Attributes:
        sender: Name of sending agent (or "user" for user messages)
        receiver: Name of receiving agent (or "broadcast" for all)
        message_type: Type of message
        content: Message payload
        metadata: Additional metadata
    """
    sender: str
    receiver: str
    message_type: MessageType
    content: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Auto-generated fields
    message_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp: datetime = field(default_factory=datetime.now)
    priority: MessagePriority = MessagePriority.NORMAL
    
    # Correlation for request-response
    correlation_id: Optional[str] = None
    reply_to: Optional[str] = None
    
    def __post_init__(self):
        """Set correlation_id if not provided."""
        if self.correlation_id is None:
            self.correlation_id = self.message_id
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary."""
        return {
            "message_id": self.message_id,
            "sender": self.sender,
            "receiver": self.receiver,
            "message_type": self.message_type.value,
            "content": self.content,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
            "priority": self.priority.value,
            "correlation_id": self.correlation_id,
            "reply_to": self.reply_to,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentMessage":
        """Create message from dictionary."""
        return cls(
            sender=data["sender"],
            receiver=data["receiver"],
            message_type=MessageType(data["message_type"]),
            content=data["content"],
            metadata=data.get("metadata", {}),
            message_id=data.get("message_id", str(uuid.uuid4())[:8]),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.now(),
            priority=MessagePriority(data.get("priority", 1)),
            correlation_id=data.get("correlation_id"),
            reply_to=data.get("reply_to"),
        )
    
    def create_reply(
        self,
        sender: str,
        content: Dict[str, Any],
        message_type: MessageType = MessageType.AGENT_RESULT
    ) -> "AgentMessage":
        """Create a reply to this message."""
        return AgentMessage(
            sender=sender,
            receiver=self.sender,
            message_type=message_type,
            content=content,
            metadata={"original_message_id": self.message_id},
            correlation_id=self.correlation_id,
            reply_to=self.message_id,
        )
    
    def create_error_reply(self, sender: str, error: str) -> "AgentMessage":
        """Create an error reply to this message."""
        return AgentMessage(
            sender=sender,
            receiver=self.sender,
            message_type=MessageType.ERROR,
            content={"error": error},
            metadata={"original_message_id": self.message_id},
            correlation_id=self.correlation_id,
            reply_to=self.message_id,
        )


def create_user_request(
    query: str,
    parameters: Dict[str, Any],
    request_id: Optional[str] = None
) -> AgentMessage:
    """Create a user request message."""
    return AgentMessage(
        sender="user",
        receiver="supervisor",
        message_type=MessageType.REQUEST,
        content={
            "query": query,
            "parameters": parameters,
        },
        metadata={
            "request_id": request_id or str(uuid.uuid4())[:8],
        }
    )


def create_agent_query(
    sender: str,
    receiver: str,
    query: str,
    parameters: Dict[str, Any],
    correlation_id: Optional[str] = None
) -> AgentMessage:
    """Create an agent-to-agent query message."""
    return AgentMessage(
        sender=sender,
        receiver=receiver,
        message_type=MessageType.AGENT_QUERY,
        content={
            "query": query,
            "parameters": parameters,
        },
        correlation_id=correlation_id,
    )


def create_tool_call(
    agent: str,
    tool_name: str,
    tool_input: Dict[str, Any],
    correlation_id: Optional[str] = None
) -> AgentMessage:
    """Create a tool call message."""
    return AgentMessage(
        sender=agent,
        receiver=f"tool:{tool_name}",
        message_type=MessageType.TOOL_CALL,
        content={
            "tool": tool_name,
            "input": tool_input,
        },
        correlation_id=correlation_id,
    )


def create_broadcast(
    sender: str,
    content: Dict[str, Any],
    priority: MessagePriority = MessagePriority.NORMAL
) -> AgentMessage:
    """Create a broadcast message to all agents."""
    return AgentMessage(
        sender=sender,
        receiver="broadcast",
        message_type=MessageType.BROADCAST,
        content=content,
        priority=priority,
    )
