export type AssistantState = "LOADING" | "SLEEP" | "LISTENING" | "THINKING" | "DOING" | "SPEAKING" | "FOLLOW_UP" | "ERROR";
export type HudScene = "world" | "core" | "earth" | "solar" | "model" | "math" | "neural" | "mail" | "telemetry" | "harness" | "alerts";
export type RenderQuality = "HIGH" | "BALANCED" | "ECO";

export interface TelemetrySnapshot {
  local_time: string;
  local_time_24: string;
  date: string;
  weekday: string;
  day_phase: string;
  cpu_percent: number;
  ram_used_gb: number;
  ram_total_gb: number;
  ram_percent: number;
  battery: {
    percent: number | null;
    plugged_in: boolean | null;
    secs_left: number | null;
  };
  gpu: {
    available: boolean;
    accelerator?: string;
    vram_used_mb?: number;
    vram_total_mb?: number;
    vram_percent?: number;
    gpu_util_percent?: number;
    temp_c?: number;
  };
  network?: {
    online: boolean;
    ping_ms?: number | null;
    speed_mbps?: number | null;
  };
}

export interface HudConfig {
  boot_sequence: boolean;
  ambient_idle_sec: number;
  ui_sounds: boolean;
  reduce_motion: boolean;
  high_contrast: boolean;
  live_captions: boolean;
  performance_governor: boolean;
}

export interface TurnTimings {
  wake_ms: number;
  vad_ms: number;
  stt_ms: number;
  llm_ttft_ms: number;
  tts_first_chunk_ms: number;
  total_ms: number;
}

export interface AlertItem {
  id: string;
  level: "info" | "warn" | "critical";
  title: string;
  message: string;
  ts: number;
}

export interface Tier2Confirm {
  action_id: string;
  tool_name: string;
  args: Record<string, unknown>;
  summary: string;
}

export interface MathPayload {
  kind: "equation" | "calculus" | "matrix" | "vectors" | "plot";
  latex?: string;
  solutions?: string[];
  result?: unknown;
  vectors?: { label: string; coords: number[]; color: string }[];
  dot_product?: number;
  cross_product?: number[];
  angle_deg?: number;
  mode?: "2d" | "3d";
  x?: number[];
  y?: number[];
  z?: number[][];
  points?: number[][];
  expression?: string;
}

export interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
  ts: number;
}

export interface GestureTelemetry {
  active: boolean;
  hands: number;
  mode: string;
  fps: number;
  holisticYaw: number;
  holisticPitch: number;
  cursor: { x: number; y: number } | null;
  dwellProgress: number;
  landmarks: Array<Array<{ x: number; y: number; z: number }>>;
}

export interface PlanStep {
  id: number;
  action: string;
  args: Record<string, unknown>;
  label: string;
  status: "pending" | "running" | "done" | "cancelled" | "blocked" | "error";
  tier: number;
  requires_confirm: boolean;
  note?: string;
}

export interface PlanSnapshot {
  heard: string;
  language: string;
  mode: "planning" | "execute" | "cancel" | "cancelled" | "clarify" | "chat";
  steps: PlanStep[];
  ack_text: string;
  clarify_question: string;
  confidence: number;
  source: string;
}
