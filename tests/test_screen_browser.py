"""Unit & planner tests for Option A (Playwright CDP DOM) and Option B (PIL Vision + C++ UIA)."""

from __future__ import annotations

from core.planner import plan_utterance
from tools.screen_browser import (
    _filter_uia_video_elements,
    _parse_duration_secs,
    _pick_video_candidate,
    click_youtube_video_dom,
    describe_screen_vision,
    read_webmail_smart,
    select_video_on_screen,
)


def test_parse_duration_secs() -> None:
    assert _parse_duration_secs("3:45") == 225
    assert _parse_duration_secs("1:02:10") == 3730
    assert _parse_duration_secs("0:42") == 42
    assert _parse_duration_secs("") is None


def test_pick_video_candidate_by_index_and_title() -> None:
    vids = [
        {"index": 1, "title": "Python Tutorial Full Course", "href": "https://youtube.com/watch?v=aaaaaaaaaaa"},
        {"index": 2, "title": "Transformers Explained Simply", "href": "https://youtube.com/watch?v=bbbbbbbbbbb"},
        {"index": 3, "title": "Relaxing Lo-Fi Music Mix", "href": "https://youtube.com/watch?v=ccccccccccc"},
    ]
    assert _pick_video_candidate(vids, index=2)["title"] == "Transformers Explained Simply"
    assert _pick_video_candidate(vids, index=1, title_query="lo-fi music")["index"] == 3
    assert _pick_video_candidate(vids, index=9) is None


def test_filter_uia_video_elements_skips_chrome_and_shorts() -> None:
    raw = [
        {"name": "Home", "control_type_id": 50005, "rect": [10, 120, 180, 150]},
        {"name": "12:34", "control_type_id": 50020, "rect": [100, 200, 240, 230]},
        {"name": "Cool #shorts clip here", "control_type_id": 50005, "rect": [100, 200, 400, 240]},
        {"name": "Build a Local AI Assistant from Scratch", "control_type_id": 50005, "rect": [100, 220, 520, 260]},
        {"name": "Topbar button ignored", "control_type_id": 50000, "rect": [100, 20, 400, 60]},
        {"name": "Sponsored Best VPN Deal", "control_type_id": 50005, "rect": [100, 300, 520, 340]},
        {"name": "CUDA Programming Full Beginner Guide", "control_type_id": 50005, "rect": [100, 420, 520, 460]},
    ]
    res = _filter_uia_video_elements(raw)
    assert [r["title"] for r in res] == [
        "Build a Local AI Assistant from Scratch",
        "CUDA Programming Full Beginner Guide",
    ]
    assert [r["index"] for r in res] == [1, 2]


def test_screen_browser_dry_run_safe() -> None:
    assert click_youtube_video_dom(index=2, dry_run=True)["dry_run"] is True
    assert select_video_on_screen(index=3, dry_run=True)["dry_run"] is True
    assert describe_screen_vision("test", dry_run=True)["dry_run"] is True
    assert read_webmail_smart("outlook", dry_run=True)["dry_run"] is True


def test_planner_ordinal_video_screen_and_webmail() -> None:
    p1 = plan_utterance("play the second video on youtube")
    assert p1.mode == "execute" and p1.steps[0].action == "youtube_select_nth"
    assert p1.steps[0].args["index"] == 2

    p2 = plan_utterance("രണ്ടാമത്തെ വീഡിയോ പ്ലേ ചെയ്യൂ")
    assert p2.mode == "execute" and p2.steps[0].action == "youtube_select_nth"
    assert p2.steps[0].args["index"] == 2

    p3 = plan_utterance("click the 3rd video")
    assert p3.mode == "execute" and p3.steps[0].action == "youtube_select_nth"
    assert p3.steps[0].args["index"] == 3

    p4 = plan_utterance("what is on my screen")
    assert p4.mode == "execute" and p4.steps[0].action == "screen_describe"

    p5 = plan_utterance("എന്റെ സ്ക്രീനിൽ എന്താണ് ഉള്ളത്")
    assert p5.mode == "execute" and p5.steps[0].action == "screen_describe"

    p6 = plan_utterance("check outlook mail")
    assert p6.mode == "execute" and p6.steps[0].action == "webmail_read"
    assert p6.steps[0].args["provider"] == "outlook"

    p7 = plan_utterance("play that python video on screen")
    assert p7.mode == "execute" and p7.steps[0].action == "youtube_select_nth"
    assert "python" in p7.steps[0].args["query"].lower()

    p8 = plan_utterance("സ്ക്രീനിലെ CUDA വീഡിയോ പ്ലേ ചെയ്യൂ")
    assert p8.mode == "execute" and p8.steps[0].action == "youtube_select_nth"
    assert "cuda" in p8.steps[0].args["query"].lower()
