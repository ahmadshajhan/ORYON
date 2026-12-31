"""Phase 5 Real Windows Workflows (runtime StartApps discovery, Explorer copy, Wikipedia exact article,
YouTube full original video filter, best-link search, Copilot, Lenovo Vantage, winget confirm, VS Code run).
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import urllib.parse

logger = logging.getLogger(__name__)
import urllib.request
from pathlib import Path
from typing import Any

from core.platform import is_windows
from tools.automation_cpp import VK_RETURN, get_automation_bridge, log_automation_action


_START_APPS_CACHE: list[dict[str, str]] | None = None


def discover_start_apps(force_refresh: bool = False) -> list[dict[str, str]]:
    """Runtime discovery of ALL installed Windows & Microsoft Store apps via Get-StartApps."""
    global _START_APPS_CACHE
    if _START_APPS_CACHE is not None and not force_refresh:
        return _START_APPS_CACHE
    if not is_windows():
        return []
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
            capture_output=True,
            text=True,
            timeout=8,
            encoding="utf-8",
            errors="replace",
        )
        raw = (r.stdout or "").strip()
        if not raw:
            return []
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        _START_APPS_CACHE = [
            {"name": str(d.get("Name", "")).strip(), "app_id": str(d.get("AppID", "")).strip()}
            for d in data
            if d.get("Name") and d.get("AppID")
        ]
        return _START_APPS_CACHE
    except Exception:
        return []


def _find_direct_exe(app_query: str) -> str | None:
    """Find per-user or Program Files .exe directly (handles Electron apps like Antigravity reliably)."""
    q = re.sub(r"[^a-z0-9]", "", (app_query or "").lower())
    if not q:
        return None
    exe = shutil.which(app_query) or shutil.which(f"{app_query}.exe")
    if exe:
        return exe
    roots = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
    ]
    for r in roots:
        if not r.is_dir():
            continue
        try:
            for d in r.iterdir():
                if not d.is_dir():
                    continue
                if q in re.sub(r"[^a-z0-9]", "", d.name.lower()):
                    for cand in d.glob("*.exe"):
                        cn = re.sub(r"[^a-z0-9]", "", cand.stem.lower())
                        if "uninstall" in cn or "update" in cn:
                            continue
                        if cn == q or q in cn:
                            return str(cand)
        except Exception as exc:
            logger.debug("StartApp scan skipped: %s", exc)
            continue
    return None


def open_installed_app_runtime(app_name: str, dry_run: bool | None = None) -> dict[str, Any]:
    """Open or focus ANY installed desktop or Microsoft Store app (StartApps + direct .exe fallback)."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    q = (app_name or "").strip().lower()
    if not q:
        return {"ok": False, "status": "clarify", "error": "No app name provided."}

    direct_exe = _find_direct_exe(q)
    apps = discover_start_apps()
    exact = next((a for a in apps if a["name"].lower() == q), None)
    partial = exact or next((a for a in apps if q in a["name"].lower()), None)

    if not dr:
        # Focus already-running window first so apps like Antigravity jump straight to the foreground
        try:
            from tools.windows_apps import _bring_win32_foreground
            if _bring_win32_foreground(partial["name"] if partial else app_name):
                log_automation_action("open_app_runtime", {"app": app_name}, "focused", "Brought running window to front")
                return {"ok": True, "status": "focused", "name": partial["name"] if partial else app_name, "target": direct_exe or "", "dry_run": False}
        except Exception as exc:
            logger.debug("Foreground focus failed for %s: %s", app_name, exc)

    if not partial and not direct_exe:
        log_automation_action("open_app_runtime", {"app": app_name}, "not_installed", "Not found in StartApps/PATH/Programs", dry_run=dr)
        return {"ok": False, "status": "not_installed", "error": f"{app_name} is not installed on this laptop."}

    # Prefer direct executable launch when found (more reliable than shell:AppsFolder for Electron apps like Antigravity)
    if direct_exe:
        if not dr:
            subprocess.Popen([direct_exe], shell=False)
        log_automation_action("open_app_runtime", {"app": app_name, "exe": direct_exe}, "dry_run" if dr else "ok", dry_run=dr)
        return {"ok": True, "status": "launched", "name": partial["name"] if partial else app_name, "target": direct_exe, "dry_run": dr}

    assert partial is not None
    target_uri = f"shell:AppsFolder\\{partial['app_id']}"
    if not dr:
        try:
            os.startfile(target_uri)
        except OSError:
            subprocess.Popen(["explorer.exe", target_uri], shell=False)
    log_automation_action("open_app_runtime", {"app": app_name, "matched": partial["name"]}, "dry_run" if dr else "ok", dry_run=dr)
    return {"ok": True, "status": "launched", "name": partial["name"], "target": target_uri, "dry_run": dr}


