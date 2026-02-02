/**
 * WebSocket service for real-time conversation updates
 */

import { EventBus } from '../utils/eventBus.js';

class WebSocketService {
  constructor() {
    this.connections = new Map(); // conversationId -> WebSocket
    this.eventBus = EventBus;
    this.reconnectAttempts = new Map(); // conversationId -> attempts
    this.maxReconnectAttempts = 5;
    this.reconnectDelay = 2000; // 2 seconds
    this.baseURL = (process.env.REACT_APP_API_URL || 'http://localhost:8000').replace('http', 'ws');
  }

  /**
   * Connect to WebSocket for a conversation
   */
  connect(conversationId) {
    if (this.connections.has(conversationId)) {
      // Already connected
      return this.connections.get(conversationId);
    }

    const wsUrl = `${this.baseURL}/ws/${conversationId}`;
    
    try {
      const ws = new WebSocket(wsUrl);
      
      ws.onopen = () => {
        console.log(`WebSocket connected for conversation ${conversationId}`);
        
        // Reset reconnect attempts
        this.reconnectAttempts.set(conversationId, 0);
        
        // Subscribe to updates
        ws.send(JSON.stringify({ type: 'subscribe' }));
        
        // Notify listeners
        this.eventBus.emit('websocket:connected', { conversationId });
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          this.handleMessage(conversationId, data);
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error);
        }
      };

      ws.onclose = (event) => {
        console.log(`WebSocket disconnected for conversation ${conversationId}`);
        this.connections.delete(conversationId);
        
        // Notify listeners
        this.eventBus.emit('websocket:disconnected', { conversationId });
        
        // Attempt reconnection if not a normal closure
        if (event.code !== 1000) {
          this.attemptReconnect(conversationId);
        }
      };

      ws.onerror = (error) => {
        console.error(`WebSocket error for conversation ${conversationId}:`, error);
        this.eventBus.emit('websocket:error', { conversationId, error });
      };

      this.connections.set(conversationId, ws);
      return ws;

    } catch (error) {
      console.error('Failed to create WebSocket:', error);
      return null;
    }
  }

  /**
   * Disconnect WebSocket for a conversation
   */
  disconnect(conversationId) {
    const ws = this.connections.get(conversationId);
    if (ws) {
      ws.close(1000, 'Normal closure');
      this.connections.delete(conversationId);
      this.reconnectAttempts.delete(conversationId);
      console.log(`WebSocket disconnected for conversation ${conversationId}`);
    }
  }

  /**
   * Send message through WebSocket
   */
  send(conversationId, message) {
    const ws = this.connections.get(conversationId);
    if (ws && ws.readyState === WebSocket.OPEN) {
      try {
        ws.send(JSON.stringify(message));
        return true;
      } catch (error) {
        console.error('Failed to send WebSocket message:', error);
        return false;
      }
    }
    return false;
  }

  /**
   * Check if WebSocket is connected
   */
  isConnected(conversationId) {
    const ws = this.connections.get(conversationId);
    return ws && ws.readyState === WebSocket.OPEN;
  }

  /**
   * Get connection status
   */
  getConnectionStatus(conversationId) {
    const ws = this.connections.get(conversationId);
    if (!ws) return 'disconnected';
    
    switch (ws.readyState) {
      case WebSocket.CONNECTING: return 'connecting';
      case WebSocket.OPEN: return 'connected';
      case WebSocket.CLOSING: return 'closing';
      case WebSocket.CLOSED: return 'disconnected';
      default: return 'unknown';
    }
  }

  /**
   * Handle incoming WebSocket messages
   */
  handleMessage(conversationId, data) {
    switch (data.type) {
      case 'message':
        this.eventBus.emit('conversation:message', {
          conversationId,
          message: data.data
        });
        break;
        
      case 'status':
        this.eventBus.emit('conversation:status', {
          conversationId,
          status: data.data.status
        });
        break;
        
      case 'subscribed':
        this.eventBus.emit('conversation:subscribed', {
          conversationId,
          status: data.data.status
        });
        break;
        
      case 'pong':
        // Handle ping/pong for connection health
        break;
        
      case 'error':
        this.eventBus.emit('conversation:error', {
          conversationId,
          error: data.data.message
        });
        break;
        
      default:
        console.log(`Unknown WebSocket message type: ${data.type}`, data);
    }
  }

  /**
   * Attempt to reconnect WebSocket
   */
  attemptReconnect(conversationId) {
    const attempts = this.reconnectAttempts.get(conversationId) || 0;
    
    if (attempts >= this.maxReconnectAttempts) {
      console.error(`Max reconnect attempts reached for conversation ${conversationId}`);
      this.eventBus.emit('websocket:reconnect-failed', { conversationId });
      return;
    }

    const newAttempts = attempts + 1;
    this.reconnectAttempts.set(conversationId, newAttempts);

    console.log(`Attempting to reconnect to conversation ${conversationId} (attempt ${newAttempts})`);

    setTimeout(() => {
      const ws = this.connect(conversationId);
      if (ws && ws.readyState === WebSocket.OPEN) {
        console.log(`Successfully reconnected to conversation ${conversationId}`);
      }
    }, this.reconnectDelay * newAttempts); // Exponential backoff
  }

  /**
   * Send ping to keep connection alive
   */
  ping(conversationId) {
    return this.send(conversationId, {
      type: 'ping',
      timestamp: Date.now()
    });
  }

  /**
   * Disconnect all WebSocket connections
   */
  disconnectAll() {
    for (const [conversationId, ws] of this.connections) {
      this.disconnect(conversationId);
    }
  }

  /**
   * Get all connected conversations
   */
  getConnectedConversations() {
    const connected = [];
    for (const [conversationId, ws] of this.connections) {
      if (ws.readyState === WebSocket.OPEN) {
        connected.push(conversationId);
      }
    }
    return connected;
  }
}

export default new WebSocketService();