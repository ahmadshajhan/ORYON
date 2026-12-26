import type { PlanSnapshot, PlanStep } from "../types";
import type { ThemePalette } from "../theme";

function stepColor(status: PlanStep["status"], primary: string): string {
  switch (status) {
    case "running":
      return primary;
    case "done":
      return "#34D399";
    case "cancelled":
      return "#FBBF24";
    case "blocked":
    case "error":
      return "#F87171";
    default:
      return "#94A3B8";
  }
}

function stepGlyph(status: PlanStep["status"]): string {
  switch (status) {
    case "running":
      return "▸";
    case "done":
      return "✓";
    case "cancelled":
      return "×";
    case "blocked":
    case "error":
      return "!";
    default:
      return "○";
  }
}

export function PlanBanner({
  plan,
  palette,
  privacyScreen,
  onStop,
}: {
  plan: PlanSnapshot;
  palette: ThemePalette;
  privacyScreen: boolean;
  onStop: () => void;
}) {
  const hasActive = plan.steps.some((s) => s.status === "running" || s.status === "pending") || plan.mode === "planning";
  const borderCol =
    plan.mode === "cancelled"
      ? "#FBBF24"
      : plan.mode === "clarify"
      ? "#38BDF8"
      : plan.steps.some((s) => s.status === "error" || s.status === "blocked")
      ? "#F87171"
      : hasActive
      ? palette.primary
      : "#34D399";

  return (
    <div
      className="hud-panel"
      style={{
        width: "100%",
        padding: "8px 12px",
        fontSize: 11.5,
        lineHeight: 1.35,
        pointerEvents: "auto",
        borderColor: borderCol,
        background: "rgba(4, 12, 24, 0.86)",
        display: "flex",
        flexDirection: "column",
        gap: 5,
      }}
      data-testid="plan-banner"
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <div style={{ minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          <span className="font-hud" style={{ fontSize: 9.5, color: palette.primary, marginRight: 6, letterSpacing: "0.08em" }}>
            HEARD
          </span>
          <span className={privacyScreen ? "privacy-blur" : ""} style={{ color: palette.text }}>
            {plan.heard}
          </span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
          <span
            className="font-mono-hud"
            style={{
              fontSize: 9,
              textTransform: "uppercase",
              color: borderCol,
              letterSpacing: "0.06em",
            }}
          >
            {plan.mode}
          </span>
          {hasActive && (
            <button
              className="hud-btn hud-btn-danger"
              style={{ padding: "1px 7px", fontSize: 9 }}
              onClick={onStop}
            >
              STOP
            </button>
          )}
        </div>
      </div>

      {plan.steps.length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 5, alignItems: "center" }}>
          <span className="font-hud" style={{ fontSize: 9.5, color: palette.secondary, marginRight: 2, letterSpacing: "0.08em" }}>
            PLAN
          </span>
          {plan.steps.map((s) => {
            const col = stepColor(s.status, palette.primary);
            return (
              <span
                key={s.id}
                className="font-mono-hud"
                style={{
                  fontSize: 10,
                  padding: "2px 8px",
                  borderRadius: 999,
                  border: `1px solid ${col}66`,
                  background: `${col}18`,
                  color: col,
                  whiteSpace: "nowrap",
                }}
              >
                {stepGlyph(s.status)} {s.id}. {s.label}
              </span>
            );
          })}
        </div>
      )}

      {plan.mode === "clarify" && plan.clarify_question && (
        <div style={{ fontSize: 11, color: "#E0F2FE" }}>
          <span className="font-hud" style={{ fontSize: 9.5, color: "#38BDF8", marginRight: 6 }}>
            ASK
          </span>
          {plan.clarify_question}
        </div>
      )}
    </div>
  );
}
