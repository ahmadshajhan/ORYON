import { useEffect, useRef, useState } from "react";
import { DATASETS, rasterizeCanvasTo35, type DatasetId } from "../neural/datasets";
import type { ActivationType, HyperParams, LossType, OptimizerType } from "../neural/mlpEngine";
import type { NeuralSnapshot, WorkerRequest } from "../neural/neuralWorker";
import type { SelectedNeuralEntity } from "../scenes/NeuralLabScene";
import type { ThemePalette } from "../theme";

interface NeuralLabPanelProps {
  palette: ThemePalette;
  snapshot: NeuralSnapshot | null;
  lossHistory: number[];
  selected: SelectedNeuralEntity | null;
  showGradients: boolean;
  onToggleGradients: () => void;
  connectMode: boolean;
  onToggleConnectMode: () => void;
  flyMode: boolean;
  onToggleFlyMode: () => void;
  clusterZoom: boolean;
  onToggleClusterZoom: () => void;
  gradCheckText: string;
  benchText: string;
  explainText: string;
  digitProbs: number[] | null;
  privacyScreen: boolean;
  onWorkerCmd: (msg: WorkerRequest) => void;
  onRunExplain: () => void;
  onExportPython: () => void;
  onDownloadJson: () => void;
  onPredictDigitVec: (vec: number[]) => void;
}

