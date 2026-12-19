# ORYON Licenses & Usage Terms

This document tracks the licenses and usage restrictions of all models, libraries, and reference repositories used or studied for ORYON.

## Models

| Component | Model / Asset | License | Commercial / Usage Note |
|---|---|---|---|
| Local LLM Brain | Google Gemma 4 (E4B / E2B) via Ollama | Gemma Terms of Use (Google) | Local inference; check Gemma Terms for redistribution |
| Malayalam Voice Clone TTS | `ai4bharat/IndicF5` | Gated Hugging Face repository; underlying training corpora include Rasa / IndicTTS / LIMMITS / IndicVoices-R (non-commercial subsets) | **Personal use only** |
| English Voice Clone TTS | `Qwen/Qwen3-TTS-12Hz-0.6B-Base` / `1.7B-Base` | Apache-2.0 | Open weights, Apache-2.0 |
| Fallback English TTS | Kokoro (`hexgrad/Kokoro-82M`) | Apache-2.0 | Fast CPU/GPU fallback |
| Malayalam STT | `ai4bharat/indic-conformer-600m-multilingual` | MIT License (gated HF access; already authorized on `wincode`) | Local CPU/GPU inference |
| Malayalam STT (alt) | `sajilck/whisper-small-malayalam-v2` (CTranslate2) | Gated Hugging Face repo (currently HTTP 403 until terms accepted) | Local inference |
| English STT | `faster-whisper` (`Systran/faster-whisper-small.en` / `distil-large-v3`) | MIT | Local inference |
| VAD | `snakers4/silero-vad` | MIT | Local CPU inference |
| Wake Word | `dscripka/openWakeWord` | Apache-2.0 | Local CPU inference |

## Reference Repositories (Studied / Cloned)

| Repository | License | How Used in ORYON |
|---|---|---|
| `QwenLM/Qwen3-TTS` | Apache-2.0 | Cloned to `third_party/Qwen3-TTS` and run in isolated `.venvs/tts-qwen3` for English voice cloning |
| `hrshx3o5o6/indic-voice-cloning` | MIT | Cloned to `third_party/indic-voice-cloning` for IndicF5 reference architecture study |
| `SAGAR-TAMANG/ultron-by-sagar-builds` | MIT | Cloned to `third_party/ultron-by-sagar-builds` to study R3F/Three.js holographic orb & MediaPipe pinch hysteresis |
| `AI4Bharat/IndicF5` | No explicit GitHub LICENSE file (gated HF model) | Installed cleanly as package in isolated `.venvs/tts-indicf5`; zero source copied into `oryon` |
| `heeelol/jester` | No explicit LICENSE | Studied README/architecture concepts only; zero code copied |
| `saumya1singh/jarvis-hud` | No explicit LICENSE | Studied README/architecture concepts only; zero code copied |
| `Arshdeep54/gmail-mcp` | MIT License | Studied read/draft-only separation & wrapper layout; zero code copied |
| `klodr/gmail-mcp` | MIT License | Studied scope-gating, attachment path jail, send rate limits; zero code copied |
| `alexneamtu/gmail-mcp` | MIT License | Studied drafts vs full mode enforcement in code (not scope alone); zero code copied |
| `harrie-vns/gmail-mcp-server` | Community open-source (GitHub) | Studied confirmation gate requirement for send tools; zero code copied |
| `tensorflow/playground` | Apache-2.0 | Studied MLP dataset patterns & live decision boundary architecture; original TS engine written from scratch |
| `MrZoller/neural-viz` / `writerforight/mlp-space-deformation` / `Hadifard/mnist-mlp-3d-inference-visualizer` | No explicit LICENSE | Studied conceptual 3D activation & digit inference ideas only; zero code copied |
