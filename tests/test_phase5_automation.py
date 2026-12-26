"""Phase 5 tests: C++ Win32/UIA/SendInput bridge, abort hotkey, dry-run, audit log, and all Windows workflows."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from unittest.mock import patch

from core.state import OryonStateMachine
from tools.automation_cpp import AUDIT_LOG_PATH, get_automation_bridge, log_automation_action
from tools.phase5_workflows import (
    choose_best_search_link,
    discover_start_apps,
    explorer_copy_file,
    open_installed_app_runtime,
    vscode_create_folder_and_open,
    vscode_write_and_run_python,
    wikipedia_open_article,
    winget_install_preview_or_run,
)


def test_cpp_automate_dll_loads_and_abort_flag_works() -> None:
    b = get_automation_bridge()
    assert b.available is True, f"oryon_automate.dll failed to load: {b.load_error}"
    b.reset_abort()
    assert b.is_aborted() is False
    b.abort()
    assert b.is_aborted() is True
    # Triggering kill_switch (Ctrl+Shift+X) or barge_in raises C++ abort!
    b.reset_abort()
    sm = OryonStateMachine()
    asyncio.run(sm.trigger_kill_switch())
    assert b.is_aborted() is True
    b.reset_abort()
    asyncio.run(sm.trigger_barge_in(reason="test"))
    assert b.is_aborted() is True
    b.reset_abort()


def test_dry_run_blocks_live_input_and_audit_redacts_secrets() -> None:
    b = get_automation_bridge()
    assert b.move_mouse(100, 100, dry_run=True)["dry_run"] is True
    assert b.click_element("Notepad", "Edit", dry_run=True)["dry_run"] is True
    assert b.type_text("secret123", dry_run=True)["dry_run"] is True

    log_automation_action("test_secret", {"password": "my_real_password", "user": "ahmad"}, "dry_run", dry_run=True)
    tail = AUDIT_LOG_PATH.read_text(encoding="utf-8").splitlines()[-1]
    rec = json.loads(tail)
    assert rec["args"]["password"] == "[REDACTED]"
    assert rec["args"]["user"] == "ahmad"


def test_runtime_start_apps_discovery_and_not_installed_honesty() -> None:
    apps = discover_start_apps()
    assert len(apps) >= 5
    names = " | ".join(a["name"].lower() for a in apps)
    assert "calculator" in names or "notepad" in names or "copilot" in names

    ok = open_installed_app_runtime("Calculator", dry_run=True)
    assert ok["ok"] is True and ok["dry_run"] is True

    missing = open_installed_app_runtime("NonExistentApp99999", dry_run=True)
    assert missing["ok"] is False and missing["status"] == "not_installed"


def test_explorer_copy_overwrite_confirmation(tmp_path: Path) -> None:
    src = tmp_path / "hello.txt"
    dst_dir = tmp_path / "dest"
    src.write_text("ORYON phase5 test data", encoding="utf-8")

    # Initial copy succeeds & verifies exact byte size
    r1 = explorer_copy_file(str(src), str(dst_dir), overwrite_approved=False, dry_run=False)
    assert r1["ok"] is True
    assert (dst_dir / "hello.txt").read_text(encoding="utf-8") == "ORYON phase5 test data"

    # Overwrite without confirmation MUST stop and ask!
    src.write_text("UPDATED", encoding="utf-8")
    r2 = explorer_copy_file(str(src), str(dst_dir), overwrite_approved=False, dry_run=False)
    assert r2["ok"] is False and r2["requires_confirm"] is True
    assert (dst_dir / "hello.txt").read_text(encoding="utf-8") == "ORYON phase5 test data"

    # Approved overwrite succeeds
    r3 = explorer_copy_file(str(src), str(dst_dir), overwrite_approved=True, dry_run=False)
    assert r3["ok"] is True
    assert (dst_dir / "hello.txt").read_text(encoding="utf-8") == "UPDATED"


def test_best_search_link_skips_ads_and_explains_reason() -> None:
    results = [
        {"title": "Sponsored Ad", "url": "https://duckduckgo.com/y.js?ad_provider=foo", "snippet": "buy python course"},
        {"title": "Random Blog", "url": "https://example.org/blog", "snippet": "some thoughts"},
        {"title": "Python Docs", "url": "https://docs.python.org/3/", "snippet": "Official Python 3 documentation"},
    ]
    best = choose_best_search_link("python documentation", results)
    assert best is not None
    assert best["url"] == "https://docs.python.org/3/"
    assert "authoritative" in best["reason"]


def test_wikipedia_exact_article_and_winget_confirm() -> None:
    class _FakeResp:
        def __init__(self, payload: bytes) -> None:
            self._p = payload
        def read(self) -> bytes:
            return self._p
        def __enter__(self):
            return self
        def __exit__(self, *_a):
            return False

    fake_json = json.dumps(["Kerala", ["Kerala"], ["State in India"], ["https://en.wikipedia.org/wiki/Kerala"]]).encode()
    with patch("urllib.request.urlopen", return_value=_FakeResp(fake_json)):
        w = wikipedia_open_article("Kerala", open_browser=False, dry_run=True)
        assert w["ok"] is True and w["exact"] is True and w["url"].endswith("/wiki/Kerala")

    wg_block = winget_install_preview_or_run("7zip", confirmed=False, dry_run=True)
    assert wg_block["ok"] is False and wg_block["requires_confirm"] is True
    wg_dry = winget_install_preview_or_run("7zip", confirmed=True, dry_run=True)
    assert wg_dry["ok"] is True and wg_dry["dry_run"] is True


def test_vscode_create_folder_write_and_run_real_python(tmp_path: Path) -> None:
    proj = tmp_path / "demo_proj"
    cf = vscode_create_folder_and_open(str(proj), dry_run=True)
    assert cf["ok"] is True and cf["dry_run"] is True

    with patch("shutil.which", return_value=None):  # do not pop VS Code GUI during pytest
        res = vscode_write_and_run_python(str(proj), "calc.py", "print(6 * 7)", overwrite_approved=True, dry_run=False)
        assert res["ok"] is True
        assert res["exit_code"] == 0
        assert res["stdout"] == "42"


def test_youtube_filter_skips_shorts_and_short_clips() -> None:
    from tools.web_media import youtube_search_or_play

    fake_html = (
        '"videoRenderer":{"videoId":"SHORT000001","title":{"runs":[{"text":"Quick #shorts"}]},'
        '"lengthText":{"simpleText":"0:32"},"navigationEndpoint":{}}'
        '"videoRenderer":{"videoId":"SPONSOR0002","title":{"runs":[{"text":"Ad Sponsored"}]},'
        '"adBadge":true,"lengthText":{"simpleText":"2:10"},"navigationEndpoint":{}}'
        '"videoRenderer":{"videoId":"FULLVID0003","title":{"runs":[{"text":"Full Original Tutorial"}]},'
        '"lengthText":{"simpleText":"14:25"},"navigationEndpoint":{}}'
    )

    class _FakeYt:
        def read(self) -> bytes:
            return fake_html.encode("utf-8")
        def __enter__(self):
            return self
        def __exit__(self, *_a):
            return False

    with patch("urllib.request.urlopen", return_value=_FakeYt()), patch("tools.web_media.open_uri_or_path", return_value={"status": "launched"}):
        out = youtube_search_or_play("python tutorial", play_first=True)
        assert out["video_id"] == "FULLVID0003", out