export function NeuralLabPanel({
  palette,
  snapshot,
  lossHistory,
  selected,
  showGradients,
  onToggleGradients,
  connectMode,
  onToggleConnectMode,
  flyMode,
  onToggleFlyMode,
  clusterZoom,
  onToggleClusterZoom,
  gradCheckText,
  benchText,
  explainText,
  digitProbs,
  onWorkerCmd,
  onRunExplain,
  onExportPython,
  onDownloadJson,
  onPredictDigitVec,
}: NeuralLabPanelProps) {
  const drawCanvasRef = useRef<HTMLCanvasElement>(null);
  const drawingRef = useRef(false);
  const [hasDrawn, setHasDrawn] = useState(false);

  const params = snapshot?.params;
  const metrics = snapshot?.metrics;
  const layers = snapshot?.layers ?? [2, 6, 6, 1];
  const datasetId: DatasetId = snapshot?.datasetId ?? "xor";

  useEffect(() => {
    const cvs = drawCanvasRef.current;
    if (!cvs) return;
    const ctx = cvs.getContext("2d");
    if (!ctx) return;
    ctx.fillStyle = "#120B08";
    ctx.fillRect(0, 0, cvs.width, cvs.height);
  }, [datasetId]);

  const sampleDigitFromCanvas = () => {
    const cvs = drawCanvasRef.current;
    if (!cvs) return;
    const ctx = cvs.getContext("2d");
    if (!ctx) return;
    const img = ctx.getImageData(0, 0, cvs.width, cvs.height);
    const vec = Array.from(rasterizeCanvasTo35(img.data, cvs.width, cvs.height));
    onPredictDigitVec(vec);
  };

  const handleCanvasDraw = (clientX: number, clientY: number) => {
    const cvs = drawCanvasRef.current;
    if (!cvs) return;
    const ctx = cvs.getContext("2d");
    if (!ctx) return;
    const rect = cvs.getBoundingClientRect();
    const x = ((clientX - rect.left) / rect.width) * cvs.width;
    const y = ((clientY - rect.top) / rect.height) * cvs.height;
    ctx.fillStyle = "#FFD166";
    ctx.beginPath();
    ctx.arc(x, y, 5.5, 0, Math.PI * 2);
    ctx.fill();
    setHasDrawn(true);
    sampleDigitFromCanvas();
  };

  // Loss curve SVG points
  const lossMax = Math.max(0.05, ...lossHistory);
  const lossPts = lossHistory
    .map((v, idx) => {
      const x = (idx / Math.max(1, lossHistory.length - 1)) * 220;
      const y = 46 - (Math.min(lossMax, v) / lossMax) * 42;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 9, fontSize: 12 }}>
      <div className="font-display" style={{ fontSize: 11, letterSpacing: "0.14em", color: palette.secondary }}>
        NEURAL LAB ENGINE
      </div>

      {/* Transport controls */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
        <button
          className="hud-btn"
          data-active={Boolean(snapshot?.running)}
          onClick={() => onWorkerCmd({ type: "set_running", running: !snapshot?.running })}
        >
          {snapshot?.running ? "PAUSE" : "TRAIN"}
        </button>
        <button className="hud-btn" onClick={() => onWorkerCmd({ type: "step", steps: 1 })}>
          STEP
        </button>
        <button className="hud-btn" onClick={() => onWorkerCmd({ type: "reset" })}>
          RESET
        </button>
        <button className="hud-btn" disabled={!snapshot?.canUndo} onClick={() => onWorkerCmd({ type: "undo" })}>
          UNDO
        </button>
        <button className="hud-btn" disabled={!snapshot?.canRedo} onClick={() => onWorkerCmd({ type: "redo" })}>
          REDO
        </button>
      </div>

      {/* Telemetry Readout */}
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
        <span>STEP: {metrics?.step ?? 0}</span>
        <span>LOSS: {(metrics?.loss ?? 0).toFixed(4)}</span>
        <span>ACC: {((metrics?.accuracy ?? 0) * 100).toFixed(1)}%</span>
        <span>|∇|: {(metrics?.gradNorm ?? 0).toFixed(4)}</span>
        <span>PARAMS: {metrics?.activeParams ?? 0}</span>
        <span>DT: {(metrics?.stepMs ?? 0).toFixed(1)} ms</span>
      </div>

      {/* Dataset & Hyperparameters */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
        <label style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span style={{ opacity: 0.72, fontSize: 10 }}>DATASET</span>
          <select
            className="hud-btn"
            style={{ textTransform: "none" }}
            value={datasetId}
            onChange={(e) => onWorkerCmd({ type: "set_dataset", datasetId: e.target.value as DatasetId })}
          >
            {DATASETS.map((d) => (
              <option key={d.id} value={d.id} style={{ background: "#140F0D" }}>
                {d.label}
              </option>
            ))}
          </select>
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span style={{ opacity: 0.72, fontSize: 10 }}>ACTIVATION</span>
          <select
            className="hud-btn"
            style={{ textTransform: "none" }}
            value={params?.activation ?? "tanh"}
            onChange={(e) =>
              onWorkerCmd({
                type: "set_params",
                params: { activation: e.target.value as HyperParams["activation"] },
              })
            }
          >
            {(["tanh", "relu", "leaky_relu", "sigmoid"] as ActivationType[]).map((a) => (
              <option key={a} value={a} style={{ background: "#140F0D" }}>
                {a}
              </option>
            ))}
          </select>
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span style={{ opacity: 0.72, fontSize: 10 }}>OPTIMIZER</span>
          <select
            className="hud-btn"
            style={{ textTransform: "none" }}
            value={params?.optimizer ?? "adam"}
            onChange={(e) =>
              onWorkerCmd({ type: "set_params", params: { optimizer: e.target.value as OptimizerType } })
            }
          >
            <option value="adam" style={{ background: "#140F0D" }}>Adam</option>
            <option value="sgd" style={{ background: "#140F0D" }}>SGD</option>
          </select>
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <span style={{ opacity: 0.72, fontSize: 10 }}>LOSS FN</span>
          <select
            className="hud-btn"
            style={{ textTransform: "none" }}
            value={params?.loss ?? "mse"}
            onChange={(e) =>
              onWorkerCmd({ type: "set_params", params: { loss: e.target.value as LossType } })
            }
          >
            <option value="mse" style={{ background: "#140F0D" }}>MSE</option>
            <option value="cross_entropy" style={{ background: "#140F0D" }}>Cross-Entropy</option>
          </select>
        </label>
      </div>

      {/* Sliders: LR & Noise */}
      <label style={{ display: "flex", flexDirection: "column", gap: 2 }}>
        <div className="font-mono-hud" style={{ display: "flex", justifyContent: "space-between", fontSize: 10 }}>
          <span>LEARNING RATE</span>
          <span>{(params?.learningRate ?? 0.03).toFixed(3)}</span>
        </div>
        <input
          type="range"
          min={0.002}
          max={0.2}
          step={0.002}
          value={params?.learningRate ?? 0.03}
          onChange={(e) =>
            onWorkerCmd({ type: "set_params", params: { learningRate: Number(e.target.value) } })
          }
        />
      </label>

      <label style={{ display: "flex", flexDirection: "column", gap: 2 }}>
        <div className="font-mono-hud" style={{ display: "flex", justifyContent: "space-between", fontSize: 10 }}>
          <span>NOISE LEVEL</span>
          <span>{(snapshot?.noise ?? 0.08).toFixed(2)}</span>
        </div>
        <input
          type="range"
          min={0}
          max={0.35}
          step={0.01}
          value={snapshot?.noise ?? 0.08}
          onChange={(e) =>
            onWorkerCmd({ type: "set_dataset", datasetId, noise: Number(e.target.value) })
          }
        />
      </label>

      {/* Architecture Layers */}
      <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 10, opacity: 0.72 }}>TOPOLOGY</span>
          <div style={{ display: "flex", gap: 4 }}>
            <button className="hud-btn" style={{ padding: "2px 6px", fontSize: 10 }} onClick={() => onWorkerCmd({ type: "add_layer", size: 8 })}>
              + LAYER
            </button>
            <button className="hud-btn" style={{ padding: "2px 6px", fontSize: 10 }} onClick={() => onWorkerCmd({ type: "remove_layer" })}>
              - LAYER
            </button>
          </div>
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
          {layers.map((sz, idx) => {
            const isEdgeLayer = idx === 0 || idx === layers.length - 1;
            return (
              <div
                key={idx}
                className="font-mono-hud"
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 3,
                  padding: "2px 6px",
                  border: `1px solid ${palette.ringGlow}`,
                  borderRadius: 4,
                  fontSize: 10,
                }}
              >
                {!isEdgeLayer && (
                  <button
                    className="hud-btn"
                    style={{ padding: "0 4px", fontSize: 10 }}
                    onClick={() => {
                      const next = layers.slice();
                      next[idx] = Math.max(1, sz - 1);
                      onWorkerCmd({ type: "rebuild", layers: next });
                    }}
                  >
                    -
                  </button>
                )}
                <span>{sz}</span>
                {!isEdgeLayer && (
                  <button
                    className="hud-btn"
                    style={{ padding: "0 4px", fontSize: 10 }}
                    onClick={() => {
                      const next = layers.slice();
                      next[idx] = Math.min(32, sz + 1);
                      onWorkerCmd({ type: "rebuild", layers: next });
                    }}
                  >
                    +
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Mode toggles */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
        <button className="hud-btn" data-active={showGradients} onClick={onToggleGradients} style={{ fontSize: 10 }}>
          GRADIENTS
        </button>
        <button className="hud-btn" data-active={connectMode} onClick={onToggleConnectMode} style={{ fontSize: 10 }}>
          CONNECT
        </button>
        <button className="hud-btn" data-active={flyMode} onClick={onToggleFlyMode} style={{ fontSize: 10 }}>
          FLY NAV
        </button>
        <button className="hud-btn" data-active={clusterZoom} onClick={onToggleClusterZoom} style={{ fontSize: 10 }}>
          CLUSTERS
        </button>
      </div>

      {/* Selected neuron / axon inspector */}
      {selected && (
        <div
          className="font-mono-hud"
          style={{
            padding: 7,
            background: "rgba(255,107,26,0.08)",
            border: `1px solid ${palette.primary}`,
            borderRadius: 6,
            display: "flex",
            flexDirection: "column",
            gap: 5,
            fontSize: 11,
          }}
        >
          {selected.kind === "edge" ? (
            <>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>AXON #{selected.index}</span>
                <span>w={(snapshot?.edgeWeight[selected.index] ?? selected.weight ?? 0).toFixed(3)}</span>
              </div>
              <input
                type="range"
                min={-3}
                max={3}
                step={0.05}
                value={snapshot?.edgeWeight[selected.index] ?? selected.weight ?? 0}
                onChange={(e) => onWorkerCmd({ type: "set_weight", edgeIndex: selected.index, weight: Number(e.target.value), recordUndo: false })}
              />
              <button
                className="hud-btn hud-btn-danger"
                style={{ fontSize: 10 }}
                onClick={() => onWorkerCmd({ type: "delete_edge", edgeIndex: selected.index })}
              >
                PRUNE AXON
              </button>
            </>
          ) : (
            <>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>NEURON L{selected.layer}:{selected.localIdx}</span>
                <span>a={(snapshot?.nodeAct[selected.index] ?? selected.act ?? 0).toFixed(3)}</span>
              </div>
              <div style={{ fontSize: 10, opacity: 0.78 }}>
                b={(snapshot?.bias[selected.index] ?? 0).toFixed(3)} | δ={(snapshot?.nodeDelta[selected.index] ?? 0).toFixed(4)}
              </div>
              {selected.layer !== undefined && selected.layer > 0 && selected.layer < layers.length - 1 && (
                <button
                  className="hud-btn hud-btn-danger"
                  style={{ fontSize: 10 }}
                  onClick={() => onWorkerCmd({ type: "delete_neuron", globalIdx: selected.index })}
                >
                  PRUNE NEURON
                </button>
              )}
            </>
          )}
        </div>
      )}

      {/* Decision Boundary Heatmap / Sine / Draw-a-Digit */}
      {datasetId === "digits" ? (
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <canvas
              ref={drawCanvasRef}
              width={70}
              height={98}
              style={{
                border: `1px solid ${palette.ringGlow}`,
                borderRadius: 4,
                cursor: "crosshair",
                touchAction: "none",
              }}
              onPointerDown={(e) => {
                drawingRef.current = true;
                handleCanvasDraw(e.clientX, e.clientY);
              }}
              onPointerMove={(e) => {
                if (drawingRef.current) handleCanvasDraw(e.clientX, e.clientY);
              }}
              onPointerUp={() => {
                drawingRef.current = false;
              }}
            />
            <button
              className="hud-btn"
              style={{ fontSize: 10 }}
              onClick={() => {
                const cvs = drawCanvasRef.current;
                const ctx = cvs?.getContext("2d");
                if (cvs && ctx) {
                  ctx.fillStyle = "#120B08";
                  ctx.fillRect(0, 0, cvs.width, cvs.height);
                  setHasDrawn(false);
                  onPredictDigitVec(new Array(35).fill(0));
                }
              }}
            >
              CLEAR DIGIT
            </button>
          </div>
          <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 2 }}>
            <div style={{ fontSize: 10, opacity: 0.72 }}>
              {hasDrawn ? "DIGIT CONFIDENCE" : "DRAW 0-9 HERE"}
            </div>
            {(digitProbs ?? new Array(10).fill(0.1)).slice(0, 10).map((p, d) => (
              <div key={d} className="font-mono-hud" style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10 }}>
                <span style={{ width: 10 }}>{d}</span>
                <div style={{ flex: 1, height: 6, background: "rgba(255,255,255,0.08)", borderRadius: 2 }}>
                  <div style={{ width: `${Math.min(100, Math.max(0, p * 100)).toFixed(0)}%`, height: "100%", background: palette.secondary, borderRadius: 2 }} />
                </div>
                <span style={{ width: 28, textAlign: "right" }}>{(p * 100).toFixed(0)}%</span>
              </div>
            ))}
          </div>
        </div>
      ) : snapshot?.boundaryGrid && snapshot.boundarySize ? (
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <BoundarySvg
            grid={snapshot.boundaryGrid}
            size={snapshot.boundarySize}
            preview={snapshot.datasetPreview}
            palette={palette}
          />
          <WeightHistogram bins={metrics?.histogram.bins ?? []} palette={palette} />
        </div>
      ) : snapshot?.sineCurve ? (
        <SineSvg points={snapshot.sineCurve} palette={palette} />
      ) : null}

      {/* Loss curve */}
      <div style={{ background: "rgba(0,0,0,0.3)", borderRadius: 6, padding: 6, border: `1px solid ${palette.ringGlow}` }}>
        <div style={{ fontSize: 10, opacity: 0.72, marginBottom: 2 }}>LOSS CURVE</div>
        <svg viewBox="0 0 220 48" style={{ width: "100%", height: 48 }}>
          {lossPts && (
            <polyline fill="none" stroke={palette.secondary} strokeWidth="2" points={lossPts} />
          )}
        </svg>
      </div>

      {/* Verification, Grounded Explain & Export */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
        <button className="hud-btn" style={{ fontSize: 10 }} onClick={() => onWorkerCmd({ type: "grad_check" })}>
          GRAD CHECK
        </button>
        <button className="hud-btn" style={{ fontSize: 10 }} onClick={() => onWorkerCmd({ type: "benchmark_5k" })}>
          5K BENCH
        </button>
        <button className="hud-btn" style={{ fontSize: 10 }} onClick={onRunExplain}>
          EXPLAIN
        </button>
        <button className="hud-btn" style={{ fontSize: 10 }} onClick={onDownloadJson}>
          SAVE JSON
        </button>
        <button className="hud-btn" style={{ fontSize: 10 }} onClick={onExportPython}>
          EXPORT .PY
        </button>
      </div>

      {(gradCheckText || benchText || explainText) && (
        <div
          className="font-mono-hud"
          style={{
            padding: 7,
            background: "rgba(0,0,0,0.35)",
            border: `1px solid ${palette.ringGlow}`,
            borderRadius: 6,
            fontSize: 11,
            lineHeight: 1.4,
          }}
        >
          {gradCheckText && <div>{gradCheckText}</div>}
          {benchText && <div>{benchText}</div>}
          {explainText && <div style={{ color: palette.text, marginTop: 4 }}>{explainText}</div>}
        </div>
      )}
    </div>
  );
}

