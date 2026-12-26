"""ORYON Phase 4 Gym-Style Character Action Environment & Action Arbitrator.

Single source of truth: parses footprints & SPACE_BASE_Y directly from
`hud/src/scenes/worldLayout.ts` so Python physics/contracts and Three.js never drift.

Every action implements:
- precondition(env) -> (ok, reason)
- step(dt) -> (done, info)
- success_check(env) -> bool
- failure_reason() -> str | None
- reset() -> observation dict
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

ROOT = Path(r"C:\Assistant")
LAYOUT_TS = ROOT / "hud" / "src" / "scenes" / "worldLayout.ts"
HERO_RADIUS = 0.55
PALM_TRUNK_SURFACE_R = 0.42
PALM_CROWN_Y = 6.9
BASKET_POS = (7.6, 0.0, 4.6)
CHAIR_SIT_POS = (-4.95, 0.0, 6.6)
CHAIR_YAW = math.pi * 0.5
ROCKET_PAD_POS = (23.8, 0.04, -3.8)
FISHING_SPOT = (12.3, 0.28, 7.2)
GARDEN_PLOT_0 = (-11.8, 0.03, 3.6)


def load_world_layout() -> tuple[dict[str, float], dict[str, dict[str, Any]]]:
    """Read constants and WORLD_FOOTPRINTS directly from worldLayout.ts."""
    txt = LAYOUT_TS.read_text(encoding="utf-8")
    consts: dict[str, float] = {}
    for m in re.finditer(r"export const ([A-Z0-9_]+)\s*=\s*([0-9.\-]+);", txt):
        consts[m.group(1)] = float(m.group(2))

    vec_consts: dict[str, list[float]] = {}
    for m in re.finditer(r"export const ([A-Z0-9_]+)\s*(?::[^=]+)?=\s*\[([^\]]+)\];", txt):
        try:
            vec_consts[m.group(1)] = [float(x.strip()) for x in m.group(2).split(",")]
        except ValueError:
            pass

    m_palms = re.search(r"export const COCONUT_PALM_SPOTS[^=]*=\s*\[(.*?)\n\];", txt, re.DOTALL)
    palms: list[list[float]] = []
    if m_palms:
        for row in re.finditer(r"\[([0-9.\-,\s]+)\]", m_palms.group(1)):
            palms.append([float(v.strip()) for v in row.group(1).split(",")])

    def _eval(expr: str) -> float:
        e = expr.strip()
        if e in consts:
            return consts[e]
        mp = re.fullmatch(r"COCONUT_PALM_SPOTS\[(\d+)\]\[(\d+)\]", e)
        if mp:
            return palms[int(mp.group(1))][int(mp.group(2))]
        mv = re.fullmatch(r"([A-Z0-9_]+)\[(\d+)\]", e)
        if mv and mv.group(1) in vec_consts:
            return vec_consts[mv.group(1)][int(mv.group(2))]
        return float(e)

    m_fp = re.search(r"export const WORLD_FOOTPRINTS[^=]*=\s*\[(.*?)\n\];", txt, re.DOTALL)
    assert m_fp, "WORLD_FOOTPRINTS missing from worldLayout.ts"
    objects: dict[str, dict[str, Any]] = {}
    for row in re.finditer(r"\{([^}]+)\}", m_fp.group(1)):
        fields: dict[str, str] = {}
        for kv in row.group(1).split(","):
            if ":" in kv:
                k, v = kv.split(":", 1)
                fields[k.strip()] = v.strip().strip("\"'")
        oid = fields["id"]
        objects[oid] = {
            "id": oid,
            "x": _eval(fields["x"]),
            "y": _eval(fields["y"]),
            "z": _eval(fields["z"]),
            "r": _eval(fields["r"]),
            "kind": fields["kind"],
        }
    return consts, objects


# Human-friendly aliases -> WORLD_FOOTPRINTS IDs for generic "go to / touch <object>"
OBJECT_ALIASES: dict[str, str] = {
    "steampunk bar": "steampunk_bar",
    "bar": "steampunk_bar",
    "villa": "steampunk_bar",
    "house": "steampunk_bar",
    "main building": "steampunk_bar",
    "youtube": "youtube",
    "mail": "mail",
    "mail hub": "mail",
    "whatsapp": "whatsapp",
    "games": "games",
    "cabin": "cabin",
    "windmill": "windmill",
    "open barn": "open_barn",
    "small barn": "small_barn",
    "barn": "barn",
    "silo": "silo",
    "west farm": "west_farm",
    "east farm": "east_farm",
    "farm": "west_farm",
    "christmas tree": "xmas_tree",
    "xmas tree": "xmas_tree",
    "sports car": "car_l",
    "car": "car_l",
    "suv": "car_r",
    "rocks": "rocks_l",
    "rocket": "rocket",
    "spaceship": "rocket",
    "lake": "lake_deep",
    "pond": "lake_deep",
    "table": "tea_table",
    "tea table": "tea_table",
    "sofa": "lounge_sofa",
    "desk": "equip_desk",
    "bookcase": "bookcase",
    "shelf": "bookcase",
    "palm": "palm_0",
    "coconut tree": "palm_0",
    "coconut palm": "palm_0",
}


def resolve_object_id(query: str, objects: dict[str, dict[str, Any]]) -> str | None:
    q = (query or "").strip().lower()
    if q in objects:
        return q
    if q in OBJECT_ALIASES and OBJECT_ALIASES[q] in objects:
        return OBJECT_ALIASES[q]
    for alias, oid in OBJECT_ALIASES.items():
        if alias in q and oid in objects:
            return oid
    for oid in objects:
        if oid.replace("_", " ") in q:
            return oid
    return None


@dataclass
class ActionContract:
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    max_steps: int = 300
    status: str = "pending"  # pending | running | succeeded | failed | cancelled
    failure_reason: str = ""
    steps_run: int = 0
    phase: str = "init"


class OryonCharacterEnv:
    """Deterministic OpenAI Gym-style environment for ORYON character actions & arbitration."""

    def __init__(self, character_id: str = "hero") -> None:
        self.character_id = character_id
        self.consts, self.objects = load_world_layout()
        self.space_y = float(self.consts.get("SPACE_BASE_Y", 140.0))
        self.active: ActionContract | None = None
        self.queue: list[ActionContract] = []
        self.history: list[dict[str, Any]] = []
        self.cancelled_count = 0
        self.reset()

    def reset(self) -> dict[str, Any]:
        self.x = 0.0
        self.y = 0.05
        self.z = 6.8
        self.yaw = 0.0
        self.holding_tool = False
        self.holding_coconut = False
        self.sitting = False
        self.fishing = False
        self.climbing = False
        self.in_space = False
        self.in_station = False
        self.observing_moon = False
        self.touching_id: str | None = None
        self.coconuts_hanging = 3
        self.coconuts_ground = 0
        self.coconuts_basket = 0
        self.planted_count = 0
        self.active = None
        self.queue.clear()
        return self.observe()

    def observe(self) -> dict[str, Any]:
        return {
            "character_id": self.character_id,
            "pos": [round(self.x, 3), round(self.y, 3), round(self.z, 3)],
            "yaw": round(self.yaw, 3),
            "holding_tool": self.holding_tool,
            "holding_coconut": self.holding_coconut,
            "sitting": self.sitting,
            "fishing": self.fishing,
            "climbing": self.climbing,
            "in_space": self.in_space,
            "in_station": self.in_station,
            "observing_moon": self.observing_moon,
            "touching_id": self.touching_id,
            "coconuts": {
                "hanging": self.coconuts_hanging,
                "ground": self.coconuts_ground,
                "basket": self.coconuts_basket,
            },
            "active_action": self.active.name if self.active else None,
            "queue_len": len(self.queue),
            "cancelled_count": self.cancelled_count,
        }

    def check_precondition(self, name: str, args: dict[str, Any]) -> tuple[bool, str]:
        if name == "go_to_space":
            return True, ""
        if name == "come_down":
            return (True, "") if (self.y > 0.25 or self.in_space or self.in_station) else (False, "Already on the ground.")
        if name in ("climb_coconut_tree", "drop_coconut"):
            if "palm_0" not in self.objects:
                return False, "Coconut palm not found in world."
            if name == "drop_coconut" and self.coconuts_hanging <= 0:
                return False, "No coconuts left hanging on the palm."
            return True, ""
        if name == "pick_coconut":
            if self.coconuts_ground <= 0 and self.coconuts_hanging <= 0:
                return False, "No coconuts available to pick."
            return True, ""
        if name == "go_to_object":
            oid = resolve_object_id(str(args.get("target", "")), self.objects)
            return (True, "") if oid else (False, f"Object '{args.get('target', '')}' does not exist in this world.")
        if name in ("sit_chair", "stand_up", "dig", "plant", "fish", "space_station", "observe_moon"):
            return True, ""
        return False, f"I cannot perform '{name}' in this 3D world."

    def submit(self, name: str, args: dict[str, Any] | None = None, mode: str = "cancel") -> ActionContract:
        """Arbitrate a new command: mode='cancel' cleanly preempts active action; mode='queue' appends."""
        args = dict(args or {})
        contract = ActionContract(name=name, args=args)
        if mode == "cancel":
            if self.active is not None and self.active.status == "running":
                self.active.status = "cancelled"
                self.active.failure_reason = "preempted_by_new_command"
                self.cancelled_count += 1
                self.history.append({"action": self.active.name, "status": "cancelled"})
            self.queue.clear()
            self._release_temporary_states()
            self.active = None
            return self._start_contract(contract)
        else:
            if self.active is None or self.active.status != "running":
                return self._start_contract(contract)
            self.queue.append(contract)
            return contract

    def _release_temporary_states(self) -> None:
        self.holding_tool = False
        self.climbing = False
        self.fishing = False
        self.sitting = False
        self.touching_id = None
        self.observing_moon = False

    def _start_contract(self, contract: ActionContract) -> ActionContract:
        ok, reason = self.check_precondition(contract.name, contract.args)
        if not ok:
            contract.status = "failed"
            contract.failure_reason = reason
            self.history.append({"action": contract.name, "status": "failed", "reason": reason})
            self.active = None
            return contract
        contract.status = "running"
        contract.phase = "moving"
        self.active = contract
        return contract

    def _move_toward(self, tx: float, tz: float, speed: float, dt: float) -> float:
        dx, dz = tx - self.x, tz - self.z
        dist = math.hypot(dx, dz)
        if dist > 0.01:
            step = min(dist, speed * dt)
            self.x += (dx / dist) * step
            self.z += (dz / dist) * step
            self.yaw = math.atan2(dx, dz)
        return math.hypot(tx - self.x, tz - self.z)

    def _face_point(self, tx: float, tz: float) -> None:
        self.yaw = math.atan2(tx - self.x, tz - self.z)

    def _dist_to_surface(self, obj: dict[str, Any]) -> float:
        return math.hypot(self.x - obj["x"], self.z - obj["z"]) - (obj["r"] + HERO_RADIUS)

    def step(self, dt: float = 0.05) -> tuple[dict[str, Any], float, bool, dict[str, Any]]:
        """Advance simulation by dt (Gymnasium-compatible tuple: obs, reward, terminated, info)."""
        if self.active is None:
            if self.queue:
                nxt = self.queue.pop(0)
                self._start_contract(nxt)
            if self.active is None:
                return self.observe(), 0.0, False, {"status": "idle"}

        c = self.active
        c.steps_run += 1
        reward = 0.0
        if c.steps_run > c.max_steps:
            c.status = "failed"
            c.failure_reason = "timeout"
            self.history.append({"action": c.name, "status": "failed", "reason": "timeout"})
            self.active = None
            return self.observe(), -1.0, True, {"status": "failed", "reason": "timeout"}

        done = False
        if c.name == "go_to_space":
            if c.phase == "moving":
                self.in_station = False
                d = self._move_toward(ROCKET_PAD_POS[0] - 2.2, ROCKET_PAD_POS[2] + 1.4, 7.5, dt)
                if d < 0.35:
                    c.phase = "climbing"
            else:
                self.y = min(self.space_y, self.y + 42.0 * dt)
                if self.y >= self.space_y - 0.05:
                    self.y = self.space_y
                    self.in_space = True
                    done = True

        elif c.name == "come_down":
            self.in_station = False
            self.observing_moon = False
            self.climbing = False
            self.y = max(0.05, self.y - 45.0 * dt)
            if self.y <= 0.05:
                self.y = 0.05
                self.in_space = False
                d = self._move_toward(0.0, 6.8, 6.5, dt)
                if d < 0.35:
                    done = True

        elif c.name in ("climb_coconut_tree", "drop_coconut"):
            palm = self.objects["palm_0"]
            stand_r = PALM_TRUNK_SURFACE_R + HERO_RADIUS
            tx, tz = palm["x"] - stand_r, palm["z"]
            if c.phase == "moving":
                d = self._move_toward(tx, tz, 6.0, dt)
                if d < 0.25:
                    self._face_point(palm["x"], palm["z"])
                    self.climbing = True
                    c.phase = "climbing"
            elif c.phase == "climbing":
                # Surface-hugging climb: NEVER penetrates trunk center (distance == stand_r)
                self.x, self.z = tx, tz
                self._face_point(palm["x"], palm["z"])
                self.y = min(PALM_CROWN_Y, self.y + 3.2 * dt)
                if self.y >= PALM_CROWN_Y - 0.05:
                    self.touching_id = "palm_0"
                    if c.name == "drop_coconut" and self.coconuts_hanging > 0:
                        self.coconuts_hanging -= 1
                        self.coconuts_ground += 1
                    done = True

        elif c.name == "pick_coconut":
            palm = self.objects["palm_0"]
            if c.phase == "moving":
                if self.coconuts_ground == 0 and self.coconuts_hanging > 0:
                    # Detach one first so pick works cleanly from ground or tree
                    self.coconuts_hanging -= 1
                    self.coconuts_ground += 1
                d = self._move_toward(palm["x"] - 1.1, palm["z"] + 1.1, 6.0, dt)
                if d < 0.25:
                    self.y = 0.05
                    self.climbing = False
                    self.coconuts_ground = max(0, self.coconuts_ground - 1)
                    self.holding_coconut = True
                    self.touching_id = "coconut"
                    c.phase = "to_basket"
            elif c.phase == "to_basket":
                d = self._move_toward(BASKET_POS[0] - 0.8, BASKET_POS[2], 5.5, dt)
                if d < 0.3:
                    self.holding_coconut = False
                    self.coconuts_basket += 1
                    self.touching_id = "coconut_basket"
                    done = True

        elif c.name == "go_to_object":
            oid = resolve_object_id(str(c.args.get("target", "")), self.objects)
            assert oid is not None
            obj = self.objects[oid]
            stop_r = obj["r"] + HERO_RADIUS + 0.15
            dx = self.x - obj["x"]
            dz = self.z - obj["z"]
            dist = math.hypot(dx, dz) or 1.0
            tx = obj["x"] + (dx / dist) * stop_r
            tz = obj["z"] + (dz / dist) * stop_r
            d = self._move_toward(tx, tz, 6.2, dt)
            if d < 0.28:
                self._face_point(obj["x"], obj["z"])
                self.touching_id = oid
                done = True

        elif c.name == "sit_chair":
            d = self._move_toward(CHAIR_SIT_POS[0], CHAIR_SIT_POS[2], 5.5, dt)
            if d < 0.25:
                self.yaw = CHAIR_YAW
                self.sitting = True
                self.touching_id = "hero_chair"
                done = True

        elif c.name == "stand_up":
            self.sitting = False
            done = True

        elif c.name == "dig":
            self.holding_tool = True
            d = self._move_toward(GARDEN_PLOT_0[0], GARDEN_PLOT_0[2], 5.8, dt)
            if d < 0.35:
                self.touching_id = "garden_plot"
                done = True

        elif c.name == "plant":
            self.holding_tool = True
            d = self._move_toward(GARDEN_PLOT_0[0], GARDEN_PLOT_0[2], 5.8, dt)
            if d < 0.35:
                self.planted_count += 1
                self.holding_tool = False
                self.touching_id = "planted_tree"
                done = True

        elif c.name == "fish":
            d = self._move_toward(FISHING_SPOT[0], FISHING_SPOT[2], 5.8, dt)
            if d < 0.35:
                self.fishing = True
                self._face_point(15.6, 7.2)
                self.touching_id = "lake_deep"
                done = True

        elif c.name in ("space_station", "observe_moon"):
            self.y = self.space_y
            self.in_space = True
            self.in_station = True
            self.observing_moon = (c.name == "observe_moon")
            self.touching_id = "telescope" if self.observing_moon else "space_station"
            done = True

        if done:
            if self.verify_success(c):
                c.status = "succeeded"
                reward = 1.0
                self.history.append({"action": c.name, "status": "succeeded", "steps": c.steps_run})
            else:
                c.status = "failed"
                c.failure_reason = "postcondition_unmet"
                reward = -0.5
                self.history.append({"action": c.name, "status": "failed", "reason": c.failure_reason})
            self.active = None
            return self.observe(), reward, True, {"status": c.status, "action": c.name}

        return self.observe(), reward, False, {"status": "running", "action": c.name, "phase": c.phase}

    def verify_success(self, c: ActionContract) -> bool:
        if c.name == "go_to_space":
            return self.in_space and self.y >= self.space_y - 0.1
        if c.name == "come_down":
            return (not self.in_space) and (not self.in_station) and self.y <= 0.15
        if c.name == "climb_coconut_tree":
            palm = self.objects["palm_0"]
            surf_dist = math.hypot(self.x - palm["x"], self.z - palm["z"])
            return self.climbing and self.y >= PALM_CROWN_Y - 0.1 and surf_dist >= PALM_TRUNK_SURFACE_R + HERO_RADIUS - 0.05
        if c.name == "drop_coconut":
            return self.coconuts_ground >= 1 and self.y >= PALM_CROWN_Y - 0.1
        if c.name == "pick_coconut":
            return (not self.holding_coconut) and self.coconuts_basket >= 1
        if c.name == "go_to_object":
            oid = resolve_object_id(str(c.args.get("target", "")), self.objects)
            if not oid:
                return False
            obj = self.objects[oid]
            surf_gap = self._dist_to_surface(obj)
            # Touching without clipping through collider surface!
            return self.touching_id == oid and -0.05 <= surf_gap <= 0.65
        if c.name == "sit_chair":
            return self.sitting
        if c.name == "stand_up":
            return not self.sitting
        if c.name == "dig":
            return self.holding_tool
        if c.name == "plant":
            return self.planted_count >= 1
        if c.name == "fish":
            return self.fishing
        if c.name == "space_station":
            return self.in_station
        if c.name == "observe_moon":
            return self.in_station and self.observing_moon
        return False

    def run_until_done(self, max_iters: int = 320, dt: float = 0.05) -> dict[str, Any]:
        info: dict[str, Any] = {}
        obs = self.observe()
        for _ in range(max_iters):
            obs, _r, done, info = self.step(dt)
            if done and not self.queue:
                break
        return {"obs": obs, "info": info, "history": list(self.history)}
