#!/usr/bin/env python3
"""
Simple test script for backend startup
"""

import asyncio
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))


async def test_backend():
    """Test backend services"""
    print("Testing backend services...")

    try:
        # Test messagebus service
        from services.messagebus_service import MessageBusService

        messagebus = MessageBusService()
        await messagebus.initialize()
        print("[OK] MessageBus service initialized")

        # Test creating a conversation
        test_config = {
            "contextA": "Test context for Claude A",
            "contextB": "Test context for Claude B",
            "startingTopic": "Test topic",
            "maxExchanges": 5,
        }

        success = await messagebus.create_conversation("test-convo", test_config)
        if success:
            print("[OK] Test conversation created")

            # Test adding messages
            await messagebus.add_message(
                "test-convo", "Claude A", "Hello from Claude A"
            )
            await messagebus.add_message(
                "test-convo", "Claude B", "Hello from Claude B"
            )
            print("[OK] Test messages added")

            # Get conversation
            convo = await messagebus.get_conversation("test-convo")
            if convo:
                print(
                    f"[OK] Retrieved conversation with {len(convo['messages'])} messages"
                )

        await messagebus.cleanup()
        print("[OK] MessageBus cleanup completed")

    except Exception as e:
        print(f"[ERROR] Error testing backend: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_backend())
