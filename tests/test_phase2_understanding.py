"""Phase 2 tests: 18 commands x 10 phrasings (>=90%), multi-step, clarify, cancel, timing, and honest boundaries."""

from __future__ import annotations

import asyncio
import time
from unittest.mock import patch

from fastapi.testclient import TestClient

from core.auth import get_session_token
from core.app import app, runtime
from core.planner import ACTION_CATALOG, plan_from_llm_json, plan_utterance
from core.state import AssistantState


# 18 core commands x 10 realistic non-native English / typo / Manglish / Malayalam phrasings = 180 cases
PHRASINGS: dict[str, list[str]] = {
    "world_go_space": [
        "go to space",
        "please take me to the sky",
        "i want fly spaceship",
        "launch the roket into space",
        "can you ascend to cosmos",
        "board the spaceship now",
        "send him to the stars",
        "let us travel into orbit",
        "സ്പേസിലോട്ട് പോകാം",
        "ആകാശത്തേക്ക് പറക്കൂ",
    ],
    "world_exit_space": [
        "come down",
        "bring him back down to ground",
        "return to earth from space",
        "exit the space station now",
        "please land the rocket back to village",
        "go outside from station",
        "come back to snow village",
        "leave space and come down",
        "ഭൂമിയിലേക്ക് തിരിച്ച് വരൂ",
        "സ്പേസിൽ നിന്ന് പുറത്തിറങ്ങൂ",
    ],
    "world_climb_palm": [
        "climb the coconut tree",
        "i want climb coconut",
        "please go up the palm tree",
        "scale the tall coconut palm",
        "climb coconut trre",
        "go top of the palm",
        "can you climb tree",
        "clime the cocnut tree please",
        "തെങ്ങിൽ കയറൂ",
        "മരത്തിൽ കയറാൻ പറയൂ",
    ],
    "world_drop_coconuts": [
        "climb and drop coconuts",
        "shake the coconut down",
        "knock down some cocnuts",
        "drop a coconut from palm",
        "pluck coconuts down please",
        "make coconuts fall from tree",
        "climb palm drop fresh coconut",
        "throw down a coconut",
        "തെങ്ങിൽ കയറി തേങ്ങ ഇടൂ",
        "തേങ്ങ വീഴ്ത്തൂ",
    ],
    "world_pick_coconuts": [
        "pick a coconut",
        "pick up the fallen coconuts",
        "collect all coconuts into basket",
        "gather those cocnuts",
        "grab the coconut on ground",
        "take the coconut and put in basket",
        "harvest the coconuts now",
        "fetch fallen coconut",
        "തേങ്ങ പെറുക്കി കൊട്ടയിൽ വയ്ക്കൂ",
        "തേങ്ങ പറിക്കൂ",
    ],
    "world_observe_moon": [
        "observe the moon",
        "look at moon using telescope",
        "i want to watch moon with telscope",
        "view the lunar surface",
        "check moon through telescope",
        "open the moon telescope",
        "can see the moon closely",
        "inspect moon in observatory",
        "ടെലിസ്കോപ്പിലൂടെ ചന്ദ്രനെ കാണൂ",
        "ചന്ദ്രനെ നിരീക്ഷിക്കൂ",
    ],
    "world_space_station": [
        "go to space station",
        "enter the orbital station",
        "visit the space statn",
        "stay inside the space station",
        "take me inside station",
        "fly to orbital space station",
        "i want to check the space station",
        "go inside orbital station",
        "സ്പേസ് സ്റ്റേഷനിൽ പോകൂ",
        "ബഹിരാകാശ നിലയത്തിലേക്ക് പോകൂ",
    ],
    "world_fish": [
        "go fishing",
        "catch a fish from the lake",
        "start fshing at pier",
        "let us do some angling",
        "can you catch fish for me",
        "fish in the pond please",
        "walk and go fishing",
        "catch fish now",
        "തടാകത്തിൽ മീൻ പിടിക്കൂ",
        "ചൂണ്ടയിടാൻ പോകൂ",
    ],
    "world_sit_chair": [
        "sit on the chair",
        "take a seat please",
        "go sit down on chare",
        "please have a seat",
        "walk to chair and sit",
        "sit in that chair",
        "can you sit down",
        "i want him to sit",
        "കസേരയിൽ ഇരിക്കൂ",
        "ദയവായി ഇരിക്ക്",
    ],
    "world_dig": [
        "pick up the axe and dig",
        "start digging soil",
        "use pickaxe to dig ground",
        "please chop with ax",
        "grab pickaxe now",
        "dig the ground here",
        "mine some dirt with pickax",
        "take the axe",
        "മഴു എടുത്ത് കിളയ്ക്കൂ",
        "നിലം കിളയ്ക്കൂ",
    ],
    "world_plant": [
        "plant a tree",
        "grow a new sapling here",
        "please plant some trees",
        "put a flower seed in garden",
        "can you plant one tree",
        "make a new tree grow",
        "plant tree in ground",
        "plnt a tree please",
        "ഒരു മരം നടൂ",
        "ചെടി നടാൻ പറയൂ",
    ],
    "system_time": [
        "what time is it",
        "tell me the time now",
        "whats current tme",
        "can say time please",
        "what is the clock showing",
        "time right now",
        "please tell time",
        "how late is it time",
        "ഇപ്പോൾ സമയം എത്രയായി",
        "സമയമെത്ര",
    ],
    "system_battery": [
        "what is my battery percentage",
        "how much charge laptop left",
        "check batery level",
        "tell me power percent",
        "is laptop charging",
        "how many percentage charge",
        "battery status please",
        "battry left how much",
        "ബാറ്ററി എത്ര ശതമാനമുണ്ട്",
        "ചാർജ് എത്രയുണ്ട്",
    ],
    "system_gpu": [
        "check my gpu workload",
        "how much vram is used",
        "tell gpu usage and temp",
        "whats cpu and ram usage",
        "check graphics card temperature",
        "show memory usage",
        "is gpu busy now",
        "cuda gpu status please",
        "ജിപിയു എത്ര ഉപയോഗിക്കുന്നു",
        "റാം എത്രയുണ്ട്",
    ],
    "screenshot": [
        "take a screenshot",
        "capture my screen",
        "take photo of my screen",
        "please grab a screnshot",
        "snap the screen right now",
        "save screen image",
        "take screen picture",
        "sshot please",
        "സ്ക്രീൻഷോട്ട് എടുക്കൂ",
        "ഒരു സ്ക്രീൻഷോട്ട് വേണം",
    ],
    "media_volume": [
        "volume up",
        "make sound louder please",
        "turn volume little bit more",
        "increase the volumn",
        "turn sound low",
        "make audio quieter",
        "put sound zero",
        "mute the speakers",
        "ശബ്ദം കൂട്ടൂ",
        "സൗണ്ട് കുറയ്ക്കൂ",
    ],
    "youtube_play": [
        "play the first video on youtube for python",
        "open youtube and play interstellar trailer",
        "search music on youtbe and play",
        "play latest movie trailer",
        "watch cat video on utube",
        "play first video on youtube",
        "find lo-fi song on youtube",
        "play song on yutube please",
        "യൂട്യൂബിൽ ആദ്യത്തെ വീഡിയോ പ്ലേ ചെയ്യൂ",
        "ട്രെയിലർ പ്ലേ ചെയ്യൂ",
    ],
    "wikipedia_search": [
        "search python on wikipedia",
        "open wikipedia page for kerala",
        "find quantum mechanics on wiki",
        "look up albert einstein on wikpedia",
        "show wikipedia article about mars",
        "read about gravity on wikipidia",
        "search india in wikipedia",
        "open wiki for robotics",
        "വിക്കിപീഡിയയിൽ കേരളം തിരയൂ",
        "വിക്കിപീഡിയയിൽ സോളാർ സിസ്റ്റം കാണിക്കൂ",
    ],
}


