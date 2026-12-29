"""Register all ORYON tools (Windows PC automation, HUD, Math Lab, Time/Battery/Weather)."""

from __future__ import annotations

import asyncio
import datetime
import time
from typing import Any

from core.memory import OryonMemory
from core.state import OryonStateMachine
from core.world_engine import get_world_engine
from mathlab.engine import analyze_vectors, calculus_op, matrix_op, sample_function, solve_equation
from tools.registry import (
    TIER_CONFIRM,
    TIER_FORBIDDEN,
    TIER_READ_ONLY,
    TIER_REVERSIBLE,
    ToolRegistry,
)
from tools.system_tools import (
    capture_screenshot,
    fetch_weather,
    get_system_telemetry,
    read_clipboard_safe,
    search_user_files,
    send_media_key,
    set_screen_brightness,
)
from tools.web_media import (
    open_url_safe,
    search_web_ddg,
    whatsapp_open_desktop,
    whatsapp_send_via_desktop,
    youtube_search_or_play,
)
from tools.windows_apps import (
    apply_window_layout,
    close_app_by_name,
    focus_window_by_title,
    launch_target,
    resolve_app_target,
)


def register_all_tools(
    registry: ToolRegistry,
    memory: OryonMemory,
    state: OryonStateMachine,
    speak_callback: Any = None,
) -> None:
    """Attach all built-in ORYON tools to the registry."""

    @registry.register("system_info", tier=TIER_READ_ONLY)
    def system_info() -> dict[str, Any]:
        """Get local time, date, battery percentage, charging status, CPU, RAM, and GPU VRAM telemetry."""
        return get_system_telemetry()

    @registry.register("weather", tier=TIER_READ_ONLY)
    def weather(city: str = "Kochi") -> dict[str, Any]:
        """Get current weather temperature, humidity, and wind for a city using Open-Meteo."""
        return fetch_weather(city)

    @registry.register("file_search", tier=TIER_READ_ONLY)
    def file_search(query: str, max_results: int = 10) -> list[dict[str, Any]]:
        """Search files by name across Desktop, Documents, Downloads, and ORYON workspace."""
        return search_user_files(query, max_results=max_results)

    @registry.register("screenshot", tier=TIER_READ_ONLY)
    async def screenshot() -> dict[str, Any]:
        """Capture a desktop screenshot and return its file path."""
        res = capture_screenshot()
        await state.broadcast("hud_event", {"kind": "screenshot", **res})
        return res

    @registry.register("read_clipboard", tier=TIER_READ_ONLY)
    def read_clipboard() -> dict[str, Any]:
        """Read current clipboard text as untrusted data."""
        return read_clipboard_safe()

    @registry.register("web_search", tier=TIER_READ_ONLY)
    def web_search(query: str, max_results: int = 5) -> dict[str, Any]:
        """Search the web and return summarized search snippets as untrusted data."""
        return search_web_ddg(query, max_results=max_results)

    @registry.register("open_app", tier=TIER_REVERSIBLE)
    async def open_app(app_name: str) -> dict[str, Any]:
        """Open a desktop application, game, web portal (YouTube/Gmail/WhatsApp), or shortcut."""
        resolved = resolve_app_target(app_name, memory)
        name_low = resolved["name"].lower()
        portal = "center"
        if "youtube" in name_low:
            portal = "youtube"
        elif "mail" in name_low or "gmail" in name_low:
            portal = "mail"
        elif "whatsapp" in name_low:
            portal = "whatsapp"
        elif resolved.get("kind") == "steam_game" or any(g in name_low for g in ("game", "steam", "epic")):
            portal = "games"
        w_state = get_world_engine().set_portal(portal)
        await state.broadcast("character_action", {"action": "launch_portal", "portal": portal, "label": resolved["name"], "world": w_state})
        launch_res = launch_target(resolved["target"], focus_hint=resolved["name"])
        return {"opened": resolved["name"], "target": resolved["target"], "kind": resolved["kind"], "portal": portal, **launch_res}

    @registry.register("close_app", tier=TIER_REVERSIBLE)
    def close_app(app_name: str) -> dict[str, Any]:
        """Close a running Windows application (never closes ORYON HUD)."""
        return close_app_by_name(app_name)

    @registry.register("focus_window", tier=TIER_REVERSIBLE)
    def focus_window(title: str) -> dict[str, Any]:
        """Focus a desktop window by title (excluding ORYON HUD)."""
        return focus_window_by_title(title)

    @registry.register("window_layout", tier=TIER_REVERSIBLE)
    def window_layout(title: str, layout: str = "maximize") -> dict[str, Any]:
        """Arrange a window: left, right, maximize, minimize, or restore."""
        return apply_window_layout(title, layout)

    @registry.register("open_url", tier=TIER_REVERSIBLE)
    def open_url(url: str) -> dict[str, Any]:
        """Open an HTTP/HTTPS URL in the default browser."""
        return open_url_safe(url)

    @registry.register("youtube_search_play", tier=TIER_REVERSIBLE)
    async def youtube_search_play(query: str, play_first: bool = True) -> dict[str, Any]:
        """Search YouTube for a query and play the first video result or open search page."""
        w_state = get_world_engine().set_portal("youtube")
        await state.broadcast("character_action", {"action": "launch_portal", "portal": "youtube", "label": f"YouTube: {query}", "world": w_state})
        return youtube_search_or_play(query, play_first=play_first)

    @registry.register("media_control", tier=TIER_REVERSIBLE)
    def media_control(action: str, steps: int = 2) -> dict[str, Any]:
        """Control media & volume: play, pause, next, prev, stop, mute, volume_up, volume_down."""
        return send_media_key(action, steps=steps)

    @registry.register("set_brightness", tier=TIER_REVERSIBLE)
    def set_brightness(percent: int) -> dict[str, Any]:
        """Set laptop display brightness percentage (5 to 100)."""
        return set_screen_brightness(percent)

    @registry.register("whatsapp_open", tier=TIER_REVERSIBLE)
    async def whatsapp_open() -> dict[str, Any]:
        """Open WhatsApp Desktop application."""
        w_state = get_world_engine().set_portal("whatsapp")
        await state.broadcast("character_action", {"action": "launch_portal", "portal": "whatsapp", "label": "WhatsApp", "world": w_state})
        return whatsapp_open_desktop()

    @registry.register("whatsapp_send_message", tier=TIER_CONFIRM)
    async def whatsapp_send_message(recipient: str, message: str) -> dict[str, Any]:
        """Send a WhatsApp message (Tier 2: requires explicit user confirmation)."""
        w_state = get_world_engine().set_portal("whatsapp")
        await state.broadcast("character_action", {"action": "launch_portal", "portal": "whatsapp", "label": f"WhatsApp -> {recipient}", "world": w_state})
        return whatsapp_send_via_desktop(recipient, message)

    @registry.register("file_open", tier=TIER_REVERSIBLE)
    def file_open(path: str) -> dict[str, Any]:
        """Open a non-executable document, image, or folder by path."""
        import os
        from pathlib import Path
        from core.platform import is_windows, open_uri_or_path

        p = Path(path)
        if not p.exists():
            return {"status": "failed", "error": f"Path not found: {path}"}
        if p.suffix.lower() in {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".msi", ".sh", ".appimage", ".run", ".desktop"}:
            return {"status": "failed", "error": "Executable files require manual launch."}
        if not is_windows() and p.is_file() and os.access(p, os.X_OK):
            return {"status": "failed", "error": "Executable file bit set; manual launch required."}
        return {"opened": str(p), **open_uri_or_path(str(p))}

    @registry.register("set_timer", tier=TIER_REVERSIBLE)
    async def set_timer(seconds: int, label: str = "Timer") -> dict[str, Any]:
        """Set a countdown timer in seconds with HUD animation and voice alert."""
        secs = max(1, int(seconds))
        due = time.time() + secs
        rid = memory.add_reminder(f"Timer: {label}", due_at=due, language=state.language_override)
        await state.broadcast("timer_started", {"id": rid, "label": label, "seconds": secs, "due_at": due})

        async def _wait_and_fire() -> None:
            await asyncio.sleep(secs)
            memory.update_reminder_status(rid, "triggered")
            await state.broadcast("alert", {"level": "info", "title": "Timer Complete", "message": f"{label} ({secs}s) finished!"})
            if speak_callback:
                await speak_callback(f"Timer finished: {label}")

        asyncio.create_task(_wait_and_fire())
        return {"timer_id": rid, "label": label, "seconds": secs}

    @registry.register("set_reminder", tier=TIER_REVERSIBLE)
    async def set_reminder(title: str, minutes_from_now: float = 5.0) -> dict[str, Any]:
        """Schedule a reminder stored in local SQLite memory."""
        due = time.time() + max(0.1, float(minutes_from_now)) * 60.0
        rid = memory.add_reminder(title, due_at=due, language=state.language_override)
        await state.broadcast("reminders_updated", {"reminders": memory.list_reminders("pending")})
        due_str = datetime.datetime.fromtimestamp(due).strftime("%I:%M %p")
        return {"reminder_id": rid, "title": title, "due_at_local": due_str}

    # ---- HUD Tools ----
    @registry.register("hud_show", tier=TIER_REVERSIBLE)
    async def hud_show(scene: str, target: str = "") -> dict[str, Any]:
        """Switch HUD scene: world (Christmas snow village + space sky) | core | earth | solar | model | math | neural | mail | telemetry | harness | alerts."""
        sc = scene.lower().strip()
        if sc in ("space", "sky", "cosmos", "universe"):
            sc = "world"
            target = "space"
        elif target and any(p in target.lower() for p in ("mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "solar")):
            sc = "solar"
        if sc in ("solar", "earth") or target == "space":
            w_state = get_world_engine().set_portal("space")
            await state.broadcast("character_action", {"action": "fly_space", "portal": "space", "label": "Space Flight", "world": w_state})
        elif sc == "world":
            w_state = get_world_engine().set_portal("center")
            await state.broadcast("character_action", {"action": "village_home", "portal": "center", "label": "Winter Village", "world": w_state})
        state.active_scene = sc
        await state.broadcast("hud_scene", {"scene": sc, "target": target})
        return {"scene": sc, "target": target}

    @registry.register("hud_theme", tier=TIER_REVERSIBLE)
    async def hud_theme(theme: str = "FROST") -> dict[str, Any]:
        """Switch HUD color theme: FROST | POLAR_NIGHT | FORGE | VIRIDIAN | CRIMSON | CONTRAST."""
        th = theme.upper().strip()
        if th not in ("FROST", "POLAR_NIGHT", "FORGE", "VIRIDIAN", "CRIMSON", "CONTRAST"):
            th = "FROST"
        state.active_theme = th
        memory.set_pref("theme", th)
        await state.broadcast("hud_theme", {"theme": th})
        return {"theme": th}

    @registry.register("hud_privacy", tier=TIER_REVERSIBLE)
    async def hud_privacy(enabled: bool = True) -> dict[str, Any]:
        """Toggle Privacy Screen mode to blur sender names, subjects, and messages for screen sharing."""
        state.privacy_screen = bool(enabled)
        await state.broadcast("privacy_screen", {"enabled": state.privacy_screen})
        return {"privacy_screen": state.privacy_screen}

    # ---- Math Lab Tools ----
    @registry.register("math_solve", tier=TIER_READ_ONLY)
    async def math_solve(equation: str, variable: str = "x") -> dict[str, Any]:
        """Solve an algebraic equation symbolically with SymPy and display KaTeX on the HUD."""
        res = solve_equation(equation, variable=variable)
        state.active_scene = "math"
        await state.broadcast("math_result", {"kind": "equation", **res})
        return res

    @registry.register("math_calculus", tier=TIER_READ_ONLY)
    async def math_calculus(
        expression: str,
        operation: str = "diff",
        variable: str = "x",
        order: int = 1,
        lower: str = "",
        upper: str = "",
        point: str = "0",
    ) -> dict[str, Any]:
        """Run simplify, factor, diff, integrate, or limit using SymPy and render KaTeX on HUD."""
        res = calculus_op(
            expression,
            operation=operation,
            variable=variable,
            order=order,
            lower=lower or None,
            upper=upper or None,
            point=point,
        )
        state.active_scene = "math"
        await state.broadcast("math_result", {"kind": "calculus", **res})
        return res

    @registry.register("math_matrix", tier=TIER_READ_ONLY)
    async def math_matrix(
        matrix_a: list[list[float]],
        operation: str = "det",
        matrix_b: list[list[float]] | None = None,
    ) -> dict[str, Any]:
        """Compute matrix determinant, inverse, RREF, eigenvalues, or product."""
        res = matrix_op(matrix_a, operation=operation, matrix_b=matrix_b)
        state.active_scene = "math"
        await state.broadcast("math_result", {"kind": "matrix", **res})
        return res

    @registry.register("plot_vectors", tier=TIER_READ_ONLY)
    async def plot_vectors(v1: list[float], v2: list[float] | None = None) -> dict[str, Any]:
        """Compute dot product, cross product, angle, projection and plot 3D vectors on HUD."""
        res = analyze_vectors(v1, v2)
        state.active_scene = "math"
        await state.broadcast("math_result", {"kind": "vectors", **res})
        return res

    @registry.register("plot_function", tier=TIER_READ_ONLY)
    async def plot_function(
        expression: str,
        mode: str = "2d",
        x_min: float = -5.0,
        x_max: float = 5.0,
        y_min: float = -5.0,
        y_max: float = 5.0,
    ) -> dict[str, Any]:
        """Plot a 2D curve y=f(x) or 3D surface z=f(x,y) in the HUD Math Lab."""
        res = sample_function(expression, mode=mode, x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max)
        state.active_scene = "math"
        await state.broadcast("math_result", {"kind": "plot", **res})
        return res

    # ---- Tier 2 destructive example & Tier 3 forbidden sentinel ----
    @registry.register("delete_file", tier=TIER_CONFIRM)
    def delete_file(path: str) -> dict[str, Any]:
        """Delete a file (Tier 2: requires explicit HUD & voice confirmation)."""
        from pathlib import Path

        p = Path(path)
        if not p.exists() or not p.is_file():
            return {"error": f"File not found: {path}"}
        p.unlink()
        return {"deleted": str(p)}

    @registry.register("shell_exec", tier=TIER_FORBIDDEN)
    def shell_exec(command: str) -> dict[str, Any]:
        """Blocked by Tier 3 safety policy."""
        return {"error": "Forbidden"}

    # ---- Phase 13 Power Actions: In-tab YouTube, Google, ChatGPT, Wallpaper DL, Video/Image DL, System Settings ----
    from tools.power_actions import (
        apply_system_setting,
        chatgpt_ask_open,
        download_image,
        download_video,
        google_search_open,
        youtube_in_tab_control,
    )

    @registry.register("youtube_in_tab", tier=TIER_REVERSIBLE)
    def youtube_in_tab(action: str = "next") -> dict[str, Any]:
        """Control the currently open YouTube tab (next, prev, pause, play, mute, fullscreen, forward, rewind)."""
        return youtube_in_tab_control(action)

    @registry.register("google_search", tier=TIER_REVERSIBLE)
    def google_search(query: str) -> dict[str, Any]:
        """Open live Google Search results in the browser."""
        return google_search_open(query)

    @registry.register("chatgpt_ask", tier=TIER_REVERSIBLE)
    def chatgpt_ask(query: str) -> dict[str, Any]:
        """Open ChatGPT pre-filled with the user's question."""
        return chatgpt_ask_open(query)

    @registry.register("download_wallpaper", tier=TIER_REVERSIBLE)
    def download_wallpaper(query: str = "mountain sunset landscape") -> dict[str, Any]:
        """Download a crisp HD photo from Wikimedia Commons and apply it as Windows desktop wallpaper."""
        return download_image(query, apply_wallpaper=True)

    @registry.register("download_image", tier=TIER_REVERSIBLE)
    def download_image_tool(query: str) -> dict[str, Any]:
        """Download an HD image from Wikimedia Commons to Downloads/ORYON_Downloads."""
        return download_image(query, apply_wallpaper=False)

    @registry.register("download_video", tier=TIER_REVERSIBLE)
    def download_video_tool(url_or_query: str) -> dict[str, Any]:
        """Download a video via yt-dlp to Downloads/ORYON_Downloads."""
        return download_video(url_or_query)

    @registry.register("system_setting", tier=TIER_REVERSIBLE)
    def system_setting(setting: str, value: str = "") -> dict[str, Any]:
        """Change safe Windows system settings (dark_mode, light_mode, minimize_all, lock_screen, ms-settings pages)."""
        return apply_system_setting(setting, value)

    # ---- Phase 14 Power Actions: Time, FFmpeg Screen Record, Shorts Scroll, YT Nth, Person Deep Search, Game Play ----
    from tools.power_actions import (
        game_play_control as _game_play_control,
        person_deep_search as _person_deep_search,
        screen_record_control as _screen_record_control,
        tell_current_time as _tell_current_time,
        youtube_select_nth_or_title as _youtube_select_nth,
        youtube_shorts_scroll as _youtube_shorts_scroll,
    )

    @registry.register("tell_time", tier=TIER_READ_ONLY)
    def tell_time() -> dict[str, Any]:
        """Return accurate current local time and date in English and Malayalam."""
        return _tell_current_time()

    @registry.register("screen_record", tier=TIER_REVERSIBLE)
    def screen_record(action: str = "start", max_duration_s: int = 1800) -> dict[str, Any]:
        """Start, stop, or check status of desktop MP4 screen recording via FFmpeg gdigrab."""
        return _screen_record_control(action=action, max_duration_s=max_duration_s)

    @registry.register("youtube_shorts_scroll", tier=TIER_REVERSIBLE)
    def youtube_shorts_scroll(direction: str = "next", count: int = 1) -> dict[str, Any]:
        """Scroll YouTube Shorts to the next/previous Short inside the currently open tab."""
        return _youtube_shorts_scroll(direction=direction, count=count)

    @registry.register("youtube_select_nth", tier=TIER_REVERSIBLE)
    def youtube_select_nth(index: int = 1, title_query: str = "") -> dict[str, Any]:
        """Click the 1st/2nd/Nth or title-matched video visible on the currently open YouTube page."""
        return _youtube_select_nth(index=index, title_query=title_query)

    @registry.register("person_deep_search", tier=TIER_READ_ONLY)
    def person_deep_search(name: str, open_results: bool = False) -> dict[str, Any]:
        """Fetch Wikipedia summary, web snippets, and YouTube channel search link for a person/entity."""
        return _person_deep_search(name=name, open_results=open_results)

    @registry.register("game_play_control", tier=TIER_REVERSIBLE)
    def game_play_control(game_name: str = "", keys: list[str] | None = None, hold_ms: int = 240) -> dict[str, Any]:
        """Focus/launch a safe Windows game and send bounded keyboard movement inputs."""
        return _game_play_control(game_name=game_name, keys=keys, hold_ms=hold_ms)
