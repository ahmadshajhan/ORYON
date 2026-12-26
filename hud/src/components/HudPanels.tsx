import { useEffect, useState } from "react";
import * as SymbolicRenderer from "katex";
import type {
  AlertItem,
  AssistantState,
  ChatTurn,
  GestureTelemetry,
  HudScene,
  MathPayload,
  TelemetrySnapshot,
  Tier2Confirm,
  TurnTimings,
} from "../types";
import { getTimeGreeting, type ThemeName, type ThemePalette } from "../theme";

export function SymbolFormula({ latex }: { latex: string }) {
  const html = SymbolicRenderer.renderToString(latex, { throwOnError: false, displayMode: true });
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}

interface TopBarProps {
  palette: ThemePalette;
  themeName: ThemeName;
  onThemeChange: (t: ThemeName) => void;
  assistantState: AssistantState;
  statusDetail?: string;
  gpuLabel?: string;
  liveFps?: number;
  isDedicatedGpu?: boolean;
  language: string;
  onLanguageChange: (l: string) => void;
  telemetry: TelemetrySnapshot | null;
  quality: "HIGH" | "BALANCED" | "ECO";
  gesturesOn: boolean;
  onToggleGestures: () => void;
  airDrawOn: boolean;
  onToggleAirDraw: () => void;
  privacyScreen: boolean;
  onTogglePrivacy: () => void;
  ownerLock: boolean;
  onToggleOwnerLock: () => void;
  focusMode: boolean;
  onToggleFocus: () => void;
  alertsCount: number;
  onToggleAlertsDrawer: () => void;
  onOpenPalette: () => void;
  onOpenWizard: () => void;
  debugOn: boolean;
  devMode: boolean;
  onToggleDebug: () => void;
  onEmergencyStop: () => void;
  handsDetected?: number;
  audioLevel?: number;
}

