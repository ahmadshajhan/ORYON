"""ORYON Multi-Agent Brain & Sarvam AI Cloud Voice Hub.

Connects Unity 3D world characters (Raccoon, Robot, George, Leela, Officer Stan,
all world NPCs, Lioness, Rabbit) to:
1. JEPA-inspired Latent World Model (`core.jepa_world`) for state/mood/credits/memory.
2. Local Ollama `gemma4:e4b` (fast fallback to `gemma4:e2b` -> contextual fallback).
3. Live Sarvam AI Cloud TTS (`bulbul:v3` distinct speaker personas + Ahmad clone for Raccoon).
4. Bilingual English + Malayalam + Manglish voice command parser driving Unity actions.
"""

from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from typing import Any

import httpx

from core.config import ROOT_DIR
from core.jepa_world import AgentRecord, get_jepa_world
from tts.sarvam_client import get_sarvam_client, normalize_lang_code

AGENT_AUDIO_DIR = ROOT_DIR / "data" / "tts_cache" / "agents"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"

PLACE_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("Earth_Puranadu", ("puranadu", "kerala", "പുറനാട്", "പുറനാട്ട്", "നാട്", "തെങ്ങ്")),
    ("Earth_Camping", ("camping", "camp", "forest", "ക്യാമ്പ്", "ക്യാമ്പിംഗ്", "കാട്")),
    ("Earth_Meadow", ("meadow", "garden", "മേഡോ", "മീഡോ", "തോട്ടം")),
    ("Earth_MotelRoad", ("motel", "highway", "മോഡൽ റോഡ്", "മോട്ടൽ", "ഹൈവേ")),
    ("Earth_SnowPeak", ("snow", "mountain", "മഞ്ഞു", "മഞ്ഞുമല", "സ്നോ")),
    ("Earth_CobaltCity", ("cobalt", "citadel", "ocean station", "കൊബാൾട്ട്", "കടൽ സ്റ്റേഷൻ", "സ്റ്റേഷൻ")),
    ("Earth_LastTide", ("last tide", "shipwreck", "beach", "ലാസ്റ്റ് ടൈഡ്", "കടൽക്കര", "ബീച്ച്")),
    ("Earth_BridgeBay", ("bridge bay", "bridge", "ബ്രിഡ്ജ്", "പാലം")),
    ("Earth_Home", ("home", "house village", "വീട്", "ഹോം")),
]

MALAYALAM_RANGE_RE = re.compile(r"[\u0D00-\u0D7F]")


def detect_ml_or_en(text: str, preferred: str = "auto") -> str:
    p = (preferred or "auto").strip().lower()
    if p.startswith("ml"):
        return "ml-IN"
    if p.startswith("en"):
        return "en-IN"
    return "ml-IN" if MALAYALAM_RANGE_RE.search(text or "") else "en-IN"