def wikipedia_open_article(query: str, lang: str = "en", open_browser: bool = True, dry_run: bool | None = None) -> dict[str, Any]:
    """Resolve exact canonical Wikipedia article via OpenSearch API."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    host = "ml.wikipedia.org" if lang == "ml" else "en.wikipedia.org"
    api = f"https://{host}/w/api.php?" + urllib.parse.urlencode(
        {"action": "opensearch", "search": query, "limit": 1, "namespace": 0, "format": "json"}
    )
    req = urllib.request.Request(api, headers={"User-Agent": "ORYON/1.0 (desktop assistant)"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        titles = payload[1] if len(payload) > 1 else []
        urls = payload[3] if len(payload) > 3 else []
        if urls and titles:
            url = str(urls[0])
            title = str(titles[0])
            if open_browser and not dr:
                from tools.web_media import open_url_safe
                open_url_safe(url)
            log_automation_action("wikipedia_article", {"query": query, "url": url}, "dry_run" if dr else "ok", title, dry_run=dr)
            return {"ok": True, "title": title, "url": url, "exact": True, "dry_run": dr}
    except Exception as exc:
        err = str(exc)
    else:
        err = "No exact Wikipedia article found."
    fallback = f"https://{host}/wiki/Special:Search?search={urllib.parse.quote_plus(query)}"
    if open_browser and not dr:
        from tools.web_media import open_url_safe
        open_url_safe(fallback)
    return {"ok": False, "title": query, "url": fallback, "exact": False, "error": err, "dry_run": dr}


def choose_best_search_link(query: str, results: list[dict[str, str]]) -> dict[str, Any] | None:
    """Rank search results deterministically (avoid ads, prefer official/authoritative domains & term overlap)."""
    q_terms = {t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 2}
    best: tuple[float, dict[str, str], str] | None = None
    trusted = ("wikipedia.org", "docs.python.org", "developer.mozilla.org", "github.com", "microsoft.com", "learn.microsoft.com", "arxiv.org", "pytorch.org", ".gov", ".edu")
    for idx, r in enumerate(results or []):
        url = str(r.get("url", ""))
        title = str(r.get("title", ""))
        snip = str(r.get("snippet", ""))
        ul = url.lower()
        # Skip ad redirects / DuckDuckGo y.js ad clicks
        if "duckduckgo.com/y.js" in ul or "ad_provider=" in ul or "/ads/" in ul:
            continue
        score = max(0.0, 5.0 - idx * 0.6)
        reasons: list[str] = []
        hay = (title + " " + snip + " " + url).lower()
        overlap = sum(1 for t in q_terms if t in hay)
        if overlap:
            score += overlap * 2.0
            reasons.append(f"matches {overlap} query terms")
        if any(dom in ul for dom in trusted):
            score += 3.5
            reasons.append("authoritative documentation/reference domain")
        if idx == 0 and not reasons:
            reasons.append("top organic result")
        reason_str = ", ".join(reasons) or "highest ranked non-ad link"
        if best is None or score > best[0]:
            best = (score, r, reason_str)
    if best is None:
        return None
    return {"title": best[1].get("title", ""), "url": best[1].get("url", ""), "reason": best[2], "score": round(best[0], 2)}


def explorer_copy_file(
    source: str,
    destination: str,
    overwrite_approved: bool = False,
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Copy a file to destination directory/path with mandatory overwrite confirmation."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    src = Path(source)
    dst_raw = Path(destination)
    if not src.is_file():
        return {"ok": False, "error": f"Source file does not exist: {source}"}
    treat_as_dir = (
        dst_raw.is_dir()
        or str(destination).endswith(("\\", "/"))
        or (not dst_raw.exists() and dst_raw.suffix == "" and src.suffix != "")
    )
    dst = (dst_raw / src.name) if treat_as_dir else dst_raw
    if dst.exists() and not overwrite_approved:
        log_automation_action("explorer_copy", {"src": str(src), "dst": str(dst)}, "needs_confirm", "Overwrite confirmation required", tier=2, dry_run=dr)
        return {
            "ok": False,
            "requires_confirm": True,
            "reason": f"Destination '{dst.name}' already exists. Confirm overwrite before copying?",
            "destination": str(dst),
        }
    if dr:
        log_automation_action("explorer_copy", {"src": str(src), "dst": str(dst)}, "dry_run", "Skipped disk write", tier=2, dry_run=True)
        return {"ok": True, "dry_run": True, "source": str(src), "destination": str(dst)}
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    verified = dst.is_file() and dst.stat().st_size == src.stat().st_size
    log_automation_action("explorer_copy", {"src": str(src), "dst": str(dst)}, "ok" if verified else "failed", f"bytes={dst.stat().st_size}", tier=2)
    return {"ok": verified, "source": str(src), "destination": str(dst), "bytes": dst.stat().st_size}


def ask_copilot_workflow(question: str, dry_run: bool | None = None) -> dict[str, Any]:
    """Open Microsoft Copilot, focus window, type question & submit via C++ SendInput."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    opened = open_installed_app_runtime("copilot", dry_run=dr)
    if not opened.get("ok"):
        return opened
    if dr:
        log_automation_action("copilot_ask", {"question": question}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "question": question, "app": opened["name"]}
    import time
    time.sleep(2.0)
    bridge.reset_abort()
    bridge.focus_window("copilot")
    time.sleep(0.4)
    ok_type = bridge.type_text(question, delay_ms=10)
    ok_enter = bridge.send_hotkey(VK_RETURN)
    log_automation_action("copilot_ask", {"question": question}, "ok" if (ok_type["ok"] and ok_enter["ok"]) else "partial")
    return {"ok": bool(ok_type["ok"] and ok_enter["ok"]), "question": question, "app": opened["name"]}


