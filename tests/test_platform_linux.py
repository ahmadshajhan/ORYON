"""Cross-platform Linux (Wayland/X11) & Windows OS abstraction tests for P10."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.platform import _write_fallback_secret, _read_fallback_secret, get_platform_info, open_uri_or_path
from tools.windows_apps import apply_window_layout, focus_window_by_title, launch_target, parse_desktop_file


def test_parse_desktop_file_and_filters() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "org.gnome.Calculator.desktop"
        p.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Calculator\n"
            "Exec=gnome-calculator %u\n",
            encoding="utf-8",
        )
        parsed = parse_desktop_file(p)
        assert parsed is not None
        assert parsed["name"] == "Calculator"
        assert parsed["exec"] == "gnome-calculator"
        assert parsed["desktop_id"] == "org.gnome.Calculator.desktop"

        hidden = Path(td) / "hidden.desktop"
        hidden.write_text("[Desktop Entry]\nType=Application\nName=Hidden\nExec=foo\nNoDisplay=true\n", encoding="utf-8")
        assert parse_desktop_file(hidden) is None


def test_fallback_encrypted_secret_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as td:
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": td}):
            _write_fallback_secret("test_refresh_token", "tok_secret_123")
            got = _read_fallback_secret("test_refresh_token")
            assert got == "tok_secret_123"
            _write_fallback_secret("test_refresh_token", None)
            assert _read_fallback_secret("test_refresh_token") is None


def test_linux_wayland_window_truthful_status() -> None:
    with (
        patch("tools.windows_apps.is_windows", return_value=False),
        patch("tools.windows_apps.get_platform_info", return_value={"os": "linux", "session_type": "wayland", "desktop": "ubuntu:GNOME"}),
    ):
        res_focus = focus_window_by_title("Firefox")
        assert res_focus["status"] == "unverified"
        assert "wayland" in res_focus["session"]

        res_tile = apply_window_layout("Firefox", "left")
        assert res_tile["status"] == "unverified"
        assert "X11" in res_tile["error"]


def test_linux_x11_window_done_with_mock_wmctrl() -> None:
    class _Done:
        def __init__(self, stdout: str = "", rc: int = 0) -> None:
            self.stdout = stdout
            self.stderr = ""
            self.returncode = rc

    def _fake_which(cmd: str) -> str | None:
        return f"/usr/bin/{cmd}" if cmd in ("wmctrl", "xdotool") else None

    def _fake_run(cmd: list[str], **_: object) -> _Done:
        if cmd[:2] == ["xdotool", "getactivewindow"]:
            return _Done("Mozilla Firefox", 0)
        return _Done("1920 1080", 0)

    with (
        patch("tools.windows_apps.is_windows", return_value=False),
        patch("tools.windows_apps.get_platform_info", return_value={"os": "linux", "session_type": "x11", "desktop": "ubuntu:X11"}),
        patch("tools.windows_apps.shutil.which", side_effect=_fake_which),
        patch("tools.windows_apps.subprocess.run", side_effect=_fake_run),
    ):
        res_focus = focus_window_by_title("Firefox")
        assert res_focus["status"] == "done"
        res_tile = apply_window_layout("Firefox", "left")
        assert res_tile["status"] == "done" and res_tile["layout"] == "left"


def test_linux_gio_launch_and_open_uri() -> None:
    class _Proc:
        pid = 9999
        stderr = None

        def wait(self, timeout: float = 0.0) -> int:
            return 0

        def poll(self):
            return None

    with (
        patch("core.platform.is_windows", return_value=False),
        patch("core.platform.shutil.which", side_effect=lambda c: "/usr/bin/gio" if c == "gio" else None),
        patch("core.platform.subprocess.Popen", return_value=_Proc()),
    ):
        r = open_uri_or_path("https://example.com")
        assert r["status"] == "done" and r["backend"] == "gio"

    with tempfile.TemporaryDirectory() as td:
        df = Path(td) / "app.desktop"
        df.write_text("[Desktop Entry]\nType=Application\nName=Demo\nExec=demo\n", encoding="utf-8")
        with (
            patch("tools.windows_apps.is_windows", return_value=False),
            patch("tools.windows_apps.shutil.which", side_effect=lambda c: "/usr/bin/gio" if c == "gio" else None),
            patch("tools.windows_apps.subprocess.Popen", return_value=_Proc()),
        ):
            r2 = launch_target(str(df))
            assert r2["status"] == "done" and r2["backend"] == "gio_launch"


def test_platform_info_structure() -> None:
    info = get_platform_info()
    assert "os" in info and "session_type" in info and "audio_server" in info
