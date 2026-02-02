"""
WebSocket routes for real-time conversation updates
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from fastapi.responses import HTMLResponse
import json
import logging
from typing import Dict, Set

logger = logging.getLogger("WebSocketRoutes")

router = APIRouter()


class ConnectionManager:
    """Manages WebSocket connections"""

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, conversation_id: str):
        """Accept and register WebSocket connection"""
        await websocket.accept()
        if conversation_id not in self.active_connections:
            self.active_connections[conversation_id] = set()
        self.active_connections[conversation_id].add(websocket)
        logger.info(f"WebSocket connected for conversation {conversation_id}")

    def disconnect(self, websocket: WebSocket, conversation_id: str):
        """Remove WebSocket connection"""
        if conversation_id in self.active_connections:
            self.active_connections[conversation_id].discard(websocket)
            if not self.active_connections[conversation_id]:
                del self.active_connections[conversation_id]
        logger.info(f"WebSocket disconnected for conversation {conversation_id}")

    async def send_personal_message(self, message: str, websocket: WebSocket):
        """Send message to specific WebSocket"""
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.error(f"Failed to send WebSocket message: {e}")

    async def broadcast_to_conversation(self, message: str, conversation_id: str):
        """Broadcast message to all connections in a conversation"""
        if conversation_id in self.active_connections:
            disconnected = []
            for connection in self.active_connections[conversation_id]:
                try:
                    await connection.send_text(message)
                except Exception:
                    disconnected.append(connection)

            # Remove disconnected connections
            for conn in disconnected:
                self.disconnect(conn, conversation_id)


manager = ConnectionManager()


def get_messagebus_service(request):
    """Get messagebus service from app state"""
    return request.app.state.messagebus_service


@router.websocket("/{conversation_id}")
async def websocket_endpoint(websocket: WebSocket, conversation_id: str):
    """WebSocket endpoint for real-time conversation updates"""
    messagebus = get_messagebus_service(websocket)

    # Register with messagebus service
    messagebus.register_websocket(conversation_id, websocket)

    await manager.connect(websocket, conversation_id)

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()

            try:
                message_data = json.loads(data)
                message_type = message_data.get("type")

                if message_type == "ping":
                    # Respond to ping with pong
                    await manager.send_personal_message(
                        json.dumps(
                            {"type": "pong", "timestamp": message_data.get("timestamp")}
                        ),
                        websocket,
                    )
                elif message_type == "subscribe":
                    # Client is subscribing to updates (already handled by connection)
                    await manager.send_personal_message(
                        json.dumps(
                            {
                                "type": "subscribed",
                                "conversation_id": conversation_id,
                                "status": "connected",
                            }
                        ),
                        websocket,
                    )
                else:
                    logger.info(f"Received WebSocket message: {message_type}")

            except json.JSONDecodeError:
                logger.error("Invalid JSON received on WebSocket")
                await manager.send_personal_message(
                    json.dumps({"type": "error", "message": "Invalid JSON format"}),
                    websocket,
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket, conversation_id)
        messagebus.unregister_websocket(conversation_id, websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket, conversation_id)
        messagebus.unregister_websocket(conversation_id, websocket)


@router.get("/test/{conversation_id}")
async def websocket_test_page(conversation_id: str):
    """Simple HTML page to test WebSocket connection"""
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>WebSocket Test - Conversation {conversation_id}</title>
    </head>
    <body>
        <h1>WebSocket Test - Conversation {conversation_id}</h1>
        <div id="messages"></div>
        <br>
        <input type="text" id="messageInput" placeholder="Type a message...">
        <button onclick="sendMessage()">Send</button>
        <button onclick="ping()">Ping</button>
        
        <script>
            const ws = new WebSocket(`ws://localhost:8000/ws/{conversation_id}`);
            const messages = document.getElementById('messages');
            
            ws.onmessage = function(event) {{
                const message = document.createElement('div');
                message.textContent = 'Received: ' + event.data;
                messages.appendChild(message);
            }};
            
            ws.onopen = function(event) {{
                const message = document.createElement('div');
                message.textContent = 'Connected to WebSocket';
                messages.appendChild(message);
                
                // Subscribe to updates
                ws.send(JSON.stringify({{type: 'subscribe'}}));
            }};
            
            ws.onclose = function(event) {{
                const message = document.createElement('div');
                message.textContent = 'Disconnected from WebSocket';
                messages.appendChild(message);
            }};
            
            function sendMessage() {{
                const input = document.getElementById('messageInput');
                ws.send(input.value);
                input.value = '';
            }}
            
            function ping() {{
                ws.send(JSON.stringify({{type: 'ping', timestamp: Date.now()}}));
            }}
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html)


# Export manager for use by messagebus service
__all__ = ["manager"]
