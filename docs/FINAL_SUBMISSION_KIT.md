# ORYON — Sarvam Year-End Hackathon Final Submission Kit

**Deadline:** December 30, 2026 — 12:00 AM IST  
**Creator:** Ahmad Shajahan (`@ahmadshajhan`)  
**GitHub Repository:** `https://github.com/ahmadshajhan/ORYON`  
**Demo Videos:** [1080p Trailer](https://youtu.be/yV4w_tcBew4) · [16s Demo Clip](https://youtu.be/ZfM3O4vH8ww) *(plus fresh 2-min Phase 12 recording script below!)*

---

## 1. Ready-to-Copy Final Submission Form Answers

### Project Name
```text
ORYON — Living Virtual AI Simulation World
```

### One-Line Tagline
```text
A bilingual Malayalam & English 3D open world where autonomous JEPA-guided AI citizens think with local Gemma 4 and speak with distinct Sarvam AI voices.
```

### Problem Statement (2–3 lines)
```text
Most AI assistants are isolated English text boxes disconnected from Indian languages, visual worlds, and everyday desktop workflows. Malayalam and Manglish speakers rarely get a responsive, multi-agent voice simulation that feels alive, natural, and genuinely useful.
```

### Solution (2–3 lines)
```text
ORYON unites 9 highway-connected Unity 6 URP worlds, a live online-learning JEPA-inspired latent world model (113 scene actors, 14 persistent civilization profiles), local Ollama Gemma 4 reasoning, native C++ Windows automation, and Sarvam AI Cloud speech so every citizen and companion thinks, routes with A*, drives between worlds, and speaks back in Malayalam or English.
```

### How Sarvam AI Is Used (Copy-Paste)
```text
1. Bulbul TTS (bulbul:v3 & bulbul:v4-flash): Assigns distinct Indian & English voices to every character in the 3D world (Robot/shubh, George/rahul, Leela/priya, Officer Stan/dev, Kuttan/gokul, Maya/neha, Meera/shreya, etc.), served over /api/agents/audio/{file} to each character's 3D spatial AudioSource.
2. Instant Voice Cloning (/voices/clone): Clones the creator's Malayalam & English voices (Ahmad-ORYON-ML & Ahmad-ORYON-EN) for the Raccoon co-pilot and personal assistant.
3. Saaras v4 STT (mode="codemix"): Real-time Malayalam, English & Manglish voice transcription driving hands-free movement, driving, boarding, and desktop automation.
4. Sarvam Translate / Mayura, Text-LID & sarvam-105b-conversations: 11-language translation, script identification, and optional cloud chat fallback — while keeping local offline engines intact.
```

### Key Verified Engineering Metrics (Copy-Paste)
```text
• 180 / 180 automated tests PASS (95 Python core + 15 white-box/black-box/security/perf + 55 Unity EditMode + 15 Unity PlayMode)
• JEPA online learning (200 ticks, 14 agents): 2.063 ms/tick | Prediction error reduced 95.6% (0.1224 -> 0.0054)
• Live end-to-end Malayalam reply (JEPA + Gemma 4 e2b + Sarvam AI bulbul:v3/priya): 2.06s
• 9 seamlessly connected Unity 6 URP Earth worlds (Home, Puranadu, Camping, Meadow, Motel Road, Snow Peak, Cobalt City w/ enterable Ocean Citadel Sky-Deck, Last Tide, Bridge Bay)
• 42 drivable vehicles (incl. Herbie Beetle), 18 Interstate Highway Portal Gates, 113 JepaAgentVisual actors, 0 pink shaders, 0 missing scripts, 0 MeshColliders
• Security verified: 6/6 path-traversal attacks blocked, prompt-injection/XSS/SQLi safe, 0 secret leaks across both git repos
• Standalone ORYON.exe live smoke test: 980.3 MB RAM on RTX 5050 Laptop GPU, 0 player errors
```

---

## 2. 2-Minute Screen-Record Judge Demo Script (`START_ORYON_WORLD.bat`)

1. **`0:00–0:15` — Launch:** Double-click `C:\Assistant\START_ORYON_WORLD.bat`. Show `Earth_Home` opening with the new smooth rigged **Raccoon**, companions (`Robot`, `George`, `Leela`), and top-left `ORYON` status HUD (`JEPA Step #... · Loss ... · Live Sarvam Voice`).
2. **`0:15–0:40` — Live Malayalam/English AI Voice (`G` Key):** Walk near **Leela** or **George** and press **`G`**. Judges hear **real Gemma 4 + Sarvam AI `bulbul:v3`** speaking aloud from the character's 3D `AudioSource`! Type `"നടക്ക്"` or `"drive herbie beetle"` in the bottom chat bar to show hands-free bilingual control inside Unity!
3. **`0:40–1:10` — Drive Straight Between Worlds:** Press **`Enter`** near **Herbie VW Beetle** (or **Thunder**). Hold **`W` + `Shift`** and drive straight down the continuous asphalt highway through the glowing cyan **Highway Gate → `PURANADU`** — show your car carrying right into the Kerala palm & rocket village with zero loading menu!
4. **`1:10–1:35` — Cobalt Ocean Citadel Boarding:** Click **`Cobalt`**, walk straight out along the **glowing cyan Sky-Bridge pier** past orbiting shuttles and holo-rings, press **`E`** to board the **Floating Citadel Command Deck** (holo-table, cryo cores, monitors!).
5. **`1:35–1:55` — `BridgeBay` + Live Metrics:** Click **`BridgeBay`** (9th Earth world!), show Engineer Meera + `Herbie Beetle` + the open GitHub repo (`https://github.com/ahmadshajhan/ORYON`) showing **`docs/FULL_QA_REPORT.md` (`180/180 PASS`)**.
6. **`1:55–2:00` — Closing:** *"Built solo with Sarvam AI, Ollama Gemma 4, Unity 6 & Blender 5.3. Thank you!"*

---

## 3. X (Twitter) — Free-Plan Final Submission Post (Strictly ≤ 280 chars)

```text
My #SarvamYearEndHackathon final build is live: ORYON — 9 highway-connected 3D worlds where JEPA-guided AI citizens think with local Gemma 4 & speak via @SarvamAI voices in Malayalam & English.

180/180 tests PASS. 0 leaks.
https://github.com/ahmadshajhan/ORYON
```

## 4. Discord `#submissions` Post (Copy-Paste)

```text
**ORYON — Living Virtual AI Simulation World** (Sarvam Year-End Hackathon Final Submission)

What if every character in a 3D open world had its own brain and Indian voice?
• **Sarvam AI**: Bulbul v3/v4-flash (distinct voice per character), Instant Voice Cloning (EN/ML), Saaras v4 codemix STT, 11-lang Translate & Text-LID
• **JEPA-inspired World Model + Ollama Gemma 4**: 14 persistent agents (`2.06 ms/tick`, `95.6%` error drop over 200 ticks), `2.06s` live Malayalam voice replies
• **9 Highway-Connected Unity 6 Worlds**: Drive any of 42 cars (incl. Herbie Beetle!) straight through glowing Highway Gates + board the floating Cobalt Ocean Citadel Sky-Deck
• **QA Verified**: `180/180` automated tests PASS (White-box, Black-box, Security, Perf, Visual & standalone `ORYON.exe` smoke!)

GitHub: https://github.com/ahmadshajhan/ORYON
QA Report: https://github.com/ahmadshajhan/ORYON/blob/main/docs/FULL_QA_REPORT.md
```