function BoundarySvg({
  grid,
  size,
  preview,
  palette,
}: {
  grid: Float32Array;
  size: number;
  preview?: NeuralSnapshot["datasetPreview"];
  palette: ThemePalette;
}) {
  const cell = 112 / size;
  const dots: { cx: number; cy: number; pos: boolean }[] = [];
  if (preview) {
    const step = Math.max(1, Math.floor(preview.count / 70));
    for (let i = 0; i < preview.count; i += step) {
      const x = preview.inputs[i * 2] ?? 0;
      const y = preview.inputs[i * 2 + 1] ?? 0;
      dots.push({
        cx: ((x + 1) * 0.5) * 112,
        cy: ((1 - y) * 0.5) * 112,
        pos: (preview.targets[i] ?? 0) >= 0,
      });
    }
  }
  return (
    <svg viewBox="0 0 112 112" style={{ width: 112, height: 112, border: `1px solid ${palette.ringGlow}`, borderRadius: 4 }}>
      {Array.from({ length: size * size }, (_, idx) => {
        const r = Math.floor(idx / size);
        const c = idx % size;
        const v = Math.max(-1, Math.min(1, grid[idx] ?? 0));
        // Warm amber for >=0, emerald viridian (#18E09F) for <0 — zero blue/purple!
        const fill = v >= 0 ? `rgba(245, 166, 35, ${(0.18 + Math.abs(v) * 0.72).toFixed(2)})` : `rgba(24, 224, 159, ${(0.18 + Math.abs(v) * 0.72).toFixed(2)})`;
        return <rect key={idx} x={c * cell} y={r * cell} width={cell + 0.5} height={cell + 0.5} fill={fill} />;
      })}
      {dots.map((d, i) => (
        <circle
          key={i}
          cx={d.cx}
          cy={d.cy}
          r={2.1}
          fill={d.pos ? "#FFF1DC" : "#0D4D38"}
          stroke="#140F0D"
          strokeWidth={0.6}
        />
      ))}
    </svg>
  );
}