export function TopBar({
  palette,
  themeName,
  onThemeChange,
  assistantState,
  statusDetail = "",
  gpuLabel = "",
  liveFps = 0,
  isDedicatedGpu = false,
  language,
  onLanguageChange,
  telemetry,
  quality,
  gesturesOn,
  onToggleGestures,
  privacyScreen,
  onTogglePrivacy,
  ownerLock,
  onToggleOwnerLock,
  focusMode,
  onToggleFocus,
  alertsCount,
  onToggleAlertsDrawer,
  onOpenPalette,
  onEmergencyStop,
  handsDetected = 0,
  audioLevel = 0,
}: TopBarProps) {
  const [clock, setClock] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setClock(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  const tg = getTimeGreeting(clock.getHours());
  const batPct = telemetry?.battery?.percent;
  const plugged = telemetry?.battery?.plugged_in;

  return (
    <header
      className="hud-panel"
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "7px 16px",
        margin: "10px 14px 0",
        borderRadius: 999,
        gap: "12px",
        zIndex: 25,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
        <div
          style={{
            width: 10,
            height: 10,
            borderRadius: "50%",
            background:
              assistantState === "ERROR"
                ? "#EF4444"
                : assistantState === "LOADING"
                ? "#F59E0B"
                : assistantState === "DOING"
                ? "#38BDF8"
                : assistantState === "SPEAKING"
                ? palette.accent
                : assistantState === "LISTENING" || audioLevel > 0.05
                ? "#34D399"
                : palette.primary,
            boxShadow: `0 0 ${Math.round(10 + audioLevel * 14)}px ${assistantState === "ERROR" ? "#EF4444" : palette.primary}`,
            transform: `scale(${1 + Math.min(0.45, audioLevel * 0.6)})`,
            transition: "transform 80ms ease",
          }}
        />
        <span className="font-hud" style={{ fontSize: "13px", color: palette.secondary, fontWeight: 700, whiteSpace: "nowrap" }}>
          ORYON
        </span>
        <span style={{ fontSize: "11px", color: palette.muted, whiteSpace: "nowrap" }} title={statusDetail || assistantState}>
          {tg.greeting} •{" "}
          <strong
            style={{
              color:
                assistantState === "ERROR"
                  ? "#F87171"
                  : assistantState === "LOADING"
                  ? "#FBBF24"
                  : assistantState === "DOING"
                  ? "#38BDF8"
                  : assistantState === "SPEAKING"
                  ? palette.accent
                  : assistantState === "LISTENING"
                  ? "#34D399"
                  : palette.secondary,
            }}
          >
            {assistantState}
          </strong>
        </span>
      </div>

      <div className="font-mono-hud" style={{ display: "flex", alignItems: "center", gap: "12px", fontSize: "11px", whiteSpace: "nowrap" }}>
        <span>
          <strong style={{ color: palette.secondary }}>{clock.toLocaleTimeString()}</strong>
        </span>
        <span>
          BAT{" "}
          <strong style={{ color: batPct !== null && batPct !== undefined && batPct <= 20 ? palette.alert : palette.accent }}>
            {batPct !== null && batPct !== undefined ? `${batPct}%${plugged ? "⚡" : ""}` : "AC"}
          </strong>
        </span>
        <span>
          NET{" "}
          <strong
            style={{
              color:
                telemetry?.network?.online === false || (telemetry?.network?.speed_mbps ?? 10) < 1.5
                  ? palette.alert
                  : palette.accent,
            }}
          >
            {telemetry?.network?.online === false
              ? "OFF"
              : telemetry?.network?.speed_mbps != null
              ? `${telemetry.network.speed_mbps}M`
              : "OK"}
          </strong>
        </span>
        <span>
          CPU <strong style={{ color: palette.text }}>{telemetry?.cpu_percent ?? 0}%</strong>
        </span>
        {liveFps > 0 && (
          <span title={gpuLabel || "WebGL GPU"}>
            <strong style={{ color: isDedicatedGpu ? "#34D399" : "#FBBF24" }}>
              {liveFps} FPS
            </strong>
          </span>
        )}
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: "5px" }}>
        {(["POLAR_NIGHT", "FROST", "FORGE"] as ThemeName[]).map((t) => (
          <button
            key={t}
            className="hud-btn hud-dwell-target"
            data-active={themeName === t}
            onClick={() => onThemeChange(t)}
          >
            {t === "FROST" ? "ICE" : t === "POLAR_NIGHT" ? "BLACK" : t}
          </button>
        ))}
        <button
          className="hud-btn hud-dwell-target"
          data-active={language === "ml"}
          onClick={() => onLanguageChange(language === "ml" ? "auto" : "ml")}
          title="Toggle Malayalam / Auto"
        >
          {language === "ml" ? "മലയാളം" : language.toUpperCase()}
        </button>
        <button className="hud-btn hud-dwell-target" data-active={gesturesOn} onClick={onToggleGestures}>
          {gesturesOn ? `HANDS (${handsDetected})` : "HANDS OFF"}
        </button>
        <button className="hud-btn hud-dwell-target" data-active={ownerLock} onClick={onToggleOwnerLock}>
          {ownerLock ? "AHMAD LOCK" : "ANY"}
        </button>
        <button className="hud-btn hud-dwell-target" data-active={!focusMode} onClick={onToggleFocus}>
          PANELS
        </button>
        <button className="hud-btn hud-dwell-target" onClick={onToggleAlertsDrawer}>
          ALERTS{alertsCount > 0 ? ` (${alertsCount})` : ""}
        </button>
        <button className="hud-btn hud-dwell-target" onClick={onOpenPalette}>
          CMD
        </button>
        <button className="hud-btn hud-btn-danger hud-dwell-target" onClick={onEmergencyStop}>
          STOP
        </button>
      </div>
    </header>
  );
}

interface LeftTranscriptProps {
  palette: ThemePalette;
  turns: ChatTurn[];
  streamingReply: string;
  inputText: string;
  onInputChange: (v: string) => void;
  onSend: () => void;
  onPushToTalk: () => void;
  mathData: MathPayload | null;
  privacyScreen: boolean;
}

