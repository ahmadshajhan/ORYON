"""Local advisory Triage Net MLP trained on owner feedback and exportable to Neural Lab JSON.

SECURITY INVARIANT (Section 6.2):
Triage Net provides ONLY advisory suggestions (suggested category, needs_reply, urgency).
It NEVER overrides deterministic L0-L4 safety rules, header checks, prompt-injection filters,
blocklists, caps, cooldowns, or drafts-only mode enforced by mail/policy.py & mail/mcp_server.py.
"""

from __future__ import annotations

import hashlib
import math
import random
from typing import Any


TRIAGE_INPUT_DIM = 24
TRIAGE_HIDDEN_DIM = 12
TRIAGE_OUTPUT_LABELS = [
    "personal",
    "meeting_ack",
    "newsletter",
    "sensitive",
    "urgent",
]


def _sigmoid(z: float) -> float:
    if z >= 0:
        ez = math.exp(-min(40.0, z))
        return 1.0 / (1.0 + ez)
    ez = math.exp(max(-40.0, z))
    return ez / (1.0 + ez)


def extract_triage_features(msg: dict[str, Any]) -> list[float]:
    """Convert sanitized mail payload metadata/text into a fixed 24-element numeric vector."""
    vec = [0.0] * TRIAGE_INPUT_DIM
    from_addr = str(msg.get("from_addr", "")).lower()
    subject = str(msg.get("subject", "")).lower()
    body = str(msg.get("body_clean", "")).lower()
    tokens = f"{from_addr} {subject} {body}".split()

    for tok in tokens[:80]:
        digest = hashlib.blake2b(tok.encode("utf-8", errors="ignore"), digest_size=4).digest()
        bucket = int.from_bytes(digest, "little") % 18
        vec[bucket] += 0.25
    for i in range(18):
        if vec[i] > 1.0:
            vec[i] = 1.0

    # Explicit structural & safety-context indicators
    auth_raw = str(msg.get("auth_results", "")).lower()
    vec[18] = 1.0 if (msg.get("list_unsubscribe") or msg.get("precedence") in ("bulk", "list")) else 0.0
    vec[19] = 1.0 if ("noreply" in from_addr or "no-reply" in from_addr or "mailer-daemon" in from_addr) else 0.0
    vec[20] = 1.0 if "?" in f"{subject} {body}" else 0.0
    vec[21] = 1.0 if subject.startswith("re:") else 0.0
    vec[22] = 0.0 if ("fail" in auth_raw or msg.get("reply_to_mismatch")) else 1.0
    vec[23] = 1.0 if msg.get("language") == "ml" else 0.0
    return vec


