"""Cross-platform OS detection, desktop URIs, Secret Service keyring, and notifications."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


SECRET_SERVICE_NAME = "oryon-assistant"


def is_windows() -> bool:
    return sys.platform == "win32"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def venv_python(root_dir: Path, venv_name: str) -> Path:
    """Return platform-appropriate python executable inside .venvs/<venv_name>."""
    if is_windows():
        return root_dir / ".venvs" / venv_name / "Scripts" / "python.exe"
    return root_dir / ".venvs" / venv_name / "bin" / "python"


def find_binary(name: str) -> str | None:
    """Locate an executable cross-platform via PATH first, then known OS install dirs."""
    found = shutil.which(name)
    if found:
        return found
    if is_windows():
        if name == "ollama":
            cand = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
            if cand.exists():
                return str(cand)
        elif name == "ffmpeg":
            local_ff = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "FFmpeg"
            if local_ff.exists():
                hits = list(local_ff.rglob("ffmpeg.exe"))
                if hits:
                    return str(hits[0])
    else:
        for candidate in (f"/usr/bin/{name}", f"/usr/local/bin/{name}", f"/snap/bin/{name}"):
            if Path(candidate).exists():
                return candidate
    return None


def _read_os_release() -> dict[str, str]:
    p = Path("/etc/os-release")
    if not p.exists():
        return {}
    out: dict[str, str] = {}
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def detect_audio_server() -> str:
    """Detect active Linux audio server (PipeWire vs PulseAudio) or Windows audio."""
    if is_windows():
        return "wasapi"
    if shutil.which("pw-cli") or shutil.which("wpctl"):
        try:
            r = subprocess.run(["wpctl", "status"], capture_output=True, text=True, timeout=2)
            if r.returncode == 0 and r.stdout.strip():
                return "pipewire"
        except Exception as exc:
            logger.debug("PipeWire probe failed: %s", exc)
    if shutil.which("pactl"):
        try:
            r = subprocess.run(["pactl", "info"], capture_output=True, text=True, timeout=2)
            if r.returncode == 0:
                if "PipeWire" in r.stdout:
                    return "pipewire"
                if "PulseAudio" in r.stdout:
                    return "pulseaudio"
        except Exception as exc:
            logger.debug("PulseAudio probe failed: %s", exc)
    return "alsa"


def get_platform_info() -> dict[str, Any]:
    """Return structured OS, distro, desktop environment, display server, and audio stack."""
    if is_windows():
        return {
            "os": "windows",
            "distro": f"Windows {platform.release()}",
            "kernel": platform.version(),
            "arch": platform.machine(),
            "desktop": "windows-explorer",
            "session_type": "windows",
            "audio_server": "wasapi",
        }
    os_rel = _read_os_release()
    sess = (os.environ.get("XDG_SESSION_TYPE") or "").strip().lower()
    if not sess:
        sess = "wayland" if os.environ.get("WAYLAND_DISPLAY") else ("x11" if os.environ.get("DISPLAY") else "headless")
    return {
        "os": "linux" if is_linux() else sys.platform,
        "distro": os_rel.get("PRETTY_NAME") or os_rel.get("NAME") or platform.platform(),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP", "unknown"),
        "session_type": sess,
        "audio_server": detect_audio_server(),
        "wayland_display": os.environ.get("WAYLAND_DISPLAY", ""),
        "display": os.environ.get("DISPLAY", ""),
    }


def _fallback_secrets_path() -> Path:
    cfg_dir = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "oryon"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    if not is_windows():
        try:
            os.chmod(cfg_dir, 0o700)
        except OSError:
            pass
    return cfg_dir / "secrets.enc.json"


def _derive_local_key() -> bytes:
    seed = f"{platform.node()}:{os.environ.get('USER') or os.environ.get('USERNAME') or 'oryon'}".encode("utf-8")
    return base64.urlsafe_b64encode(hashlib.sha256(seed).digest())


def _xor_obfuscate(data: bytes, key: bytes) -> str:
    raw = bytes(b ^ key[i % len(key)] for i, b in enumerate(data))
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _xor_deobfuscate(token: str, key: bytes) -> bytes:
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))


def _write_fallback_secret(name: str, value: str | None) -> None:
    path = _fallback_secrets_path()
    store: dict[str, str] = {}
    if path.exists():
        try:
            store = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            store = {}
    key = _derive_local_key()
    if value is None:
        store.pop(name, None)
    else:
        try:
            from cryptography.fernet import Fernet  # type: ignore

            tok = Fernet(key).encrypt(value.encode("utf-8")).decode("ascii")
            store[name] = f"fernet:{tok}"
        except Exception:
            store[name] = f"obf:{_xor_obfuscate(value.encode('utf-8'), key)}"
    path.write_text(json.dumps(store, indent=2), encoding="utf-8")
    if not is_windows():
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def _read_fallback_secret(name: str) -> str | None:
    path = _fallback_secrets_path()
    if not path.exists():
        return None
    try:
        store = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    raw = store.get(name)
    if not isinstance(raw, str):
        return None
    key = _derive_local_key()
    try:
        if raw.startswith("fernet:"):
            from cryptography.fernet import Fernet  # type: ignore

            return Fernet(key).decrypt(raw[7:].encode("ascii")).decode("utf-8")
        if raw.startswith("obf:"):
            return _xor_deobfuscate(raw[4:], key).decode("utf-8")
    except Exception:
        return None
    return None


def get_secret(name: str, env_var: str | None = None, check_windows_registry: bool = False) -> str | None:
    """Retrieve a secret via env var -> Secret Service keyring -> Windows registry -> chmod 600 file."""
    if env_var:
        val = os.environ.get(env_var)
        if val and val.strip():
            return val.strip()

    try:
        import keyring  # type: ignore

        val = keyring.get_password(SECRET_SERVICE_NAME, name)
        if val and val.strip():
            return val.strip()
    except Exception as exc:
        logger.debug("Keyring lookup failed for %s: %s", name, exc)

    if check_windows_registry and is_windows():
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
                val, _ = winreg.QueryValueEx(key, env_var or name)
                if isinstance(val, str) and val.strip():
                    return val.strip()
        except OSError:
            pass

    return _read_fallback_secret(name)


def set_secret(name: str, value: str) -> str:
    """Store a secret in Secret Service keyring, falling back to chmod 600 encrypted file."""
    try:
        import keyring  # type: ignore

        keyring.set_password(SECRET_SERVICE_NAME, name, value)
        return "keyring"
    except Exception:
        _write_fallback_secret(name, value)
        return "encrypted_file_600"


def delete_secret(name: str) -> None:
    try:
        import keyring  # type: ignore

        keyring.delete_password(SECRET_SERVICE_NAME, name)
    except Exception as exc:
        logger.debug("Keyring delete failed for %s: %s", name, exc)
    _write_fallback_secret(name, None)


def open_uri_or_path(target: str) -> dict[str, Any]:
    """Open a file path, folder, or URI cleanly on Linux or Windows with truthful status."""
    if is_windows():
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            return {"status": "done", "target": target, "backend": "os.startfile"}
        except Exception as exc:
            return {"status": "failed", "target": target, "error": str(exc)}

    for tool in ("gio", "xdg-open"):
        exe = shutil.which(tool)
        if not exe:
            continue
        cmd = [exe, "open", target] if tool == "gio" else [exe, target]
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
            try:
                rc = proc.wait(timeout=0.6)
                if rc == 0:
                    return {"status": "done", "target": target, "backend": tool}
                err = (proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else "").strip()
                return {"status": "failed", "target": target, "backend": tool, "error": err or f"exit {rc}"}
            except subprocess.TimeoutExpired:
                return {"status": "unverified", "target": target, "backend": tool, "note": "spawned async handler"}
        except Exception as exc:
            logger.debug("Desktop open handler %s failed: %s", tool, exc)
            continue

    if target.startswith(("http://", "https://")) and webbrowser.open(target):
        return {"status": "unverified", "target": target, "backend": "webbrowser"}
    return {"status": "failed", "target": target, "error": "No desktop opener (gio/xdg-open) available"}


def send_desktop_notification(title: str, body: str, urgency: str = "normal") -> dict[str, Any]:
    """Send an OS notification on Linux via notify-send or D-Bus."""
    if is_windows():
        return {"status": "hud_only", "title": title}
    if shutil.which("notify-send"):
        urg = urgency if urgency in ("low", "normal", "critical") else "normal"
        r = subprocess.run(
            ["notify-send", "-a", "ORYON", "-u", urg, title, body],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return {"status": "done" if r.returncode == 0 else "failed", "backend": "notify-send", "stderr": r.stderr.strip()}
    if shutil.which("gdbus"):
        r = subprocess.run(
            [
                "gdbus",
                "call",
                "--session",
                "--dest=org.freedesktop.Notifications",
                "--object-path=/org/freedesktop/Notifications",
                "--method=org.freedesktop.Notifications.Notify",
                "ORYON",
                "0",
                "",
                title,
                body,
                "[]",
                "{}",
                "5000",
            ],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return {"status": "done" if r.returncode == 0 else "failed", "backend": "dbus"}
    return {"status": "failed", "error": "Neither notify-send nor gdbus available"}
