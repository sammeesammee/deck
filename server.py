import asyncio
import json
import logging
import os
import traceback
from aiohttp import web, WSMsgType
from audio_manager import WindowsAudioManager
from music_manager import MusicManager

try:
    from led_manager import LedManager
except ImportError:
    LedManager = None

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s - %(message)s",
    datefmt="%H:%M:%S"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOST = "0.0.0.0"
PORT = 8000
POLL_INTERVAL = 0.2  # Sync interval in seconds

audio_manager = WindowsAudioManager()
connected_clients = set()


@web.middleware
async def no_cache_middleware(request: web.Request, handler):
    """Prevent browsers from caching static assets during development."""
    response = await handler(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


async def _parse_json_body(request: web.Request) -> dict | None:
    """Safely parse JSON request bodies without raising unhandled 500 errors."""
    try:
        return await request.json()
    except Exception:
        return None


# --- Frontend & Audio WebSocket Handlers ---
async def index_handler(request: web.Request):
    """Serve the main index.html entry point."""
    return web.FileResponse(os.path.join(BASE_DIR, "index.html"))


async def websocket_handler(request: web.Request):
    """Handle real-time bidirectional WebSocket connections."""
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    connected_clients.add(ws)

    # Immediately send current audio state upon connection
    try:
        initial_state = audio_manager.get_audio_state()
        await ws.send_str(json.dumps({"type": "state", "channels": initial_state}))
    except Exception:
        traceback.print_exc()

    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    data = json.loads(msg.data)
                    action = data.get("type")

                    if action == "set_volume":
                        audio_manager.set_volume(data["id"], int(data["volume"]))
                    elif action == "set_mute":
                        audio_manager.set_mute(data["id"], bool(data["muted"]))
                except Exception:
                    traceback.print_exc()
    finally:
        connected_clients.discard(ws)

    return ws


async def audio_sync_loop(app: web.Application):
    """Background task that broadcasts Windows audio changes to all clients."""
    last_snapshot = ""
    while True:
        try:
            if connected_clients:
                channels = audio_manager.get_audio_state()
                payload = json.dumps({"type": "state", "channels": channels})

                # Broadcast only when volumes, mute states, or active apps change
                if payload != last_snapshot:
                    last_snapshot = payload
                    for ws in list(connected_clients):
                        if not ws.closed:
                            await ws.send_str(payload)
        except Exception:
            traceback.print_exc()

        await asyncio.sleep(POLL_INTERVAL)


# --- Music Handlers (Pear Desktop API on port 9000) ---
async def handle_music_state(request: web.Request) -> web.Response:
    state = await request.app["music_manager"].get_state()
    return web.json_response(state)


async def handle_music_command(request: web.Request) -> web.Response:
    data = await _parse_json_body(request)
    if not data:
        return web.json_response({"status": "error", "message": "Invalid JSON"}, status=400)

    action = data.get("action", "")
    ok = await request.app["music_manager"].send_command(action)
    return web.json_response({"status": "ok" if ok else "error"})


async def handle_music_search(request: web.Request) -> web.Response:
    data = await _parse_json_body(request)
    if not data:
        return web.json_response({"results": []}, status=400)

    results = await request.app["music_manager"].search(data.get("query", ""))
    return web.json_response({"results": results})


async def handle_music_queue_add(request: web.Request) -> web.Response:
    data = await _parse_json_body(request)
    if not data:
        return web.json_response({"status": "error", "message": "Invalid JSON"}, status=400)

    video_id = data.get("videoId", "")
    position = data.get("position", "INSERT_AFTER_CURRENT_VIDEO")
    ok = await request.app["music_manager"].add_to_queue(video_id, position)
    return web.json_response({"status": "ok" if ok else "error"})


# --- LED Handlers ---
async def handle_led_sync(request: web.Request) -> web.Response:
    led_manager = request.app.get("led_manager")
    if not led_manager:
        return web.json_response({"status": "error", "message": "LedManager not configured"}, status=503)

    data = await _parse_json_body(request)
    if not data:
        return web.json_response({"status": "error", "message": "Invalid JSON"}, status=400)

    zones = data.get("zones", [])
    power = bool(data.get("power", True))
    color = data.get("color", {"r": 0, "g": 170, "b": 255})
    brightness = int(data.get("brightness", 80))

    await led_manager.apply_sync(zones, power, color, brightness)
    return web.json_response({"status": "ok"})


# --- App Lifecycle ---
async def start_background_tasks(app: web.Application):
    app["sync_task"] = asyncio.create_task(audio_sync_loop(app))
    app["music_manager"] = MusicManager(base_url="http://127.0.0.1:9000/api/v1")
    app["led_manager"] = LedManager() if LedManager else None


async def cleanup_background_tasks(app: web.Application):
    app["sync_task"].cancel()
    try:
        await app["sync_task"]
    except asyncio.CancelledError:
        pass

    await app["music_manager"].close()
    if app.get("led_manager"):
        await app["led_manager"].close()


def create_app() -> web.Application:
    app = web.Application(middlewares=[no_cache_middleware])
    app.router.add_get("/", index_handler)
    app.router.add_get("/ws", websocket_handler)
    app.router.add_static("/css/", os.path.join(BASE_DIR, "css"))
    app.router.add_static("/js/", os.path.join(BASE_DIR, "js"))

    app.on_startup.append(start_background_tasks)
    app.on_cleanup.append(cleanup_background_tasks)

    app.router.add_get("/api/music/state", handle_music_state)
    app.router.add_post("/api/music/command", handle_music_command)
    app.router.add_post("/api/music/search", handle_music_search)
    app.router.add_post("/api/music/queue/add", handle_music_queue_add)
    app.router.add_post("/api/led/sync", handle_led_sync)

    return app


if __name__ == "__main__":
    print(f"Control Deck server running on http://{HOST}:{PORT}")
    web.run_app(create_app(), host=HOST, port=PORT, print=None)