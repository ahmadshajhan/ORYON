import { useEffect, useMemo, useState } from "react";
import type { ThemeName, ThemePalette } from "../theme";
import type { AlertItem, GestureTelemetry, HudScene } from "../types";

const BOOT_SYSTEMS = [
  "CORE // REASONING BUS",
  "VOICE // SPEECH SYNTHESIS",
  "EARS // ACOUSTIC CAPTURE",
  "VISION // SPATIAL TRACKER",
  "MAIL // LOCAL GATEWAY",
  "MATH // SYMBOLIC ENGINE",
  "NEURAL LAB // TENSOR WORKER",
];

export function BootSequenceOverlay({
  palette,
  onDone,
}: {
  palette: ThemePalette;
  onDone: () => void;
}) {
  const [step, setStep] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setStep((prev) => {
        if (prev + 1 >= BOOT_SYSTEMS.length) {
          window.clearInterval(id);
          window.setTimeout(onDone, 450);
          return BOOT_SYSTEMS.length;
        }
        return prev + 1;
      });
    }, 220);
    return () => window.clearInterval(id);
  }, [onDone]);

  return (
    <div
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 80,
        background: "rgba(10, 8, 6, 0.94)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        flexDirection: "column",
        gap: 20,
      }}
    >
      <div
        style={{
          width: 140,
          height: 140,
          borderRadius: "50%",
          border: `3px solid ${palette.primary}`,
          boxShadow: `0 0 36px ${palette.ringGlow}, inset 0 0 24px ${palette.ringGlow}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          position: "relative",
        }}
      >
        <div
          style={{
            width: 94,
            height: 94,
            borderRadius: "50%",
            border: `2px dashed ${palette.secondary}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <span className="font-hud" style={{ color: palette.secondary, fontSize: 16, fontWeight: 700 }}>
            ORYON
          </span>
        </div>
      </div>

      <div className="hud-panel hud-bracket" style={{ width: 380, maxWidth: "90vw", padding: 16 }}>
        <div className="font-hud" style={{ fontSize: 12, color: palette.secondary, marginBottom: 10 }}>
          SYSTEM INITIALIZATION // LOCAL STACK
        </div>
        <div className="font-mono-hud" style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 11 }}>
          {BOOT_SYSTEMS.map((label, idx) => {
            const ready = idx < step;
            return (
              <div key={label} style={{ display: "flex", justifyContent: "space-between", opacity: idx <= step ? 1 : 0.35 }}>
                <span>{label}</span>
                <span style={{ color: ready ? palette.accent : palette.secondary }}>
                  {ready ? "[ONLINE]" : "[CHECK]"}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      <button className="hud-btn" onClick={onDone}>
        SKIP BOOT
      </button>
    </div>
  );
}

export function IdleAmbientOverlay({
  palette,
  privacyScreen,
  onWake,
}: {
  palette: ThemePalette;
  privacyScreen: boolean;
  onWake: () => void;
}) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);

  return (
    <div
      onClick={onWake}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 35,
        background: "radial-gradient(circle at center, rgba(10,8,6,0.25) 0%, rgba(10,8,6,0.78) 75%)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        cursor: "pointer",
        textAlign: "center",
      }}
    >
      <div className={`font-hud ${privacyScreen ? "privacy-blur" : ""}`} style={{ fontSize: 54, color: palette.secondary, fontWeight: 700 }}>
        {now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
      </div>
      <div className="font-mono-hud" style={{ fontSize: 13, color: palette.muted, marginTop: 6 }}>
        ORYON AMBIENT WATCH • SPEAK, WAVE HAND, OR CLICK TO WAKE
      </div>
    </div>
  );
}

export interface PaletteAction {
  id: string;
  label: string;
  hint: string;
  run: () => void;
}

