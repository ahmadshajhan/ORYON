"""Phase 5: Per-character tool allow-list policy.

Game NPCs may only call safe in-world game tools (movement, gestures, quests,
weather inspection, dialogue memory). Desktop, shell, filesystem, browser, and
email tools are reserved strictly for the assistant persona ("oryon" / "hero")
and still require explicit confirmation IDs for sensitive actions.
"""

from __future__ import annotations

from dataclasses import dataclass

GAME_SAFE_TOOLS: frozenset[str] = frozenset({
    "move_to",
    "play_gesture",
    "face_target",
    "update_quest",
    "inspect_weather",
    "recall_memory",
    "store_memory",
    "share_item",
    "open_dialogue",
    "read_world_status",
})

ASSISTANT_EXTRA_TOOLS: frozenset[str] = frozenset({
    "tell_time",
    "open_app",
    "open_url",
    "search_files",
    "youtube_search_play",
    "youtube_shorts_scroll",
    "youtube_select_nth",
    "youtube_in_tab",
    "person_deep_search",
    "game_play_control",
    "download_wallpaper",
    "download_video",
    "download_image",
    "chatgpt_ask",
    "google_search",
    "whatsapp_open",
    "system_setting",
    "media_control",
    "screen_record",
    "mail_list",
    "mail_draft",
    "mail_send",
    "mail_send_confirmed",
    "run_shell",
    "web_lookup",
    "take_note",
    "morning_digest",
})

PRIVILEGED_AGENTS: frozenset[str] = frozenset({"oryon", "assistant", "hero"})

# Explicit per-character caps (NPCs strictly inherit GAME_SAFE_TOOLS only).
CHARACTER_TOOL_ALLOWLIST: dict[str, frozenset[str]] = {
    "oryon": GAME_SAFE_TOOLS | ASSISTANT_EXTRA_TOOLS,
    "assistant": GAME_SAFE_TOOLS | ASSISTANT_EXTRA_TOOLS,
    "hero": GAME_SAFE_TOOLS | ASSISTANT_EXTRA_TOOLS,
    "puranadu_farmer": GAME_SAFE_TOOLS,
    "leela": GAME_SAFE_TOOLS,
    "bridge_engineer": GAME_SAFE_TOOLS,
    "officer_stan": GAME_SAFE_TOOLS,
    "camp_ranger": GAME_SAFE_TOOLS,
    "meadow_host": GAME_SAFE_TOOLS,
    "motel_clerk": GAME_SAFE_TOOLS,
    "snow_scout": GAME_SAFE_TOOLS,
    "harbor_captain": GAME_SAFE_TOOLS,
    "lioness": GAME_SAFE_TOOLS,
    "rabbit": GAME_SAFE_TOOLS,
    "robot": GAME_SAFE_TOOLS,
    "george": GAME_SAFE_TOOLS,
    "kai": GAME_SAFE_TOOLS,
    "maya": GAME_SAFE_TOOLS,
    "nyx": GAME_SAFE_TOOLS,
    "titan": GAME_SAFE_TOOLS,
    "shadow": GAME_SAFE_TOOLS,
    "sage": GAME_SAFE_TOOLS,
    "nova": GAME_SAFE_TOOLS,
}


@dataclass(frozen=True)
class ToolDecision:
    allowed: bool
    agent_id: str
    tool_name: str
    requires_confirmation: bool
    reason: str


CONFIRM_REQUIRED_TOOLS: frozenset[str] = frozenset({
    "mail_send",
    "mail_send_confirmed",
    "run_shell",
    "screen_record",
})


def allowed_tools_for(agent_id: str) -> frozenset[str]:
    key = (agent_id or "").strip().lower()
    return CHARACTER_TOOL_ALLOWLIST.get(key, GAME_SAFE_TOOLS)


def check_tool_permission(agent_id: str, tool_name: str) -> ToolDecision:
    aid = (agent_id or "").strip().lower() or "unknown"
    tn = (tool_name or "").strip().lower()
    allowed = allowed_tools_for(aid)
    if tn in allowed:
        needs_confirm = tn in CONFIRM_REQUIRED_TOOLS
        return ToolDecision(
            allowed=True,
            agent_id=aid,
            tool_name=tn,
            requires_confirmation=needs_confirm,
            reason="allowed_with_confirmation" if needs_confirm else "allowed",
        )
    if tn in ASSISTANT_EXTRA_TOOLS and aid not in PRIVILEGED_AGENTS:
        return ToolDecision(
            allowed=False,
            agent_id=aid,
            tool_name=tn,
            requires_confirmation=True,
            reason=f"denied: NPC '{aid}' is restricted to game-safe tools and cannot invoke '{tn}'.",
        )
    return ToolDecision(
        allowed=False,
        agent_id=aid,
        tool_name=tn,
        requires_confirmation=True,
        reason=f"denied: tool '{tn}' is not in allow-list for '{aid}'.",
    )
