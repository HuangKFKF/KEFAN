"""
WebSocket connection manager
"""
from fastapi import WebSocket
from typing import Dict, Set, List
import json
import logging

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manager for WebSocket connections"""
    
    def __init__(self):
        # Store active connections by channel
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # Store subscriptions for each connection
        self.subscriptions: Dict[WebSocket, Set[str]] = {}
    
    async def connect(self, websocket: WebSocket, channel: str):
        """Add a new WebSocket connection to a channel"""
        if channel not in self.active_connections:
            self.active_connections[channel] = set()
        
        self.active_connections[channel].add(websocket)
        self.subscriptions[websocket] = set()
        
        logger.info(f"WebSocket connected to channel: {channel}")
    
    async def disconnect(self, websocket: WebSocket, channel: str):
        """Remove WebSocket connection from a channel"""
        if channel in self.active_connections:
            self.active_connections[channel].discard(websocket)
            
            # Clean up empty channels
            if not self.active_connections[channel]:
                del self.active_connections[channel]
        
        # Clean up subscriptions
        if websocket in self.subscriptions:
            del self.subscriptions[websocket]
        
        logger.info(f"WebSocket disconnected from channel: {channel}")
    
    async def subscribe(self, websocket: WebSocket, channel: str, event_type: str):
        """Subscribe a WebSocket to specific event types"""
        if websocket in self.subscriptions:
            self.subscriptions[websocket].add(f"{channel}:{event_type}")
            logger.info(f"WebSocket subscribed to {channel}:{event_type}")
    
    async def unsubscribe(self, websocket: WebSocket, channel: str, event_type: str):
        """Unsubscribe a WebSocket from specific event types"""
        if websocket in self.subscriptions:
            self.subscriptions[websocket].discard(f"{channel}:{event_type}")
            logger.info(f"WebSocket unsubscribed from {channel}:{event_type}")
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        """Send a message to a specific WebSocket"""
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.error(f"Failed to send personal message: {e}")
    
    async def broadcast(self, channel: str, message: str, event_type: str = None):
        """Broadcast a message to all connections in a channel"""
        if channel not in self.active_connections:
            return
        
        # Get connections to send to
        connections_to_send = set()
        
        for websocket in self.active_connections[channel]:
            # Check if websocket is subscribed to this event type
            if event_type:
                subscription_key = f"{channel}:{event_type}"
                if websocket in self.subscriptions and subscription_key in self.subscriptions[websocket]:
                    connections_to_send.add(websocket)
            else:
                # Send to all connections in channel if no event type specified
                connections_to_send.add(websocket)
        
        # Send messages
        disconnected_websockets = []
        for websocket in connections_to_send:
            try:
                await websocket.send_text(message)
            except Exception as e:
                logger.error(f"Failed to send broadcast message: {e}")
                disconnected_websockets.append(websocket)
        
        # Clean up disconnected websockets
        for websocket in disconnected_websockets:
            await self.disconnect(websocket, channel)
    
    async def broadcast_to_all(self, message: str):
        """Broadcast a message to all active connections"""
        for channel in self.active_connections:
            await self.broadcast(channel, message)
    
    def get_connection_count(self, channel: str = None) -> int:
        """Get the number of active connections"""
        if channel:
            return len(self.active_connections.get(channel, set()))
        else:
            return sum(len(connections) for connections in self.active_connections.values())
    
    def get_channels(self) -> List[str]:
        """Get list of active channels"""
        return list(self.active_connections.keys())
    
    async def send_json(self, websocket: WebSocket, data: dict):
        """Send JSON data to a specific WebSocket"""
        try:
            await websocket.send_text(json.dumps(data))
        except Exception as e:
            logger.error(f"Failed to send JSON message: {e}")
    
    async def broadcast_json(self, channel: str, data: dict, event_type: str = None):
        """Broadcast JSON data to all connections in a channel"""
        message = json.dumps(data)
        await self.broadcast(channel, message, event_type)