def lenovo_vantage_scan_workflow(dry_run: bool | None = None) -> dict[str, Any]:
    """Open Lenovo Vantage and click Scan button via C++ Windows UI Automation (never fakes results)."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    opened = open_installed_app_runtime("lenovo vantage", dry_run=dr)
    if not opened.get("ok"):
        return opened
    if dr:
        log_automation_action("lenovo_vantage_scan", {}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "app": opened["name"], "note": "Dry-run skipped UIA Scan click."}
    import time
    time.sleep(2.6)
    bridge.reset_abort()
    for label in ("Hardware Scan", "Run a scan", "Scan", "Check for Updates"):
        res = bridge.click_element("Lenovo Vantage", label, control_type="button")
        if res.get("ok"):
            return {"ok": True, "clicked": label, "app": opened["name"], "note": "Scan triggered via Windows UI Automation."}
    return {
        "ok": False,
        "app": opened["name"],
        "error": "Opened Lenovo Vantage, but could not locate a clickable Scan button via UI Automation (may require manual click or admin prompt).",
    }


def winget_install_preview_or_run(app_name: str, confirmed: bool = False, dry_run: bool | None = None) -> dict[str, Any]:
    """Require explicit confirmation before installing any app via winget/Microsoft Store."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    clean = re.sub(r"[^A-Za-z0-9._\- ]+", "", app_name).strip()
    if not clean:
        return {"ok": False, "error": "Invalid app name."}
    cmd = ["winget", "install", "--name", clean, "--accept-source-agreements", "--accept-package-agreements"]
    if not confirmed:
        log_automation_action("store_install", {"app": clean}, "needs_confirm", "Requires user confirmation", tier=2, dry_run=dr)
        return {"ok": False, "requires_confirm": True, "command": " ".join(cmd), "app": clean}
    if dr:
        log_automation_action("store_install", {"app": clean}, "dry_run", "Skipped live winget install", tier=2, dry_run=True)
        return {"ok": True, "dry_run": True, "command": " ".join(cmd), "app": clean}
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    log_automation_action("store_install", {"app": clean}, "ok" if ok else "failed", (r.stdout or r.stderr)[-220:], tier=2)
    return {"ok": ok, "exit_code": r.returncode, "output": (r.stdout or r.stderr)[-600:]}