def parse_unity_voice_command(text: str) -> dict[str, Any] | None:
    """Parse English / Malayalam / Manglish voice commands into direct Unity world_interact payloads."""
    raw = (text or "").strip()
    if not raw:
        return None
    low = raw.lower()

    # Emergency / Stop
    if any(k in low for k in ("stop", "freeze", "നിർത്ത്", "നിൽക്ക്", "നിർത്തൂ")):
        return {"action": "stop"}

    # Boarding Cobalt Ocean Citadel specifically
    if any(k in low for k in ("board cobalt", "enter cobalt", "go inside station", "ocean station", "സ്റ്റേഷനിൽ കയറ്", "സ്റ്റേഷനുള്ളിൽ")):
        return {"action": "board_cobalt"}

    # Drive specific Herbie/Beetle or nearest car
    if any(k in low for k in ("herbie", "beetle", "ഹെർബി", "ബീറ്റിൽ")):
        return {"action": "drive_vehicle", "target": "beetle"}
    if any(k in low for k in ("exit car", "get out", "leave car", "ഇറങ്ങ്", "കാറിൽ നിന്ന് ഇറങ്ങ്")):
        return {"action": "exit_car"}
    if any(k in low for k in ("drive", "get in car", "take the car", "വണ്ടി ഓടിക്ക്", "കാർ ഓടിക്ക്", "കാറിൽ കയറ്")):
        return {"action": "drive_car"}

    # Enter house / building
    if any(k in low for k in ("enter house", "go inside", "open door", "വീട്ടിൽ കയറ്", "അകത്ത് കയറ്", "കതക് തുറക്ക്")):
        return {"action": "enter_building"}

    # Next / Previous connected world along highway
    if any(k in low for k in ("next world", "next earth", "അടുത്ത വേൾഡ്", "അടുത്ത ലോകം")):
        return {"action": "next_world"}

    # Named world navigation
    if any(v in low for v in ("go to", "travel to", "drive to", "take me to", "പോ", "പോകാം", "കൊണ്ടുപോ")):
        for scene, keys in PLACE_PATTERNS:
            if any(k in low for k in keys):
                return {"action": "goto_scene", "scene": scene}

    # Locomotion commands
    if any(k in low for k in ("run", "sprint", "ഓട്", "വേഗം നടക്ക്")):
        return {"action": "run"}
    if any(k in low for k in ("walk", "move forward", "നടക്ക്", "മുന്നോട്ട്")):
        return {"action": "walk"}
    if any(k in low for k in ("turn left", "left", "ഇടത്തോട്ട്")):
        return {"action": "turn_left"}
    if any(k in low for k in ("turn right", "right", "വലത്തോട്ട്")):
        return {"action": "turn_right"}
    if any(k in low for k in ("jump", "ചാട്")):
        return {"action": "jump"}
    if any(k in low for k in ("climb", "കയറ്")):
        return {"action": "climb_palm"}
    if any(k in low for k in ("shake", "കുലുക്ക്", "തേങ്ങ")):
        return {"action": "shake_palm"}
    if any(k in low for k in ("rain", "weather", "snow", "മഴ", "കാലാവസ്ഥ")):
        return {"action": "weather"}
    if any(k in low for k in ("wave", "say hi", "ഹായ്", "നമസ്കാരം")):
        return {"action": "wave"}

    # Explicit talk-to agent
    if any(k in low for k in ("talk to ", "ask ", "speak to ", "സംസാരിക്ക്")):
        m = re.search(r"(?:talk to|ask|speak to)\s+([a-zA-Z0-9_ ]{2,24})", raw, re.IGNORECASE)
        target = m.group(1).strip() if m else raw
        rec = get_jepa_world().find_agent(target)
        if rec is not None:
            return {"action": "talk_to", "agent_id": rec.agent_id, "text": raw}

    return None


async def _query_ollama_gemma(prompt: str, timeout_s: float = 28.0) -> tuple[str, str]:
    """Query local Ollama Gemma 4 (gemma4:e2b fast low-latency first, then gemma4:e4b)."""
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        for model in ("gemma4:e2b", "gemma4:e4b"):
            try:
                resp = await client.post(
                    OLLAMA_URL,
                    json={
                        "model": model,
                        "prompt": prompt,
                        "stream": False,
                        "think": False,
                        "keep_alive": "15m",
                        "options": {"temperature": 0.65, "num_predict": 64},
                    },
                )
                if resp.status_code == 200:
                    txt = str(resp.json().get("response", "")).strip()
                    txt = re.sub(r"\s+", " ", txt).strip(' "\'')
                    if txt:
                        return txt, model
            except Exception:
                continue
    return "", "fallback"


def _fallback_line(rec: AgentRecord, world: str, lang_code: str) -> str:
    if lang_code == "ml-IN":
        return f"ഹലോ അഹ്മദ്! ഞാൻ {rec.display_name}, ഇപ്പോൾ {world.replace('Earth_', '')} ലോകത്ത് എന്റെ ജോലി തുടരുകയാണ്."
    return (
        f"Hey Ahmad! I'm {rec.display_name}, working as {rec.role} in {world.replace('Earth_', '')} — "
        f"my mood is {rec.mood} and I've earned {rec.credits} credits."
    )


