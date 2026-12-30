"""Gate: does the learned model actually matter?  Run from the repo root:  python tools/agent/brain_gate.py

Passes only if, over 5 seeds under changing conditions:
  1. removing the learned model changes at least 5% of decisions,
  2. agents are better off with the model than without it,
  3. the model predicts better than "nothing changes".
If you refactor the brain, update make(), ablate() and predict_errors(). Never lower the thresholds.
"""
from __future__ import annotations

import pathlib
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.dont_write_bytecode = True
import core.jepa_world as J  # noqa: E402

STEPS, SEEDS = 3000, range(5)


def make(seed):
    path = pathlib.Path(tempfile.mkdtemp()) / "state.json"
    return J.JepaWorldModel(state_path=path, seed=seed)


def ablate(model):
    zero = np.zeros(J.LATENT_DIM, dtype=np.float32)
    model.predict_next = lambda z, i: zero


def wellbeing(rec):
    return float(np.mean([rec.energy, 1 - rec.hunger, rec.social, 1 - rec.threat]))


def predict_errors(model, aid, near):
    """One step. Returns (model error, 'nothing changes' error)."""
    before = model.encode(model._state_vec(model.agents[aid], player_near=near))
    out = step(model, aid, near)
    after = model.encode(model._state_vec(model.agents[aid], player_near=near))
    return out, out["jepa_loss"], float(np.mean((before - after) ** 2))


CONDITIONS: dict = {}


def step(model, aid, near):
    return model.step_agent(aid, player_near=near, **CONDITIONS)


def run(seed, use_model):
    model = make(seed)
    if not use_model:
        ablate(model)
    rng = np.random.default_rng(seed)
    ids = list(model.agents)
    actions, well, err, base = [], [], [], []
    for t in range(STEPS):
        aid = ids[t % len(ids)]
        CONDITIONS.clear()
        CONDITIONS.update(
            weather=str(rng.choice(["clear", "rain", "storm", "snow"])),
            time_of_day=str(rng.choice(["day", "dusk", "night"])),
            threat_level=float(rng.random() * 0.9) if rng.random() < 0.2 else 0.0,
        )
        near = bool(rng.random() < 0.4)
        out, e, b = predict_errors(model, aid, near)
        actions.append(out["action"])
        well.append(wellbeing(model.agents[aid]))
        err.append(e)
        base.append(b)
    tail = STEPS // 2
    return actions, float(np.mean(well)), float(np.mean(err[tail:])), float(np.mean(base[tail:]))


def main():
    changed, gain, err, base = [], [], [], []
    for seed in SEEDS:
        a1, w1, e1, b1 = run(seed, True)
        a0, w0, _, _ = run(seed, False)
        changed.append(np.mean([x != y for x, y in zip(a1, a0)]))
        gain.append(w1 - w0)
        err.append(e1)
        base.append(b1)
    checks = [
        ("decisions changed by the model", f"{100*np.mean(changed):.1f}% (need >= 5%)", np.mean(changed) >= 0.05),
        ("wellbeing gain from the model", f"{np.mean(gain):+.4f} (need > 0 on every seed)", min(gain) > 0),
        ("prediction error vs baseline", f"{np.mean(err):.4f} vs {np.mean(base):.4f}", np.mean(err) < np.mean(base)),
    ]
    for name, value, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {value}")
    return 0 if all(ok for *_, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
