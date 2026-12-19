# ORYON Pinned Versions (Verified December 2026)

## System & Runtimes
- OS: Microsoft Windows 11 Home (10.0.26300)
- GPU: NVIDIA GeForce RTX 5050 Laptop GPU (`8151 MiB`, `sm_120`, Driver `592.15`, CUDA `13.1`)
- Python: `3.12.14` (via `uv 0.12.12`)
- Node.js / npm: `v24.21.0` / `11.19.0`
- Ollama: `0.40.24`
- FFmpeg: `9.1-essentials_build`

## Core Environment (`.venvs/core`)
- `torch==2.11.0+cu128`, `torchaudio==2.11.0+cu128`
- `fastapi==0.168.3`, `uvicorn==0.58.0`, `websockets==17.4`, `httpx==0.29.0`, `pydantic==2.14.4`
- `sympy==1.14.0`, `numpy==2.5.5`, `scipy==1.18.1`
- `silero-vad==6.3`, `openwakeword==0.6.0`, `onnxruntime==1.32.0`
- `sounddevice==0.5.6`, `soundfile==0.14.0`
- `psutil==7.2.2`, `nvidia-ml-py==13.620.70`
- `pywin32==312`, `pywinauto==0.6.9`, `pystray==0.19.5`, `keyring==25.7.0`, `cryptography==51.0.1`, `pytest==9.2.0`
- `mcp==2.4.0`, `google-api-python-client==2.204.1`, `google-auth==2.63.7`, `google-auth-oauthlib==1.6.0`

## STT Environment (`.venvs/stt`)
- `torch==2.11.0+cpu`, `torchaudio==2.11.0+cpu` (pinned for `torch.jit.load` in `IndicConformer`)
- `transformers==5.27.1`, `onnx==1.24.0`, `onnxruntime==1.32.0`
- `faster-whisper==1.2.1`, `ctranslate2==4.9.4`, `jiwer==4.0.0`
- `huggingface-hub==2.8.0`, `tokenizers==0.23.3`

## English Voice Clone Environment (`.venvs/tts-qwen3`)
- `torch==2.11.0+cu128`, `torchaudio==2.11.0+cu128`
- `qwen-tts==0.1.1` (editable from `third_party/Qwen3-TTS`)
- `transformers==4.57.3`, `accelerate==1.12.0`, `kokoro==0.9.4`, `en-core-web-sm==3.8.0`

## Malayalam Voice Clone Environment (`.venvs/tts-indicf5`)
- `torch==2.11.0+cu128`, `torchaudio==2.11.0+cu128`
- `f5-tts==0.1.0` (from `git+https://github.com/ai4bharat/IndicF5.git@13f7c4d627cc10111aea8fe9c0039462cacacdc7`)
- `transformers==4.49.0`, `numpy==1.26.4`, `torchcodec==1.0.0`, `vocos==0.1.0`

## LiteLLM Gateway Environment (`.venvs/gateway`)
- `litellm==1.114.2`, `fastapi==0.168.3`, `uvicorn==0.58.0`, `websockets==17.4`
- `expression==5.8.0`, `sqlalchemy==2.0.59`, `openai==3.74.1`, `httpx==0.29.0`

## HUD Frontend (`hud/package.json`)
- `react==19.2.7`, `three==0.187.0`, `@react-three/fiber==9.8.2`, `@react-three/postprocessing==3.2.2`
- `@mediapipe/tasks-vision==1.5.0`, `katex==0.16.22`, `vite==7.3.8`
- `@fontsource/orbitron`, `@fontsource/rajdhani`, `@fontsource/jetbrains-mono`, `@fontsource/noto-sans-malayalam` (`^5.3.1`)

## Measured VRAM & Latency Matrix (RTX 5050 Laptop 8,151 MiB)
| Component / Model | VRAM (MiB) | Warm Latency / Throughput | Notes |
| --- | --- | --- | --- |
| `gemma4:e4b` (Q4 via Ollama) | 4508 | 128.6 ms TTFT (104.93 tok/s) standalone | 100% GPU; 10.38s cold load |
| `gemma4:e2b` (Q4 via Ollama) | 2870 | 94.2 ms TTFT (78.01 tok/s) standalone | 100% GPU; 7412 MiB total with both TTS workers |
| `IndicF5` (`fp16` DiT + `fp32` Vocos) | 1346 | 5365 ms for 3.15s ML clip (RTF 1.703) | `TORCH_COMPILE_DISABLE=1` |
| `Qwen3-TTS-12Hz-0.6B-Base` (`bf16`) | 2073–2665 | 6030 ms for 3.20s EN clip (RTF 1.884) | Non-streaming per upstream library |
| `Kokoro-82M` (`en-core-web-sm`) | CPU/shared | 1318 ms for 3.48s EN clip (RTF 0.379) | Low-VRAM fallback |
| `IndicConformer-600M` RNNT (CPU) | CPU | ~998 ms | `torch==2.11.0+cpu` |
| `faster-whisper small.en` (int8 CPU) | CPU | ~1244–2360 ms | Pre-decoded 16 kHz numpy input |
| Neural Lab Worker (Chromium) | Browser Worker | 16.3 ms sparse step (`5,000` neurons / `54,868` edges) | Real `Float32Array` DAG engine |
