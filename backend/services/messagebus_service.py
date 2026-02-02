"""
Message Bus Service
Wrapper around messagebus_integrated.py for FastAPI integration
"""

import asyncio
import logging
import json
from typing import Dict, List, Optional, Any
from datetime import datetime
import sys
import os

# Add parent directory to path to import messagebus
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

try:
    from messagebus_integrated import AsyncMessageBus, Message, ClaudeDialogueManager
except ImportError as e:
    print(f"Import error: {e}")
    AsyncMessageBus = None
    Message = None
    ClaudeDialogueManager = None

logger = logging.getLogger("MessageBusService")


class MessageBusService:
    """Service wrapper for AsyncMessageBus"""

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self.messagebus = None
        self.dialogue_manager = None
        self.running = False
        self.conversations: Dict[str, Dict] = {}
        self.websocket_connections: Dict[str, List] = {}

    async def initialize(self):
        """Initialize the message bus"""
        if AsyncMessageBus is None:
            logger.warning("MessageBus not available, running in mock mode")
            self.running = True
            return

        try:
            self.messagebus = AsyncMessageBus(redis_url=self.redis_url)
            await self.messagebus.initialize()
            self.running = True
            logger.info("MessageBus service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize MessageBus: {e}")
            # Continue in mock mode for development
            self.running = True

    async def start_dialogue(
        self, conversation_id: str, config: Dict[str, Any], claude_service
    ) -> bool:
        """Start a new Claude-to-Claude dialogue"""
        try:
            if not self.dialogue_manager and ClaudeDialogueManager:
                self.dialogue_manager = ClaudeDialogueManager(
                    self.messagebus, claude_service
                )

            # Create conversation record
            self.conversations[conversation_id] = {
                "id": conversation_id,
                "config": config,
                "messages": [],
                "status": "starting",
                "current_exchange": 0,
                "max_exchanges": config.get("maxExchanges", 100),
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
            }

            if self.dialogue_manager:
                # Start actual dialogue
                success = await self.dialogue_manager.start_dialogue(
                    conversation_id=conversation_id,
                    context_a=config.get("contextA", ""),
                    context_b=config.get("contextB", ""),
                    starting_topic=config.get("startingTopic", ""),
                    max_exchanges=config.get("maxExchanges", 100),
                )

                if success:
                    self.conversations[conversation_id]["status"] = "running"
                    return True
            else:
                # Mock mode - just create the conversation
                self.conversations[conversation_id]["status"] = "running"
                logger.info(f"Mock dialogue started for {conversation_id}")
                return True

        except Exception as e:
            logger.error(f"Failed to start dialogue: {e}")
            return False

    async def add_message(
        self, conversation_id: str, speaker: str, content: str
    ) -> bool:
        """Add a message to conversation"""
        try:
            if conversation_id not in self.conversations:
                return False

            message = {
                "speaker": speaker,
                "content": content,
                "timestamp": datetime.now(),
                "id": f"{conversation_id}_{len(self.conversations[conversation_id]['messages'])}",
            }

            self.conversations[conversation_id]["messages"].append(message)
            self.conversations[conversation_id]["updated_at"] = datetime.now()

            if self.messagebus and Message:
                # Store in MessageBus
                await self.messagebus.save_message(
                    Message.create(
                        content=content,
                        sender=speaker,
                        provider="claude",
                        conversation_id=conversation_id,
                    )
                )

            # Notify WebSocket connections
            await self._notify_websockets(
                conversation_id, {"type": "message", "data": message}
            )

            logger.info(f"Added message to {conversation_id}: {speaker}")
            return True
        except Exception as e:
            logger.error(f"Failed to add message: {e}")
            return False

    async def get_conversation(self, conversation_id: str) -> Optional[Dict]:
        """Get conversation details"""
        # Try to get from dialogue manager first
        if self.dialogue_manager:
            state = self.dialogue_manager.get_conversation_state(conversation_id)
            if state:
                # Update our local conversation with latest state
                if conversation_id in self.conversations:
                    self.conversations[conversation_id]["current_exchange"] = state.get(
                        "currentExchange", 0
                    )
                    self.conversations[conversation_id]["status"] = (
                        "running" if state.get("isRunning") else "paused"
                    )

        return self.conversations.get(conversation_id)

    async def get_conversations(self) -> List[Dict]:
        """Get all conversations"""
        # Update status for all conversations
        for conv_id in list(self.conversations.keys()):
            await self.get_conversation(conv_id)

        return list(self.conversations.values())

    async def update_conversation_status(
        self, conversation_id: str, status: str
    ) -> bool:
        """Update conversation status"""
        try:
            if conversation_id in self.conversations:
                self.conversations[conversation_id]["status"] = status
                self.conversations[conversation_id]["updated_at"] = datetime.now()

                # Control dialogue manager if available
                if self.dialogue_manager:
                    if status == "paused":
                        await self.dialogue_manager.pause_dialogue(conversation_id)
                    elif status == "running":
                        await self.dialogue_manager.resume_dialogue(conversation_id)

                # Notify WebSocket connections
                await self._notify_websockets(
                    conversation_id, {"type": "status", "data": {"status": status}}
                )

                return True
        except Exception as e:
            logger.error(f"Failed to update status: {e}")
        return False

    async def inject_facilitator_message(
        self, conversation_id: str, message: str
    ) -> bool:
        """Inject facilitator message"""
        try:
            if conversation_id not in self.conversations:
                return False

            # Add to local conversation
            await self.add_message(
                conversation_id, "Facilitator (Nils - Human)", message
            )

            # Inject into dialogue manager if available
            if self.dialogue_manager:
                await self.dialogue_manager.inject_facilitator_message(
                    conversation_id, message
                )

            return True
        except Exception as e:
            logger.error(f"Failed to inject facilitator message: {e}")
            return False

    def register_websocket(self, conversation_id: str, websocket):
        """Register WebSocket connection for conversation"""
        if conversation_id not in self.websocket_connections:
            self.websocket_connections[conversation_id] = []
        self.websocket_connections[conversation_id].append(websocket)

    def unregister_websocket(self, conversation_id: str, websocket):
        """Unregister WebSocket connection"""
        if conversation_id in self.websocket_connections:
            try:
                self.websocket_connections[conversation_id].remove(websocket)
                if not self.websocket_connections[conversation_id]:
                    del self.websocket_connections[conversation_id]
            except ValueError:
                pass

    async def _notify_websockets(self, conversation_id: str, message: Dict):
        """Notify all WebSocket connections for a conversation"""
        if conversation_id in self.websocket_connections:
            message["timestamp"] = datetime.now().isoformat()
            message_json = json.dumps(message)

            # Send to all connected websockets
            disconnected = []
            for websocket in self.websocket_connections[conversation_id]:
                try:
                    await websocket.send_text(message_json)
                except Exception:
                    disconnected.append(websocket)

            # Remove disconnected websockets
            for ws in disconnected:
                self.unregister_websocket(conversation_id, ws)

    async def cleanup(self):
        """Clean up resources"""
        if self.messagebus:
            await self.messagebus.cleanup()
        self.running = False
        logger.info("MessageBus service shut down")
