#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

export OLLAMA_MAX_LOADED_MODELS="${OLLAMA_MAX_LOADED_MODELS:-1}"
export HF_HUB_DISABLE_SYMLINKS_WARNING=1
export ORYON_ENABLE_MIC="${ORYON_ENABLE_MIC:-1}"

PIDS=()
cleanup() {
  echo "Stopping ORYON stack..."
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup INT TERM EXIT

if command -v ollama >/dev/null 2>&1 && ! pgrep -x ollama >/dev/null 2>&1; then
  ollama serve >/tmp/oryon-ollama.log 2>&1 &
  PIDS+=("$!")
  sleep 2
fi

[[ -x ".venvs/tts-indicf5/bin/python" ]] && .venvs/tts-indicf5/bin/python tts/indicf5_worker.py >/tmp/oryon-indicf5.log 2>&1 &
[[ -n "${!}" ]] && PIDS+=("$!") || true

[[ -x ".venvs/tts-qwen3/bin/python" ]] && .venvs/tts-qwen3/bin/python tts/qwen3_worker.py >/tmp/oryon-qwen3.log 2>&1 &
[[ -n "${!}" ]] && PIDS+=("$!") || true

[[ -x ".venvs/stt/bin/python" ]] && .venvs/stt/bin/python audio/stt_worker.py >/tmp/oryon-stt.log 2>&1 &
[[ -n "${!}" ]] && PIDS+=("$!") || true

.venvs/core/bin/python core/app.py &
PIDS+=("$!")

(cd hud && npm run dev) >/tmp/oryon-hud.log 2>&1 &
PIDS+=("$!")

if [[ "${1:-}" != "--headless" ]]; then
  sleep 3
  xdg-open "http://127.0.0.1:5173" >/dev/null 2>&1 || true
fi

echo "ORYON stack running: Core=:8765 IndicF5=:8771 Qwen3-TTS=:8772 STT=:8773 HUD=:5173"
wait
