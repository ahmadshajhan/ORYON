# ORYON Architecture

ORYON is a local-first, bilingual (Malayalam + English) spatial AI assistant built for Windows 11 + NVIDIA RTX 5050 (8 GB VRAM, Blackwell `sm_120`).

```
+-------------------------------------------------------------------------+
| Browser HUD (Vite + React + Three.js + MediaPipe Hand/Face Landmarker)  |
| - Themes: FORGE | VIRIDIAN | CRIMSON (No blue/purple hues 190..310 deg) |
| - Scenes: Core, Earth, Solar, 3D Model, Math Lab, Telemetry, Harness    |
+------------------------------------+------------------------------------+
                                     | WebSocket + HTTP (/api/*, /ws)
+------------------------------------v------------------------------------+
| oryon-core (FastAPI + asyncio, .venvs/core, :8765)                      |
| - State Machine: SLEEP -> LISTENING -> THINKING -> SPEAKING -> FOLLOWUP |
| - Harness Memory + Draft Memory (SQLite NFC-normalized)                 |
| - Proactive Alert Engine (Battery %, Time, Reminders, GPU/VRAM)         |
| - Tiered Safety Gate (Tier 0 Read / Tier 1 UI / Tier 2 Confirm / Tier 3)|
+-----+----------------+----------------+----------------+----------------+
      |                |                |                |
  [Ollama]      [IndicF5 TTS]      [Qwen3-TTS]       [STT Worker]
  :11434        .venvs/tts-indicf5 .venvs/tts-qwen3  .venvs/stt
  Gemma 4       :8771 (Malayalam   :8772 (English    :8773 (Whisper-ml,
  E4B/E2B       zero-shot clone)   clone + Kokoro)   Conformer, EN)
```

## Process Isolation & Dependency Hygiene
Because `ai4bharat/IndicF5` pins `transformers==4.49.0` + `numpy<=1.26.4` while `QwenLM/Qwen3-TTS` pins `transformers==4.57.3`, each voice/STT model runs inside its own `uv` Python 3.12 virtual environment and communicates over local HTTP (`127.0.0.1`).

## Security & Safety Boundaries
- `HF_TOKEN` is read exclusively from the Windows User Environment Variable at runtime and never logged or written to git.
- Web search, clipboard, and file search results are wrapped as untrusted DATA (`UNTRUSTED_TOOL_DATA`).
- Outbound/destructive actions (`whatsapp_send_message`, `delete_file`) pass through the Tier 2 Confirmation Gate requiring HUD approval, Thumbs-Up gesture, or explicit voice read-back confirmation.
