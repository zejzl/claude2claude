#!/usr/bin/env python3
"""
Test integrated MessageBus with Claude service
"""

import asyncio
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))


async def test_integrated_backend():
    """Test integrated backend services"""
    print("Testing integrated MessageBus with Claude service...")

    try:
        from services.messagebus_service import MessageBusService
        from services.claude_service import ClaudeService

        # Initialize services
        messagebus = MessageBusService()
        await messagebus.initialize()
        print("[OK] MessageBus service initialized")

        claude_service = ClaudeService()
        print("[OK] Claude service initialized")

        # Test starting a dialogue
        test_config = {
            "contextA": "You are Claude A, talking with Claude B.",
            "contextB": "You are Claude B, talking with Claude A.",
            "startingTopic": "What do you think about artificial intelligence?",
            "maxExchanges": 3,
        }

        conversation_id = "test-dialogue-001"
        success = await messagebus.start_dialogue(
            conversation_id, test_config, claude_service
        )

        if success:
            print("[OK] Dialogue started successfully")

            # Wait a bit for the first exchange
            await asyncio.sleep(3)

            # Get conversation status
            conv = await messagebus.get_conversation(conversation_id)
            if conv:
                print(f"[OK] Conversation status: {conv['status']}")
                print(f"[OK] Messages so far: {len(conv['messages'])}")

                # Test injecting facilitator message
                inject_success = await messagebus.inject_facilitator_message(
                    conversation_id,
                    "Both of you, please discuss the ethical implications.",
                )
                if inject_success:
                    print("[OK] Facilitator message injected")

            # Wait for more exchanges
            await asyncio.sleep(3)

            # Check final status
            final_conv = await messagebus.get_conversation(conversation_id)
            if final_conv:
                print(f"[OK] Final message count: {len(final_conv['messages'])}")
                for i, msg in enumerate(final_conv["messages"][-3:], 1):
                    print(f"  {i}. {msg['speaker']}: {msg['content'][:100]}...")

        await messagebus.cleanup()
        print("[OK] Integration test completed")

    except Exception as e:
        print(f"[ERROR] Integration test failed: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_integrated_backend())