def vscode_create_folder_and_open(folder_path: str, dry_run: bool | None = None) -> dict[str, Any]:
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    p = Path(folder_path)
    if not p.is_absolute():
        p = Path.home() / "Documents" / "ORYON_Projects" / folder_path
    if dr:
        log_automation_action("vscode_create_folder", {"path": str(p)}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "folder": str(p)}
    p.mkdir(parents=True, exist_ok=True)
    code_bin = shutil.which("code") or shutil.which("code.cmd")
    opened = False
    if code_bin:
        subprocess.Popen([code_bin, str(p)], shell=False)
        opened = True
    log_automation_action("vscode_create_folder", {"path": str(p), "opened_vscode": opened}, "ok")
    return {"ok": True, "folder": str(p), "opened_vscode": opened}


def vscode_write_and_run_python(
    folder_path: str,
    filename: str,
    code: str,
    overwrite_approved: bool = False,
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Save Python file, optionally open in VS Code, run with timeout, and report real stdout/stderr/exit_code."""
    bridge = get_automation_bridge()
    dr = bridge.is_dry_run(dry_run)
    p = Path(folder_path)
    if not p.is_absolute():
        p = Path.home() / "Documents" / "ORYON_Projects" / folder_path
    target = p / (filename if filename.endswith(".py") else f"{filename}.py")
    if target.exists() and not overwrite_approved:
        return {"ok": False, "requires_confirm": True, "file": str(target), "reason": f"{target.name} already exists. Confirm overwrite?"}
    if dr:
        log_automation_action("vscode_write_run", {"file": str(target)}, "dry_run", dry_run=True)
        return {"ok": True, "dry_run": True, "file": str(target)}
    p.mkdir(parents=True, exist_ok=True)
    target.write_text(code, encoding="utf-8")
    code_bin = shutil.which("code") or shutil.which("code.cmd")
    if code_bin:
        subprocess.Popen([code_bin, str(target)], shell=False)
    py_exe = str(Path(r"C:\Assistant\.venvs\core\Scripts\python.exe"))
    if not Path(py_exe).is_file():
        py_exe = shutil.which("python") or "python"
    r = subprocess.run([py_exe, str(target)], capture_output=True, text=True, timeout=20, cwd=str(p), encoding="utf-8", errors="replace")
    log_automation_action("vscode_write_run", {"file": str(target)}, "ok" if r.returncode == 0 else "error", f"rc={r.returncode}")
    return {
        "ok": r.returncode == 0,
        "file": str(target),
        "exit_code": r.returncode,
        "stdout": (r.stdout or "").strip(),
        "stderr": (r.stderr or "").strip(),
    }