export function LeftTranscriptPanel({
  palette,
  turns,
  streamingReply,
  inputText,
  onInputChange,
  onSend,
  onPushToTalk,
  mathData,
  privacyScreen,
}: LeftTranscriptProps) {
  return (
    <aside
      className="hud-panel hud-bracket hud-side-panel"
      style={{
        width: "clamp(210px, 19.5vw, 275px)",
        minWidth: 0,
        display: "flex",
        flexDirection: "column",
        padding: 12,
        gap: 10,
        zIndex: 15,
        maxHeight: "100%",
      }}
    >
      <div className="font-hud" style={{ fontSize: "12px", color: palette.primary }}>
        VOICE & DIALOG STREAM
      </div>

      {mathData?.latex && (
        <div
          style={{
            border: `1px solid ${palette.primary}`,
            background: "rgba(255, 107, 26, 0.08)",
            padding: "8px 10px",
            borderRadius: 4,
            overflowX: "auto",
          }}
        >
          <div className="font-hud" style={{ fontSize: "10px", color: palette.accent, marginBottom: 4 }}>
            MATH LAB // SYMBOLIC
          </div>
          <div style={{ fontSize: "0.78em" }}>
            <SymbolFormula latex={mathData.latex} />
          </div>
        </div>
      )}

      <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8, paddingRight: 4 }}>
        {turns.map((t) => (
          <div
            key={t.id}
            style={{
              padding: "8px 10px",
              borderRadius: 4,
              borderLeft: `2px solid ${t.role === "user" ? palette.accent : palette.primary}`,
              background: t.role === "user" ? "rgba(53, 224, 138, 0.06)" : "rgba(255, 107, 26, 0.07)",
              fontSize: "13px",
              lineHeight: 1.4,
            }}
          >
            <div className="font-hud" style={{ fontSize: "10px", color: t.role === "user" ? palette.accent : palette.secondary }}>
              {t.role === "user" ? "YOU" : "ORYON"}
            </div>
            <div className={privacyScreen ? "privacy-blur" : ""}>{t.text}</div>
          </div>
        ))}
        {streamingReply && (
          <div
            style={{
              padding: "8px 10px",
              borderRadius: 4,
              borderLeft: `2px solid ${palette.secondary}`,
              background: "rgba(255, 194, 71, 0.09)",
              fontSize: "13px",
            }}
          >
            <div className="font-hud" style={{ fontSize: "10px", color: palette.secondary }}>
              ORYON (LIVE)
            </div>
            <div className={privacyScreen ? "privacy-blur" : ""}>{streamingReply}</div>
          </div>
        )}
      </div>

      <div style={{ display: "flex", gap: 6 }}>
        <input
          value={inputText}
          onChange={(e) => onInputChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") onSend();
          }}
          placeholder="Ask ORYON (ML / EN)..."
          style={{
            flex: 1,
            minWidth: 0,
            background: palette.surface,
            border: `1px solid ${palette.primary}`,
            color: palette.text,
            padding: "8px 10px",
            fontSize: "13px",
            outline: "none",
            fontFamily: "inherit",
            borderRadius: 4,
          }}
        />
        <button className="hud-btn hud-dwell-target" onClick={onSend}>
          SEND
        </button>
        <button className="hud-btn hud-dwell-target" onClick={onPushToTalk} title="Ctrl+Space">
          MIC
        </button>
      </div>
    </aside>
  );
}

interface RightVaultPanelProps {
  palette: ThemePalette;
  scene: HudScene;
  telemetry: TelemetrySnapshot | null;
  timings: TurnTimings;
  alerts: AlertItem[];
  privacyScreen: boolean;
  onRunCompare: (prompt: string) => Promise<unknown>;
}

