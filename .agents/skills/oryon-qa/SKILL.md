---
name: oryon-qa
description: "Use to test ORYON: pytest, Unity EditMode and PlayMode, visual and audio evidence, performance budgets, soak tests and release checks."
---

# QA

## Layers
1. Unit (fast, no network, no Windows calls). Runs in CI.
2. Integration: core + socket + a fake LLM and fake TTS with fixed replies.
3. Unity EditMode and PlayMode on the Windows laptop.
4. Live checks with real Ollama and Sarvam, few and clearly marked.
5. Human play at the end of each phase.

## Commands
```
python -m pytest -q
"<path to Unity.exe>" -batchmode -projectPath C:\OryonUnity -runTests -testPlatform EditMode -testResults edit.xml -logFile edit.log
"<path to Unity.exe>" -batchmode -projectPath C:\OryonUnity -runTests -testPlatform PlayMode -testResults play.xml -logFile play.log
```
Do not add `-quit` to `-runTests`. Read the XML; a zero-test run is a failure.

## A good test
Asserts behaviour the player would notice, not only that an object exists. It would fail if the feature
were removed. It does not read another machine's paths.

## Budgets
Set them from the Phase 0 baseline, then hold them: frame time (average and 1% low), RAM, VRAM
(the laptop has 8 GB, shared with the local model), reply-to-audio latency, and a 30-minute soak with
no exceptions or steady memory growth.
