"""WebSocket management for real-time chat and notifications"""

from .chat_manager import ChatConnectionManager, ChatMessageQueue, handle_chat_connection

__all__ = ['ChatConnectionManager', 'ChatMessageQueue', 'handle_chat_connection']
