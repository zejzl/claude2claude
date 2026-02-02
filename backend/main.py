#!/usr/bin/env python3
"""
FastAPI Backend for Claude Dialogue System
Integrates React frontend with MessageBus and Claude API
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Optional
import asyncio
import json
import os
from datetime import datetime

try:
    from api.routes.conversations import router as conversations_router
    from api.routes.websocket import router as websocket_router
    from services.messagebus_service import MessageBusService
    from services.claude_service import ClaudeService
except ImportError as e:
    print(f"Import error: {e}")
    # Fallback imports for development
    conversations_router = None
    websocket_router = None
    MessageBusService = None
    ClaudeService = None

app = FastAPI(
    title="Claude Dialogue System",
    description="Backend for Claude-to-Claude conversations with MessageBus",
    version="1.0.0",
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
if conversations_router:
    app.include_router(
        conversations_router, prefix="/api/conversations", tags=["conversations"]
    )
if websocket_router:
    app.include_router(websocket_router, prefix="/ws", tags=["websocket"])

# Global services
messagebus_service = None
claude_service = None


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global messagebus_service, claude_service

    # Initialize services
    if MessageBusService:
        messagebus_service = MessageBusService()
        await messagebus_service.initialize()

    if ClaudeService:
        claude_service = ClaudeService()

    print("[OK] Backend services initialized")


@app.on_event("shutdown")
async def shutdown_event():
    """Clean up on shutdown"""
    global messagebus_service
    if messagebus_service:
        await messagebus_service.cleanup()
    print("[OK] Backend services shut down")


@app.get("/")
async def root():
    return {"message": "Claude Dialogue System API", "status": "running"}


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {
            "messagebus": messagebus_service is not None and messagebus_service.running,
            "claude": claude_service is not None,
        },
    }


# Make services available to routes
app.state.messagebus_service = messagebus_service
app.state.claude_service = claude_service

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
