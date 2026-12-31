"""Python ctypes bridge to native C++ Win32 / Windows UI Automation / SendInput engine.

Provides:
- Visible smooth mouse movement & runtime UIA element lookup (no hard-coded coords)
- Global atomic emergency-stop abort() hooked to Ctrl+Shift+X & stop/cancel
- Global dry_run mode (ORYON_AUTOMATION_DRY_RUN=1) so tests never affect real users/apps
- Full JSONL action audit log at data/automation_audit.jsonl (secrets stripped)
"""

from __future__ import annotations

import ctypes
import logging

logger = logging.getLogger(__name__)
import json
import os
import time
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR
from core.privacy import sanitize_ui_text

DLL_PATH = ROOT_DIR / "native" / "oryon_automate.dll"
AUDIT_LOG_PATH = ROOT_DIR / "data" / "automation_audit.jsonl"

VK_RETURN = 0x0D
VK_ESCAPE = 0x1B
VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_ALT = 0x12
VK_C = 0x43
VK_V = 0x56
VK_S = 0x53


def log_automation_action(
    action: str,
    args: dict[str, Any],
    status: str,
    detail: str = "",
    tier: int = 1,
    dry_run: bool = False,
) -> None:
    try:
        AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        # Never persist passwords or tokens into audit log
        safe_args = {
            k: ("[REDACTED]" if any(s in k.lower() for s in ("pass", "token", "secret", "key")) else v)
            for k, v in (args or {}).items()
        }
        rec = {
            "ts": round(time.time(), 3),
            "action": action,
            "tier": tier,
            "dry_run": bool(dry_run),
            "status": status,
            "args": safe_args,
            "detail": sanitize_ui_text(str(detail)[:300], dev_mode=False),
        }
        with AUDIT_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as exc:
        logger.debug("Automation audit log write failed: %s", exc)


