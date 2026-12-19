# ORYON — Local-First Iron-Man Personal AI Assistant

ORYON is a bilingual (Malayalam & English) local AI assistant designed for Windows 11 + NVIDIA RTX 5050 (8 GB VRAM).

## Quick Start
1. Ensure `HF_TOKEN` is set in Windows User Environment Variables and accept gated model terms for:
   - [`ai4bharat/IndicF5`](https://huggingface.co/ai4bharat/IndicF5)
   - [`ai4bharat/indic-conformer-600m-multilingual`](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual)
2. Run one-command setup:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
   ```
3. Enroll your Malayalam & English voice clips:
   ```powershell
   .venvs\core\Scripts\python.exe core\cli.py enroll-voice
   ```
4. Verify diagnostics:
   ```powershell
   .venvs\core\Scripts\python.exe core\cli.py doctor
   ```
5. Launch ORYON (Core, TTS workers, STT worker, Holographic HUD):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\run_oryon.ps1
   ```

## Demo Commands
- `Oryon, യൂട്യൂബ് തുറക്കൂ`
- `Oryon, വാട്സ്ആപ്പ് തുറക്കൂ`
- `Oryon, ഭൂമി കാണിക്കൂ`
- `Oryon, show Saturn`
- `Oryon, solve x squared minus 5x plus 6 equals zero`
- `Oryon, plot the vectors (1, 2, 3) and (4, 0, -1)`
