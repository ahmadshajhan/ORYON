$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "=== ORYON One-Command Windows Setup ==="

# 1. Check uv
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv..."
    irm https://astral.sh/uv/install.ps1 | iex
}

# 2. Create isolated virtual environments (dependency conflict isolation)
uv python install 3.12

if (-not (Test-Path ".venvs\core\Scripts\python.exe")) {
    uv venv .venvs\core --python 3.12
}
uv pip install --python .venvs\core\Scripts\python.exe --index-url https://download.pytorch.org/whl/cu128 torch torchaudio
uv pip install --link-mode=copy --python .venvs\core\Scripts\python.exe fastapi "uvicorn[standard]" websockets httpx pydantic pyyaml psutil nvidia-ml-py sympy numpy sounddevice soundfile pillow keyring cryptography pywin32 pywinauto silero-vad openwakeword pystray pytest

if (-not (Test-Path ".venvs\tts-indicf5\Scripts\python.exe")) {
    uv venv .venvs\tts-indicf5 --python 3.12
}
uv pip install --python .venvs\tts-indicf5\Scripts\python.exe --index-url https://download.pytorch.org/whl/cu128 torch torchaudio
uv pip install --link-mode=copy --python .venvs\tts-indicf5\Scripts\python.exe fastapi uvicorn soundfile pyyaml "numpy<=1.26.4" "pyarrow<19" "datasets<4" "transformers==4.49.0" torchcodec hf_xet "git+https://github.com/ai4bharat/IndicF5.git"

if (-not (Test-Path ".venvs\tts-qwen3\Scripts\python.exe")) {
    uv venv .venvs\tts-qwen3 --python 3.12
}
uv pip install --python .venvs\tts-qwen3\Scripts\python.exe --index-url https://download.pytorch.org/whl/cu128 torch torchaudio
uv pip install --link-mode=copy --python .venvs\tts-qwen3\Scripts\python.exe fastapi uvicorn soundfile pyyaml "transformers==4.57.3" "accelerate==1.12.0" librosa einops onnxruntime sox kokoro hf_xet "https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl" -e third_party\Qwen3-TTS

if (-not (Test-Path ".venvs\stt\Scripts\python.exe")) {
    uv venv .venvs\stt --python 3.12
}
uv pip install --link-mode=copy --python .venvs\stt\Scripts\python.exe --index-url https://download.pytorch.org/whl/cpu "torch==2.11.0" "torchaudio==2.11.0"
uv pip install --link-mode=copy --python .venvs\stt\Scripts\python.exe fastapi uvicorn python-multipart soundfile numpy "av<16" faster-whisper jiwer pyyaml transformers onnx

# 3. Frontend HUD
Push-Location hud
npm.cmd install --legacy-peer-deps
Pop-Location

Write-Host "=== Setup complete. Run scripts\run_oryon.ps1 to launch ORYON! ==="
