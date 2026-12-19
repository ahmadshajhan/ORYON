# ORYON Architectural Decisions

1. **Multi-venv Isolation (`uv` Python 3.12)**
   - Decision: Separate `.venvs/core`, `.venvs/tts-indicf5`, `.venvs/tts-qwen3`, and `.venvs/stt`.
   - Reason: IndicF5 requires `transformers<4.50` and `numpy<=1.26.4`, whereas `Qwen3-TTS` requires `transformers==4.57.3`.

2. **PyTorch cu128 for RTX 5050 (Blackwell `sm_120`)**
   - Decision: Install PyTorch from `https://download.pytorch.org/whl/cu128` across GPU venvs.
   - Reason: Older CUDA wheels lack `sm_120` kernels and fail at runtime on RTX 50-series GPUs.

3. **Bilingual Voice Cloning Split Routing**
   - Decision: Malayalam script segments route to `ai4bharat/IndicF5` (DiT `fp16` with `Vocos` pinned to `float32` + `TORCH_COMPILE_DISABLE=1` on Windows), while English segments route to `Qwen/Qwen3-TTS-12Hz-0.6B-Base` (`bfloat16`, `sdpa`, with Kokoro fallback).
   - Reason: `IndicF5` covers 11 Indian languages including Malayalam (avoiding `ComplexHalf` silence in `fp16` Vocos on Windows), while `Qwen3-TTS` provides zero-shot English voice cloning under Apache-2.0.

4. **Local Ollama Primary + LiteLLM Gateway Compatibility + 8 GB VRAM Profile**
   - Decision: Keep `gemma4:e4b` (`4508 MiB`, `100% GPU`) as `llm.model` for reliable structured tool calling and Malayalam synthesis, with `gemma4:e2b` (`2870 MiB`, `100% GPU`) as `llm.fallback_model` and `litellm_config.yaml` / `scripts/start_litellm.ps1` serving `http://127.0.0.1:4000/v1`.
   - Reason: Connectivity audit showed Hugging Face Inference Router (`router.huggingface.co/v1`) returns `HTTP 402` (account `wincode` lacks Pro/billing credits) and `gemma4:e4b` outperforms `gemma4:e2b` on tool-call formatting (no raw tool-name echo). On 8,151 MiB RTX 5050, `gemma4:e2b` + `IndicF5` (`1346 MiB`) + `Qwen3-TTS` (`2073 MiB`) coexist at `7412 / 8151 MiB` (`100% GPU`), whereas `gemma4:e4b` + both GPU TTS workers reaches `~8114 / 8151 MiB` (`99.5%` WDDM headroom); switch to `gemma4:e2b` or Kokoro CPU if continuous zero-paging coexistence is preferred.
   - Ollama Window Fix: Set `OLLAMA_MAX_LOADED_MODELS=1` without `OLLAMA_KV_CACHE_TYPE=q8_0` (which crashes Gemma 4 `llama-server` on Windows).

5. **Strict Warm-Only HUD Palette & Automated CI Scanner**
   - Decision: Enforce FORGE, VIRIDIAN, and CRIMSON themes and verify via `tests/test_color_rule.py` that zero non-gray colors enter hues `190°–310°`.

6. **High-Level Harness + Draft Memory**
   - Decision: Store structured persistent notes in `harness_memory` and multi-model comparison candidates/benchmarks in `draft_memory` inside `data/oryon.db` with NFC normalization.

7. **Cross-Platform Linux (Wayland/X11) + Windows Abstraction (P10)**
   - Decision: Route all OS launch, notification, media, brightness, screenshot, clipboard, secret storage, and hotkey paths through `core/platform.py` and `audio/hotkeys.py`, reporting Wayland arbitrary-window focus limits truthfully instead of silently failing.

8. **HUD UI Privacy Enforcement Outside `dev_mode` (P11)**
   - Decision: Scrub internal model/vendor/library/runtime strings dynamically via `core/privacy.py` and enforce source + `dist/index.html` cleanliness via `tests/test_privacy_strings.py`. Offline fonts (`@fontsource/*`) and cached vision assets under `/api/vision/*` ensure zero external CDN dependencies after asset cache.

9. **Local Stdio Mail MCP + Zero-Tool Prompt-Injection Isolation (P12–P14)**
   - Decision: Wrap Gmail API in a local stdio `mcp==2.4.0` `MCPServer` (`mail/mcp_server.py`) rather than direct HTTP calls in tools; keep `mail.mode: drafts` by omitting `mail_send_draft` structurally until owner explicitly opts into `full`; isolate untrusted email bodies in zero-tool LLM calls (`complete_isolated_no_tools`) guarded by L0–L4 deterministic policy + output validators + L3 cancel windows.

10. **Real `Float32Array` Web Worker MLP + Strict Grounded Explain (P15–P16)**
    - Decision: Implement genuine topological SoA `Float32Array` forward/backward passes inside `hud/src/neural/mlpEngine.ts` (verified via finite-difference checks) running inside a Web Worker, with CPU-safe PyTorch `.py` script generation only on backend `POST /api/neural/export`. `TriageNet` stays strictly advisory and never overrides `mail/policy.py`.
