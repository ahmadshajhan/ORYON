"""Gymnasium RL Environment backed directly by compiled C++ oryon_world.dll rigid-body physics."""

from __future__ import annotations

import ctypes
import math
from pathlib import Path
from typing import Any

import gymnasium as gym
import numpy as np
from gymnasium import spaces

ROOT_DIR = Path(__file__).resolve().parent.parent
DLL_PATH = ROOT_DIR / "native" / "oryon_world.dll"


class OryonRaccoonEnv(gym.Env):
    """High-speed 152x152m alpine snow & space RL environment powered by native C++ physics."""

    metadata = {"render_modes": [], "render_fps": 60}

    def __init__(self, dt: float = 1.0 / 60.0, max_steps: int = 600, snow_count: int = 400) -> None:
        super().__init__()
        self.dt = float(dt)
        self.max_steps = int(max_steps)
        self._steps = 0
        self.goal = np.array([12.0, 0.0, -10.0], dtype=np.float32)

        # Action: [move_x, move_z, jump, thruster, head_yaw, head_pitch, arm_wave]
        self.action_space = spaces.Box(
            low=np.array([-1.0, -1.0, 0.0, 0.0, -1.0, -1.0, 0.0], dtype=np.float32),
            high=np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0], dtype=np.float32),
            dtype=np.float32,
        )
        # Observation (18-D): pos(3), vel(3), yaw(1), goal_delta(3), terrain_h(1), alt(1), mode(1), head(3), ear(2)
        self.observation_space = spaces.Box(low=-200.0, high=200.0, shape=(18,), dtype=np.float32)

        if not DLL_PATH.exists():
            raise FileNotFoundError(f"Missing native physics DLL: {DLL_PATH}")
        self.lib = ctypes.CDLL(str(DLL_PATH))
        self.lib.oryon_world_init.argtypes = [ctypes.c_int]
        self.lib.oryon_world_step.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_int, ctypes.c_float]
        self.lib.oryon_world_apply_action.argtypes = [ctypes.c_float] * 7
        self.lib.oryon_world_terrain_height.argtypes = [ctypes.c_float, ctypes.c_float]
        self.lib.oryon_world_terrain_height.restype = ctypes.c_float
        self.lib.oryon_world_get_state.argtypes = [ctypes.POINTER(ctypes.c_float)]
        self.lib.oryon_world_get_vel.argtypes = [ctypes.POINTER(ctypes.c_float)]
        self.lib.oryon_world_get_rig.argtypes = [ctypes.POINTER(ctypes.c_float)]
        self._snow_count = int(snow_count)
        self.lib.oryon_world_init(self._snow_count)

    def _obs(self) -> tuple[np.ndarray, dict[str, Any]]:
        st = (ctypes.c_float * 14)()
        vel = (ctypes.c_float * 3)()
        rig = (ctypes.c_float * 24)()
        self.lib.oryon_world_get_state(st)
        self.lib.oryon_world_get_vel(vel)
        self.lib.oryon_world_get_rig(rig)
        x, y, z, yaw = float(st[0]), float(st[1]), float(st[2]), float(st[3])
        th = float(self.lib.oryon_world_terrain_height(ctypes.c_float(x), ctypes.c_float(z)))
        gx, gy, gz = float(self.goal[0]), float(self.goal[1]), float(self.goal[2])
        obs = np.array(
            [
                x, y, z,
                float(vel[0]), float(vel[1]), float(vel[2]),
                yaw,
                gx - x, gy - y, gz - z,
                th, float(st[10]), float(st[6]),
                float(rig[0]), float(rig[1]), float(rig[2]),
                float(rig[3]), float(rig[4]),
            ],
            dtype=np.float32,
        )
        dist = float(math.sqrt((gx - x) ** 2 + (gz - z) ** 2))
        return obs, {"dist_to_goal": dist, "mode": int(round(st[6])), "height_above_ground": y - th}

    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)
        self.lib.oryon_world_init(self._snow_count)
        self._steps = 0
        if options and "goal" in options:
            self.goal = np.asarray(options["goal"], dtype=np.float32)
        else:
            ang = float(self.np_random.uniform(0.0, 2.0 * math.pi))
            rad = float(self.np_random.uniform(8.0, 28.0))
            gx, gz = math.cos(ang) * rad, math.sin(ang) * rad
            gy = float(self.lib.oryon_world_terrain_height(ctypes.c_float(gx), ctypes.c_float(gz)))
            self.goal = np.array([gx, gy, gz], dtype=np.float32)
        return self._obs()

    def step(self, action: np.ndarray) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        act = np.clip(np.asarray(action, dtype=np.float32), self.action_space.low, self.action_space.high)
        self.lib.oryon_world_apply_action(
            ctypes.c_float(act[0]),
            ctypes.c_float(act[1]),
            ctypes.c_float(act[2]),
            ctypes.c_float(act[3]),
            ctypes.c_float(act[4]),
            ctypes.c_float(act[5]),
            ctypes.c_float(act[6]),
        )
        self.lib.oryon_world_step(ctypes.c_float(self.dt), ctypes.c_float(0.0), ctypes.c_int(0), ctypes.c_float(0.0))
        self._steps += 1
        obs, info = self._obs()
        dist = info["dist_to_goal"]
        energy_pen = 0.01 * float(np.sum(act[:4] ** 2))
        reward = -0.05 * dist - energy_pen
        terminated = dist < 1.2
        if terminated:
            reward += 100.0
        truncated = self._steps >= self.max_steps
        return obs, float(reward), bool(terminated), bool(truncated), info


def pd_goal_policy(obs: np.ndarray) -> np.ndarray:
    """Fast proportional-derivative navigation policy targeting the active goal."""
    dx, _, dz = float(obs[7]), float(obs[8]), float(obs[9])
    vx, _, vz = float(obs[3]), float(obs[4]), float(obs[5])
    dist = max(1e-4, math.hypot(dx, dz))
    mx = max(-1.0, min(1.0, (dx / dist) * 1.2 - vx * 0.08))
    mz = max(-1.0, min(1.0, (dz / dist) * 1.2 - vz * 0.08))
    jump = 1.0 if (obs[10] > 1.2 and obs[11] < 0.05 and dist > 4.0) else 0.0
    head_yaw = max(-1.0, min(1.0, math.atan2(dx, max(0.5, abs(dz))) * 0.6))
    return np.array([mx, mz, jump, 0.0, head_yaw, -0.08, 0.0], dtype=np.float32)


if __name__ == "__main__":
    import time

    env = OryonRaccoonEnv()
    obs, info = env.reset(seed=42)
    t0 = time.perf_counter()
    total_steps = 0
    total_reward = 0.0
    while True:
        act = pd_goal_policy(obs)
        obs, r, term, trunc, info = env.step(act)
        total_reward += r
        total_steps += 1
        if term or trunc:
            break
    dt_s = time.perf_counter() - t0
    print(f"Gymnasium RL test: steps={total_steps} terminated={term} final_dist={info['dist_to_goal']:.2f}m reward={total_reward:.1f} rate={total_steps/max(dt_s,1e-6):.0f} steps/s")
