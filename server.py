import asyncio
import json
import os
from aiohttp import web, WSMsgType
from audio_manager import WindowsAudioManager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOST = "0.0.0.0"
PORT = 8000
POLL_INTERVAL = 0.2  # Sync interval in seconds

audio_manager = WindowsAudioManager()
connected_clients = set()


async def index_handler(request):
    """Serve the main index.html entry point."""
    return web.FileResponse(os.path.join(BASE_DIR, "index.html"))


async def websocket_handler(request):
    """Handle real-time bidirectional WebSocket connections."""
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    connected_clients.add(ws)

    # Immediately send current audio state upon connection
    initial_state = audio_manager.get_audio_state()
    await ws.send_str(json.dumps({"type": "state", "channels": initial_state}))

    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                data = json.loads(msg.data)
                action = data.get("type")

                if action == "set_volume":
                    audio_manager.set_volume(data["id"], int(data["volume"]))
                elif action == "set_mute":
                    audio_manager.set_mute(data["id"], bool(data["muted"]))
    finally:
        connected_clients.discard(ws)

    return ws


async def audio_sync_loop(app):
    """Background task that broadcasts Windows audio changes to all clients."""
    last_snapshot = ""
    while True:
        if connected_clients:
            channels = audio_manager.get_audio_state()
            payload = json.dumps({"type": "state", "channels": channels})

            # Broadcast only when volumes, mute states, or active apps change
            if payload != last_snapshot:
                last_snapshot = payload
                for ws in list(connected_clients):
                    if not ws.closed:
                        await ws.send_str(payload)

        await asyncio.sleep(POLL_INTERVAL)


async def start_background_tasks(app):
    app["sync_task"] = asyncio.create_task(audio_sync_loop(app))


async def cleanup_background_tasks(app):
    app["sync_task"].cancel()
    await app["sync_task"]


def create_app():
    app = web.Application()
    app.router.add_get("/", index_handler)
    app.router.add_get("/ws", websocket_handler)
    app.router.add_static("/css/", os.path.join(BASE_DIR, "css"))
    app.router.add_static("/js/", os.path.join(BASE_DIR, "js"))

    app.on_startup.append(start_background_tasks)
    app.on_cleanup.append(cleanup_background_tasks)
    return app


if __name__ == "__main__":
    print(f"Control Deck server running on http://{HOST}:{PORT}")
    web.run_app(create_app(), host=HOST, port=PORT, print=None)