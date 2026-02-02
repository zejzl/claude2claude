#!/usr/bin/env python3
"""
Async Message Bus for Claude Dialogue System
Clean, minimal, fast - integrated with Claude API
"""

import asyncio
import logging
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Dict, List, Optional, Any
from uuid import uuid4
import pickle
import json

try:
    import redis.asyncio as aioredis
except ImportError:
    aioredis = None

logger = logging.getLogger("MessageBus")


@dataclass
class Message:
    """Message structure for the bus"""

    id: str
    content: str
    timestamp: datetime
    sender: str
    provider: str
    response: Optional[str] = None
    response_time: Optional[float] = None
    error: Optional[str] = None
    conversation_id: str = "default"

    @classmethod
    def create(
        cls, content: str, sender: str, provider: str, conversation_id: str = "default"
    ):
        """Factory method to create a new message"""
        return cls(
            id=str(uuid4()),
            content=content,
            timestamp=datetime.now(),
            sender=sender,
            provider=provider,
            conversation_id=conversation_id,
        )


class AsyncMessageBus:
    """
    High-performance async message bus with Redis persistence
    """

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self.redis = None
        self.running = False
        self.message_queue = asyncio.Queue()
        self.subscribers: Dict[str, List[asyncio.Queue]] = {}
        self.conversation_cache: Dict[str, List[Dict]] = {}
        self.in_memory_storage: Dict[str, List[Message]] = {}

    async def initialize(self):
        """Initialize the message bus and Redis connection"""
        if aioredis is None:
            logger.warning("Redis not available, running in-memory mode")
            self.running = True
            return

        try:
            self.redis = aioredis.from_url(self.redis_url, decode_responses=False)
            await self.redis.ping()
            self.running = True
            logger.info(f"[OK] Message bus initialized (Redis: {self.redis_url})")
        except Exception as e:
            logger.error(f"[ERROR] Failed to initialize Redis: {e}")
            logger.info("Falling back to in-memory mode")
            self.running = True

    async def publish(self, channel: str, message: Message):
        """Publish message to a channel"""
        if not self.running:
            raise RuntimeError("Message bus not running")

        # Store in memory (fallback or primary)
        if channel not in self.in_memory_storage:
            self.in_memory_storage[channel] = []
        self.in_memory_storage[channel].append(message)

        # Store in Redis if available
        if self.redis:
            try:
                message_data = pickle.dumps(asdict(message))
                await self.redis.publish(channel, message_data)
            except Exception as e:
                logger.error(f"Failed to publish to Redis: {e}")

        # Notify local subscribers
        if channel in self.subscribers:
            for queue in self.subscribers[channel]:
                await queue.put(message)

        logger.debug(f"Published to {channel}: {message.id}")

    async def subscribe(self, channel: str) -> asyncio.Queue:
        """Subscribe to a channel, returns queue for receiving messages"""
        if channel not in self.subscribers:
            self.subscribers[channel] = []

        queue = asyncio.Queue()
        self.subscribers[channel].append(queue)
        logger.debug(f"Subscribed to channel: {channel}")
        return queue

    async def unsubscribe(self, channel: str, queue: asyncio.Queue):
        """Unsubscribe from a channel"""
        if channel in self.subscribers and queue in self.subscribers[channel]:
            self.subscribers[channel].remove(queue)
            if not self.subscribers[channel]:
                del self.subscribers[channel]

    async def save_message(self, message: Message):
        """Persist message to Redis or in-memory storage"""
        conversation_key = f"conversation:{message.conversation_id}"

        if self.redis:
            try:
                message_data = pickle.dumps(asdict(message))
                # Add to list (newest first)
                await self.redis.lpush(conversation_key, message_data)
                # Keep only last 100 messages
                await self.redis.ltrim(conversation_key, 0, 99)
                # Set 30-day expiration
                await self.redis.expire(conversation_key, 30 * 24 * 3600)
            except Exception as e:
                logger.error(f"Failed to save to Redis: {e}")
                # Fallback to in-memory

        # In-memory fallback
        if conversation_key not in self.in_memory_storage:
            self.in_memory_storage[conversation_key] = []
        self.in_memory_storage[conversation_key].append(message)

        # Keep only last 100 messages in memory
        if len(self.in_memory_storage[conversation_key]) > 100:
            self.in_memory_storage[conversation_key] = self.in_memory_storage[
                conversation_key
            ][:100]

    async def get_history(self, conversation_id: str, limit: int = 10) -> List[Dict]:
        """Retrieve conversation history"""
        conversation_key = f"conversation:{conversation_id}"

        # Check cache first
        if conversation_id in self.conversation_cache:
            cached = self.conversation_cache[conversation_id]
            if len(cached) >= limit:
                return cached[:limit]

        # Fetch from Redis or in-memory
        message_data_list = []

        if self.redis:
            try:
                message_data_list = await self.redis.lrange(
                    conversation_key, 0, limit - 1
                )
            except Exception as e:
                logger.error(f"Failed to fetch from Redis: {e}")

        # Fallback to in-memory storage
        if not message_data_list and conversation_key in self.in_memory_storage:
            messages = self.in_memory_storage[conversation_key]
            for msg in messages[-limit:]:
                message_data_list.append(pickle.dumps(asdict(msg)))

        history = []
        for message_data in message_data_list:
            try:
                msg_dict = pickle.loads(message_data)
                if msg_dict.get("response"):
                    history.append({"role": "user", "content": msg_dict["content"]})
                    history.append(
                        {"role": "assistant", "content": msg_dict["response"]}
                    )
            except Exception as e:
                logger.error(f"Error deserializing message: {e}")

        # Update cache
        self.conversation_cache[conversation_id] = history
        return history

    async def cleanup(self):
        """Clean up resources"""
        self.running = False
        if self.redis:
            try:
                await self.redis.aclose()
            except Exception as e:
                logger.error(f"Error closing Redis: {e}")
        logger.info("Message bus shut down")


