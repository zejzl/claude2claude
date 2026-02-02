"""
Claude API Service
Handles communication with Anthropic Claude API
"""

import asyncio
import logging
import json
from typing import Dict, Optional, Any
import httpx
from datetime import datetime

logger = logging.getLogger("ClaudeService")


class ClaudeService:
    """Service for interacting with Claude API"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or "YOUR_ANTHROPIC_API_KEY"  # Should come from env
        self.base_url = "https://api.anthropic.com/v1/messages"
        self.model = "claude-sonnet-4-20250514"
        self.max_tokens = 1000

    async def call_claude(
        self, messages: list, speaker_name: str = "Claude"
    ) -> Optional[str]:
        """Call Claude API with messages"""
        if self.api_key == "YOUR_ANTHROPIC_API_KEY":
            logger.warning("No API key provided, returning mock response")
            return f"Mock response from {speaker_name}: This is a test response since no API key is configured."

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }

        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": messages,
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.base_url, headers=headers, json=payload
                )

                if response.status_code != 200:
                    error_data = response.json().get("error", {})
                    raise Exception(
                        f"API error {response.status_code}: {error_data.get('message', 'Unknown error')}"
                    )

                data = response.json()
                return self._extract_text_from_response(data.get("content", []))

        except Exception as e:
            logger.error(f"Error calling Claude API: {e}")
            return None

    def _extract_text_from_response(self, content) -> str:
        """Extract text content from Claude API response"""
        if isinstance(content, list):
            return "\n\n".join(
                [
                    block.get("text", "")
                    for block in content
                    if block.get("type") == "text"
                ]
            )
        elif isinstance(content, dict) and content.get("text"):
            return content["text"]
        elif isinstance(content, str):
            return content
        return ""

    async def start_dialogue_exchange(
        self,
        context_a: str,
        context_b: str,
        starting_topic: str,
        conversation_id: str,
        messagebus_service,
    ) -> bool:
        """Start a Claude-to-Claude dialogue exchange"""
        try:
            # Initialize conversation histories
            history_a = [
                {"role": "user", "content": f"{context_a}\n\n{starting_topic}"}
            ]
            history_b = []

            # Get first response from Claude A
            response_a = await self.call_claude(history_a, "Claude A")
            if not response_a:
                return False

            # Add message A to conversation
            await messagebus_service.add_message(
                conversation_id, "Claude A", response_a
            )

            # Update history for Claude B
            history_b.append(
                {"role": "user", "content": f"{context_b}\n\n{response_a}"}
            )

            # Get response from Claude B
            response_b = await self.call_claude(history_b, "Claude B")
            if not response_b:
                return False

            # Add message B to conversation
            await messagebus_service.add_message(
                conversation_id, "Claude B", response_b
            )

            # Update histories
            history_a.append({"role": "assistant", "content": response_a})
            history_a.append({"role": "user", "content": response_b})
            history_b.append({"role": "assistant", "content": response_b})

            logger.info(f"Completed initial exchange for {conversation_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to start dialogue exchange: {e}")
            return False

    async def continue_dialogue_exchange(
        self, conversation_id: str, messagebus_service, max_exchanges: int = 100
    ) -> bool:
        """Continue a dialogue exchange"""
        try:
            conversation = await messagebus_service.get_conversation(conversation_id)
            if not conversation:
                return False

            messages = conversation["messages"]
            config = conversation["config"]

            current_exchange = conversation["current_exchange"]

            if current_exchange >= max_exchanges:
                await messagebus_service.update_conversation_status(
                    conversation_id, "completed"
                )
                return True

            # Rebuild conversation histories for both Claude instances
            history_a = self._rebuild_history(
                messages, config["contextA"], is_claude_a=True
            )
            history_b = self._rebuild_history(
                messages, config["contextB"], is_claude_a=False
            )

            # Determine whose turn it is
            last_message = messages[-1] if messages else None
            next_speaker = (
                "Claude B"
                if (last_message and last_message["speaker"] == "Claude A")
                else "Claude A"
            )

            # Get next response
            if next_speaker == "Claude A":
                response = await self.call_claude(history_a, "Claude A")
            else:
                response = await self.call_claude(history_b, "Claude B")

            if not response:
                await messagebus_service.update_conversation_status(
                    conversation_id, "error"
                )
                return False

            # Add response to conversation
            await messagebus_service.add_message(
                conversation_id, next_speaker, response
            )

            # Update exchange count
            conversation["current_exchange"] = current_exchange + 1
            if conversation["current_exchange"] >= max_exchanges:
                await messagebus_service.update_conversation_status(
                    conversation_id, "completed"
                )

            return True

        except Exception as e:
            logger.error(f"Failed to continue dialogue exchange: {e}")
            await messagebus_service.update_conversation_status(
                conversation_id, "error"
            )
            return False

    def _rebuild_history(self, messages: list, context: str, is_claude_a: bool) -> list:
        """Rebuild conversation history for Claude API"""
        history = [{"role": "user", "content": context}]

        for msg in messages:
            if is_claude_a:
                # Claude A sees its own messages as assistant, Claude B's as user
                if msg["speaker"] == "Claude A":
                    history.append({"role": "assistant", "content": msg["content"]})
                else:
                    history.append({"role": "user", "content": msg["content"]})
            else:
                # Claude B sees its own messages as assistant, Claude A's as user
                if msg["speaker"] == "Claude B":
                    history.append({"role": "assistant", "content": msg["content"]})
                else:
                    history.append({"role": "user", "content": msg["content"]})

        return history
