"""Phase 4 Gym-style tests: action contracts, arbitration, zero-clip palm climb, walk-face-touch, and honest refusals."""

from __future__ import annotations

import math
from core.character_env import (
    HERO_RADIUS,
    PALM_CROWN_Y,
    PALM_TRUNK_SURFACE_R,
    OryonCharacterEnv,
    load_world_layout,
)
from core.planner import plan_utterance


def test_go_to_space_stays_and_come_down_from_any_height() -> None:
    env = OryonCharacterEnv()
    c_up = env.submit("go_to_space")
    res_up = env.run_until_done()
    assert c_up.status == "succeeded", res_up
    assert env.in_space is True
    assert env.y >= env.space_y - 0.1
    # Stays in space across idle steps
    for _ in range(20):
        env.step(0.05)
    assert env.in_space is True and env.y >= env.space_y - 0.1

    # Come down from arbitrary mid-air height works safely
    env.y = 77.5
    c_dn = env.submit("come_down")
    res_dn = env.run_until_done()
    assert c_dn.status == "succeeded", res_dn
    assert env.in_space is False and env.y <= 0.15

    # Precondition failure when already on ground
    c_bad = env.submit("come_down")
    assert c_bad.status == "failed" and "ground" in c_bad.failure_reason.lower()


def test_climb_drop_and_pick_coconut_without_trunk_clipping() -> None:
    env = OryonCharacterEnv()
    palm = env.objects["palm_0"]
    c_climb = env.submit("climb_coconut_tree")
    min_surf_dist = math.inf
    for _ in range(300):
        obs, _r, done, _info = env.step(0.05)
        if env.climbing:
            d = math.hypot(obs["pos"][0] - palm["x"], obs["pos"][2] - palm["z"])
            min_surf_dist = min(min_surf_dist, d)
        if done:
            break
    assert c_climb.status == "succeeded"
    assert env.y >= PALM_CROWN_Y - 0.1
    # Never penetrates trunk center!
    assert min_surf_dist >= PALM_TRUNK_SURFACE_R + HERO_RADIUS - 0.05, min_surf_dist

    c_drop = env.submit("drop_coconut")
    env.run_until_done()
    assert c_drop.status == "succeeded"
    assert env.coconuts_ground >= 1 and env.coconuts_hanging == 2

    c_pick = env.submit("pick_coconut")
    env.run_until_done()
    assert c_pick.status == "succeeded"
    assert env.coconuts_basket == 1 and env.holding_coconut is False


def test_walk_to_any_object_faces_and_touches_without_clipping() -> None:
    _, objs = load_world_layout()
    env = OryonCharacterEnv()
    for target in ("windmill", "barn", "xmas_tree", "car_l", "tea_table", "bookcase", "steampunk_bar", "silo"):
        env.reset()
        c = env.submit("go_to_object", {"target": target})
        res = env.run_until_done()
        assert c.status == "succeeded", f"{target}: {res}"
        o = objs[target]
        surf_gap = math.hypot(env.x - o["x"], env.z - o["z"]) - (o["r"] + HERO_RADIUS)
        assert -0.05 <= surf_gap <= 0.65, f"{target}: surf_gap={surf_gap:.2f}"
        # Verify character faces the object!
        expected_yaw = math.atan2(o["x"] - env.x, o["z"] - env.z)
        yaw_diff = abs((env.yaw - expected_yaw + math.pi) % (2 * math.pi) - math.pi)
        assert yaw_diff < 0.15, f"{target}: yaw_diff={yaw_diff:.3f}"


def test_cancel_and_queue_arbitration_never_fight() -> None:
    env = OryonCharacterEnv()
    c1 = env.submit("dig")
    env.step(0.05)
    assert c1.status == "running" and env.holding_tool is True

    # Cancel preemption releases holding_tool cleanly before starting sit_chair
    c2 = env.submit("sit_chair", mode="cancel")
    assert c1.status == "cancelled"
    assert env.holding_tool is False
    assert env.cancelled_count == 1
    assert c2.status == "running"

    # Queue mode runs stand_up AFTER sit_chair completes (no fighting!)
    c3 = env.submit("stand_up", mode="queue")
    assert c3.status == "pending" and len(env.queue) == 1
    env.run_until_done(max_iters=400)
    assert c2.status == "succeeded"
    assert c3.status == "succeeded"
    assert env.sitting is False


def test_unsupported_action_honest_refusal_and_planner_routing() -> None:
    env = OryonCharacterEnv()
    c = env.submit("swim_underwater")
    assert c.status == "failed" and "cannot" in c.failure_reason.lower()

    p_ref = plan_utterance("please swim underwater right now")
    assert p_ref.mode == "execute" and p_ref.steps[0].action == "unsupported_action"

    p_obj = plan_utterance("walk to the windmill")
    assert p_obj.mode == "execute" and p_obj.steps[0].action == "world_goto_object"
    assert p_obj.steps[0].args["target"] == "windmill"
