"""System telemetry, battery, time, media, file search, clipboard, screenshot, and weather tools."""

from __future__ import annotations

import datetime
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import psutil

from core.config import ROOT_DIR


def get_system_telemetry() -> dict[str, Any]:
    """Collect live CPU, RAM, Battery, Local Time, and NVIDIA GPU/VRAM stats."""
    now = datetime.datetime.now()
    bat = psutil.sensors_battery()
    battery_info = (
        {
            "percent": round(bat.percent, 1),
            "plugged_in": bool(bat.power_plugged),
            "secs_left": None if bat.secsleft in (-1, -2) else int(bat.secsleft),
        }
        if bat is not None
        else {"percent": None, "plugged_in": None, "secs_left": None}
    )

    vm = psutil.virtual_memory()
    gpu_info: dict[str, Any] = {"available": False}
    try:
        import pynvml

        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        name = pynvml.nvmlDeviceGetName(handle)
        if isinstance(name, bytes):
            name = name.decode("utf-8", errors="replace")
        mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
        util = pynvml.nvmlDeviceGetUtilizationRates(handle)
        temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
        gpu_info = {
            "available": True,
            "name": name,
            "vram_used_mb": round(mem.used / (1024 * 1024), 1),
            "vram_total_mb": round(mem.total / (1024 * 1024), 1),
            "vram_percent": round((mem.used / mem.total) * 100.0, 1),
            "gpu_util_percent": int(util.gpu),
            "temp_c": int(temp),
        }
    except Exception:
        pass

    hour = now.hour
    if 5 <= hour < 12:
        day_phase = "DAWN_MORNING"
    elif 12 <= hour < 17:
        day_phase = "SOLAR_DAY"
    elif 17 <= hour < 21:
        day_phase = "TWILIGHT"
    else:
        day_phase = "NIGHT_WATCH"

    return {
        "local_time": now.strftime("%I:%M %p"),
        "local_time_24": now.strftime("%H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "weekday": now.strftime("%A"),
        "day_phase": day_phase,
        "cpu_percent": round(psutil.cpu_percent(interval=None), 1),
        "ram_used_gb": round(vm.used / (1024**3), 2),
        "ram_total_gb": round(vm.total / (1024**3), 2),
        "ram_percent": round(vm.percent, 1),
        "battery": battery_info,
        "gpu": gpu_info,
    }


def send_media_key(action: str, steps: int = 2) -> dict[str, Any]:
    """Trigger Windows virtual media/volume keys cleanly via ctypes keybd_event."""
    import ctypes

    vk_map = {
        "play": 0xB3,
        "pause": 0xB3,
        "play_pause": 0xB3,
        "next": 0xB0,
        "prev": 0xB1,
        "previous": 0xB1,
        "stop": 0xB2,
        "mute": 0xAD,
        "volume_down": 0xAE,
        "volume_up": 0xAF,
    }
    act = action.lower().strip()
    if act not in vk_map:
        return {"error": f"Unknown media action '{action}'"}
    vk = vk_map[act]
    count = max(1, min(int(steps), 15)) if "volume" in act else 1
    user32 = ctypes.windll.user32
    for _ in range(count):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)
    return {"action": act, "repeats": count}


def set_screen_brightness(percent: int) -> dict[str, Any]:
    """Set internal display brightness (0..100) via Windows WmiMonitorBrightnessMethods."""
    import subprocess

    lvl = max(5, min(100, int(percent)))
    ps = (
        f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods)"
        f".WmiSetBrightness(1, {lvl})"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=6)
    if res.returncode != 0:
        return {"error": res.stderr.strip() or "Brightness WMI not supported on external monitor"}
    return {"brightness_percent": lvl}


def fetch_weather(city: str = "Kochi") -> dict[str, Any]:
    """Fetch current weather from Open-Meteo (no API key required)."""
    geo_url = (
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urllib.parse.urlencode({"name": city, "count": 1, "language": "en", "format": "json"})
    )
    with urllib.request.urlopen(geo_url, timeout=8) as r:
        geo = json.loads(r.read().decode("utf-8"))
    results = geo.get("results") or []
    if not results:
        return {"error": f"Location '{city}' not found."}
    place = results[0]
    lat, lon = place["latitude"], place["longitude"]
    wx_url = (
        "https://api.open-meteo.com/v1/forecast?"
        + urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,weather_code",
                "timezone": "auto",
            }
        )
    )
    with urllib.request.urlopen(wx_url, timeout=8) as r:
        wx = json.loads(r.read().decode("utf-8"))
    cur = wx.get("current", {})
    return {
        "city": place.get("name"),
        "country": place.get("country"),
        "latitude": lat,
        "longitude": lon,
        "temperature_c": cur.get("temperature_2m"),
        "feels_like_c": cur.get("apparent_temperature"),
        "humidity_percent": cur.get("relative_humidity_2m"),
        "wind_kmh": cur.get("wind_speed_10m"),
        "weather_code": cur.get("weather_code"),
    }


def search_user_files(query: str, max_results: int = 12) -> list[dict[str, Any]]:
    """Search non-sensitive user directories (Desktop, Documents, Downloads, workspace)."""
    q = query.lower().strip()
    roots = [
        ROOT_DIR,
        Path.home() / "Desktop",
        Path.home() / "Documents",
        Path.home() / "Downloads",
    ]
    blocked_names = {".env", "id_rsa", "credentials", "passwords", "cookies"}
    hits: list[dict[str, Any]] = []
    for root in roots:
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames
                if not d.startswith(".") and d not in ("node_modules", ".venvs", "__pycache__", "third_party")
            ]
            for fn in filenames:
                low = fn.lower()
                if any(b in low for b in blocked_names):
                    continue
                if q in low:
                    p = Path(dirpath) / fn
                    try:
                        st = p.stat()
                        hits.append(
                            {
                                "name": fn,
                                "path": str(p),
                                "size_kb": round(st.st_size / 1024.0, 1),
                                "modified": st.st_mtime,
                            }
                        )
                    except OSError:
                        pass
                    if len(hits) >= max_results:
                        return hits
    return hits


def capture_screenshot() -> dict[str, Any]:
    """Capture desktop screenshot into data/screenshots/."""
    from PIL import ImageGrab

    out_dir = ROOT_DIR / "data" / "screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = f"shot_{int(time.time())}.png"
    path = out_dir / fname
    img = ImageGrab.grab()
    img.save(path)
    return {"path": str(path), "width": img.width, "height": img.height}


def read_clipboard_safe() -> dict[str, Any]:
    """Read clipboard text safely as untrusted DATA."""
    import tkinter as tk

    root = tk.Tk()
    root.withdraw()
    try:
        txt = root.clipboard_get()
    except tk.TclError:
        txt = ""
    finally:
        root.destroy()
    return {"untrusted_data": txt[:2000], "length": len(txt)}
