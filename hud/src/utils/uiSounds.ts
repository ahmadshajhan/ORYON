import type { ThemeName } from "../theme";

export type UiSoundKind = "click" | "chime" | "alert" | "boot" | "confirm";

let audioCtx: AudioContext | null = null;

function getCtx(): AudioContext | null {
  if (typeof window === "undefined") return null;
  if (!audioCtx) {
    const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (Ctor) audioCtx = new Ctor();
  }
  return audioCtx;
}

const THEME_BASE_HZ: Record<ThemeName, number> = {
  FROST: 587.33,
  POLAR_NIGHT: 493.88,
  FORGE: 440,
  VIRIDIAN: 523.25,
  CRIMSON: 392,
  CONTRAST: 493.88,
};

export function playUiSound(kind: UiSoundKind, theme: ThemeName, enabled: boolean): void {
  if (!enabled) return;
  try {
    const ctx = getCtx();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume();

    const base = THEME_BASE_HZ[theme] ?? 440;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);

    if (kind === "click") {
      osc.type = "triangle";
      osc.frequency.setValueAtTime(base * 1.5, now);
      osc.frequency.exponentialRampToValueAtTime(base * 0.9, now + 0.05);
      gain.gain.setValueAtTime(0.035, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.055);
      osc.start(now);
      osc.stop(now + 0.06);
    } else if (kind === "confirm") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(base, now);
      osc.frequency.setValueAtTime(base * 1.25, now + 0.06);
      gain.gain.setValueAtTime(0.05, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.16);
      osc.start(now);
      osc.stop(now + 0.17);
    } else if (kind === "alert") {
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(base * 0.75, now);
      osc.frequency.linearRampToValueAtTime(base * 1.1, now + 0.12);
      gain.gain.setValueAtTime(0.04, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
      osc.start(now);
      osc.stop(now + 0.2);
    } else if (kind === "boot") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(base * 0.5, now);
      osc.frequency.exponentialRampToValueAtTime(base * 1.5, now + 0.28);
      gain.gain.setValueAtTime(0.045, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.34);
      osc.start(now);
      osc.stop(now + 0.35);
    } else {
      osc.type = "sine";
      osc.frequency.setValueAtTime(base, now);
      gain.gain.setValueAtTime(0.03, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
      osc.start(now);
      osc.stop(now + 0.13);
    }
  } catch {
    // Ignore audio context block before user gesture
  }
}