export function CommandPalette({
  palette,
  scenes,
  onClose,
  onSelectScene,
  onSelectTheme,
  onRunCommand,
  onTogglePrivacy,
  onToggleFocus,
  onToggleReduceMotion,
  onToggleSounds,
  onToggleCaptions,
  onOpenWizard,
  onEnterAmbient,
}: {
  palette: ThemePalette;
  scenes: HudScene[];
  onClose: () => void;
  onSelectScene: (s: HudScene) => void;
  onSelectTheme: (t: ThemeName) => void;
  onRunCommand: (text: string) => void;
  onTogglePrivacy: () => void;
  onToggleFocus: () => void;
  onToggleReduceMotion: () => void;
  onToggleSounds: () => void;
  onToggleCaptions: () => void;
  onOpenWizard: () => void;
  onEnterAmbient: () => void;
}) {
  const [query, setQuery] = useState("");
  const actions = useMemo<PaletteAction[]>(() => {
    const base: PaletteAction[] = [
      ...scenes.map((s) => ({
        id: `scene-${s}`,
        label: `Switch View: ${s.toUpperCase()}`,
        hint: "SCENE",
        run: () => onSelectScene(s),
      })),
      ...(["FROST", "POLAR_NIGHT", "FORGE", "VIRIDIAN", "CRIMSON", "CONTRAST"] as ThemeName[]).map((t) => ({
        id: `theme-${t}`,
        label: `Theme: ${t}`,
        hint: "PALETTE",
        run: () => onSelectTheme(t),
      })),
      { id: "priv", label: "Toggle Privacy Screen (Blur Sensitive Data)", hint: "PRIVACY", run: onTogglePrivacy },
      { id: "focus", label: "Toggle Focus Mode (Hide Side Panels)", hint: "LAYOUT", run: onToggleFocus },
      { id: "motion", label: "Toggle Reduce Motion", hint: "ACCESSIBILITY", run: onToggleReduceMotion },
      { id: "sound", label: "Toggle UI Audio Chimes", hint: "AUDIO", run: onToggleSounds },
      { id: "cap", label: "Toggle Live Speech Captions", hint: "CAPTIONS", run: onToggleCaptions },
      { id: "wiz", label: "Open Gesture Calibration Wizard", hint: "VISION", run: onOpenWizard },
      { id: "amb", label: "Enter Idle Ambient Mode", hint: "AMBIENT", run: onEnterAmbient },
    ];
    const q = query.trim().toLowerCase();
    return q ? base.filter((a) => a.label.toLowerCase().includes(q) || a.hint.toLowerCase().includes(q)) : base;
  }, [
    query,
    scenes,
    onSelectScene,
    onSelectTheme,
    onTogglePrivacy,
    onToggleFocus,
    onToggleReduceMotion,
    onToggleSounds,
    onToggleCaptions,
    onOpenWizard,
    onEnterAmbient,
  ]);

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 70,
        background: "rgba(10, 8, 6, 0.72)",
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "center",
        paddingTop: "12vh",
      }}
    >
      <div
        className="hud-panel hud-bracket"
        onClick={(e) => e.stopPropagation()}
        style={{ width: 520, maxWidth: "92vw", padding: 14, display: "flex", flexDirection: "column", gap: 10 }}
      >
        <div className="font-hud" style={{ fontSize: 12, color: palette.secondary, display: "flex", justifyContent: "space-between" }}>
          <span>COMMAND PALETTE // CTRL+K</span>
          <span style={{ color: palette.muted }}>ESC TO CLOSE</span>
        </div>
        <input
          autoFocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Escape") onClose();
            if (e.key === "Enter") {
              if (actions.length > 0 && !query.includes(" ")) {
                actions[0].run();
                onClose();
              } else if (query.trim()) {
                onRunCommand(query.trim());
                onClose();
              }
            }
          }}
          placeholder="Search commands, scenes, themes, or type request to ORYON..."
          style={{
            background: palette.surface,
            border: `1px solid ${palette.primary}`,
            color: palette.text,
            padding: "8px 10px",
            fontSize: 13,
            outline: "none",
          }}
        />
        <div style={{ maxHeight: 280, overflowY: "auto", display: "flex", flexDirection: "column", gap: 4 }}>
          {actions.map((a) => (
            <button
              key={a.id}
              className="hud-btn"
              style={{ display: "flex", justifyContent: "space-between", textAlign: "left", padding: "7px 10px" }}
              onClick={() => {
                a.run();
                onClose();
              }}
            >
              <span>{a.label}</span>
              <span style={{ color: palette.secondary }}>{a.hint}</span>
            </button>
          ))}
          {query.trim() && (
            <button
              className="hud-btn"
              style={{ borderColor: palette.accent, color: palette.accent }}
              onClick={() => {
                onRunCommand(query.trim());
                onClose();
              }}
            >
              Ask ORYON: &ldquo;{query.trim()}&rdquo;
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export function GestureWizardModal({
  palette,
  gesture,
  gesturesOn,
  onEnableGestures,
  onClose,
}: {
  palette: ThemePalette;
  gesture: GestureTelemetry;
  gesturesOn: boolean;
  onEnableGestures: () => void;
  onClose: () => void;
}) {
  const steps = [
    ["1. Pinch + Drag", "Rotate orbital scenes, inspect nodes, or drag controls."],
    ["2. Two-Hand Spread / Pinch", "Zoom 3D holograms smoothly in or out."],
    ["3. Wrist Swipe Left / Right", "Cycle scenes (Core, Earth, Solar, Math Lab, Vault)."],
    ["4. Thumbs-Up Hold", "Confirm sensitive Tier 2 actions or start training."],
    ["5. Open Palm Hold", "Trigger immediate voice/audio Emergency Stop."],
    ["6. Index Point Dwell", "Hover a HUD control for 0.8s to click hands-free."],
  ];

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 65,
        background: "rgba(10, 8, 6, 0.78)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <div
        className="hud-panel hud-bracket"
        onClick={(e) => e.stopPropagation()}
        style={{ width: 480, maxWidth: "92vw", padding: 18, display: "flex", flexDirection: "column", gap: 12 }}
      >
        <div className="font-hud" style={{ fontSize: 13, color: palette.secondary }}>
          VISION CALIBRATION & GESTURE GUIDE
        </div>
        <div className="font-mono-hud" style={{ fontSize: 11, color: gesture.hands > 0 ? palette.accent : palette.muted }}>
          SENSOR: {gesturesOn ? `ACTIVE (${gesture.hands} hand(s) • ${gesture.fps} FPS • mode=${gesture.mode})` : "STANDBY"}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          {steps.map(([title, desc]) => (
            <div key={title} style={{ borderLeft: `2px solid ${palette.primary}`, paddingLeft: 10 }}>
              <div className="font-hud" style={{ fontSize: 11, color: palette.secondary }}>{title}</div>
              <div style={{ fontSize: 12, color: palette.text }}>{desc}</div>
            </div>
          ))}
        </div>
        <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
          {!gesturesOn && (
            <button className="hud-btn" onClick={onEnableGestures}>
              ENABLE HAND SENSOR
            </button>
          )}
          <button className="hud-btn" onClick={onClose}>
            DONE
          </button>
        </div>
      </div>
    </div>
  );
}

export function NotificationDrawer({
  palette,
  alerts,
  privacyScreen,
  onClear,
  onClose,
}: {
  palette: ThemePalette;
  alerts: AlertItem[];
  privacyScreen: boolean;
  onClear: () => void;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<"alerts" | "audit" | "tools">("alerts");
  const [auditItems, setAuditItems] = useState<Array<{ kind: string; title: string; detail: string }>>([]);
  const [notes, setNotes] = useState<Array<{ mem_key: string; content: string }>>([]);
  const [noteInput, setNoteInput] = useState("");
  const [healthInfo, setHealthInfo] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    if (tab === "audit") {
      fetch("/api/audit/today")
        .then((r) => r.json())
        .then((d) => setAuditItems(d.items ?? []))
        .catch(() => {});
    } else if (tab === "tools") {
      fetch("/api/notes/quick")
        .then((r) => r.json())
        .then((d) => setNotes(d.notes ?? []))
        .catch(() => {});
      fetch("/api/health/doctor")
        .then((r) => r.json())
        .then(setHealthInfo)
        .catch(() => {});
    }
  }, [tab]);

  return (
    <div
      className="hud-panel hud-bracket"
      style={{
        position: "fixed",
        top: 64,
        right: 14,
        width: 360,
        maxWidth: "90vw",
        maxHeight: "70vh",
        overflowY: "auto",
        padding: 12,
        zIndex: 55,
        display: "flex",
        flexDirection: "column",
        gap: 8,
      }}
    >
      <div className="font-hud" style={{ fontSize: 11, color: palette.secondary, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span>COMMAND DRAWER ({alerts.length})</span>
        <div style={{ display: "flex", gap: 6 }}>
          <button className="hud-btn" onClick={onClear}>CLEAR</button>
          <button className="hud-btn" onClick={onClose}>X</button>
        </div>
      </div>

      <div style={{ display: "flex", gap: 4 }}>
        <button className="hud-btn" data-active={tab === "alerts"} style={{ fontSize: 10, flex: 1 }} onClick={() => setTab("alerts")}>
          ALERTS
        </button>
        <button className="hud-btn" data-active={tab === "audit"} style={{ fontSize: 10, flex: 1 }} onClick={() => setTab("audit")}>
          TODAY AUDIT
        </button>
        <button className="hud-btn" data-active={tab === "tools"} style={{ fontSize: 10, flex: 1 }} onClick={() => setTab("tools")}>
          HEALTH &amp; NOTES
        </button>
      </div>

      {tab === "alerts" ? (
        alerts.length === 0 ? (
          <div style={{ fontSize: 12, color: palette.muted }}>No notifications queued.</div>
        ) : (
          alerts.map((a) => (
            <div
              key={a.id}
              style={{
                padding: "6px 8px",
                borderLeft: `3px solid ${a.level === "critical" ? palette.alert : a.level === "warn" ? palette.secondary : palette.accent}`,
                background: "rgba(255, 107, 26, 0.06)",
                fontSize: 12,
              }}
            >
              <div className="font-hud" style={{ fontSize: 10, color: palette.secondary }}>{a.title}</div>
              <div className={privacyScreen ? "privacy-blur" : ""}>{a.message}</div>
            </div>
          ))
        )
      ) : tab === "audit" ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
          {auditItems.length === 0 ? (
            <div style={{ fontSize: 12, color: palette.muted }}>No logged actions today yet.</div>
          ) : (
            auditItems.map((it, idx) => (
              <div key={idx} style={{ padding: "5px 7px", background: "rgba(255, 107, 26, 0.05)", borderLeft: `2px solid ${palette.primary}`, fontSize: 11 }}>
                <div className="font-mono-hud" style={{ fontSize: 10, color: palette.secondary }}>{it.title}</div>
                <div className={privacyScreen ? "privacy-blur" : ""}>{it.detail}</div>
              </div>
            ))
          )}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: 11 }}>
          {healthInfo && (
            <div className="font-mono-hud" style={{ padding: 7, background: "rgba(0,0,0,0.32)", border: `1px solid ${palette.ringGlow}`, borderRadius: 6 }}>
              <div>CORE: {healthInfo.ok ? "ONLINE" : "DOWN"} | CPU: {String(healthInfo.cpu_percent ?? 0)}%</div>
              <div>MAIL AUTH: {healthInfo.mail_auth_ready ? "READY" : "NEEDS SETUP"} | MODE: {String(healthInfo.mail_mode ?? "drafts")}</div>
            </div>
          )}
          <div style={{ display: "flex", gap: 5 }}>
            <input
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              placeholder="Quick voice/text note..."
              style={{ flex: 1, background: "rgba(10,8,6,0.9)", border: `1px solid ${palette.primary}`, color: palette.text, padding: "4px 6px", fontSize: 11 }}
            />
            <button
              className="hud-btn"
              onClick={() => {
                if (!noteInput.trim()) return;
                fetch("/api/notes/quick", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ text: noteInput.trim() }),
                })
                  .then((r) => r.json())
                  .then(() => {
                    setNoteInput("");
                    return fetch("/api/notes/quick").then((r) => r.json());
                  })
                  .then((d) => setNotes(d.notes ?? []))
                  .catch(() => {});
              }}
            >
              SAVE
            </button>
          </div>
          {notes.map((n) => (
            <div key={n.mem_key} className={privacyScreen ? "privacy-blur" : ""} style={{ padding: "4px 6px", background: "rgba(255,107,26,0.05)" }}>
              {n.content}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function LiveCaptionsBar({
  palette,
  text,
  privacyScreen,
}: {
  palette: ThemePalette;
  text: string;
  privacyScreen: boolean;
}) {
  if (!text) return null;
  return (
    <div
      className="hud-panel"
      style={{
        position: "fixed",
        bottom: 162,
        left: "50%",
        transform: "translateX(-50%)",
        maxWidth: "min(680px, 88vw)",
        padding: "6px 14px",
        zIndex: 25,
        textAlign: "center",
        fontSize: 14,
        borderColor: palette.secondary,
      }}
    >
      <span className="font-hud" style={{ fontSize: 9, color: palette.accent, marginRight: 8 }}>
        LIVE CAPTION
      </span>
      <span className={privacyScreen ? "privacy-blur" : ""}>{text}</span>
    </div>
  );
}