def test_10_phrasings_per_command_accuracy_at_least_90_percent() -> None:
    total = 0
    correct = 0
    misses: list[str] = []
    for expected_action, phrases in PHRASINGS.items():
        assert len(phrases) == 10, f"Expected 10 phrasings for {expected_action}"
        for p in phrases:
            total += 1
            plan = plan_utterance(p)
            got = [s.action for s in plan.steps]
            if plan.mode == "execute" and expected_action in got:
                correct += 1
            else:
                misses.append(f"[{expected_action}] {p!r} -> mode={plan.mode} steps={got}")
    acc = correct / total
    assert acc >= 0.90, f"Accuracy {correct}/{total} ({acc:.1%}) < 90%.\nMisses:\n" + "\n".join(misses)
    print(f"PHASE2_ACCURACY={correct}/{total} ({acc:.1%}) misses={len(misses)}")


def test_multi_step_and_self_correction_planning() -> None:
    p1 = plan_utterance("Open VS Code, write this code print('hello') and run it")
    assert p1.mode == "execute"
    acts1 = [s.action for s in p1.steps]
    assert acts1 == ["open_app", "dev_write_code", "dev_run_code"], acts1
    assert p1.steps[0].args["app_name"] == "vscode"

    p2 = plan_utterance("Open YouTube and turn the volume up")
    assert [s.action for s in p2.steps] == ["open_app", "media_volume"]

    p3 = plan_utterance("Open Notepad, wait no, open Calculator")
    assert [s.action for s in p3.steps] == ["open_app"]
    assert p3.steps[0].args["app_name"] == "calculator"

    p4 = plan_utterance("Go to the coconut tree, climb it and pick a coconut")
    acts4 = [s.action for s in p4.steps]
    assert "world_climb_palm" in acts4 and "world_pick_coconuts" in acts4, acts4

    p5 = plan_utterance("Create a folder called demo_app and open it in VS Code")
    acts5 = [s.action for s in p5.steps]
    assert "dev_create_folder" in acts5 and "open_app" in acts5, acts5


