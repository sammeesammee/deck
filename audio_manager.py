import base64
import io
import os
import comtypes
import psutil
import win32api
import win32con
import win32gui
import win32ui
from PIL import Image
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, ISimpleAudioVolume

# Default SVG icons encoded as Data URIs (Purple Nebula primary & secondary tones)
MASTER_ICON = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23cdb3fb'>"
    "<path d='M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"
    "M14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z'/></svg>"
)

SYSTEM_ICON = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%23cfc3e6'>"
    "<path d='M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z'/></svg>"
)


class WindowsAudioManager:
    def __init__(self):
        # Initialize COM library for the current thread
        comtypes.CoInitialize()
        self._icon_cache = {}
        self._name_cache = {}
        self._master_interface = self._init_master_endpoint()

    def _init_master_endpoint(self):
        """Acquire the active default playback endpoint across all pycaw versions."""
        try:
            devices = AudioUtilities.GetSpeakers()
            if devices is None:
                return None

            # Modern pycaw AudioDevice wrapper exposes EndpointVolume directly
            if hasattr(devices, "EndpointVolume"):
                return devices.EndpointVolume

            # Legacy pycaw fallback via raw IMMDevice
            raw_device = getattr(devices, "_dev", devices)
            interface = raw_device.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None)
            return interface.QueryInterface(IAudioEndpointVolume)
        except Exception as exc:
            print(f"[AudioManager] Warning: Could not initialize master endpoint: {exc}")
            return None

    def _get_session_volume_control(self, session):
        """Return ISimpleAudioVolume interface for an audio session."""
        if hasattr(session, "SimpleAudioVolume") and session.SimpleAudioVolume is not None:
            return session.SimpleAudioVolume
        return session._ctl.QueryInterface(ISimpleAudioVolume)

    def _get_friendly_name(self, exe_path: str, fallback: str) -> str:
        """Read the FileDescription metadata from the Windows executable."""
        if not exe_path or not os.path.exists(exe_path):
            return fallback
        if exe_path in self._name_cache:
            return self._name_cache[exe_path]

        try:
            langs = win32api.GetFileVersionInfo(exe_path, "\\VarFileInfo\\Translation")
            if langs:
                lang, codepage = langs[0]
                sub_block = f"\\StringFileInfo\\{lang:04x}{codepage:04x}\\FileDescription"
                description = win32api.GetFileVersionInfo(exe_path, sub_block)
                if description and description.strip():
                    clean_name = description.strip()
                    self._name_cache[exe_path] = clean_name
                    return clean_name
        except Exception:
            pass

        clean_fallback = os.path.splitext(os.path.basename(exe_path))[0].capitalize()
        self._name_cache[exe_path] = clean_fallback
        return clean_fallback

    def _extract_icon_base64(self, exe_path: str) -> str:
        """Extract the primary icon from an executable and return it as a Base64 PNG Data URI."""
        if not exe_path or not os.path.exists(exe_path):
            return SYSTEM_ICON
        if exe_path in self._icon_cache:
            return self._icon_cache[exe_path]

        try:
            large_icons, small_icons = win32gui.ExtractIconEx(exe_path, 0)
            hicon = large_icons[0] if large_icons else (small_icons[0] if small_icons else None)
            if not hicon:
                self._icon_cache[exe_path] = SYSTEM_ICON
                return SYSTEM_ICON

            ico_x = win32api.GetSystemMetrics(win32con.SM_CXICON)
            ico_y = win32api.GetSystemMetrics(win32con.SM_CYICON)

            screen_dc = win32gui.GetDC(0)
            hdc = win32ui.CreateDCFromHandle(screen_dc)
            hbmp = win32ui.CreateBitmap()
            hbmp.CreateCompatibleBitmap(hdc, ico_x, ico_y)
            hdc_mem = hdc.CreateCompatibleDC()
            hdc_mem.SelectObject(hbmp)
            hdc_mem.DrawIcon((0, 0), hicon)

            bmp_info = hbmp.GetInfo()
            bmp_str = hbmp.GetBitmapBits(True)
            img = Image.frombuffer(
                "RGBA",
                (bmp_info["bmWidth"], bmp_info["bmHeight"]),
                bmp_str,
                "raw",
                "BGRA",
                0,
                1,
            )

            # Release GDI resources to prevent memory leaks
            win32gui.DestroyIcon(hicon)
            for handle in large_icons[1:]:
                win32gui.DestroyIcon(handle)
            for handle in small_icons:
                win32gui.DestroyIcon(handle)
            hdc_mem.DeleteDC()
            hdc.DeleteDC()
            win32gui.ReleaseDC(0, screen_dc)
            win32gui.DeleteObject(hbmp.GetHandle())

            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
            data_uri = f"data:image/png;base64,{encoded}"
            self._icon_cache[exe_path] = data_uri
            return data_uri
        except Exception:
            self._icon_cache[exe_path] = SYSTEM_ICON
            return SYSTEM_ICON

    def _resolve_session_identity(self, session):
        """Return (unique_id, display_name, icon_data_uri) for an audio session."""
        if session.Process is None:
            return "system_sounds", "System", SYSTEM_ICON

        try:
            exe_path = session.Process.exe()
            proc_name = session.Process.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return None, None, None

        app_id = exe_path.lower()
        friendly_name = self._get_friendly_name(exe_path, proc_name)
        icon_uri = self._extract_icon_base64(exe_path)
        return app_id, friendly_name, icon_uri

    def _read_master_channel(self):
        """Read Master volume and mute state, re-acquiring endpoint if audio device changed."""
        if self._master_interface is None:
            self._master_interface = self._init_master_endpoint()
        if self._master_interface is None:
            return None

        try:
            master_vol = round(self._master_interface.GetMasterVolumeLevelScalar() * 100)
            master_mute = bool(self._master_interface.GetMute())
            return {
                "id": "master",
                "name": "Master",
                "volume": master_vol,
                "muted": master_mute,
                "icon": MASTER_ICON,
            }
        except Exception:
            self._master_interface = self._init_master_endpoint()
            if self._master_interface is None:
                return None
            try:
                master_vol = round(self._master_interface.GetMasterVolumeLevelScalar() * 100)
                master_mute = bool(self._master_interface.GetMute())
                return {
                    "id": "master",
                    "name": "Master",
                    "volume": master_vol,
                    "muted": master_mute,
                    "icon": MASTER_ICON,
                }
            except Exception:
                return None

    def get_audio_state(self) -> list:
        """Collect Master volume and all active application audio sessions."""
        channels = []

        # 1. Master Volume Channel (active default device, e.g., Rubix22)
        master_channel = self._read_master_channel()
        if master_channel:
            channels.append(master_channel)

        # 2. Per-Application Channels (grouped by executable path)
        seen_apps = set()
        try:
            sessions = AudioUtilities.GetAllSessions()
        except Exception as exc:
            print(f"[AudioManager] Warning: Failed to enumerate audio sessions: {exc}")
            return channels

        for session in sessions:
            app_id, name, icon = self._resolve_session_identity(session)
            if not app_id or app_id in seen_apps:
                continue

            try:
                vol_ctl = self._get_session_volume_control(session)
                vol = round(vol_ctl.GetMasterVolume() * 100)
                muted = bool(vol_ctl.GetMute())

                seen_apps.add(app_id)
                channels.append({
                    "id": app_id,
                    "name": name,
                    "volume": vol,
                    "muted": muted,
                    "icon": icon,
                })
            except Exception:
                continue

        return channels

    def set_volume(self, channel_id: str, volume_percent: int):
        """Set volume (0-100) for Master or all sessions matching channel_id."""
        scalar = max(0.0, min(1.0, volume_percent / 100.0))

        if channel_id == "master":
            if self._master_interface is None:
                self._master_interface = self._init_master_endpoint()
            if self._master_interface:
                try:
                    self._master_interface.SetMasterVolumeLevelScalar(scalar, None)
                except Exception:
                    self._master_interface = self._init_master_endpoint()
            return

        for session in AudioUtilities.GetAllSessions():
            app_id, _, _ = self._resolve_session_identity(session)
            if app_id == channel_id:
                try:
                    vol_ctl = self._get_session_volume_control(session)
                    vol_ctl.SetMasterVolume(scalar, None)
                except Exception:
                    continue

    def set_mute(self, channel_id: str, muted: bool):
        """Set mute state for Master or all sessions matching channel_id."""
        mute_flag = 1 if muted else 0

        if channel_id == "master":
            if self._master_interface is None:
                self._master_interface = self._init_master_endpoint()
            if self._master_interface:
                try:
                    self._master_interface.SetMute(mute_flag, None)
                except Exception:
                    self._master_interface = self._init_master_endpoint()
            return

        for session in AudioUtilities.GetAllSessions():
            app_id, _, _ = self._resolve_session_identity(session)
            if app_id == channel_id:
                try:
                    vol_ctl = self._get_session_volume_control(session)
                    vol_ctl.SetMute(mute_flag, None)
                except Exception:
                    continue