class TriageNet:
    """Small real 24 -> 12 -> 5 MLP with tanh hidden + sigmoid outputs trained via SGD."""

    def __init__(self, state: dict[str, Any] | None = None, seed: int = 108) -> None:
        self.layers = [TRIAGE_INPUT_DIM, TRIAGE_HIDDEN_DIM, len(TRIAGE_OUTPUT_LABELS)]
        self.seed = seed
        self.trained_samples = 0
        self.step_count = 0

        if state and state.get("w1") and state.get("w2"):
            self.w1: list[list[float]] = [list(map(float, row)) for row in state["w1"]]
            self.b1: list[float] = list(map(float, state["b1"]))
            self.w2: list[list[float]] = [list(map(float, row)) for row in state["w2"]]
            self.b2: list[float] = list(map(float, state["b2"]))
            self.trained_samples = int(state.get("trained_samples", 0))
            self.step_count = int(state.get("step_count", 0))
        else:
            rng = random.Random(seed)
            s1 = math.sqrt(1.0 / TRIAGE_INPUT_DIM)
            s2 = math.sqrt(1.0 / TRIAGE_HIDDEN_DIM)
            self.w1 = [[rng.gauss(0.0, s1) for _ in range(TRIAGE_INPUT_DIM)] for _ in range(TRIAGE_HIDDEN_DIM)]
            self.b1 = [0.0] * TRIAGE_HIDDEN_DIM
            self.w2 = [[rng.gauss(0.0, s2) for _ in range(TRIAGE_HIDDEN_DIM)] for _ in range(len(TRIAGE_OUTPUT_LABELS))]
            self.b2 = [0.0] * len(TRIAGE_OUTPUT_LABELS)

    def _forward(self, x: list[float]) -> tuple[list[float], list[float]]:
        h = []
        for j in range(TRIAGE_HIDDEN_DIM):
            z = self.b1[j] + sum(self.w1[j][i] * x[i] for i in range(TRIAGE_INPUT_DIM))
            h.append(math.tanh(z))
        out = []
        for k in range(len(TRIAGE_OUTPUT_LABELS)):
            z = self.b2[k] + sum(self.w2[k][j] * h[j] for j in range(TRIAGE_HIDDEN_DIM))
            out.append(_sigmoid(z))
        return h, out

    def predict(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Return advisory category, needs_reply, and urgency scores (never overrides safety rules)."""
        x = extract_triage_features(msg)
        _, out = self._forward(x)
        scores = {TRIAGE_OUTPUT_LABELS[k]: round(out[k], 4) for k in range(len(TRIAGE_OUTPUT_LABELS))}

        cat_keys = ["personal", "meeting_ack", "newsletter", "sensitive"]
        best_cat = max(cat_keys, key=lambda name: scores[name])
        best_conf = scores[best_cat]
        needs_reply = scores["personal"] >= 0.55 or scores["meeting_ack"] >= 0.55
        if scores["sensitive"] >= 0.55 or scores["newsletter"] >= 0.55:
            needs_reply = False
        urgency = "high" if scores["urgent"] >= 0.6 else ("normal" if needs_reply else "low")
        return {
            "advisory_only": True,
            "suggested_category": best_cat if best_cat != "sensitive" else "financial",
            "needs_reply": needs_reply,
            "urgency": urgency,
            "confidence": round(best_conf, 4),
            "scores": scores,
        }

    def train_examples(self, examples: list[dict[str, Any]], epochs: int = 12, lr: float = 0.08) -> dict[str, Any]:
        """Train locally via binary cross-entropy backprop on owner feedback pairs."""
        if not examples:
            return {"ok": True, "loss": 0.0, "step_count": self.step_count, "trained_samples": self.trained_samples}

        last_loss = 0.0
        for _ in range(max(1, min(epochs, 100))):
            epoch_loss = 0.0
            for item in examples:
                x = extract_triage_features(item["message"]) if "message" in item else list(item["features"])
                target_map = item.get("labels") or {}
                y = [1.0 if target_map.get(lbl) else 0.0 for lbl in TRIAGE_OUTPUT_LABELS]

                h, out = self._forward(x)
                d_out = [out[k] - y[k] for k in range(len(TRIAGE_OUTPUT_LABELS))]
                for k in range(len(TRIAGE_OUTPUT_LABELS)):
                    c = min(1.0 - 1e-6, max(1e-6, out[k]))
                    epoch_loss += -(y[k] * math.log(c) + (1.0 - y[k]) * math.log(1.0 - c))

                # Hidden deltas via tanh'(z) = 1 - h^2
                d_hid = []
                for j in range(TRIAGE_HIDDEN_DIM):
                    upstream = sum(self.w2[k][j] * d_out[k] for k in range(len(TRIAGE_OUTPUT_LABELS)))
                    d_hid.append(upstream * (1.0 - h[j] * h[j]))

                # Gradient step with tiny L2 decay
                l2 = 1e-4
                for k in range(len(TRIAGE_OUTPUT_LABELS)):
                    self.b2[k] -= lr * d_out[k]
                    for j in range(TRIAGE_HIDDEN_DIM):
                        self.w2[k][j] -= lr * (d_out[k] * h[j] + l2 * self.w2[k][j])

                for j in range(TRIAGE_HIDDEN_DIM):
                    self.b1[j] -= lr * d_hid[j]
                    for i in range(TRIAGE_INPUT_DIM):
                        self.w1[j][i] -= lr * (d_hid[j] * x[i] + l2 * self.w1[j][i])

                self.step_count += 1
            last_loss = epoch_loss / (len(examples) * len(TRIAGE_OUTPUT_LABELS))
        self.trained_samples = max(self.trained_samples, len(examples))
        return {
            "ok": True,
            "loss": round(last_loss, 5),
            "step_count": self.step_count,
            "trained_samples": self.trained_samples,
        }

    def to_state_dict(self) -> dict[str, Any]:
        return {
            "w1": self.w1,
            "b1": self.b1,
            "w2": self.w2,
            "b2": self.b2,
            "trained_samples": self.trained_samples,
            "step_count": self.step_count,
        }

    def to_neural_lab_json(self) -> dict[str, Any]:
        """Serialize into the exact SerializedNetwork schema used by HUD Neural Lab."""
        layers = self.layers
        total = sum(layers)
        biases = [0.0] * TRIAGE_INPUT_DIM + self.b1 + self.b2
        edges: list[dict[str, Any]] = []
        for j in range(TRIAGE_HIDDEN_DIM):
            for i in range(TRIAGE_INPUT_DIM):
                edges.append(
                    {
                        "srcLayer": 0,
                        "srcIdx": i,
                        "dstLayer": 1,
                        "dstIdx": j,
                        "weight": round(self.w1[j][i], 6),
                        "active": True,
                    }
                )
        for k in range(len(TRIAGE_OUTPUT_LABELS)):
            for j in range(TRIAGE_HIDDEN_DIM):
                edges.append(
                    {
                        "srcLayer": 1,
                        "srcIdx": j,
                        "dstLayer": 2,
                        "dstIdx": k,
                        "weight": round(self.w2[k][j], 6),
                        "active": True,
                    }
                )

        return {
            "version": 1,
            "seed": self.seed,
            "layers": layers,
            "params": {
                "learningRate": 0.04,
                "optimizer": "adam",
                "loss": "cross_entropy",
                "activation": "tanh",
                "outputActivation": "sigmoid",
                "l2": 0.0001,
                "batchSize": 16,
            },
            "stepCount": self.step_count,
            "biases": [round(v, 6) for v in biases],
            "nodeDeleted": [False] * total,
            "edges": edges,
        }
