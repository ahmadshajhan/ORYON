"""ORYON Tool Registry & Tiered Permission Gate."""

from __future__ import annotations

import inspect
import uuid
from dataclasses import dataclass
from typing import Any, Callable, get_type_hints

from core.memory import OryonMemory
from core.state import OryonStateMachine, PendingConfirmation


# Risk Tiers (Section 5.5):
# 0 = Read-only (auto-run)
# 1 = Reversible UI/system action (auto-run)
# 2 = Outbound / irreversible (requires HUD + voice confirmation)
# 3 = Forbidden forever (never executed)
TIER_READ_ONLY = 0
TIER_REVERSIBLE = 1
TIER_CONFIRM = 2
TIER_FORBIDDEN = 3


@dataclass
class ToolSpec:
    name: str
    description: str
    tier: int
    fn: Callable[..., Any]
    parameters_schema: dict[str, Any]


_TYPE_MAP = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    list: "array",
    dict: "object",
}


def _python_type_to_json(tp: Any) -> str:
    origin = getattr(tp, "__origin__", None)
    if origin in _TYPE_MAP:
        return _TYPE_MAP[origin]
    if tp in _TYPE_MAP:
        return _TYPE_MAP[tp]
    return "string"


def _build_schema(fn: Callable[..., Any]) -> dict[str, Any]:
    sig = inspect.signature(fn)
    try:
        hints = get_type_hints(fn)
    except Exception:
        hints = {}
    props: dict[str, Any] = {}
    required: list[str] = []
    for pname, param in sig.parameters.items():
        if pname in ("self", "ctx"):
            continue
        tp = hints.get(pname, str)
        jtype = _python_type_to_json(tp)
        prop: dict[str, Any] = {"type": jtype}
        if jtype == "array":
            prop["items"] = {"type": "number"}
        props[pname] = prop
        if param.default is inspect.Parameter.empty:
            required.append(pname)
    return {"type": "object", "properties": props, "required": required}


class ToolRegistry:
    """Decorator-based tool registry with OpenAI/Ollama schema export & safety gate."""

    def __init__(self, memory: OryonMemory, state_machine: OryonStateMachine) -> None:
        self.memory = memory
        self.state = state_machine
        self.tools: dict[str, ToolSpec] = {}

    def register(self, name: str | None = None, tier: int = TIER_READ_ONLY, description: str = ""):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            tname = name or fn.__name__
            desc = description or (inspect.getdoc(fn) or tname)
            schema = _build_schema(fn)
            self.tools[tname] = ToolSpec(
                name=tname,
                description=desc,
                tier=tier,
                fn=fn,
                parameters_schema=schema,
            )
            return fn

        return decorator

    def ollama_tools(self) -> list[dict[str, Any]]:
        """Return tool definitions formatted for Ollama / OpenAI function calling."""
        return [
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.parameters_schema,
                },
            }
            for spec in self.tools.values()
            if spec.tier < TIER_FORBIDDEN
        ]

    async def execute(
        self,
        name: str,
        args: dict[str, Any] | None = None,
        confirm_timeout: float = 30.0,
    ) -> dict[str, Any]:
        args = args or {}
        spec = self.tools.get(name)
        if spec is None:
            self.memory.log_audit(TIER_FORBIDDEN, name, args, "error", "Unknown tool")
            return {"ok": False, "error": f"Unknown tool: {name}"}

        if spec.tier >= TIER_FORBIDDEN:
            self.memory.log_audit(spec.tier, name, args, "blocked", "Tier 3 forbidden")
            return {"ok": False, "blocked": True, "error": "This action is forbidden by Tier 3 safety policy."}

        if spec.tier == TIER_CONFIRM:
            action_id = f"act_{uuid.uuid4().hex[:8]}"
            summary = f"{name}({', '.join(f'{k}={v!r}' for k, v in args.items())})"
            pending = PendingConfirmation(
                action_id=action_id,
                tool_name=name,
                tier=spec.tier,
                summary=summary,
                args=args,
            )
            self.state.pending_confirmations[action_id] = pending
            await self.state.broadcast(
                "tier2_confirm",
                {
                    "action_id": action_id,
                    "tool_name": name,
                    "args": args,
                    "summary": summary,
                },
            )
            try:
                import asyncio

                await asyncio.wait_for(pending.event.wait(), timeout=confirm_timeout)
            except TimeoutError:
                pending.approved = False
            finally:
                self.state.pending_confirmations.pop(action_id, None)

            if not pending.approved:
                self.memory.log_audit(spec.tier, name, args, "rejected", "User declined or timed out")
                return {
                    "ok": False,
                    "requires_confirmation": True,
                    "confirmed": False,
                    "summary": summary,
                    "message": "Action cancelled because confirmation was not granted.",
                }

        try:
            res = spec.fn(**args)
            if inspect.isawaitable(res):
                res = await res
            status = "confirmed" if spec.tier == TIER_CONFIRM else "executed"
            self.memory.log_audit(spec.tier, name, args, status, str(res)[:500])
            return {"ok": True, "data": res}
        except Exception as exc:
            self.memory.log_audit(spec.tier, name, args, "error", str(exc))
            return {"ok": False, "error": str(exc)}