class ClaudeDialogueManager:
    """
    Manages Claude-to-Claude dialogues using MessageBus
    """

    def __init__(self, messagebus: AsyncMessageBus, claude_service):
        self.messagebus = messagebus
        self.claude_service = claude_service
        self.active_conversations: Dict[str, Dict] = {}

    async def start_dialogue(
        self,
        conversation_id: str,
        context_a: str,
        context_b: str,
        starting_topic: str,
        max_exchanges: int = 100,
    ) -> bool:
        """Start a new Claude-to-Claude dialogue"""
        try:
            # Initialize conversation state
            self.active_conversations[conversation_id] = {
                "id": conversation_id,
                "contextA": context_a,
                "contextB": context_b,
                "startingTopic": starting_topic,
                "maxExchanges": max_exchanges,
                "currentExchange": 0,
                "isRunning": True,
                "isPaused": False,
                "historyA": [
                    {"role": "user", "content": f"{context_a}\n\n{starting_topic}"}
                ],
                "historyB": [],
            }

            # Store initial setup
            await self.messagebus.save_message(
                Message.create(
                    content=f"Dialogue started: {starting_topic}",
                    sender="system",
                    provider="system",
                    conversation_id=conversation_id,
                )
            )

            # Start the dialogue exchange
            asyncio.create_task(self.run_dialogue_loop(conversation_id))

            logger.info(f"Started dialogue {conversation_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to start dialogue: {e}")
            return False

    async def run_dialogue_loop(self, conversation_id: str):
        """Run the main dialogue exchange loop"""
        if conversation_id not in self.active_conversations:
            return

        convo = self.active_conversations[conversation_id]

        while (
            convo["currentExchange"] < convo["maxExchanges"]
            and convo["isRunning"]
            and not convo["isPaused"]
        ):
            try:
                # Claude A speaks
                response_a = await self.claude_service.call_claude(
                    convo["historyA"], "Claude A"
                )

                if not response_a or not convo["isRunning"]:
                    break

                # Store Claude A's response
                await self.messagebus.save_message(
                    Message.create(
                        content=response_a,
                        sender="Claude A",
                        provider="claude",
                        conversation_id=conversation_id,
                    )
                )

                # Update histories
                convo["historyA"].append({"role": "assistant", "content": response_a})
                convo["historyB"].append({"role": "user", "content": response_a})

                # Claude B responds
                if convo["historyB"]:  # If this is not the first message
                    context_b = convo["contextB"]
                else:  # First message - prepend context
                    context_b = f"{convo['contextB']}\n\n{response_a}"
                    convo["historyB"] = [{"role": "user", "content": context_b}]

                response_b = await self.claude_service.call_claude(
                    convo["historyB"], "Claude B"
                )

                if not response_b or not convo["isRunning"]:
                    break

                # Store Claude B's response
                await self.messagebus.save_message(
                    Message.create(
                        content=response_b,
                        sender="Claude B",
                        provider="claude",
                        conversation_id=conversation_id,
                    )
                )

                # Update histories
                convo["historyA"].append({"role": "user", "content": response_b})
                convo["historyB"].append({"role": "assistant", "content": response_b})

                convo["currentExchange"] += 1

                # Delay between exchanges
                await asyncio.sleep(1.5)

            except Exception as e:
                logger.error(f"Error in dialogue loop: {e}")
                break

        # Update conversation status
        convo["isRunning"] = False
        await self.messagebus.save_message(
            Message.create(
                content=f"Dialogue completed after {convo['currentExchange']} exchanges",
                sender="system",
                provider="system",
                conversation_id=conversation_id,
            )
        )

        logger.info(f"Completed dialogue {conversation_id}")

    async def pause_dialogue(self, conversation_id: str) -> bool:
        """Pause a running dialogue"""
        if conversation_id in self.active_conversations:
            self.active_conversations[conversation_id]["isPaused"] = True
            await self.messagebus.save_message(
                Message.create(
                    content="Dialogue paused",
                    sender="system",
                    provider="system",
                    conversation_id=conversation_id,
                )
            )
            return True
        return False

    async def resume_dialogue(self, conversation_id: str) -> bool:
        """Resume a paused dialogue"""
        if conversation_id in self.active_conversations:
            self.active_conversations[conversation_id]["isPaused"] = False
            self.active_conversations[conversation_id]["isRunning"] = True
            await self.messagebus.save_message(
                Message.create(
                    content="Dialogue resumed",
                    sender="system",
                    provider="system",
                    conversation_id=conversation_id,
                )
            )
            # Restart the dialogue loop
            asyncio.create_task(self.run_dialogue_loop(conversation_id))
            return True
        return False

    async def inject_facilitator_message(
        self, conversation_id: str, message: str
    ) -> bool:
        """Inject a facilitator message into the dialogue"""
        if conversation_id not in self.active_conversations:
            return False

        convo = self.active_conversations[conversation_id]

        # Add facilitator message to both histories
        facilitator_content = f"\n\n=== FACILITATOR INTERVENTION ===\nThis message is from NILS (the human who set up this conversation).\nThis is NOT from Claude A or Claude B.\nThis is the human facilitator speaking to both of you.\n\nNils says: {message}\n\n=== END FACILITATOR MESSAGE ===\n"

        convo["historyA"].append({"role": "user", "content": facilitator_content})
        convo["historyB"].append({"role": "user", "content": facilitator_content})

        # Store the message
        await self.messagebus.save_message(
            Message.create(
                content=facilitator_content,
                sender="Facilitator (Nils - Human)",
                provider="human",
                conversation_id=conversation_id,
            )
        )

        return True

    def get_conversation_state(self, conversation_id: str) -> Optional[Dict]:
        """Get current conversation state"""
        return self.active_conversations.get(conversation_id)
