"""Data-driven highway gate relay registry for connected ORYON worlds.

Reads `worlds/world_relays.json` (immutable graph definition) and persists player
relay restorations and lasting branch choices to `data/world_relays_state.json`.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core.config import ROOT_DIR

logger = logging.getLogger(__name__)

DEFAULT_REGISTRY_PATH = ROOT_DIR / "worlds" / "world_relays.json"
DEFAULT_STATE_PATH = ROOT_DIR / "data" / "world_relays_state.json"


@dataclass(frozen=True)
class RelayDefinition:
    relay_id: str
    world: str
    display_name: str
    quest_id: str
    requires: tuple[str, ...]
    unlocks_gates: tuple[str, ...]
    initial_state: str
    world_sheet: str | None
    choice_branches: tuple[str, ...]


@dataclass
class RelayState:
    status: str = "dark"  # "dark" | "restored"
    choice: str = ""
    notes: list[str] = field(default_factory=list)


class WorldRelayRegistry:
    """Manages connected highway gate relays and cross-world persistent state."""

    def __init__(
        self,
        registry_path: Path | None = None,
        state_path: Path | None = None,
    ) -> None:
        self.registry_path = Path(registry_path or DEFAULT_REGISTRY_PATH)
        self.state_path = Path(state_path or DEFAULT_STATE_PATH)
        self.relays: dict[str, RelayDefinition] = {}
        self.state: dict[str, RelayState] = {}
        self._load_definitions()
        self.load_state()

    def _load_definitions(self) -> None:
        raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
        for item in raw.get("relays", []):
            rid = str(item["relay_id"]).strip()
            self.relays[rid] = RelayDefinition(
                relay_id=rid,
                world=str(item["world"]).strip(),
                display_name=str(item["display_name"]).strip(),
                quest_id=str(item["quest_id"]).strip(),
                requires=tuple(str(r) for r in item.get("requires", [])),
                unlocks_gates=tuple(str(g) for g in item.get("unlocks_gates", [])),
                initial_state=str(item.get("initial_state", "dark")).strip(),
                world_sheet=item.get("world_sheet"),
                choice_branches=tuple(str(c) for c in item.get("choice_branches", [])),
            )

    def load_state(self) -> None:
        self.state = {
            rid: RelayState(status=defn.initial_state)
            for rid, defn in self.relays.items()
        }
        if not self.state_path.exists():
            return
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Failed to read relay state %s: %s", self.state_path, exc)
            return
        for rid, entry in (data.get("relays") or {}).items():
            if rid in self.relays and isinstance(entry, dict):
                self.state[rid] = RelayState(
                    status=str(entry.get("status", self.relays[rid].initial_state)),
                    choice=str(entry.get("choice", "")),
                    notes=[str(n) for n in entry.get("notes", [])][-10:],
                )

    def save_state(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1,
            "relays": {
                rid: {"status": st.status, "choice": st.choice, "notes": st.notes}
                for rid, st in self.state.items()
            },
        }
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self.state_path)

    def is_relay_restored(self, relay_id: str) -> bool:
        st = self.state.get(relay_id)
        return bool(st and st.status == "restored")

    def can_restore(self, relay_id: str) -> tuple[bool, str]:
        defn = self.relays.get(relay_id)
        if defn is None:
            return False, f"Unknown relay '{relay_id}'."
        missing = [req for req in defn.requires if not self.is_relay_restored(req)]
        if missing:
            return False, f"Prerequisite relay(s) still dark: {', '.join(missing)}."
        return True, "ready"

    def restore_relay(
        self,
        relay_id: str,
        choice: str = "",
        note: str = "",
        persist: bool = True,
    ) -> dict[str, Any]:
        ok, reason = self.can_restore(relay_id)
        if not ok:
            raise ValueError(reason)
        defn = self.relays[relay_id]
        clean_choice = (choice or "").strip()
        if clean_choice and defn.choice_branches and clean_choice not in defn.choice_branches:
            raise ValueError(
                f"Invalid choice '{clean_choice}' for '{relay_id}'. Expected one of {defn.choice_branches}."
            )
        st = self.state[relay_id]
        st.status = "restored"
        if clean_choice:
            st.choice = clean_choice
        if note:
            st.notes.append(note.strip()[:160])
            st.notes = st.notes[-10:]
        if persist:
            self.save_state()
        return {
            "ok": True,
            "relay_id": relay_id,
            "world": defn.world,
            "status": st.status,
            "choice": st.choice,
            "unlocked_gates": list(defn.unlocks_gates),
        }

    def unlocked_worlds(self) -> list[str]:
        worlds: set[str] = {"Earth_Home"}
        for rid, defn in self.relays.items():
            if self.is_relay_restored(rid):
                worlds.add(defn.world)
                worlds.update(defn.unlocks_gates)
        return sorted(worlds)

    def can_travel_to(self, target_world: str) -> bool:
        return target_world in self.unlocked_worlds()

    def carry_forward_context(self, from_world: str) -> dict[str, Any]:
        for rid, defn in self.relays.items():
            if defn.world == from_world:
                st = self.state[rid]
                return {
                    "relay_id": rid,
                    "world": defn.world,
                    "status": st.status,
                    "choice": st.choice,
                    "notes": list(st.notes),
                }
        return {"relay_id": "", "world": from_world, "status": "unknown", "choice": "", "notes": []}
