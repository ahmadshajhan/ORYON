"""ORYON JEPA-Inspired Multi-Agent Latent World Model.

Inspired by Yann LeCun's Joint-Embedding Predictive Architecture (JEPA):
- Context Encoder z_t = tanh(W_e s_t + b_e) maps each agent's physical/social state
  into a compact 16-D normalized latent representation (no pixel reconstruction).
- Action-Conditioned Predictor z_hat_{t+1} = tanh(W_p [z_t; e(a)] + b_p) forecasts
  future latent outcomes for candidate actions.
- Energy / Surprise Score E(z_{t+1}, z_hat_{t+1}) = ||z_{t+1} - z_hat_{t+1}||^2
  drives online gradient updates of W_p, b_p so agents adapt as the world changes.
- Tracks a persistent civilization of autonomous AI citizens & creatures across all
  ORYON Earth worlds (jobs, credits, tasks, moods, and memories).
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from core.config import ROOT_DIR

STATE_DIM = 12
LATENT_DIM = 16
ACTIONS = (
    "walk_patrol",
    "run_explore",
    "greet_player",
    "work_task",
    "drive_world",
    "enter_building",
    "board_cobalt",
    "graze_forage",
    "flee_threat",
    "rest_recharge",
)
ACTION_TO_IDX = {a: i for i, a in enumerate(ACTIONS)}
WORLD_LIST = (
    "Earth_Home",
    "Earth_Puranadu",
    "Earth_Camping",
    "Earth_Meadow",
    "Earth_MotelRoad",
    "Earth_SnowPeak",
    "Earth_CobaltCity",
    "Earth_LastTide",
    "Earth_BridgeBay",
    "Earth_FantasticCity",
    "Earth_AbandonedCity",
    "Earth_FantasyVillage",
)
WORLD_TO_IDX = {w: i for i, w in enumerate(WORLD_LIST)}
STATE_PATH = ROOT_DIR / "data" / "jepa_world_state.json"


@dataclass
class AgentRecord:
    agent_id: str
    display_name: str
    role: str
    species: str  # "hero" | "robot" | "human" | "animal"
    home_world: str
    sarvam_model: str
    sarvam_speaker: str
    use_clone: bool = False
    default_lang: str = "en-IN"
    persona: str = ""
    # Live dynamic state
    world: str = "Earth_Home"
    energy: float = 0.85
    hunger: float = 0.25
    social: float = 0.55
    threat: float = 0.0
    work_progress: float = 0.2
    credits: int = 100
    tasks_completed: int = 0
    mood: str = "curious"
    last_action: str = "walk_patrol"
    last_thought: str = ""
    last_reply: str = ""
    last_jepa_loss: float = 0.0
    memory_log: list[str] = field(default_factory=list)


def default_civilization() -> list[AgentRecord]:
    """14 distinct autonomous agents with real verified Sarvam AI voices."""
    return [
        AgentRecord(
            agent_id="raccoon",
            display_name="Raccoon",
            role="Lead Explorer & Co-Pilot",
            species="hero",
            home_world="Earth_Home",
            sarvam_model="bulbul:v3",
            sarvam_speaker="gokul",
            use_clone=True,
            default_lang="en-IN",
            persona="Sharp, witty, loyal explorer who guides Ahmad across every connected Earth world.",
        ),
        AgentRecord(
            agent_id="robot",
            display_name="ORYON Robot",
            role="AI Systems Architect",
            species="robot",
            home_world="Earth_Home",
            sarvam_model="bulbul:v3",
            sarvam_speaker="shubh",
            default_lang="en-IN",
            persona="Calm, futuristic, analytical companion monitoring weather, energy, highways, and JEPA prediction error.",
        ),
        AgentRecord(
            agent_id="george",
            display_name="George",
            role="Chief Mechanic & Test Driver",
            species="human",
            home_world="Earth_Home",
            sarvam_model="bulbul:v3",
            sarvam_speaker="rahul",
            default_lang="en-IN",
            persona="Friendly mechanic obsessed with tuning Thunder, Herbie Beetle, and high-speed highway links.",
        ),
        AgentRecord(
            agent_id="leela",
            display_name="Leela",
            role="Bilingual Community Guide",
            species="human",
            home_world="Earth_Home",
            sarvam_model="bulbul:v3",
            sarvam_speaker="priya",
            default_lang="ml-IN",
            persona="Warm, encouraging host who welcomes visitors in Malayalam and English and introduces every world.",
        ),
        AgentRecord(
            agent_id="officer_stan",
            display_name="Officer Stan",
            role="Cobalt Harbor & Citadel Commander",
            species="human",
            home_world="Earth_CobaltCity",
            sarvam_model="bulbul:v3",
            sarvam_speaker="dev",
            default_lang="en-IN",
            persona="Crisp harbor commander clearing shuttles and boarding bridges out to the giant Cobalt Ocean Citadel.",
        ),
        AgentRecord(
            agent_id="puranadu_farmer",
            display_name="Kuttan",
            role="Kerala Farm & Coconut Caretaker",
            species="human",
            home_world="Earth_Puranadu",
            sarvam_model="bulbul:v3",
            sarvam_speaker="gokul",
            default_lang="ml-IN",
            persona="Cheerful Kerala farmer tending coconut palms, lake fish, and the village rocket launchpad.",
        ),
        AgentRecord(
            agent_id="camp_ranger",
            display_name="Ranger Kabir",
            role="Forest & Campfire Warden",
            species="human",
            home_world="Earth_Camping",
            sarvam_model="bulbul:v3",
            sarvam_speaker="amit",
            default_lang="en-IN",
            persona="Outdoorsy ranger tracking weather, rainstorms, campfire safety, and wild animals near the camp.",
        ),
        AgentRecord(
            agent_id="meadow_host",
            display_name="Ananya",
            role="Meadow Cabin Host",
            species="human",
            home_world="Earth_Meadow",
            sarvam_model="bulbul:v3",
            sarvam_speaker="kavya",
            default_lang="en-IN",
            persona="Gentle botanist looking after the meadow cottage, pond lilies, and grazing deer.",
        ),
        AgentRecord(
            agent_id="motel_clerk",
            display_name="Arjun",
            role="Highway Motel Manager",
            species="human",
            home_world="Earth_MotelRoad",
            sarvam_model="bulbul:v3",
            sarvam_speaker="aditya",
            default_lang="en-IN",
            persona="Night-shift highway manager giving directions to Snow Peak, Camping, and Cobalt City.",
        ),
        AgentRecord(
            agent_id="snow_scout",
            display_name="Maya",
            role="Alpine Weather Scout",
            species="human",
            home_world="Earth_SnowPeak",
            sarvam_model="bulbul:v3",
            sarvam_speaker="neha",
            default_lang="en-IN",
            persona="Brave mountain scout tracking blizzards, road traction, and Thunder's high-altitude heating.",
        ),
        AgentRecord(
            agent_id="harbor_captain",
            display_name="Captain Dev",
            role="Last Tide Shipwreck Historian",
            species="human",
            home_world="Earth_LastTide",
            sarvam_model="bulbul:v3",
            sarvam_speaker="varun",
            default_lang="en-IN",
            persona="Seasoned sea captain safeguarding the weathered shipwreck cove and coastal Bridge Bay road.",
        ),
        AgentRecord(
            agent_id="bridge_engineer",
            display_name="Meera",
            role="Bridge Bay Transit Engineer",
            species="human",
            home_world="Earth_BridgeBay",
            sarvam_model="bulbul:v3",
            sarvam_speaker="shreya",
            default_lang="en-IN",
            persona="Smart civil engineer maintaining the interstate highway bridges uniting all 9 Earth worlds.",
        ),
        AgentRecord(
            agent_id="lioness",
            display_name="Lioness",
            role="Apex Plains Guardian",
            species="animal",
            home_world="Earth_Camping",
            sarvam_model="bulbul:v3",
            sarvam_speaker="ratan",
            default_lang="en-IN",
            persona="Proud silent guardian of the wild plains who warns travelers respectfully when too close.",
        ),
        AgentRecord(
            agent_id="rabbit",
            display_name="Meadow Rabbit",
            role="Forest Forager",
            species="animal",
            home_world="Earth_Meadow",
            sarvam_model="bulbul:v3",
            sarvam_speaker="roopa",
            default_lang="en-IN",
            persona="Playful shy rabbit hopping between meadow clover patches and staying clear of water.",
        ),
    ]


class JepaWorldModel:
    """Compact online-learning JEPA latent predictor powering all autonomous ORYON agents."""

    def __init__(self, state_path: Path = STATE_PATH, seed: int = 42, lr: float = 0.04) -> None:
        self.state_path = Path(state_path)
        self.lr = lr
        rng = np.random.default_rng(seed)
        # Fixed random-projection context encoder (stabilizes online target embeddings)
        self.W_enc = rng.normal(0.0, 0.35, size=(LATENT_DIM, STATE_DIM)).astype(np.float32)
        self.b_enc = np.zeros(LATENT_DIM, dtype=np.float32)
        # Trainable action-conditioned predictor: [z_t (16), action_onehot (10)] -> z_hat_{t+1} (16)
        in_dim = LATENT_DIM + len(ACTIONS)
        self.W_pred = rng.normal(0.0, 0.18, size=(LATENT_DIM, in_dim)).astype(np.float32)
        self.b_pred = np.zeros(LATENT_DIM, dtype=np.float32)

        self.step_count: int = 0
        self.loss_history: list[float] = []
        self.agents: dict[str, AgentRecord] = {}
        self._init_or_load()

    def _init_or_load(self) -> None:
        for rec in default_civilization():
            rec.world = rec.home_world
            self.agents[rec.agent_id] = rec
        if self.state_path.exists():
            try:
                raw = json.loads(self.state_path.read_text(encoding="utf-8"))
                self.step_count = int(raw.get("step_count", 0))
                self.loss_history = [float(x) for x in raw.get("loss_history", [])][-120:]
                wp = raw.get("W_pred")
                bp = raw.get("b_pred")
                if wp is not None and bp is not None:
                    arr_w = np.asarray(wp, dtype=np.float32)
                    arr_b = np.asarray(bp, dtype=np.float32)
                    if arr_w.shape == self.W_pred.shape and arr_b.shape == self.b_pred.shape:
                        self.W_pred = arr_w
                        self.b_pred = arr_b
                saved_agents = raw.get("agents", {})
                for aid, adict in saved_agents.items():
                    if aid in self.agents and isinstance(adict, dict):
                        cur = self.agents[aid]
                        for k in (
                            "world", "energy", "hunger", "social", "threat", "work_progress",
                            "credits", "tasks_completed", "mood", "last_action", "last_thought",
                            "last_reply", "last_jepa_loss",
                        ):
                            if k in adict:
                                setattr(cur, k, adict[k])
                        if isinstance(adict.get("memory_log"), list):
                            cur.memory_log = [str(m) for m in adict["memory_log"]][-12:]
            except Exception:
                pass

    def save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "step_count": self.step_count,
            "architecture": "JEPA-inspired Joint-Embedding Predictive Architecture (16-D latent, online SGD)",
            "loss_history": [round(float(x), 5) for x in self.loss_history[-120:]],
            "W_pred": np.round(self.W_pred, 5).tolist(),
            "b_pred": np.round(self.b_pred, 5).tolist(),
            "agents": {aid: asdict(rec) for aid, rec in self.agents.items()},
        }
        self.state_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    @staticmethod
    def _state_vec(rec: AgentRecord, weather: str = "clear", time_of_day: str = "day", player_near: bool = False) -> np.ndarray:
        w_norm = WORLD_TO_IDX.get(rec.world, 0) / max(1, len(WORLD_LIST) - 1)
        wx_map = {"clear": 0.0, "breeze": 0.25, "rain": 0.65, "storm": 0.9, "snow": 0.8}
        tod_map = {"day": 0.1, "dusk": 0.5, "night": 0.9}
        sp_map = {"hero": 0.0, "robot": 0.33, "human": 0.66, "animal": 1.0}
        return np.asarray([
            rec.energy,
            rec.hunger,
            rec.social,
            rec.threat,
            rec.work_progress,
            min(1.0, rec.credits / 1000.0),
            w_norm,
            wx_map.get(weather.lower(), 0.2),
            tod_map.get(time_of_day.lower(), 0.3),
            1.0 if player_near else 0.0,
            sp_map.get(rec.species, 0.66),
            1.0 if rec.world == "Earth_CobaltCity" else 0.0,
        ], dtype=np.float32)

    def encode(self, s: np.ndarray) -> np.ndarray:
        return np.tanh(self.W_enc @ s + self.b_enc)

    def predict_next(self, z: np.ndarray, action_idx: int) -> np.ndarray:
        a = np.zeros(len(ACTIONS), dtype=np.float32)
        a[action_idx] = 1.0
        x = np.concatenate([z, a])
        return np.tanh(self.W_pred @ x + self.b_pred)

    @staticmethod
    def _transition_dynamics(rec: AgentRecord, action: str, weather: str) -> None:
        """Grounded environment dynamics updating agent needs, jobs, and civilization economy."""
        rec.hunger = float(np.clip(rec.hunger + (0.04 if rec.species != "robot" else 0.0), 0.0, 1.0))
        rec.energy = float(np.clip(rec.energy - 0.03, 0.05, 1.0))
        is_storm = weather.lower() in ("rain", "storm")

        if action == "flee_threat":
            rec.threat = max(0.0, rec.threat - 0.45)
            rec.energy = max(0.05, rec.energy - 0.08)
            rec.mood = "alert"
        elif action == "rest_recharge":
            rec.energy = min(1.0, rec.energy + 0.32)
            rec.mood = "calm"
        elif action == "graze_forage":
            rec.hunger = max(0.0, rec.hunger - 0.38)
            rec.mood = "content"
        elif action == "work_task":
            rec.work_progress += 0.34
            if rec.work_progress >= 1.0:
                rec.work_progress = 0.1
                rec.tasks_completed += 1
                rec.credits += 45 if rec.species == "robot" else 30
                rec.memory_log.append(f"Completed job #{rec.tasks_completed} in {rec.world}")
                rec.memory_log = rec.memory_log[-12:]
            rec.mood = "focused"
        elif action == "greet_player":
            rec.social = min(1.0, rec.social + 0.25)
            rec.mood = "happy"
        elif action == "enter_building":
            rec.energy = min(1.0, rec.energy + (0.18 if is_storm else 0.08))
            rec.mood = "cozy"
        elif action == "board_cobalt":
            rec.world = "Earth_CobaltCity"
            rec.work_progress = min(1.0, rec.work_progress + 0.15)
            rec.mood = "inspired"
        elif action == "drive_world":
            idx = (WORLD_TO_IDX.get(rec.world, 0) + 1) % len(WORLD_LIST)
            rec.world = WORLD_LIST[idx]
            rec.mood = "adventurous"
        else:
            rec.social = float(np.clip(rec.social + 0.03, 0.0, 1.0))
            rec.mood = "curious"

    def _intrinsic_value(self, rec: AgentRecord, action: str, weather: str, player_near: bool) -> float:
        """Role-aware utility prior combined with JEPA predicted-state surprise energy."""
        v = 0.10
        if rec.threat > 0.45 and action == "flee_threat":
            v += 2.2
        if rec.energy < 0.32 and action == "rest_recharge":
            v += 1.4
        if rec.species == "animal" and rec.hunger > 0.48 and action == "graze_forage":
            v += 1.5
        if player_near and rec.species != "animal" and action == "greet_player":
            v += 1.15
        if weather.lower() in ("rain", "storm") and rec.species != "animal" and action == "enter_building":
            v += 0.9
        if rec.species in ("robot", "human") and action == "work_task":
            v += 0.72 + (0.25 if rec.energy > 0.5 else 0.0)
        if rec.agent_id == "officer_stan" and action == "board_cobalt":
            v += 0.65
        if rec.agent_id in ("george", "raccoon") and action == "drive_world" and rec.energy > 0.6:
            v += 0.55
        if action == "walk_patrol":
            v += 0.35
        return v

    def step_agent(
        self,
        agent_id: str,
        weather: str = "clear",
        time_of_day: str = "day",
        player_near: bool = False,
        threat_level: float | None = None,
        world_override: str | None = None,
    ) -> dict[str, Any]:
        if agent_id not in self.agents:
            raise KeyError(f"Unknown agent: {agent_id}")
        rec = self.agents[agent_id]
        if threat_level is not None:
            rec.threat = float(np.clip(threat_level, 0.0, 1.0))
        if world_override and world_override in WORLD_TO_IDX:
            rec.world = world_override

        s_t = self._state_vec(rec, weather=weather, time_of_day=time_of_day, player_near=player_near)
        z_t = self.encode(s_t)

        # Ideal safe-goal target embedding for surprise minimization
        goal_rec = AgentRecord(**{**asdict(rec), "energy": 0.9, "hunger": 0.1, "social": 0.85, "threat": 0.0, "work_progress": 0.9})
        z_goal = self.encode(self._state_vec(goal_rec, weather=weather, time_of_day=time_of_day, player_near=player_near))

        # Evaluate candidate actions via latent forward model
        best_action = "walk_patrol"
        best_score = -1e9
        best_pred = z_t
        for i, act in enumerate(ACTIONS):
            if rec.species == "animal" and act in ("drive_world", "board_cobalt", "work_task", "enter_building"):
                continue
            if rec.species == "robot" and act == "graze_forage":
                continue
            z_hat = self.predict_next(z_t, i)
            goal_energy = float(np.sum((z_hat - z_goal) ** 2))
            val = self._intrinsic_value(rec, act, weather, player_near) - 0.18 * goal_energy
            if val > best_score:
                best_score = val
                best_action = act
                best_pred = z_hat

        # Execute real dynamics & observe z_{t+1}
        rec.last_action = best_action
        self._transition_dynamics(rec, best_action, weather)
        s_next = self._state_vec(rec, weather=weather, time_of_day=time_of_day, player_near=player_near)
        z_next = self.encode(s_next)

        # Online JEPA prediction error E(z_{t+1}, z_hat_{t+1}) + SGD update on W_pred, b_pred
        err = best_pred - z_next
        loss = float(np.mean(err ** 2))
        a_oh = np.zeros(len(ACTIONS), dtype=np.float32)
        a_oh[ACTION_TO_IDX[best_action]] = 1.0
        x = np.concatenate([z_t, a_oh])
        grad_tanh = err * (1.0 - best_pred ** 2)
        self.W_pred -= self.lr * np.outer(grad_tanh, x)
        self.b_pred -= self.lr * grad_tanh
        # Mild weight decay keeps online updates numerically bounded
        self.W_pred *= 0.9995

        rec.last_jepa_loss = round(loss, 5)
        rec.last_thought = (
            f"JEPA chose '{best_action}' in {rec.world} (mood={rec.mood}, loss={loss:.4f}, credits={rec.credits})."
        )
        return {
            "agent_id": rec.agent_id,
            "display_name": rec.display_name,
            "species": rec.species,
            "world": rec.world,
            "action": best_action,
            "mood": rec.mood,
            "energy": round(rec.energy, 3),
            "hunger": round(rec.hunger, 3),
            "credits": rec.credits,
            "tasks_completed": rec.tasks_completed,
            "jepa_loss": rec.last_jepa_loss,
            "sarvam_speaker": rec.sarvam_speaker,
            "sarvam_model": rec.sarvam_model,
        }

    def step_all(
        self,
        active_world: str = "Earth_Home",
        weather: str = "clear",
        time_of_day: str = "day",
        player_near_ids: list[str] | None = None,
        persist: bool = True,
    ) -> dict[str, Any]:
        near_set = set(player_near_ids or [])
        results = []
        for aid, rec in self.agents.items():
            r = self.step_agent(
                aid,
                weather=weather,
                time_of_day=time_of_day,
                player_near=(aid in near_set or rec.world == active_world and aid in ("raccoon", "robot", "george", "leela")),
            )
            results.append(r)
        self.step_count += 1
        avg_loss = float(np.mean([r["jepa_loss"] for r in results])) if results else 0.0
        self.loss_history.append(avg_loss)
        self.loss_history = self.loss_history[-120:]
        if persist:
            self.save()
        return {
            "ok": True,
            "step": self.step_count,
            "avg_jepa_loss": round(avg_loss, 5),
            "architecture": "JEPA-inspired Latent World Model (16-D, online SGD)",
            "active_world": active_world,
            "weather": weather,
            "agent_count": len(results),
            "agents": results,
        }

    def list_agents(self) -> dict[str, Any]:
        return {
            "ok": True,
            "step": self.step_count,
            "avg_jepa_loss": round(self.loss_history[-1], 5) if self.loss_history else 0.0,
            "loss_history": self.loss_history[-24:],
            "agents": [asdict(r) for r in self.agents.values()],
        }

    def find_agent(self, name_or_id: str) -> AgentRecord | None:
        key = (name_or_id or "").strip().lower().replace(" ", "_").replace("-", "_")
        if key in self.agents:
            return self.agents[key]
        for aid, rec in self.agents.items():
            dn = rec.display_name.lower()
            if key in aid or key in dn or dn in key:
                return rec
        aliases = {
            "റാക്കൂൺ": "raccoon", "റാക്കുൺ": "raccoon",
            "റോബോട്ട്": "robot", "ഒറിയോൺ": "robot", "oryon": "robot",
            "ജോർജ്": "george", "ലീല": "leela",
            "സ്റ്റാൻ": "officer_stan", "stan": "officer_stan",
            "സിംഹം": "lioness", "lion": "lioness",
            "മുയൽ": "rabbit", "bunny": "rabbit",
            "കുട്ടൻ": "puranadu_farmer", "farmer": "puranadu_farmer",
        }
        for k, v in aliases.items():
            if k in (name_or_id or "").lower():
                return self.agents.get(v)
        return None


_INSTANCE: JepaWorldModel | None = None


def get_jepa_world() -> JepaWorldModel:
    global _INSTANCE
    if _INSTANCE is None:
        _INSTANCE = JepaWorldModel()
    return _INSTANCE