def test_clarify_only_when_genuinely_ambiguous() -> None:
    for vague in ("open", "open it", "send an email", "send a message", "delete the file", "copy this file", "play", "do it"):
        p = plan_utterance(vague)
        assert p.mode == "clarify", f"{vague!r} -> expected clarify, got {p.mode} ({[s.action for s in p.steps]})"
        assert p.clarify_question and "could you clarify" not in p.clarify_question.lower()


def test_universal_stop_and_cancel_en_and_ml() -> None:
    for phrase in ("stop", "cancel", "abort", "stop everything", "never mind", "നിർത്തൂ", "റദ്ദാക്കൂ", "മതി"):
        p = plan_utterance(phrase)
        assert p.mode == "cancel", f"{phrase!r} -> {p.mode}"

    # Task-specific stop routes to world_stop_return cleanly
    p_task = plan_utterance("put the axe back and stand still")
    assert p_task.mode == "execute" and p_task.steps[0].action == "world_stop_return"


def test_llm_json_plan_validation_rejects_unknown_actions() -> None:
    bad = {"mode": "execute", "confidence": 0.9, "steps": [{"action": "fake_rm_rf", "args": {}}]}
    assert plan_from_llm_json("do bad", "en", bad) is None

    good = {"mode": "execute", "confidence": 0.85, "steps": [{"action": "system_battery", "args": {}}]}
    out = plan_from_llm_json("how much juice left", "en", good)
    assert out is not None and out.steps[0].action == "system_battery"
    assert "system_battery" in ACTION_CATALOG

    # Small local models sometimes put the action name in `mode` alongside valid `steps`
    alt = {"mode": "screenshot", "confidence": 0.9, "steps": [{"action": "screenshot", "args": {}}]}
    out2 = plan_from_llm_json("make a backup picture of my display", "en", alt)
    assert out2 is not None and out2.mode == "execute" and out2.steps[0].action == "screenshot"


def test_handle_user_turn_emits_plan_banner_fast_ack_and_honest_phase5_status() -> None:
    events: list[dict] = []
    first_ack_ms: list[float] = []
    orig_bc = runtime.state.broadcast
    t0 = time.perf_counter()

    async def spy(etype: str, payload: dict) -> None:
        events.append({"type": etype, **payload})
        if etype == "plan_update" and not first_ack_ms:
            first_ack_ms.append((time.perf_counter() - t0) * 1000.0)
        return await orig_bc(etype, payload)

    runtime.state.broadcast = spy
    try:
        with patch("tools.builtin_tools.launch_target", return_value={"status": "launched"}), patch("shutil.which", return_value=None):
            c = TestClient(app, base_url="http://127.0.0.1:8765", headers={"X-Oryon-Token": get_session_token()})
            t0 = time.perf_counter()
            r = c.post("/api/chat", json={"text": "Open VS Code, write this code print(1) and run it", "speak": False})
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            assert r.status_code == 200
            assert first_ack_ms and first_ack_ms[0] < 1000.0, f"Ack too slow: {first_ack_ms}"
            assert elapsed_ms < 3000.0, f"Execution too slow: {elapsed_ms:.1f}ms"
            body = r.json()
            assert "plan" in body
            plan_evs = [e for e in events if e["type"] == "plan_update"]
            assert any(e["mode"] == "planning" and e["heard"].startswith("Open VS Code") for e in plan_evs)
            assert any(len(e.get("steps", [])) == 3 for e in plan_evs)
            # Phase 5 workflow runs python safely and reports real stdout (no fake status!)
            assert "1" in body["text"] or "output" in body["text"].lower()
            statuses = {s["action"]: s["status"] for s in body["plan"]["steps"]}
            assert statuses["dev_write_code"] == "done"
            assert statuses["dev_run_code"] == "done"

            # Universal cancel via API
            rc = c.post("/api/chat", json={"text": "cancel", "speak": False})
            assert rc.status_code == 200
            assert rc.json()["plan"]["mode"] == "cancel"
            assert any(e["type"] == "plan_update" and e["mode"] == "cancelled" for e in events)
    finally:
        runtime.state.broadcast = orig_bc


def test_mid_chain_barge_in_cancels_remaining_steps() -> None:
    events: list[dict] = []
    orig_bc = runtime.state.broadcast
    orig_exec = runtime._execute_plan_step

    async def spy(etype: str, payload: dict) -> None:
        events.append({"type": etype, **payload})
        return await orig_bc(etype, payload)

    async def slow_step(step, lang_code, owner_display, owner_ml):
        # Trigger cancel right after step 1 finishes
        if step.id == 1:
            await runtime.state.trigger_barge_in(reason="mid_chain_test")
        return "done", f"did {step.action}"

    runtime.state.broadcast = spy
    runtime._execute_plan_step = slow_step
    try:
        res = asyncio.run(runtime.handle_user_turn("Open Notepad and check battery", speak=False))
        step_statuses = [s["status"] for s in res["plan"]["steps"]]
        assert step_statuses[-1] == "cancelled", step_statuses
        assert any(e["type"] == "plan_update" and e["mode"] == "cancelled" for e in events)
    finally:
        runtime.state.broadcast = orig_bc
        runtime._execute_plan_step = orig_exec
