"""In-process WebSocket hub. For multi-worker deployments, replace with Redis pub/sub."""
from collections import defaultdict
from fastapi import WebSocket

class ConnectionHub:
    def __init__(self):
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)
        self.socket_rooms: dict[WebSocket, set[str]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, room_key: str, accept: bool = True):
        if accept:
            await websocket.accept()
        self.rooms[room_key].add(websocket)
        self.socket_rooms[websocket].add(room_key)

    def disconnect(self, websocket: WebSocket):
        for room_key in self.socket_rooms.pop(websocket, set()):
            self.rooms[room_key].discard(websocket)
            if not self.rooms[room_key]:
                self.rooms.pop(room_key, None)

    async def publish(self, room_key: str, event: dict):
        stale = []
        for socket in list(self.rooms.get(room_key, set())):
            try:
                await socket.send_json(event)
            except Exception:
                stale.append(socket)
        for socket in stale:
            self.disconnect(socket)

hub = ConnectionHub()