export function RightVaultPanel({
  palette,
  scene,
  telemetry,
  timings,
  alerts,
  privacyScreen,
  onRunCompare,
}: RightVaultPanelProps) {
  const [fileQuery, setFileQuery] = useState("");
  const [files, setFiles] = useState<Array<{ name: string; path: string; size_kb: number }>>([]);
  const [harnessData, setHarnessData] = useState<{
    draft_memory: Array<{ id: number; model_name: string; latency_ms: number; score: number; selected: number; draft_text: string }>;
    harness_memory: Array<{ namespace: string; mem_key: string; content: string }>;
  } | null>(null);
  const [cmpPrompt, setCmpPrompt] = useState("Explain quantum entanglement in one crisp sentence.");
  const [comparing, setComparing] = useState(false);

  useEffect(() => {
    fetch(`/api/files?q=${encodeURIComponent(fileQuery)}`)
      .then((r) => r.json())
      .then(setFiles)
      .catch(() => {});
  }, [fileQuery]);

  const refreshHarness = () => {
    fetch("/api/harness/memory")
      .then((r) => r.json())
      .then(setHarnessData)
      .catch(() => {});
  };

  useEffect(() => {
    if (scene === "harness") refreshHarness();
  }, [scene]);

  return (
    <aside
      className="hud-panel hud-bracket hud-side-panel"
      style={{
        width: "clamp(210px, 19.5vw, 275px)",
        minWidth: 0,
        display: "flex",
        flexDirection: "column",
        padding: 12,
        gap: 10,
        zIndex: 15,
        overflowY: "auto",
      }}
    >
      <div className="font-hud" style={{ fontSize: "12px", color: palette.secondary }}>
        {scene === "harness"
          ? "HARNESS & LOCAL VAULT"
          : scene === "alerts"
            ? "ALERTS & TIMERS"
            : "SYSTEM TELEMETRY & ALERTS"}
      </div>

      {/* Live Telemetry Bars */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, fontSize: "12px" }}>
        <div style={{ border: "1px solid rgba(255,194,71,0.2)", padding: 8 }}>
          <div style={{ color: palette.muted, fontSize: "10px" }}>CPU LOAD</div>
          <div className="font-mono-hud" style={{ color: palette.secondary, fontSize: "16px" }}>
            {telemetry?.cpu_percent ?? 0}%
          </div>
        </div>
        <div style={{ border: "1px solid rgba(255,194,71,0.2)", padding: 8 }}>
          <div style={{ color: palette.muted, fontSize: "10px" }}>RAM USAGE</div>
          <div className="font-mono-hud" style={{ color: palette.accent, fontSize: "16px" }}>
            {telemetry?.ram_used_gb ?? 0}/{telemetry?.ram_total_gb ?? 16} GB
          </div>
        </div>
        <div style={{ border: "1px solid rgba(255,194,71,0.2)", padding: 8 }}>
          <div style={{ color: palette.muted, fontSize: "10px" }}>GPU TEMP</div>
          <div className="font-mono-hud" style={{ color: palette.primary, fontSize: "16px" }}>
            {telemetry?.gpu?.temp_c ?? "--"}°C
          </div>
        </div>
        <div style={{ border: "1px solid rgba(255,194,71,0.2)", padding: 8 }}>
          <div style={{ color: palette.muted, fontSize: "10px" }}>TOTAL LATENCY</div>
          <div className="font-mono-hud" style={{ color: palette.text, fontSize: "16px" }}>
            {timings.total_ms.toFixed(0)} ms
          </div>
        </div>
      </div>

      {/* Harness & Local File Explorer */}
      {scene === "harness" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div className="font-hud" style={{ fontSize: "11px", color: palette.accent }}>
            CANDIDATE STRATEGY COMPARISON
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            <input
              value={cmpPrompt}
              onChange={(e) => setCmpPrompt(e.target.value)}
              style={{
                flex: 1,
                minWidth: 0,
                background: "rgba(10,8,6,0.9)",
                border: `1px solid ${palette.primary}`,
                color: palette.text,
                padding: "4px 6px",
                fontSize: "11px",
              }}
            />
            <button
              className="hud-btn hud-dwell-target"
              style={{ flexShrink: 0, padding: "4px 8px" }}
              disabled={comparing}
              onClick={async () => {
                setComparing(true);
                try {
                  await onRunCompare(cmpPrompt);
                  refreshHarness();
                } finally {
                  setComparing(false);
                }
              }}
            >
              {comparing ? "..." : "COMPARE"}
            </button>
          </div>
          {harnessData?.draft_memory?.slice(0, 4).map((d) => (
            <div
              key={d.id}
              style={{
                padding: 6,
                border: `1px solid ${d.selected ? palette.accent : "rgba(255,194,71,0.2)"}`,
                fontSize: "11px",
              }}
            >
              <div className={`font-mono-hud ${privacyScreen ? "privacy-blur" : ""}`} style={{ color: d.selected ? palette.accent : palette.secondary }}>
                {d.model_name} • {d.latency_ms}ms • score {d.score} {d.selected ? "★" : ""}
              </div>
              <div className={privacyScreen ? "privacy-blur" : ""} style={{ color: palette.muted }}>{d.draft_text.slice(0, 120)}</div>
            </div>
          ))}

          <div className="font-hud" style={{ fontSize: "11px", color: palette.secondary, marginTop: 6 }}>
            ORYON LOCAL FILE VAULT
          </div>
          <input
            value={fileQuery}
            onChange={(e) => setFileQuery(e.target.value)}
            placeholder="Search workspace / Desktop / Docs..."
            style={{
              background: "rgba(10,8,6,0.9)",
              border: `1px solid ${palette.primary}`,
              color: palette.text,
              padding: "5px 8px",
              fontSize: "12px",
            }}
          />
          <div style={{ maxHeight: 150, overflowY: "auto", display: "flex", flexDirection: "column", gap: 4 }}>
            {files.slice(0, 8).map((f) => (
              <div
                key={f.path}
                style={{
                  padding: "4px 6px",
                  borderBottom: "1px solid rgba(255,194,71,0.12)",
                  fontSize: "11px",
                  display: "flex",
                  justifyContent: "space-between",
                }}
              >
                <span className={privacyScreen ? "privacy-blur" : ""} style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 220 }}>
                  {f.name}
                </span>
                <span style={{ color: palette.muted }}>{f.size_kb} KB</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Stage Timing Waterfall when Telemetry scene active */}
      {scene === "telemetry" && (
        <div style={{ border: "1px solid rgba(255,194,71,0.25)", padding: 8, fontSize: "11px" }}>
          <div className="font-hud" style={{ color: palette.secondary, marginBottom: 6 }}>
            PIPELINE LATENCY BREAKDOWN
          </div>
          {[
            ["Wake -> Listen", timings.wake_ms, 500],
            ["VAD End-of-Speech", timings.vad_ms, 800],
            ["EARS Transcribe", timings.stt_ms, 1000],
            ["CORE First Token", timings.llm_ttft_ms, 1500],
            ["VOICE First Chunk", timings.tts_first_chunk_ms, 1500],
            ["End-to-End Total", timings.total_ms, 3000],
          ].map(([label, val, target]) => {
            const num = Number(val);
            const pct = Math.min(100, (num / Number(target)) * 100);
            return (
              <div key={String(label)} style={{ marginBottom: 5 }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: palette.muted }}>{label}</span>
                  <span className="font-mono-hud" style={{ color: num > Number(target) ? palette.alert : palette.accent }}>
                    {num.toFixed(0)} ms
                  </span>
                </div>
                <div style={{ height: 4, background: "#1E1812", marginTop: 2 }}>
                  <div style={{ width: `${pct}%`, height: "100%", background: num > Number(target) ? palette.alert : palette.primary }} />
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Alerts Feed */}
      <div className="font-hud" style={{ fontSize: "11px", color: palette.secondary }}>
        PROACTIVE ALERT FEED
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        {alerts.length === 0 ? (
          <div style={{ fontSize: "12px", color: palette.muted }}>All subsystems nominal.</div>
        ) : (
          alerts.slice(0, 6).map((a) => (
            <div
              key={a.id}
              style={{
                padding: "6px 8px",
                borderLeft: `3px solid ${
                  a.level === "critical" ? palette.alert : a.level === "warn" ? palette.secondary : palette.accent
                }`,
                background: "rgba(255, 107, 26, 0.05)",
                fontSize: "12px",
              }}
            >
              <div className="font-hud" style={{ fontSize: "10px", color: palette.secondary }}>
                {a.title}
              </div>
              <div className={privacyScreen ? "privacy-blur" : ""}>{a.message}</div>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}

export function Tier2Modal({
  palette,
  confirm,
  onDecision,
}: {
  palette: ThemePalette;
  confirm: Tier2Confirm;
  onDecision: (approved: boolean) => void;
}) {
  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(10, 8, 6, 0.82)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        zIndex: 50,
      }}
    >
      <div
        className="hud-panel hud-bracket"
        style={{
          width: 440,
          padding: 20,
          borderColor: palette.alert,
          boxShadow: "0 0 36px rgba(255, 59, 59, 0.35)",
        }}
      >
        <div className="font-hud" style={{ color: palette.alert, fontSize: "14px", marginBottom: 8 }}>
          TIER 2 AUTHORIZATION REQUIRED
        </div>
        <div className="font-mono-hud" style={{ fontSize: "13px", marginBottom: 14, color: palette.text }}>
          {confirm.summary}
        </div>
        <div style={{ fontSize: "12px", color: palette.muted, marginBottom: 16 }}>
          Say &ldquo;Yes&rdquo; / &ldquo;അതെ&rdquo;, show Thumbs-Up gesture, or click Approve below.
        </div>
        <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
          <button className="hud-btn hud-btn-danger hud-dwell-target" onClick={() => onDecision(false)}>
            CANCEL
          </button>
          <button className="hud-btn hud-dwell-target" onClick={() => onDecision(true)}>
            APPROVE ACTION
          </button>
        </div>
      </div>
    </div>
  );
}

export function DebugOverlay({
  palette,
  gesture,
  timings,
  videoRef,
  debugCanvasRef,
}: {
  palette: ThemePalette;
  gesture: GestureTelemetry;
  timings: TurnTimings;
  videoRef: React.RefObject<HTMLVideoElement | null>;
  debugCanvasRef: React.RefObject<HTMLCanvasElement | null>;
}) {
  return (
    <div
      className="hud-panel"
      style={{
        position: "fixed",
        bottom: 68,
        left: "50%",
        transform: "translateX(-50%)",
        padding: 10,
        zIndex: 40,
        display: "flex",
        gap: 14,
        alignItems: "center",
      }}
    >
      <div style={{ position: "relative", width: 200, height: 150, border: `1px solid ${palette.primary}` }}>
        <video
          ref={videoRef}
          muted
          playsInline
          style={{ width: "100%", height: "100%", objectFit: "cover", transform: "scaleX(-1)" }}
        />
        <canvas
          ref={debugCanvasRef}
          width={200}
          height={150}
          style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}
        />
      </div>
      <div className="font-mono-hud" style={{ fontSize: "11px", lineHeight: 1.5 }}>
        <div style={{ color: palette.secondary }}>VISION // HAND & HEAD TELEMETRY</div>
        <div>Hands: {gesture.hands} | Mode: {gesture.mode} | Vision FPS: {gesture.fps}</div>
        <div>Head Parallax: yaw={gesture.holisticYaw.toFixed(2)} pitch={gesture.holisticPitch.toFixed(2)}</div>
        <div>Wake: {timings.wake_ms}ms | VAD: {timings.vad_ms}ms | EARS: {timings.stt_ms}ms</div>
        <div>CORE TTFT: {timings.llm_ttft_ms}ms | VOICE Chunk: {timings.tts_first_chunk_ms}ms | Total: {timings.total_ms}ms</div>
      </div>
    </div>
  );
}
