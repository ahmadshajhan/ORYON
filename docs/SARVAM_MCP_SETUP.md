# Sarvam AI MCP Server Setup (`sarvam-mcp`)

Official Sarvam AI MCP server (`sarvam-mcp`) is already verified working with **`uvx`** on this laptop (`Installed 65 packages in 608ms`).

> **Security:** Never commit API keys to Git. Store `SARVAM_API_KEY` only in `C:\Assistant\.env` (gitignored) or your MCP client's private local env config.

## 1. Quick MCP Client Config (Cursor / Claude Desktop / Windsurf / Antigravity)
Replace `<YOUR_SARVAM_API_KEY>` locally with the key from [indus.sarvam.ai/key-management](https://indus.sarvam.ai/key-management):

```json
{
  "mcpServers": {
    "sarvam": {
      "command": "C:\\Users\\meand\\.local\\bin\\uvx.exe",
      "args": ["sarvam-mcp"],
      "env": {
        "SARVAM_API_KEY": "<YOUR_SARVAM_API_KEY>"
      }
    }
  }
}
```

Or print the official config directly from the CLI:
```powershell
uvx sarvam-mcp --print
```

## 2. What Tools `sarvam-mcp` Exposes
- **`sarvam_tools_*` (runtime API tools):** Speech-to-Text (Saaras), Text-to-Speech (Bulbul), Translate, Transliterate, Language Detection, Sarvam 105B, Document AI, Dubbing, Pronunciation Dictionaries.
- **`sarvam_code_*` (builder tools):** SDK snippets, endpoint schema lookup, language code reference.

## 3. ORYON Built-in Sarvam Integration (Dual Cloud + Local Fallback)
ORYON keeps **both** voice stacks intact side-by-side:
- **Cloud (default in `.env`):** `ORYON_TTS_PROVIDER=sarvam`, `ORYON_STT_PROVIDER=sarvam`
  - **Voice Clone:** Ahmad's saved Sarvam Cloud voices (`Ahmad-ORYON-ML` & `Ahmad-ORYON-EN`) via `POST /voices/clone` (`multipart/form-data`).
  - **Bulbul Fallback:** `bulbul:v4-flash` / `bulbul:v3` via `POST /text-to-speech`.
  - **Saaras v4 STT:** `POST /speech-to-text` (`mode="codemix"` for bilingual Manglish).
  - **Translate & LID:** 11 Indian languages via `POST /translate` & `POST /text-lid`.
- **Local Offline (100% preserved):** flip `ORYON_TTS_PROVIDER=local` & `ORYON_STT_PROVIDER=local` (or call `POST /api/sarvam/mode`) to use local `IndicF5`, `Kokoro-82M`/`SAPI`, `IndicConformer`, and `faster-whisper`.

## 4. Round-Trip Beta Evaluation Harness
Run ORYON's automated `TTS → Saaras v4 STT` evaluation across Clone, `bulbul:v4-flash`, and `bulbul:v3`:
```powershell
Invoke-RestMethod -Method POST "http://127.0.0.1:8765/api/sarvam/eval"
```
Output is saved to `data/sarvam_eval_report.json` with latency (`ms`), audio duration, `RTF`, and character similarity.
