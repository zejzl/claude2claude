/**
 * API service for Claude Dialogue System
 * Handles all backend communication
 */

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

export class ApiService {
  constructor() {
    this.baseURL = API_BASE_URL;
    this.conversations = new Map();
  }

  /**
   * Create a new conversation
   */
  async createConversation(config) {
    try {
      const response = await fetch(`${this.baseURL}/api/conversations/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ config })
      });

      if (!response.ok) {
        throw new Error(`Failed to create conversation: ${response.statusText}`);
      }

      const conversation = await response.json();
      this.conversations.set(conversation.id, conversation);
      return conversation;
    } catch (error) {
      console.error('Error creating conversation:', error);
      throw error;
    }
  }

  /**
   * Get conversation by ID
   */
  async getConversation(conversationId) {
    try {
      // Check cache first
      if (this.conversations.has(conversationId)) {
        const cached = this.conversations.get(conversationId);
        // Return cached if recent (< 5 seconds)
        const timeDiff = new Date() - new Date(cached.updated_at);
        if (timeDiff < 5000) {
          return cached;
        }
      }

      const response = await fetch(`${this.baseURL}/api/conversations/${conversationId}`);
      if (!response.ok) {
        throw new Error(`Failed to get conversation: ${response.statusText}`);
      }

      const conversation = await response.json();
      this.conversations.set(conversationId, conversation);
      return conversation;
    } catch (error) {
      console.error('Error getting conversation:', error);
      throw error;
    }
  }

  /**
   * Get all conversations
   */
  async getAllConversations() {
    try {
      const response = await fetch(`${this.baseURL}/api/conversations/`);
      if (!response.ok) {
        throw new Error(`Failed to get conversations: ${response.statusText}`);
      }

      const conversations = await response.json();
      // Update cache
      conversations.forEach(conv => {
        this.conversations.set(conv.id, conv);
      });
      return conversations;
    } catch (error) {
      console.error('Error getting conversations:', error);
      throw error;
    }
  }

  /**
   * Pause conversation
   */
  async pauseConversation(conversationId) {
    try {
      const response = await fetch(`${this.baseURL}/api/conversations/${conversationId}/pause`, {
        method: 'POST'
      });

      if (!response.ok) {
        throw new Error(`Failed to pause conversation: ${response.statusText}`);
      }

      const result = await response.json();
      
      // Update cached conversation
      if (this.conversations.has(conversationId)) {
        const conv = this.conversations.get(conversationId);
        conv.status = 'paused';
        conv.updated_at = new Date().toISOString();
      }

      return result;
    } catch (error) {
      console.error('Error pausing conversation:', error);
      throw error;
    }
  }

  /**
   * Resume conversation
   */
  async resumeConversation(conversationId) {
    try {
      const response = await fetch(`${this.baseURL}/api/conversations/${conversationId}/resume`, {
        method: 'POST'
      });

      if (!response.ok) {
        throw new Error(`Failed to resume conversation: ${response.statusText}`);
      }

      const result = await response.json();
      
      // Update cached conversation
      if (this.conversations.has(conversationId)) {
        const conv = this.conversations.get(conversationId);
        conv.status = 'running';
        conv.updated_at = new Date().toISOString();
      }

      return result;
    } catch (error) {
      console.error('Error resuming conversation:', error);
      throw error;
    }
  }

  /**
   * Continue conversation (next exchange)
   */
  async continueConversation(conversationId) {
    try {
      const response = await fetch(`${this.baseURL}/api/conversations/${conversationId}/continue`, {
        method: 'POST'
      });

      if (!response.ok) {
        throw new Error(`Failed to continue conversation: ${response.statusText}`);
      }

      const result = await response.json();
      return result;
    } catch (error) {
      console.error('Error continuing conversation:', error);
      throw error;
    }
  }

  /**
   * Inject facilitator message
   */
  async injectFacilitatorMessage(conversationId, message) {
    try {
      const response = await fetch(`${this.baseURL}/api/conversations/${conversationId}/inject`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          conversation_id: conversationId,
          message: message
        })
      });

      if (!response.ok) {
        throw new Error(`Failed to inject message: ${response.statusText}`);
      }

      const result = await response.json();
      return result;
    } catch (error) {
      console.error('Error injecting facilitator message:', error);
      throw error;
    }
  }

  /**
   * Delete conversation
   */
  async deleteConversation(conversationId) {
    try {
      const response = await fetch(`${this.baseURL}/api/conversations/${conversationId}`, {
        method: 'DELETE'
      });

      if (!response.ok) {
        throw new Error(`Failed to delete conversation: ${response.statusText}`);
      }

      // Remove from cache
      this.conversations.delete(conversationId);
      
      const result = await response.json();
      return result;
    } catch (error) {
      console.error('Error deleting conversation:', error);
      throw error;
    }
  }

  /**
   * Check backend health
   */
  async checkHealth() {
    try {
      const response = await fetch(`${this.baseURL}/health`);
      if (!response.ok) {
        throw new Error(`Health check failed: ${response.statusText}`);
      }
      const health = await response.json();
      return health;
    } catch (error) {
      console.error('Health check failed:', error);
      throw error;
    }
  }

  /**
   * Clear conversation cache
   */
  clearCache() {
    this.conversations.clear();
  }

  /**
   * Get cached conversation (no API call)
   */
  getCachedConversation(conversationId) {
    return this.conversations.get(conversationId);
  }

  /**
   * Update cached conversation (used by WebSocket updates)
   */
  updateCachedConversation(conversationId, updates) {
    if (this.conversations.has(conversationId)) {
      const conv = this.conversations.get(conversationId);
      Object.assign(conv, updates);
      conv.updated_at = new Date().toISOString();
    }
  }

  /**
   * Add message to cached conversation (used by WebSocket updates)
   */
  addMessageToCache(conversationId, message) {
    if (this.conversations.has(conversationId)) {
      const conv = this.conversations.get(conversationId);
      if (!conv.messages) {
        conv.messages = [];
      }
      conv.messages.push({
        ...message,
        timestamp: message.timestamp || new Date().toISOString()
      });
      conv.updated_at = new Date().toISOString();
    }
  }
}

export default new ApiService();