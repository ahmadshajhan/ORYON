import { useState } from "react";
import type { MailFlowState } from "../scenes/MailFlowScene";
import type { SerializedNetwork } from "../neural/mlpEngine";
import type { ThemePalette } from "../theme";

interface MailFlowPanelProps {
  palette: ThemePalette;
  mailState: MailFlowState | null;
  privacyScreen: boolean;
  selectedStage: string;
  rewireDraft: { category: string; currentLevel: string } | null;
  onClearRewire: () => void;
  onRefreshMail: () => void;
  onOpenTriageInNeuralLab: (net: SerializedNetwork) => void;
}

const LEVELS = ["L0", "L1", "L2", "L3", "L4"];

export function MailFlowPanel({
  palette,
  mailState,
  privacyScreen,
  selectedStage,
  rewireDraft,
  onClearRewire,
  onRefreshMail,
  onOpenTriageInNeuralLab,
}: MailFlowPanelProps) {
  const [targetLevel, setTargetLevel] = useState("L3");
  const [statusMsg, setStatusMsg] = useState("");
  const [triageInfo, setTriageInfo] = useState<{ loss?: number; trained_samples?: number } | null>(null);
  const [setupGuide, setSetupGuide] = useState<{
    has_client_secret: boolean;
    client_secret_path: string;
    has_token: boolean;
    steps: string[];
  } | null>(null);

  const stageCounts: Record<string, number> = {};
  for (const ev of mailState?.events ?? []) {
    stageCounts[ev.stage] = (stageCounts[ev.stage] ?? 0) + 1;
  }
  const catLevels = mailState?.rules?.category_levels ?? {};

  const applyRewire = async (category: string, newLevel: string) => {
    setStatusMsg("Applying rule change...");
    try {
      const res = await fetch("/api/mail/rules/rewire", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ category, level: newLevel, confirmed: true }),
      });
      const data = await res.json();
      if (data.ok) {
        setStatusMsg(`Updated ${data.category}: ${data.old_level} -> ${data.new_level}`);
        onClearRewire();
        onRefreshMail();
      } else {
        setStatusMsg(String(data.detail ?? "Rewire failed."));
      }
    } catch {
      setStatusMsg("Mail control endpoint unreachable.");
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 9, fontSize: 12 }}>
      <div className="font-display" style={{ fontSize: 11, letterSpacing: "0.14em", color: palette.secondary }}>
        MAIL AUTOMATION PIPELINE
      </div>

      {/* Mode & Controls */}
      <div
        className="font-mono-hud"
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 4,
          padding: 7,
          background: "rgba(0,0,0,0.34)",
          border: `1px solid ${palette.ringGlow}`,
          borderRadius: 6,
          fontSize: 11,
        }}
      >
        <span>MODE: {String(mailState?.mode ?? "drafts").toUpperCase()}</span>
        <span>STATE: {mailState?.paused ? "PAUSED" : "ACTIVE"}</span>
        <span>EVENTS: {mailState?.events?.length ?? 0}</span>
        <span>AUTH: {mailState?.needs_reauth ? "REAUTH" : "READY"}</span>
      </div>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
        <button
          className="hud-btn"
          onClick={() => {
            fetch("/api/mail/setup-guide")
              .then((r) => r.json())
              .then((d) => setSetupGuide((prev) => (prev ? null : d)))
              .catch(() => {});
          }}
        >
          {setupGuide ? "HIDE SETUP" : "CONNECT MAIL"}
        </button>
        <button
          className="hud-btn"
          onClick={() => {
            fetch("/api/mail/poll", { method: "POST" })
              .then(() => onRefreshMail())
              .catch(() => {});
          }}
        >
          POLL NOW
        </button>
        <button
          className="hud-btn"
          data-active={!mailState?.paused}
          onClick={() => {
            fetch(`/api/mail/pause?paused=${!mailState?.paused}`, { method: "POST" })
              .then(() => onRefreshMail())
              .catch(() => {});
          }}
        >
          {mailState?.paused ? "RESUME WATCHER" : "PAUSE WATCHER"}
        </button>
      </div>

      {setupGuide && (
        <div
          className="font-mono-hud"
          style={{
            padding: 8,
            borderRadius: 6,
            border: `1px solid ${palette.primary}`,
            background: palette.surface,
            color: palette.text,
            fontSize: 10.5,
            display: "flex",
            flexDirection: "column",
            gap: 4,
          }}
        >
          <div style={{ fontWeight: 700, color: palette.primary }}>
            MAIL OAUTH STATUS: {setupGuide.has_token ? "CONNECTED" : setupGuide.has_client_secret ? "SECRET FOUND // RUN AUTH" : "SETUP NEEDED"}
          </div>
          {setupGuide.steps.map((st, idx) => (
            <div key={idx} style={{ opacity: 0.9, wordBreak: "break-word" }}>
              {st}
            </div>
          ))}
        </div>
      )}

      {/* Stage Counters */}
      <div>
        <div style={{ fontSize: 10, opacity: 0.72, marginBottom: 4 }}>
          STAGE COUNTERS {selectedStage ? `(FOCUS: ${selectedStage.toUpperCase()})` : ""}
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 4 }}>
          {["ingest", "sanitize", "classify", "policy", "draft", "review", "send", "archive"].map((st) => (
            <div
              key={st}
              className="font-mono-hud"
              style={{
                padding: "4px 5px",
                border: `1px solid ${selectedStage === st ? palette.secondary : palette.ringGlow}`,
                borderRadius: 4,
                fontSize: 10,
                textAlign: "center",
              }}
            >
              <div style={{ opacity: 0.75 }}>{st.toUpperCase()}</div>
              <div style={{ color: palette.secondary, fontWeight: 700 }}>{stageCounts[st] ?? 0}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Tier-2 Rule Rewire Confirmation Card */}
      {rewireDraft && (
        <div
          style={{
            padding: 8,
            background: "rgba(255, 107, 26, 0.1)",
            border: `1px solid ${palette.primary}`,
            borderRadius: 6,
            display: "flex",
            flexDirection: "column",
            gap: 6,
          }}
        >
          <div className="font-hud" style={{ fontSize: 11, color: palette.secondary }}>
            TIER 2 RULE REWIRE CONFIRMATION
          </div>
          <div className="font-mono-hud" style={{ fontSize: 11 }}>
            Category <b>{rewireDraft.category}</b>: {rewireDraft.currentLevel} -&gt; {targetLevel}
          </div>
          <select
            className="hud-btn"
            value={targetLevel}
            onChange={(e) => setTargetLevel(e.target.value)}
          >
            {LEVELS.map((l) => (
              <option key={l} value={l} style={{ background: "#140F0D" }}>
                {l}
              </option>
            ))}
          </select>
          <div style={{ display: "flex", gap: 6 }}>
            <button
              className="hud-btn"
              onClick={() => applyRewire(rewireDraft.category, targetLevel)}
            >
              CONFIRM REWIRE
            </button>
            <button className="hud-btn hud-btn-danger" onClick={onClearRewire}>
              CANCEL
            </button>
          </div>
        </div>
      )}

      {/* Category -> Autonomy Level quick list */}
      <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <span style={{ fontSize: 10, opacity: 0.72 }}>AUTONOMY ROUTING (CLICK GRAPH OR ROW)</span>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
          {Object.entries(catLevels).map(([cat, lvl]) => (
            <button
              key={cat}
              className="hud-btn"
              style={{ fontSize: 10, padding: "3px 6px", textTransform: "none" }}
              onClick={() => {
                setTargetLevel(lvl);
                // Rewire modal opened via parent click helper or quick toggle
                applyRewire(cat, lvl);
              }}
            >
              {cat}: {lvl}
            </button>
          ))}
        </div>
      </div>

      {/* Advisory Triage Net Controls */}
      <div
        style={{
          padding: 7,
          border: `1px solid ${palette.ringGlow}`,
          borderRadius: 6,
          background: "rgba(0,0,0,0.3)",
          display: "flex",
          flexDirection: "column",
          gap: 5,
        }}
      >
        <div style={{ fontSize: 10, color: palette.secondary }}>LOCAL TRIAGE NET (ADVISORY ONLY)</div>
        <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
          <button
            className="hud-btn"
            style={{ fontSize: 10 }}
            onClick={() => {
              fetch("/api/mail/triage/train", { method: "POST" })
                .then((r) => r.json())
                .then((d) => setTriageInfo(d))
                .catch(() => {});
            }}
          >
            TRAIN TRIAGE
          </button>
          <button
            className="hud-btn"
            style={{ fontSize: 10 }}
            onClick={() => {
              fetch("/api/mail/triage/export_neural")
                .then((r) => r.json())
                .then((net) => onOpenTriageInNeuralLab(net as SerializedNetwork))
                .catch(() => {});
            }}
          >
            OPEN IN NEURAL LAB
          </button>
        </div>
        {triageInfo && (
          <div className="font-mono-hud" style={{ fontSize: 10, color: palette.accent }}>
            loss={triageInfo.loss ?? 0} | samples={triageInfo.trained_samples ?? 0}
          </div>
        )}
      </div>

      {/* Recent Mail Events */}
      <div style={{ display: "flex", flexDirection: "column", gap: 4, maxHeight: 170, overflowY: "auto" }}>
        <div style={{ fontSize: 10, opacity: 0.72 }}>RECENT PIPELINE EVENTS</div>
        {(mailState?.events ?? []).slice(0, 8).map((ev) => (
          <div
            key={ev.id}
            style={{
              padding: "5px 7px",
              borderLeft: `2px solid ${ev.level === "L0" ? palette.alert : palette.secondary}`,
              background: "rgba(255, 107, 26, 0.05)",
              fontSize: 11,
            }}
          >
            <div className="font-mono-hud" style={{ fontSize: 10, color: palette.secondary }}>
              [{ev.stage.toUpperCase()}] {ev.level}
            </div>
            <div className={privacyScreen ? "privacy-blur" : ""} style={{ opacity: 0.9 }}>
              {ev.sender ?? ""} — {ev.subject ?? ev.detail ?? ""}
            </div>
          </div>
        ))}
      </div>

      {statusMsg && (
        <div className="font-mono-hud" style={{ fontSize: 10, color: palette.accent }}>
          {statusMsg}
        </div>
      )}
    </div>
  );
}
