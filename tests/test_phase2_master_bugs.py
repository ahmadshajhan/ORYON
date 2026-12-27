"""Phase 2 (ORYON_MASTER_PROMPT §11) regression tests:
- YouTube title regex preservation ('Avengers Doomsday trailer')
- 'play the first video' clicking inside the already-open YouTube window
- 'open Antigravity' planner + direct .exe discovery
- All 22 named world places (ensuring 'go to Snow Peak' != snow weather)
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import patch

from core.app import runtime
from core.planner import plan_utterance
from tools.phase5_workflows import _find_direct_exe, open_installed_app_runtime


def test_youtube_title_regex_preserves_full_words() -> None:
    p = plan_utterance("play Avengers Doomsday trailer")
    assert p.mode == "execute" and p.steps[0].action == "youtube_play"
    q = p.steps[0].args["query"].lower()
    assert "avengers" in q and "doomsday" in q and "trailer" in q, q

    p2 = plan_utterance("open youtube and play interstellar full trailer")
    yt_steps = [s for s in p2.steps if s.action == "youtube_play"]
    assert p2.mode == "execute" and yt_steps, p2.steps
    q2 = yt_steps[0].args["query"].lower()
    assert "interstellar" in q2 and "trailer" in q2, q2


def test_open_antigravity_planner_and_direct_exe() -> None:
    for phr in ("open antigravity", "open anti gravity app", "ആന്റി ഗ്രാവിറ്റി ആപ്പ് തുറക്കൂ"):
        p = plan_utterance(phr)
        assert p.mode == "execute" and p.steps[0].action == "open_app", (phr, p)
        assert p.steps[0].args["app_name"] == "antigravity", p

    exe = _find_direct_exe("antigravity")
    if exe is not None:
        assert Path(exe).name.lower() == "antigravity.exe"
    res = open_installed_app_runtime("antigravity", dry_run=True)
    assert res["ok"] is True and res["dry_run"] is True


def test_play_first_video_uses_open_youtube_window_before_new_tab() -> None:
    called: dict[str, object] = {"screen": False, "new_tab": False}

    def fake_select(index: int = 1, title_query: str = "", dry_run=None):
        called["screen"] = (index, title_query)
        return {"ok": True, "dry_run": False, "method": "uia_vision", "selected": {"title": "Top Home Video"}}

    async def fake_exec(name: str, args: dict):
        called["new_tab"] = (name, args)
        return {"ok": True, "data": {}}

    async def _run() -> None:
        plan = plan_utterance("play the first video")
        assert plan.mode == "execute" and plan.steps[0].action == "youtube_play"
        with (
            patch("tools.screen_browser.cdp_is_available", return_value=False),
            patch("tools.screen_browser.has_open_youtube_window", return_value=True),
            patch("tools.screen_browser.select_video_on_screen", side_effect=fake_select),
            patch.object(runtime.registry, "execute", side_effect=fake_exec),
        ):
            status, msg = await runtime._execute_plan_step(plan.steps[0], "en", "Ahmad", "അഹ്മദ്")
            assert status == "done"
            assert "open youtube window" in msg.lower()
            assert called["screen"] == (1, "")
            assert called["new_tab"] is False

    asyncio.run(_run())


def test_all_named_world_places_route_correctly_without_weather_collision() -> None:
    cases = [
        ("go to Home", "home"),
        ("go to Puranadu", "puranadu"),
        ("open house", "puranadu"),
        ("go to Camping", "camping"),
        ("go to Meadow", "meadow"),
        ("go to Lion Plains", "lion_plains"),
        ("drive to Highlands", "highlands"),
        ("travel to Motel Road", "motel_road"),
        ("go to Greenridge", "greenridge"),
        ("go to Snow Peak", "snow_peak"),
        ("fly to Last Tide", "last_tide"),
        ("go to Port Rustiko", "port_rustiko"),
        ("drive to Cobalt City", "cobalt_city"),
        ("go to Neon City", "neon_city"),
        ("fly to Enlanda", "enlanda"),
        ("go to Orbit Station", "orbit_station"),
        ("go to Babbage Station", "babbage_station"),
        ("go to Up Base", "up_base"),
        ("go to Bridge Bay", "bridge_bay"),
        ("go to Dark Chamber", "dark_chamber"),
        ("fly to Taris", "taris"),
        ("go to Blue Moon", "blue_moon"),
        ("fly to Black Hole", "black_hole"),
    ]
    for phr, expected in cases:
        p = plan_utterance(phr)
        assert p.mode == "execute" and p.steps[0].action == "world_goto_place", (phr, p)
        assert p.steps[0].args["place"] == expected, (phr, p.steps[0].args)

    # Weather command still works cleanly!
    pw = plan_utterance("make it snow")
    assert pw.mode == "execute" and pw.steps[0].action == "world_weather"
    assert pw.steps[0].args["mode"] == "snow"