async def generate_and_speak_agent(
    agent_id: str,
    user_text: str,
    world: str = "Earth_Home",
    weather: str = "clear",
    language: str = "auto",
    synthesize: bool = True,
) -> dict[str, Any]:
    """Step agent JEPA state, think with Ollama Gemma 4, synthesize live Sarvam AI voice WAV."""
    jepa = get_jepa_world()
    rec = jepa.find_agent(agent_id) or jepa.agents["robot"]
    lang_code = detect_ml_or_en(user_text, preferred=language if language != "auto" else rec.default_lang)

    # Update JEPA state before replying so response reflects real live loss/mood/credits
    step_info = jepa.step_agent(rec.agent_id, weather=weather, player_near=True, world_override=world)

    lang_rule = (
        "Reply STRICTLY in natural Malayalam script (Unicode NFC), 1-2 short spoken sentences, no emojis or markdown."
        if lang_code == "ml-IN"
        else "Reply in natural spoken English, 1-2 short sentences, no emojis or markdown."
    )
    prompt = (
        f"You are {rec.display_name}, a living AI citizen inside ORYON (a multi-agent 3D simulation world created by Ahmad). "
        f"Role: {rec.role}. Personality: {rec.persona} "
        f"Current World: {world.replace('Earth_', '')}. Weather: {weather}. "
        f"JEPA mood: {rec.mood}, action: {step_info['action']}, credits: {rec.credits}, tasks done: {rec.tasks_completed}, "
        f"prediction error: {step_info['jepa_loss']:.4f}. "
        f"{lang_rule}\n"
        f"User says: {user_text}\n"
        f"{rec.display_name}:"
    )

    reply, brain_model = await _query_ollama_gemma(prompt)
    if not reply:
        reply = _fallback_line(rec, world, lang_code)

    rec.last_reply = reply
    rec.memory_log.append(f"Talked with Ahmad: '{user_text[:45]}' -> '{reply[:55]}'")
    rec.memory_log = rec.memory_log[-12:]
    jepa.save()

    audio_url = ""
    tts_engine = "none"
    tts_speaker = rec.sarvam_speaker
    if synthesize:
        AGENT_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(f"{rec.agent_id}|{lang_code}|{reply}".encode("utf-8")).hexdigest()[:16]
        wav_path = AGENT_AUDIO_DIR / f"{rec.agent_id}_{digest}.wav"
        try:
            sc = get_sarvam_client()
            if rec.use_clone:
                try:
                    res = await sc.synthesize_clone(reply, language_code=lang_code)
                except Exception:
                    res = await sc.synthesize_bulbul(
                        reply,
                        language_code=normalize_lang_code(lang_code),
                        model=rec.sarvam_model,
                        speaker=rec.sarvam_speaker,
                    )
            else:
                res = await sc.synthesize_bulbul(
                    reply,
                    language_code=normalize_lang_code(lang_code),
                    model=rec.sarvam_model,
                    speaker=rec.sarvam_speaker,
                )
            wav_path.write_bytes(res.wav_bytes)
            audio_url = f"/api/agents/audio/{wav_path.name}"
            tts_engine = res.headers.get("x-engine", rec.sarvam_model)
            tts_speaker = res.headers.get("x-speaker", rec.sarvam_speaker)
        except Exception as exc:
            tts_engine = f"tts_error:{type(exc).__name__}"

    return {
        "ok": True,
        "agent_id": rec.agent_id,
        "speaker": rec.display_name,
        "role": rec.role,
        "world": rec.world,
        "language": lang_code,
        "text": reply,
        "brain_model": brain_model,
        "tts_engine": tts_engine,
        "tts_speaker": tts_speaker,
        "audio_url": audio_url,
        "jepa": step_info,
        "timestamp": time.time(),
    }
