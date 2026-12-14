import asyncio
import logging
import aiohttp

logger = logging.getLogger(__name__)


class MusicManager:
    """Async bridge for Pear Desktop (YouTube Music) local API Server."""

    def __init__(self, base_url: str = "http://127.0.0.1:9000/api/v1", token: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self._session: aiohttp.ClientSession | None = None

    async def get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            headers = {}
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"
            timeout = aiohttp.ClientTimeout(total=2.0)
            self._session = aiohttp.ClientSession(headers=headers, timeout=timeout)
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    async def get_state(self) -> dict:
        """Fetch current song metadata and playback queue in parallel."""
        song_res, queue_res = await asyncio.gather(
            self._request("GET", "/song"),
            self._request("GET", "/queue"),
            return_exceptions=True
        )

        if isinstance(song_res, Exception) or song_res is None:
            return {"connected": False, "song": None, "queue": []}

        return {
            "connected": True,
            "song": {
                "title": song_res.get("title", "Unknown Track"),
                "artist": song_res.get("artist", "Unknown Artist"),
                "imageSrc": song_res.get("imageSrc", ""),
                "isPaused": bool(song_res.get("isPaused", True)),
                "videoId": song_res.get("videoId", "")
            },
            "queue": self._normalize_queue(queue_res)
        }

    async def send_command(self, action: str) -> bool:
        """Execute playback or rating command (toggle-play, next, previous, like)."""
        allowed = {"toggle-play", "next", "previous", "like", "dislike"}
        if action not in allowed:
            return False

        res = await self._request("POST", f"/{action}")
        return res is not None

    async def search(self, query: str) -> list[dict]:
        """Search tracks via Pear Desktop API and return normalized items."""
        if not query.strip():
            return []

        raw = await self._request("POST", "/search", json={"query": query.strip()})
        return self._normalize_search(raw)

    async def add_to_queue(self, video_id: str, position: str = "INSERT_AFTER_CURRENT_VIDEO") -> bool:
        """Insert a track into the active queue."""
        if not video_id:
            return False

        payload = {
            "videoId": video_id,
            "insertPosition": position  # "INSERT_AFTER_CURRENT_VIDEO" or "INSERT_AT_END"
        }
        res = await self._request("POST", "/queue", json=payload)
        return res is not None

    async def _request(self, method: str, path: str, json: dict | None = None):
        session = await self.get_session()
        url = f"{self.base_url}{path}"
        try:
            async with session.request(method, url, json=json) as resp:
                if resp.status >= 400:
                    logger.warning("Pear Desktop %s %s returned HTTP %s", method, path, resp.status)
                    return None
                if resp.content_length == 0:
                    return {}
                try:
                    return await resp.json()
                except Exception:
                    return {}
        except Exception as exc:
            logger.warning("Pear Desktop unreachable (%s): %s", path, exc)
            return None

    def _normalize_queue(self, raw) -> list[dict]:
        if not raw or isinstance(raw, Exception):
            return []
        items = raw.get("items", []) if isinstance(raw, dict) else raw
        normalized = []
        for idx, item in enumerate(items[:25]):  # Cap to 25 items for fast mobile rendering
            if not isinstance(item, dict):
                continue
            # Support both simplified objects and raw YouTube renderer structures
            renderer = item.get("playlistPanelVideoRenderer", item)
            title = renderer.get("title", "")
            if isinstance(title, dict):
                title = "".join(r.get("text", "") for r in title.get("runs", []))

            artist = renderer.get("artist") or renderer.get("author") or ""
            if not artist and isinstance(renderer.get("shortBylineText"), dict):
                runs = renderer["shortBylineText"].get("runs", [])
                artist = runs[0].get("text", "") if runs else ""

            normalized.append({
                "index": idx,
                "videoId": renderer.get("videoId", ""),
                "title": title or "Unknown",
                "artist": artist,
                "selected": bool(renderer.get("selected", False))
            })
        return normalized

    def _normalize_search(self, raw) -> list[dict]:
        if not raw:
            return []
        items = raw.get("results", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            return []

        results = []
        for item in items:
            if not isinstance(item, dict):
                continue
            video_id = item.get("videoId") or item.get("id")
            if not video_id:
                continue

            artists = item.get("artists") or item.get("artist") or ""
            if isinstance(artists, list):
                artists = ", ".join(a.get("name", str(a)) if isinstance(a, dict) else str(a) for a in artists)

            thumbs = item.get("thumbnails") or []
            thumb_url = item.get("thumbnail") or (thumbs[-1].get("url", "") if thumbs else "")

            results.append({
                "videoId": video_id,
                "title": item.get("title", "Unknown"),
                "artist": artists,
                "thumbnail": thumb_url
            })
            if len(results) >= 8:
                break
        return results