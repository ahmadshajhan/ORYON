"""ORYON Doctor: checks GPU arch (sm_120), torch cu128, Ollama, GPU offload, TTS/STT, mic, cam, ffmpeg, HF token."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import get_hf_token, load_config  # noqa: E402


def _result(label: str, ok: bool, detail: str) -> bool:
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {label:<26} | {detail}")
    return ok


def check_torch_cuda() -> bool:
    try:
        import torch

        archs = torch.cuda.get_arch_list() if hasattr(torch.cuda, "get_arch_list") else []
        has_sm120 = any("120" in a or "12.0" in a for a in archs)
        if not torch.cuda.is_available():
            return _result("PyTorch CUDA", False, f"torch={torch.__version__}, cuda_available=False")
        a = torch.randn(512, 512, device="cuda")
        b = torch.randn(512, 512, device="cuda")
        c = (a @ b).sum().item()
        name = torch.cuda.get_device_name(0)
        return _result(
            "PyTorch CUDA sm_120",
            has_sm120,
            f"torch={torch.__version__} gpu={name} archs={archs} matmul_sum={c:.2f}",
        )
    except Exception as exc:
        return _result("PyTorch CUDA sm_120", False, str(exc))


def check_ollama() -> tuple[bool, bool]:
    ollama_bin = shutil.which("ollama") or str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe")
    if not Path(ollama_bin).exists() and not shutil.which("ollama"):
        _result("Ollama CLI", False, "ollama binary not found")
        _result("Ollama GPU Load", False, "skipped")
        return False, False
    ver = subprocess.run([ollama_bin, "--version"], capture_output=True, text=True, timeout=5)
    ok_ver = ver.returncode == 0
    _result("Ollama CLI", ok_ver, ver.stdout.strip() or ver.stderr.strip())

    ps = subprocess.run([ollama_bin, "ps"], capture_output=True, text=True, timeout=5)
    ps_out = (ps.stdout or "").strip()
    on_gpu = "100% GPU" in ps_out or "GPU" in ps_out
    _result("Ollama GPU (`ollama ps`)", on_gpu, ps_out.replace("\n", " ; ") if ps_out else "no model currently loaded")
    return ok_ver, on_gpu


def check_http_health(label: str, url: str, headers: dict[str, str] | None = None) -> bool:
    try:
        req = urllib.request.Request(url, headers=headers or {})
        with urllib.request.urlopen(req, timeout=5.0) as r:
            return _result(label, r.status == 200, f"HTTP {r.status} ({url})")
    except Exception as exc:
        return _result(label, False, f"offline ({url}): {exc}")


def check_ffmpeg() -> bool:
    ff = shutil.which("ffmpeg")
    if not ff:
        local_ff = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "FFmpeg"
        found = list(local_ff.rglob("ffmpeg.exe")) if local_ff.exists() else []
        ff = str(found[0]) if found else None
    if not ff:
        return _result("FFmpeg", False, "ffmpeg.exe not found on PATH")
    out = subprocess.run([ff, "-version"], capture_output=True, text=True, timeout=5)
    first = (out.stdout or "").splitlines()[0] if out.stdout else "ok"
    return _result("FFmpeg", out.returncode == 0, first)


def check_hf_token() -> bool:
    tok = get_hf_token()
    if not tok:
        return _result("HF_TOKEN", False, "not found in env or HKCU\\Environment")
    try:
        req = urllib.request.Request("https://huggingface.co/api/whoami-v2", headers={"Authorization": f"Bearer {tok}"})
        with urllib.request.urlopen(req, timeout=6) as r:
            import json

            d = json.loads(r.read().decode())
            return _result("HF_TOKEN", True, f"user={d.get('name')} type={d.get('auth', {}).get('type')}")
    except Exception as exc:
        return _result("HF_TOKEN", False, str(exc))


def check_audio_cam() -> None:
    try:
        import sounddevice as sd

        devs = sd.query_devices()
        in_devs = [d["name"] for d in devs if d["max_input_channels"] > 0]
        _result("Microphone", len(in_devs) > 0, f"{len(in_devs)} input(s); default={sd.default.device}")
    except Exception as exc:
        _result("Microphone", False, str(exc))

    try:
        ps = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "(Get-PnpDevice -Class Camera -Status OK -ErrorAction SilentlyContinue).FriendlyName"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        cams = [line.strip() for line in ps.stdout.splitlines() if line.strip()]
        _result("Camera", len(cams) > 0, ", ".join(cams) if cams else "none detected")
    except Exception as exc:
        _result("Camera", False, str(exc))


def main() -> int:
    cfg = load_config().get("network", {})
    host = cfg.get("host", "127.0.0.1")
    print("=== ORYON DOCTOR ===")
    results = [
        check_torch_cuda(),
        check_ffmpeg(),
        check_hf_token(),
    ]
    ok_ol, _ = check_ollama()
    results.append(ok_ol)
    check_audio_cam()
    check_http_health("ORYON Core API", f"http://{host}:{int(cfg.get('core_port', 8765))}/health")
    check_http_health("TTS IndicF5 Worker", f"http://{host}:{int(cfg.get('tts_indic_port', 8771))}/health")
    check_http_health("TTS Qwen3 Worker", f"http://{host}:{int(cfg.get('tts_qwen_port', 8772))}/health")
    check_http_health("STT Worker", f"http://{host}:{int(cfg.get('stt_port', 8773))}/health")
    check_http_health(
        "LiteLLM Gateway",
        f"http://{host}:4000/v1/models",
        headers={"Authorization": "Bearer sk-oryon-local"},
    )
    check_http_health("HUD Dev Server", f"http://{host}:{int(cfg.get('hud_port', 5173))}/")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
