"""ORYON CLI: `oryon doctor`, `oryon enroll-voice`, `oryon memory export|delete`, `oryon chat`."""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from pathlib import Path

_SELF_DIR = str(Path(__file__).resolve().parent)
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path = [p for p in sys.path if p != _SELF_DIR]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.memory import OryonMemory  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(prog="oryon", description="ORYON Personal AI Assistant CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="Run full hardware, CUDA, Ollama, TTS, STT, mic, cam diagnostics")

    enroll = sub.add_parser("enroll-voice", help="Record Malayalam & English reference clips for voice cloning")
    enroll.add_argument("--lang", choices=["ml", "en", "both"], default="both")
    enroll.add_argument("--seconds", type=int, default=8)

    mem = sub.add_parser("memory", help="Manage local SQLite memory")
    mem.add_argument("action", choices=["export", "delete"])
    mem.add_argument("--out", default="data/oryon_memory_export.json")

    svc = sub.add_parser("service", help="Manage Linux systemd --user / Windows autostart registration")
    svc.add_argument("action", choices=["install", "remove", "status"])

    mail_p = sub.add_parser("mail", help="Free Google Cloud Gmail setup, PKCE OAuth, and status")
    mail_p.add_argument("action", choices=["guide", "auth", "status", "reset"])
    mail_p.add_argument("--client-secret", default=None)
    mail_p.add_argument("--mode", choices=["drafts", "full"], default=None)

    args = parser.parse_args()

    if args.cmd == "doctor":
        return subprocess.call([sys.executable, str(ROOT_DIR / "scripts" / "doctor.py")])

    if args.cmd == "enroll-voice":
        return subprocess.call(
            [
                sys.executable,
                str(ROOT_DIR / "scripts" / "enroll_voice.py"),
                "--lang",
                args.lang,
                "--seconds",
                str(args.seconds),
            ]
        )

    if args.cmd == "memory":
        m = OryonMemory()
        if args.action == "export":
            out = ROOT_DIR / args.out
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(m.export_all(), indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Exported memory to {out}")
            return 0
        m.delete_all()
        print("Cleared ORYON local SQLite memory (default aliases preserved).")
        return 0

    if args.cmd == "service":
        from audio.hotkeys import detect_hotkey_capability, install_systemd_user_service
        from scripts.oryon_tray import set_autostart

        if args.action == "status":
            print(json.dumps(detect_hotkey_capability(), indent=2))
            return 0
        if args.action == "install":
            print(json.dumps(set_autostart(True) or install_systemd_user_service(True), indent=2))
            return 0
        print(json.dumps(set_autostart(False) or install_systemd_user_service(False), indent=2))
        return 0

    if args.cmd == "mail":
        from core.platform import delete_secret
        from mail.oauth import TOKEN_SECRET_KEY, auth_status, print_setup_guide, run_pkce_auth

        if args.action == "guide":
            print_setup_guide()
            return 0
        if args.action == "status":
            print(json.dumps(auth_status(), indent=2))
            return 0
        if args.action == "reset":
            delete_secret(TOKEN_SECRET_KEY)
            print("Cleared stored Gmail OAuth token from Secret Service / local encrypted store.")
            return 0
        try:
            res = run_pkce_auth(Path(args.client_secret) if args.client_secret else None, mode=args.mode)
            print(json.dumps(res, indent=2))
            return 0
        except Exception as exc:
            print(f"Gmail auth failed: {exc}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
