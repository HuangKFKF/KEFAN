"""
WebSocket endpoints for real-time communication
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import logging
import json

from app.services.websocket_service import websocket_manager

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket("/connect")
async def websocket_endpoint(websocket: WebSocket):
    """General WebSocket connection endpoint"""
    await websocket_manager.connect(websocket)
    
    try:
        while True:
            # Wait for messages from client
            data = await websocket.receive_text()
            await websocket_manager.handle_message(websocket, data)
    
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        websocket_manager.disconnect(websocket)


@router.websocket("/training/{task_id}")
async def training_websocket(websocket: WebSocket, task_id: str):
    """WebSocket endpoint for training task updates"""
    await websocket_manager.connect(websocket, {"task_id": task_id})
    
    # Automatically subscribe to the task
    websocket_manager.subscribe_to_task(task_id, websocket)
    
    try:
        # Send initial connection confirmation
        await websocket_manager.send_personal_message(websocket, {
            "type": "training_connection_established",
            "task_id": task_id,
            "message": f"Connected to training task {task_id}",
            "timestamp": "2024-01-01T00:00:00Z"
        })
        
        # Keep connection alive and handle messages
        while True:
            data = await websocket.receive_text()
            await websocket_manager.handle_message(websocket, data)
    
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"Training WebSocket error: {e}")
        websocket_manager.disconnect(websocket)


@router.get("/stats")
async def get_websocket_stats():
    """Get WebSocket connection statistics"""
    return websocket_manager.get_connection_stats()