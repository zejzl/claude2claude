"""
Pydantic models for API requests and responses
"""

from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime


class ClaudeContext(BaseModel):
    """Context configuration for Claude instances"""

    contextA: str
    contextB: str
    startingTopic: str


class ConversationConfig(BaseModel):
    """Configuration for starting a new conversation"""

    contextA: str
    contextB: str
    startingTopic: str
    maxExchanges: int = 100
    scenario: Optional[str] = "custom"


class Message(BaseModel):
    """Message in conversation"""

    speaker: str
    content: str
    timestamp: datetime
    id: Optional[str] = None


class Conversation(BaseModel):
    """Conversation model"""

    id: str
    config: ConversationConfig
    messages: List[Message]
    status: str  # "running", "paused", "completed", "error"
    current_exchange: int = 0
    max_exchanges: int = 100
    created_at: datetime
    updated_at: datetime


class ConversationCreate(BaseModel):
    """Request to create a new conversation"""

    config: ConversationConfig


class ConversationResponse(BaseModel):
    """Response with conversation data"""

    id: str
    config: ConversationConfig
    messages: List[Message]
    status: str
    current_exchange: int
    max_exchanges: int
    created_at: datetime
    updated_at: datetime


class WebSocketMessage(BaseModel):
    """Message for WebSocket communication"""

    type: str  # "message", "status", "error", "control"
    data: Dict[str, Any]
    conversation_id: Optional[str] = None
    timestamp: datetime


class InjectMessageRequest(BaseModel):
    """Request to inject facilitator message"""

    message: str
    conversation_id: str
