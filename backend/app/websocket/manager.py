import json
from typing import Dict, Set
from fastapi import WebSocket


class ConnectionManager:
    """Manages real-time WebSocket subscriptions per building and globally."""

    def __init__(self):
        self.building_connections: Dict[int, Set[WebSocket]] = {}
        self.global_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket, building_id: int | None = None):
        await websocket.accept()
        if building_id is not None:
            self.building_connections.setdefault(building_id, set()).add(websocket)
        else:
            self.global_connections.add(websocket)

    def disconnect(self, websocket: WebSocket, building_id: int | None = None):
        if building_id is not None and building_id in self.building_connections:
            self.building_connections[building_id].discard(websocket)
        self.global_connections.discard(websocket)

    async def broadcast_building(self, building_id: int, event_type: str, payload: dict):
        message = json.dumps({"event": event_type, "building_id": building_id, "data": payload})
        targets = list(self.building_connections.get(building_id, set())) + list(self.global_connections)
        dead: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, building_id)


ws_manager = ConnectionManager()