function WeightHistogram({ bins, palette }: { bins: number[]; palette: ThemePalette }) {
  const maxBin = Math.max(1, ...bins);
  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 4 }}>
      <span style={{ fontSize: 10, opacity: 0.72 }}>WEIGHT HISTOGRAM</span>
      <svg viewBox="0 0 112 88" style={{ width: "100%", height: 88, background: "rgba(0,0,0,0.28)", borderRadius: 4 }}>
        {bins.map((cnt, idx) => {
          const h = (cnt / maxBin) * 76;
          return (
            <rect
              key={idx}
              x={idx * 7 + 1}
              y={84 - h}
              width={5.2}
              height={Math.max(1, h)}
              fill={idx >= 8 ? palette.primary : "#18E09F"}
              rx={1}
            />
          );
        })}
      </svg>
    </div>
  );
}

function SineSvg({
  points,
  palette,
}: {
  points: { x: number; target: number; pred: number }[];
  palette: ThemePalette;
}) {
  const mapX = (x: number) => ((x + 1) * 0.5) * 220;
  const mapY = (y: number) => 45 - y * 36;
  const tPts = points.map((p) => `${mapX(p.x).toFixed(1)},${mapY(p.target).toFixed(1)}`).join(" ");
  const pPts = points.map((p) => `${mapX(p.x).toFixed(1)},${mapY(p.pred).toFixed(1)}`).join(" ");
  return (
    <svg viewBox="0 0 220 90" style={{ width: "100%", height: 90, border: `1px solid ${palette.ringGlow}`, borderRadius: 4, background: "rgba(0,0,0,0.28)" }}>
      <polyline fill="none" stroke="#18E09F" strokeWidth={1.6} strokeDasharray="3 2" points={tPts} />
      <polyline fill="none" stroke={palette.secondary} strokeWidth={2.2} points={pPts} />
    </svg>
  );
}
