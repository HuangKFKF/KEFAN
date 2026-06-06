"""
WebSocket service for real-time communication
"""
import json
import asyncio
import logging
from typing import Dict, List, Any
from datetime import datetime
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """WebSocket connection manager"""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.task_subscribers: Dict[str, List[WebSocket]] = {}
        self.connection_info: Dict[WebSocket, Dict[str, Any]] = {}
    
    async def connect(self, websocket: WebSocket, client_info: Dict[str, Any] = None):
        """Accept a new WebSocket connection"""
        await websocket.accept()
        self.active_connections.append(websocket)
        
        # Store connection info
        self.connection_info[websocket] = {
            "connected_at": datetime.utcnow().isoformat(),
            "client_info": client_info or {}
        }
        
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")
        
        # Send welcome message
        await self.send_personal_message(websocket, {
            "type": "connection_established",
            "message": "WebSocket connection established",
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def disconnect(self, websocket: WebSocket):
        """Handle WebSocket disconnection"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        
        # Remove from task subscriptions
        for task_id, subscribers in self.task_subscribers.items():
            if websocket in subscribers:
                subscribers.remove(websocket)
        
        # Remove connection info
        if websocket in self.connection_info:
            del self.connection_info[websocket]
        
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")
    
    async def send_personal_message(self, websocket: WebSocket, message: Dict[str, Any]):
        """Send message to a specific WebSocket connection"""
        try:
            await websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Failed to send personal message: {e}")
            self.disconnect(websocket)
    
    async def broadcast(self, message: Dict[str, Any]):
        """Broadcast message to all connected clients"""
        if not self.active_connections:
            return
        
        message_str = json.dumps(message)
        disconnected = []
        
        for connection in self.active_connections:
            try:
                await connection.send_text(message_str)
            except Exception as e:
                logger.error(f"Failed to broadcast message: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected connections
        for connection in disconnected:
            self.disconnect(connection)
    
    async def send_to_task_subscribers(self, task_id: str, message: Dict[str, Any]):
        """Send message to all subscribers of a specific task"""
        if task_id not in self.task_subscribers:
            return
        
        subscribers = self.task_subscribers[task_id].copy()  # Copy to avoid modification during iteration
        message_str = json.dumps(message)
        disconnected = []
        
        for connection in subscribers:
            try:
                await connection.send_text(message_str)
            except Exception as e:
                logger.error(f"Failed to send task message: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected connections
        for connection in disconnected:
            if connection in self.task_subscribers[task_id]:
                self.task_subscribers[task_id].remove(connection)
    
    def subscribe_to_task(self, task_id: str, websocket: WebSocket):
        """Subscribe a WebSocket connection to task updates"""
        if task_id not in self.task_subscribers:
            self.task_subscribers[task_id] = []
        
        if websocket not in self.task_subscribers[task_id]:
            self.task_subscribers[task_id].append(websocket)
            logger.info(f"WebSocket subscribed to task {task_id}")
    
    def unsubscribe_from_task(self, task_id: str, websocket: WebSocket):
        """Unsubscribe a WebSocket connection from task updates"""
        if task_id in self.task_subscribers and websocket in self.task_subscribers[task_id]:
            self.task_subscribers[task_id].remove(websocket)
            logger.info(f"WebSocket unsubscribed from task {task_id}")
    
    async def handle_message(self, websocket: WebSocket, message: str):
        """Handle incoming WebSocket message"""
        try:
            data = json.loads(message)
            message_type = data.get("type")
            
            if message_type == "ping":
                await self.send_personal_message(websocket, {
                    "type": "pong",
                    "timestamp": datetime.utcnow().isoformat()
                })
            
            elif message_type == "subscribe_task":
                task_id = data.get("task_id")
                if task_id:
                    self.subscribe_to_task(task_id, websocket)
                    await self.send_personal_message(websocket, {
                        "type": "subscription_confirmed",
                        "task_id": task_id,
                        "timestamp": datetime.utcnow().isoformat()
                    })
            
            elif message_type == "unsubscribe_task":
                task_id = data.get("task_id")
                if task_id:
                    self.unsubscribe_from_task(task_id, websocket)
                    await self.send_personal_message(websocket, {
                        "type": "unsubscription_confirmed",
                        "task_id": task_id,
                        "timestamp": datetime.utcnow().isoformat()
                    })
            
            elif message_type == "get_status":
                await self.send_personal_message(websocket, {
                    "type": "status_response",
                    "total_connections": len(self.active_connections),
                    "subscriptions": {
                        task_id: len(subscribers) 
                        for task_id, subscribers in self.task_subscribers.items()
                    },
                    "timestamp": datetime.utcnow().isoformat()
                })
            
            else:
                await self.send_personal_message(websocket, {
                    "type": "echo",
                    "original_message": data,
                    "timestamp": datetime.utcnow().isoformat()
                })
        
        except json.JSONDecodeError:
            await self.send_personal_message(websocket, {
                "type": "error",
                "message": "Invalid JSON format",
                "timestamp": datetime.utcnow().isoformat()
            })
        except Exception as e:
            logger.error(f"Error handling WebSocket message: {e}")
            await self.send_personal_message(websocket, {
                "type": "error",
                "message": "Internal server error",
                "timestamp": datetime.utcnow().isoformat()
            })
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get WebSocket connection statistics"""
        return {
            "total_connections": len(self.active_connections),
            "task_subscriptions": {
                task_id: len(subscribers) 
                for task_id, subscribers in self.task_subscribers.items()
            },
            "connections_info": [
                {
                    "connected_at": info["connected_at"],
                    "client_info": info["client_info"]
                }
                for info in self.connection_info.values()
            ]
        }


# Global WebSocket manager instance
websocket_manager = WebSocketManager()


# Training progress callback function
async def training_progress_callback(task_id: str, progress_data: Dict[str, Any]):
    """Callback function to send training progress updates via WebSocket"""
    message = {
        "type": "training_progress",
        "task_id": task_id,
        "timestamp": datetime.utcnow().isoformat(),
        **progress_data
    }
    
    await websocket_manager.send_to_task_subscribers(task_id, message)
    logger.debug(f"Sent training progress update for task {task_id}: {progress_data}")


# System notification function
async def send_system_notification(message: str, notification_type: str = "info"):
    """Send system notification to all connected clients"""
    notification = {
        "type": "system_notification",
        "notification_type": notification_type,
        "message": message,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    await websocket_manager.broadcast(notification)
    logger.info(f"Sent system notification: {message}")


# Task completion notification
async def send_task_completion_notification(task_id: str, status: str, result: Dict[str, Any] = None):
    """Send task completion notification"""
    message = {
        "type": "task_completed",
        "task_id": task_id,
        "status": status,
        "result": result,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    await websocket_manager.send_to_task_subscribers(task_id, message)
    logger.info(f"Sent task completion notification for {task_id}: {status}")