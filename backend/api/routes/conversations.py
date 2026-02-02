"""
Conversation API routes
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import List, Dict, Any
import uuid
from datetime import datetime

from api.models import (
    ConversationConfig,
    ConversationResponse,
    Message,
    InjectMessageRequest,
)

router = APIRouter()


def get_messagebus_service(request):
    """Get messagebus service from app state"""
    return request.app.state.messagebus_service


def get_claude_service(request):
    """Get claude service from app state"""
    return request.app.state.claude_service


@router.post("/", response_model=ConversationResponse)
async def create_conversation(
    config: ConversationConfig, background_tasks: BackgroundTasks, request
):
    """Create a new conversation"""
    messagebus = get_messagebus_service(request)
    claude_service = get_claude_service(request)

    if not messagebus:
        raise HTTPException(status_code=503, detail="MessageBus service not available")

    # Generate unique conversation ID
    conversation_id = str(uuid.uuid4())

    # Create conversation
    success = await messagebus.create_conversation(conversation_id, config.dict())

    if not success:
        raise HTTPException(status_code=500, detail="Failed to create conversation")

    # Start dialogue using MessageBus service
    success = await messagebus.start_dialogue(
        conversation_id, config.dict(), claude_service
    )

    if not success:
        raise HTTPException(status_code=500, detail="Failed to start dialogue")

    # Update status to running
    await messagebus.update_conversation_status(conversation_id, "running")

    # Return conversation data
    conversation = await messagebus.get_conversation(conversation_id)

    return ConversationResponse(
        id=conversation_id,
        config=config,
        messages=[Message(**msg) for msg in conversation["messages"]],
        status=conversation["status"],
        current_exchange=conversation["current_exchange"],
        max_exchanges=conversation["max_exchanges"],
        created_at=conversation["created_at"],
        updated_at=conversation["updated_at"],
    )


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(conversation_id: str, request):
    """Get conversation by ID"""
    messagebus = get_messagebus_service(request)

    conversation = await messagebus.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    config = ConversationConfig(**conversation["config"])

    return ConversationResponse(
        id=conversation_id,
        config=config,
        messages=[Message(**msg) for msg in conversation["messages"]],
        status=conversation["status"],
        current_exchange=conversation["current_exchange"],
        max_exchanges=conversation["max_exchanges"],
        created_at=conversation["created_at"],
        updated_at=conversation["updated_at"],
    )


@router.get("/", response_model=List[ConversationResponse])
async def list_conversations(request):
    """List all conversations"""
    messagebus = get_messagebus_service(request)

    conversations = await messagebus.get_conversations()

    return [
        ConversationResponse(
            id=conv["id"],
            config=ConversationConfig(**conv["config"]),
            messages=[Message(**msg) for msg in conv["messages"]],
            status=conv["status"],
            current_exchange=conv["current_exchange"],
            max_exchanges=conv["max_exchanges"],
            created_at=conv["created_at"],
            updated_at=conv["updated_at"],
        )
        for conv in conversations
    ]


@router.post("/{conversation_id}/continue")
async def continue_conversation(conversation_id: str, request):
    """Continue a conversation with next exchange"""
    messagebus = get_messagebus_service(request)

    conversation = await messagebus.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if conversation["status"] not in ["running", "paused"]:
        raise HTTPException(status_code=400, detail="Conversation cannot be continued")

    # For the integrated system, conversations continue automatically
    # Just ensure it's in running state
    await messagebus.update_conversation_status(conversation_id, "running")

    return {"status": "continuing", "conversation_id": conversation_id}


@router.post("/{conversation_id}/pause")
async def pause_conversation(conversation_id: str, request):
    """Pause a conversation"""
    messagebus = get_messagebus_service(request)

    success = await messagebus.update_conversation_status(conversation_id, "paused")
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return {"status": "paused", "conversation_id": conversation_id}


@router.post("/{conversation_id}/resume")
async def resume_conversation(
    conversation_id: str, background_tasks: BackgroundTasks, request
):
    """Resume a paused conversation"""
    messagebus = get_messagebus_service(request)
    claude_service = get_claude_service(request)

    conversation = await messagebus.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if conversation["status"] != "paused":
        raise HTTPException(status_code=400, detail="Conversation is not paused")

    success = await messagebus.update_conversation_status(conversation_id, "running")
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")

    max_exchanges = conversation["max_exchanges"]

    # Continue dialogue in background
    background_tasks.add_task(
        claude_service.continue_dialogue_exchange,
        conversation_id,
        messagebus,
        max_exchanges,
    )

    return {"status": "resumed", "conversation_id": conversation_id}


@router.post("/{conversation_id}/inject")
async def inject_facilitator_message(
    conversation_id: str, inject_request: InjectMessageRequest, request
):
    """Inject a facilitator message into the conversation"""
    messagebus = get_messagebus_service(request)

    # Check conversation exists
    conversation = await messagebus.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Inject facilitator message using MessageBus service
    success = await messagebus.inject_facilitator_message(
        conversation_id, inject_request.message
    )

    if not success:
        raise HTTPException(status_code=500, detail="Failed to inject message")

    return {"status": "message injected", "conversation_id": conversation_id}


@router.delete("/{conversation_id}")
async def delete_conversation(conversation_id: str, request):
    """Delete a conversation (mock implementation)"""
    # In a real implementation, you would delete from storage
    # For now, just return success
    return {"status": "deleted", "conversation_id": conversation_id}
