"""Phase 14 Automated Test Bench:
Tests time lookup, live 3s FFmpeg gdigrab screen recording (+ ffprobe validation!),
YouTube Shorts scroll, 1st/2nd/Nth video selection, trailer search, live person deep search
(Wikipedia + DDG + YouTube channel), safe Windows game play control, and ALL Unity autopilot /
speed / plane-rocket Space ascent / manual takeover voice parsers (EN + ML + Manglish) + security!
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.agent_hub import parse_system_automation_command, parse_unity_voice_command
from tools.power_actions import (
    game_play_control,
    person_deep_search,
    screen_record_control,
    tell_current_time,
    youtube_select_nth_or_title,
    youtube_shorts_scroll,
)


def test_time_en_and_ml() -> None:
    t = tell_current_time()
    assert t["status"] == "done" and t["time_12h"] and "ഇപ്പോൾ സമയം" in t["reply_ml"]
    c_en = parse_system_automation_command("what time is it right now")
    c_ml = parse_system_automation_command("ഇന്നത്തെ സമയം എത്രയായി")
    assert c_en and c_en["tool"] == "tell_time"
    assert c_ml and c_ml["tool"] == "tell_time"


def test_screen_record_live_mp4_and_ffprobe() -> None:
    os.environ.pop("ORYON_AUTOMATION_DRY_RUN", None)
    st = screen_record_control("start", max_duration_s=15)
    assert st["status"] == "recording", f"Expected recording, got {st}"
    time.sleep(2.4)
    sp = screen_record_control("stop")
    assert sp["status"] == "stopped", f"Expected stopped, got {sp}"
    mp4 = Path(sp["path"])
    assert mp4.exists() and mp4.stat().st_size > 8000, f"MP4 missing or tiny: {sp}"
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp4)],
        capture_output=True, text=True, timeout=10, check=False,
    )
    dur = float((probe.stdout or "0").strip() or 0)
    assert probe.returncode == 0 and dur >= 1.0, f"ffprobe failed rc={probe.returncode} out={probe.stdout!r} err={probe.stderr!r}"
    # Clean test artifact so Downloads stays tidy
    mp4.unlink(missing_ok=True)


def test_youtube_shorts_nth_trailer_parsers_and_dry_run() -> None:
    os.environ["ORYON_AUTOMATION_DRY_RUN"] = "1"
    try:
        s1 = parse_system_automation_command("scroll to next short")
        s2 = parse_system_automation_command("യൂട്യൂബ് ഷോർട്ട്സ് മുകളിലേക്ക് സ്ക്രോൾ ചെയ്യ്")
        assert s1 and s1["tool"] == "youtube_shorts_scroll" and s1["args"]["direction"] == "next"
        assert s2 and s2["tool"] == "youtube_shorts_scroll" and s2["args"]["direction"] == "prev"

        n1 = parse_system_automation_command("play first video on youtube")
        n2 = parse_system_automation_command("യൂട്യൂബിലെ സെക്കൻഡ് വീഡിയോ പ്ലേ ചെയ്യ്")
        assert n1 and n1["tool"] == "youtube_select_nth" and n1["args"]["index"] == 1
        assert n2 and n2["tool"] == "youtube_select_nth" and n2["args"]["index"] == 2

        tr = parse_system_automation_command("play Avengers Doomsday trailer")
        assert tr and tr["tool"] == "youtube_search_play" and "trailer" in tr["args"]["query"].lower()

        r_sh = youtube_shorts_scroll("next", 1)
        r_nt = youtube_select_nth_or_title(2)
        assert r_sh["status"] == "dry_run" and r_nt["status"] == "dry_run"
    finally:
        os.environ.pop("ORYON_AUTOMATION_DRY_RUN", None)


def test_person_deep_search_live() -> None:
    os.environ.pop("ORYON_AUTOMATION_DRY_RUN", None)
    res = person_deep_search("Sundar Pichai", open_results=False)
    assert res["status"] == "done"
    assert res["youtube_channel_search"].startswith("https://www.youtube.com/results?")
    assert len(res["summary"]) > 25, f"Empty summary: {res}"
    c = parse_system_automation_command("who is Yann LeCun youtube channel")
    assert c and c["tool"] == "person_deep_search" and c["args"]["open_results"] is True


def test_game_play_control_dry_run_and_parser() -> None:
    os.environ["ORYON_AUTOMATION_DRY_RUN"] = "1"
    try:
        c_en = parse_system_automation_command("open and play my windows game")
        c_ml = parse_system_automation_command("എന്റെ വിൻഡോസ് ഗെയിം എടുത്ത് കളിക്ക്")
        assert c_en and c_en["tool"] == "game_play_control"
        assert c_ml and c_ml["tool"] == "game_play_control"
        res = game_play_control("solitaire", keys=["w", "space", "d"], hold_ms=150)
        assert res["status"] == "dry_run" and res["keys"] == ["w", "space", "d"]
    finally:
        os.environ.pop("ORYON_AUTOMATION_DRY_RUN", None)


def test_unity_autopilot_speed_and_space_parsers() -> None:
    ap1 = parse_unity_voice_command("autopilot drive to next world")
    ap2 = parse_unity_voice_command("അടുത്ത വേൾഡിലേക്ക് വണ്ടി സ്വയം ഓടിക്ക്")
    assert ap1 and ap1["action"] == "autopilot_drive"
    assert ap2 and ap2["action"] == "autopilot_drive"

    sp_f = parse_unity_voice_command("speed up faster")
    sp_t = parse_unity_voice_command("ടർബോ ബൂസ്റ്റ്")
    sp_s = parse_unity_voice_command("സ്പീഡ് കുറയ്ക്ക്")
    assert sp_f and sp_f["action"] == "set_speed" and sp_f["delta"] > 1.0
    assert sp_t and sp_t["action"] == "set_speed" and sp_t["mode"] == "turbo"
    assert sp_s and sp_s["action"] == "set_speed" and sp_s["delta"] < 1.0

    fl1 = parse_unity_voice_command("take plane to space")
    fl2 = parse_unity_voice_command("സ്പേസ് സ്റ്റേഷനിൽ പോ")
    fl3 = parse_unity_voice_command("റോക്കറ്റ് വിട്ട് സ്പേസിൽ പോ")
    assert fl1 and fl1["action"] == "fly_to_space" and fl1["scene"] == "Space_SolarSystem"
    assert fl2 and fl2["action"] == "fly_to_space" and fl2["scene"] == "Space_OrbitStation"
    assert fl3 and fl3["action"] == "fly_to_space" and fl3["scene"] == "Space_SolarSystem"

    ret = parse_unity_voice_command("return to earth")
    man = parse_unity_voice_command("manual control")
    assert ret and ret["action"] == "return_to_earth"
    assert man and man["action"] == "manual_control"
