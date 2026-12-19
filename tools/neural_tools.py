"""Voice & HUD tools for controlling and explaining ORYON Neural Lab."""

from __future__ import annotations

from typing import Any

from core.state import OryonStateMachine
from neural.engine_bridge import GROUNDED_EXPLAIN_SYSTEM_PROMPT, build_grounded_explain_prompt
from tools.registry import TIER_READ_ONLY, TIER_REVERSIBLE, ToolRegistry


def register_neural_tools(
    registry: ToolRegistry,
    state: OryonStateMachine,
    llm_client: Any = None,
) -> None:
    """Register voice & command tools for ORYON's interactive 3D Neural Lab."""

    @registry.register("neural_command", tier=TIER_REVERSIBLE)
    async def neural_command(
        action: str,
        layer_size: int = 8,
        activation: str = "",
        dataset: str = "",
        learning_rate: float = 0.0,
    ) -> dict[str, Any]:
        """Control the 3D Neural Lab scene (open, play, pause, step, reset, add_layer, remove_layer, set_dataset, set_activation, toggle_gradients, benchmark)."""
        act = action.strip().lower()
        if act == "open" or dataset or layer_size:
            state.active_scene = "neural"
            await state.broadcast("hud_scene", {"scene": "neural", "target": dataset})
        payload: dict[str, Any] = {
            "action": act,
            "layer_size": int(layer_size),
            "activation": activation.strip().lower(),
            "dataset": dataset.strip().lower(),
            "learning_rate": float(learning_rate),
        }
        await state.broadcast("neural_action", payload)
        return {"ok": True, **payload}

    @registry.register("neural_explain", tier=TIER_READ_ONLY)
    async def neural_explain(metrics_json: dict[str, Any] | None = None, language: str = "en") -> dict[str, Any]:
        """Explain live Neural Lab telemetry grounded strictly in current observed metrics."""
        if not metrics_json:
            return {"ok": False, "error": "No neural metrics supplied."}
        prompt = build_grounded_explain_prompt(metrics_json, language=language)
        if llm_client is not None:
            try:
                text = await llm_client.complete_isolated_no_tools(GROUNDED_EXPLAIN_SYSTEM_PROMPT, prompt)
                return {"ok": True, "explanation": text.strip()}
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
        return {"ok": True, "explanation": prompt}
