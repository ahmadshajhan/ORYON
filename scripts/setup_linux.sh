#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "=== ORYON Linux (Ubuntu/Debian Wayland/X11) Setup ==="
echo "OS: $(grep -E '^PRETTY_NAME=' /etc/os-release 2>/dev/null || uname -s) | Session: ${XDG_SESSION_TYPE:-unknown}"

# Check Blackwell RTX 5050 NVIDIA driver requirement (>= 570 open kernel module)
if command -v nvidia-smi >/dev/null 2>&1; then
  DRV="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1 | tr -d ' ')"
  DRV_MAJOR="${DRV%%.*}"
  echo "Detected NVIDIA driver: $DRV"
  if [[ -n "$DRV_MAJOR" ]] && (( DRV_MAJOR < 570 )); then
    echo "WARNING: RTX 5050 (Blackwell sm_120) requires NVIDIA driver >= 570 with open kernel modules:"
    echo "  sudo apt update && sudo apt install -y nvidia-driver-580-open"
  fi
else
  echo "WARNING: nvidia-smi not found. Install nvidia-driver-580-open on Ubuntu/Debian for GPU acceleration."
fi

cat <<'EOF'
Recommended Ubuntu/Debian system packages (install with sudo if missing):
  sudo apt update && sudo apt install -y \
    python3.12 python3.12-venv ffmpeg git portaudio19-dev libsndfile1 \
    libsecret-1-0 gnome-keyring wl-clipboard xclip playerctl brightnessctl \
    gnome-screenshot libnotify-bin xdg-utils pipewire-audio wireplumber \
    xdotool wmctrl ydotool espeak-ng
For optional global Wayland evdev hotkeys:
  sudo usermod -aG input,video "$USER"   # then log out and back in
EOF

if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if ! command -v ollama >/dev/null 2>&1; then
  curl -fsSL https://ollama.com/install.sh | sh
fi

if [[ ! -x ".venvs/core/bin/python" ]]; then
  uv venv .venvs/core --python 3.12
fi
uv pip install --python .venvs/core/bin/python --index-url https://download.pytorch.org/whl/cu128 torch torchaudio
uv pip install --python .venvs/core/bin/python \
  fastapi "uvicorn[standard]" websockets httpx pydantic pyyaml psutil nvidia-ml-py \
  sympy numpy sounddevice soundfile pillow keyring secretstorage cryptography \
  evdev pystray silero-vad openwakeword pytest mcp

if [[ ! -x ".venvs/tts-indicf5/bin/python" ]]; then
  uv venv .venvs/tts-indicf5 --python 3.12
fi
uv pip install --python .venvs/tts-indicf5/bin/python --index-url https://download.pytorch.org/whl/cu128 torch torchaudio
uv pip install --python .venvs/tts-indicf5/bin/python \
  fastapi uvicorn soundfile pyyaml "numpy<=1.26.4" "pyarrow<19" "datasets<4" \
  "transformers==4.49.0" torchcodec hf_xet "git+https://github.com/ai4bharat/IndicF5.git"

if [[ ! -x ".venvs/tts-qwen3/bin/python" ]]; then
  uv venv .venvs/tts-qwen3 --python 3.12
fi
uv pip install --python .venvs/tts-qwen3/bin/python --index-url https://download.pytorch.org/whl/cu128 torch torchaudio
uv pip install --python .venvs/tts-qwen3/bin/python \
  fastapi uvicorn soundfile pyyaml "transformers==4.57.3" "accelerate==1.12.0" \
  librosa einops onnxruntime kokoro hf_xet \
  "https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl" \
  -e third_party/Qwen3-TTS

if [[ ! -x ".venvs/stt/bin/python" ]]; then
  uv venv .venvs/stt --python 3.12
fi
uv pip install --python .venvs/stt/bin/python --index-url https://download.pytorch.org/whl/cpu "torch==2.11.0" "torchaudio==2.11.0"
uv pip install --python .venvs/stt/bin/python \
  fastapi uvicorn python-multipart soundfile numpy "av<16" faster-whisper jiwer pyyaml transformers onnx

if [[ ! -x ".venvs/gateway/bin/python" ]]; then
  uv venv .venvs/gateway --python 3.12
fi
uv pip install --python .venvs/gateway/bin/python \
  litellm uvicorn fastapi pyyaml backoff orjson python-multipart cryptography apscheduler PyJWT \
  httpx jinja2 pydantic websockets meteorjson pynacl fastapi-sso email-validator rich \
  simpleeval restrictedpython croniter mcp sse-starlette tomlkit redis rq semver soundfile \
  casbin greenlet isodate backports-zstd hiredis "expression==5.8.0" "sqlalchemy==2.0.59"

(cd hud && npm ci && npm run build)

ollama pull gemma4:e4b
ollama pull gemma4:e2b

echo "=== Linux setup complete! Next: .venvs/core/bin/python core/cli.py doctor ==="