class CppAutomationBridge:
    """Thin, safe ctypes wrapper over native/oryon_automate.dll."""

    def __init__(self, dll_path: Path = DLL_PATH) -> None:
        self.dll_path = Path(dll_path)
        self._lib: ctypes.CDLL | None = None
        self.available = False
        self.load_error = ""
        if os.name == "nt" and self.dll_path.is_file():
            try:
                lib = ctypes.CDLL(str(self.dll_path))
                lib.oa_abort.argtypes = []
                lib.oa_abort.restype = None
                lib.oa_reset_abort.argtypes = []
                lib.oa_reset_abort.restype = None
                lib.oa_is_aborted.argtypes = []
                lib.oa_is_aborted.restype = ctypes.c_int
                lib.oa_get_last_error.argtypes = []
                lib.oa_get_last_error.restype = ctypes.c_wchar_p
                lib.oa_focus_window.argtypes = [ctypes.c_wchar_p]
                lib.oa_focus_window.restype = ctypes.c_int
                lib.oa_move_mouse_smooth.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
                lib.oa_move_mouse_smooth.restype = ctypes.c_int
                lib.oa_click_at.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
                lib.oa_click_at.restype = ctypes.c_int
                lib.oa_type_unicode.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
                lib.oa_type_unicode.restype = ctypes.c_int
                lib.oa_send_hotkey.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
                lib.oa_send_hotkey.restype = ctypes.c_int
                lib.oa_find_element_rect.argtypes = [
                    ctypes.c_wchar_p,
                    ctypes.c_wchar_p,
                    ctypes.c_wchar_p,
                    ctypes.POINTER(ctypes.c_int),
                ]
                lib.oa_find_element_rect.restype = ctypes.c_int
                lib.oa_click_element.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
                lib.oa_click_element.restype = ctypes.c_int
                lib.oa_list_elements.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
                lib.oa_list_elements.restype = ctypes.c_int
                self._lib = lib
                self.available = True
            except Exception as exc:
                self.load_error = f"{type(exc).__name__}: {exc}"
        else:
            self.load_error = "oryon_automate.dll not built yet (non-Windows or missing DLL)."

    def is_dry_run(self, override: bool | None = None) -> bool:
        if override is not None:
            return bool(override)
        return os.environ.get("ORYON_AUTOMATION_DRY_RUN", "0").strip() == "1"

    def abort(self) -> None:
        if self._lib:
            self._lib.oa_abort()
        log_automation_action("emergency_abort", {}, "aborted", "Abort flag raised", tier=0, dry_run=False)

    def reset_abort(self) -> None:
        if self._lib:
            self._lib.oa_reset_abort()

    def is_aborted(self) -> bool:
        return bool(self._lib.oa_is_aborted()) if self._lib else False

    def last_error(self) -> str:
        if not self._lib:
            return self.load_error
        return str(self._lib.oa_get_last_error() or "")

    def focus_window(self, title_substr: str, dry_run: bool | None = None) -> dict[str, Any]:
        dr = self.is_dry_run(dry_run)
        if dr:
            log_automation_action("focus_window", {"title": title_substr}, "dry_run", "Skipped live focus", dry_run=True)
            return {"ok": True, "dry_run": True, "window": title_substr}
        if not self._lib:
            return {"ok": False, "error": self.load_error}
        ok = bool(self._lib.oa_focus_window(title_substr))
        err = "" if ok else self.last_error()
        log_automation_action("focus_window", {"title": title_substr}, "ok" if ok else "failed", err)
        return {"ok": ok, "window": title_substr, "error": err}

    def move_mouse(self, x: int, y: int, duration_ms: int = 320, dry_run: bool | None = None) -> dict[str, Any]:
        dr = self.is_dry_run(dry_run)
        if dr:
            log_automation_action("move_mouse", {"x": x, "y": y}, "dry_run", "Skipped live cursor move", dry_run=True)
            return {"ok": True, "dry_run": True, "x": x, "y": y}
        if not self._lib:
            return {"ok": False, "error": self.load_error}
        ok = bool(self._lib.oa_move_mouse_smooth(int(x), int(y), int(duration_ms)))
        err = "" if ok else self.last_error()
        log_automation_action("move_mouse", {"x": x, "y": y, "duration_ms": duration_ms}, "ok" if ok else "failed", err)
        return {"ok": ok, "x": x, "y": y, "error": err}

    def find_element(self, window: str, name: str, control_type: str = "") -> dict[str, Any]:
        if not self._lib:
            return {"ok": False, "error": self.load_error}
        rect = (ctypes.c_int * 4)()
        ok = bool(self._lib.oa_find_element_rect(window, name, control_type, rect))
        if ok:
            r = [int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])]
            return {"ok": True, "rect": r, "center": [(r[0] + r[2]) // 2, (r[1] + r[3]) // 2]}
        return {"ok": False, "error": self.last_error()}

    def click_element(
        self,
        window: str,
        name: str,
        control_type: str = "",
        move_ms: int = 320,
        dry_run: bool | None = None,
    ) -> dict[str, Any]:
        dr = self.is_dry_run(dry_run)
        args = {"window": window, "name": name, "control_type": control_type}
        if dr:
            log_automation_action("uia_click", args, "dry_run", "Skipped live UIA click", dry_run=True)
            return {"ok": True, "dry_run": True, **args}
        if not self._lib:
            return {"ok": False, "error": self.load_error}
        ok = bool(self._lib.oa_click_element(window, name, control_type, int(move_ms)))
        err = "" if ok else self.last_error()
        log_automation_action("uia_click", args, "ok" if ok else "failed", err)
        return {"ok": ok, **args, "error": err}

    def type_text(self, text: str, delay_ms: int = 12, dry_run: bool | None = None) -> dict[str, Any]:
        dr = self.is_dry_run(dry_run)
        if dr:
            log_automation_action("type_text", {"len": len(text)}, "dry_run", "Skipped live typing", dry_run=True)
            return {"ok": True, "dry_run": True, "len": len(text)}
        if not self._lib:
            return {"ok": False, "error": self.load_error}
        ok = bool(self._lib.oa_type_unicode(text, int(delay_ms)))
        err = "" if ok else self.last_error()
        log_automation_action("type_text", {"len": len(text)}, "ok" if ok else "failed", err)
        return {"ok": ok, "len": len(text), "error": err}

    def send_hotkey(self, vk1: int, vk2: int = 0, vk3: int = 0, dry_run: bool | None = None) -> dict[str, Any]:
        dr = self.is_dry_run(dry_run)
        if dr:
            log_automation_action("send_hotkey", {"keys": [vk1, vk2, vk3]}, "dry_run", "Skipped hotkey", dry_run=True)
            return {"ok": True, "dry_run": True}
        if not self._lib:
            return {"ok": False, "error": self.load_error}
        ok = bool(self._lib.oa_send_hotkey(int(vk1), int(vk2), int(vk3)))
        log_automation_action("send_hotkey", {"keys": [vk1, vk2, vk3]}, "ok" if ok else "failed")
        return {"ok": ok}

    def list_elements(self, window: str, max_chars: int = 8192) -> dict[str, Any]:
        if not self._lib:
            return {"ok": False, "error": self.load_error, "elements": []}
        buf = ctypes.create_unicode_buffer(max_chars)
        cnt = int(self._lib.oa_list_elements(window, buf, max_chars))
        elems: list[dict[str, Any]] = []
        for line in (buf.value or "").splitlines():
            parts = line.split("|")
            if len(parts) == 3:
                try:
                    coords = [int(x) for x in parts[2].split(",")]
                    elems.append({"name": parts[0], "control_type_id": int(parts[1]), "rect": coords})
                except ValueError:
                    pass
        return {"ok": cnt > 0, "count": cnt, "elements": elems, "error": "" if cnt > 0 else self.last_error()}


_GLOBAL_BRIDGE: CppAutomationBridge | None = None


def get_automation_bridge() -> CppAutomationBridge:
    global _GLOBAL_BRIDGE
    if _GLOBAL_BRIDGE is None:
        _GLOBAL_BRIDGE = CppAutomationBridge()
    return _GLOBAL_BRIDGE
