"""WebSocket endpoint for real-time updates to the frontend."""

import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from services.alert_dispatcher import alert_dispatcher

logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket connection for real-time execution updates.

    Frontend connects here to receive live events as webhooks arrive.
    """
    await websocket.accept()
    alert_dispatcher._ws_connections.add(websocket)
    logger.info("WebSocket client connected. Total: %d", len(alert_dispatcher._ws_connections))

    try:
        while True:
            # Keep connection alive; handle any client messages if needed
            data = await websocket.receive_text()
            # Could handle client commands here (e.g., "ping")
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        alert_dispatcher._ws_connections.discard(websocket)
        logger.info("WebSocket client disconnected. Total: %d", len(alert_dispatcher._ws_connections))
