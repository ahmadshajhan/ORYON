"""Python ctypes bridge to the C++ snow & space world simulation engine (oryon_world.dll/.so)."""

from __future__ import annotations

import ctypes
import math
import time
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR
from core.platform import is_windows


class WorldEngineBridge:
    """Wraps native C++ simulation engine with transparent pure-Python fallback if uncompiled."""

    def __init__(self, snow_count: int = 480) -> None:
        self.lib: ctypes.CDLL | None = None
        self.backend = "python_fallback"
        self._snow_count = snow_count
        self._last_t = time.perf_counter()
        self._py_state: list[float] = [0.0, 0.0, 1.3, 0.0, 0.0, 0.0, 0.0, 0.04, 0.48, 0.36, 0.0, 0.3, 0.1, 0.0]
        self._load_native()

    def _load_native(self) -> None:
        dll_name = "oryon_world.dll" if is_windows() else "liboryon_world.so"
        cand = ROOT_DIR / "native" / dll_name
        if not cand.exists():
            return
        try:
            lib = ctypes.CDLL(str(cand))
            lib.oryon_world_init.argtypes = [ctypes.c_int]
            lib.oryon_world_init.restype = None
            lib.oryon_world_step.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_float]
            lib.oryon_world_step.restype = None
            lib.oryon_world_set_target.argtypes = [
                ctypes.c_float,
                ctypes.c_float,
                ctypes.c_float,
                ctypes.c_int,
                ctypes.c_float,
            ]
            lib.oryon_world_set_target.restype = None
            lib.oryon_world_set_portal.argtypes = [ctypes.c_char_p]
            lib.oryon_world_set_portal.restype = ctypes.c_int
            lib.oryon_world_get_state.argtypes = [ctypes.POINTER(ctypes.c_float)]
            lib.oryon_world_get_state.restype = None
            lib.oryon_world_get_snow.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.c_int]
            lib.oryon_world_get_snow.restype = ctypes.c_int
            if hasattr(lib, "oryon_world_set_attention"):
                lib.oryon_world_set_attention.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_int]
                lib.oryon_world_set_attention.restype = None
            if hasattr(lib, "oryon_world_get_rig"):
                lib.oryon_world_get_rig.argtypes = [ctypes.POINTER(ctypes.c_float)]
                lib.oryon_world_get_rig.restype = None

            lib.oryon_world_init(int(self._snow_count))
            self.lib = lib
            self.backend = "cpp_native"
        except Exception:
            self.lib = None
            self.backend = "python_fallback"

    def step(self, dt: float | None = None, audio_level: float = 0.0, is_speaking: bool = False, altitude: float = 0.0) -> dict[str, Any]:
        now = time.perf_counter()
        if dt is None:
            dt = max(0.008, min(0.08, now - self._last_t))
        self._last_t = now

        if self.lib is not None:
            self.lib.oryon_world_step(
                ctypes.c_float(dt),
                ctypes.c_float(audio_level),
                ctypes.c_int(1 if is_speaking else 0),
                ctypes.c_float(altitude),
            )
            buf = (ctypes.c_float * 14)()
            self.lib.oryon_world_get_state(buf)
            vals = [float(buf[i]) for i in range(14)]
        else:
            t = self._py_state[13] + dt
            self._py_state[13] = t
            self._py_state[10] = max(0.0, min(1.0, float(altitude)))
            if is_speaking or audio_level > 0.03:
                self._py_state[7] = min(1.0, 0.2 + max(audio_level, 0.15) * (0.5 + 0.5 * math.sin(t * 16.0)))
                self._py_state[8] = 0.4 + 0.35 * math.cos(t * 11.0)
            else:
                self._py_state[7] = 0.04
            vals = list(self._py_state)

        return {
            "backend": self.backend,
            "x": round(vals[0], 4),
            "y": round(vals[1], 4),
            "z": round(vals[2], 4),
            "yaw": round(vals[3], 4),
            "stride_phase": round(vals[4], 4),
            "reach": round(vals[5], 4),
            "mode": int(round(vals[6])),
            "mouth_open": round(vals[7], 4),
            "mouth_width": round(vals[8], 4),
            "mouth_smile": round(vals[9], 4),
            "altitude": round(vals[10], 4),
            "wind_x": round(vals[11], 4),
            "wind_z": round(vals[12], 4),
            "sim_time": round(vals[13], 3),
        }

    def set_portal(self, portal: str) -> dict[str, Any]:
        if self.lib is not None:
            ok = self.lib.oryon_world_set_portal(portal.encode("utf-8"))
            st = self.step(dt=0.016)
            return {"ok": bool(ok), "portal": portal, **st}
        coords = {
            "center": (0.0, 0.0, 1.2),
            "youtube": (-5.2, 0.15, -3.4),
            "mail": (5.4, 0.15, -3.1),
            "whatsapp": (-4.6, 0.15, 2.8),
            "games": (4.8, 0.15, 3.2),
            "automation": (0.0, 0.25, -6.0),
            "space": (0.0, 18.0, -1.5),
        }
        tx, ty, tz = coords.get(portal, (0.0, 0.0, 1.2))
        self._py_state[0], self._py_state[1], self._py_state[2] = tx, ty, tz
        self._py_state[6] = 4.0 if portal == "space" else 2.0
        return {"ok": portal in coords, "portal": portal, **self.step(dt=0.016)}

    def set_target(self, x: float, y: float, z: float, mode: int = 1, reach_sec: float = 0.0) -> dict[str, Any]:
        if self.lib is not None:
            self.lib.oryon_world_set_target(
                ctypes.c_float(x),
                ctypes.c_float(y),
                ctypes.c_float(z),
                ctypes.c_int(mode),
                ctypes.c_float(reach_sec),
            )
        else:
            self._py_state[0], self._py_state[1], self._py_state[2] = x, y, z
            self._py_state[6] = float(mode)
        return self.step(dt=0.016)

    def set_attention(self, look_x: float = 0.0, look_y: float = 0.0, user_speaking: bool = False, thinking: bool = False) -> None:
        if self.lib is not None and hasattr(self.lib, "oryon_world_set_attention"):
            self.lib.oryon_world_set_attention(
                ctypes.c_float(look_x),
                ctypes.c_float(look_y),
                ctypes.c_int(1 if user_speaking else 0),
                ctypes.c_int(1 if thinking else 0),
            )

    def get_rig(self) -> dict[str, Any]:
        if self.lib is not None and hasattr(self.lib, "oryon_world_get_rig"):
            buf = (ctypes.c_float * 24)()
            self.lib.oryon_world_get_rig(buf)
            v = [round(float(buf[i]), 4) for i in range(24)]
            return {
                "backend": self.backend,
                "head_yaw": v[0], "head_pitch": v[1], "head_roll": v[2],
                "ear_l": v[3], "ear_r": v[4],
                "arm_l_x": v[5], "arm_l_z": v[6],
                "arm_r_x": v[7], "arm_r_z": v[8],
                "leg_l_x": v[9], "leg_r_x": v[10],
                "body_bob": v[11], "body_lean": v[12],
                "thruster": v[13], "breath": v[14],
                "mouth_open": v[15], "mouth_width": v[16],
                "tail_y": [v[17], v[18], v[19], v[20]],
                "tail_x": [v[21], v[22]],
                "sim_time": v[23],
            }
        return {"backend": self.backend}

    def get_snow_sample(self, max_count: int = 160) -> list[list[float]]:
        if self.lib is not None:
            n = max(1, min(int(max_count), 600))
            buf = (ctypes.c_float * (n * 4))()
            got = self.lib.oryon_world_get_snow(buf, n)
            return [[round(buf[i * 4 + j], 3) for j in range(4)] for i in range(got)]
        return []


_ENGINE: WorldEngineBridge | None = None


def get_world_engine() -> WorldEngineBridge:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = WorldEngineBridge()
    return _ENGINE
