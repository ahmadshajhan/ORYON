import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { THEMES, type ThemeName } from "./theme";
import type {
  AlertItem,
  AssistantState,
  ChatTurn,
  GestureTelemetry,
  HudConfig,
  HudScene,
  MathPayload,
  RenderQuality,
  TelemetrySnapshot,
  Tier2Confirm,
  TurnTimings,
} from "./types";
import { HolisticGestureTracker } from "./vision/holisticTracker";
import { CoreReactorScene } from "./scenes/CoreReactorScene";
import { EarthHologramScene } from "./scenes/EarthHologramScene";
import { SolarSystemScene } from "./scenes/SolarSystemScene";
import { ModelLabScene } from "./scenes/ModelLabScene";
import { MathLabScene } from "./scenes/MathLabScene";
import { NeuralLabScene, type SelectedNeuralEntity } from "./scenes/NeuralLabScene";
import { NeuralLabPanel } from "./components/NeuralLabPanel";
import { MailFlowScene, type MailFlowState } from "./scenes/MailFlowScene";
import { MailFlowPanel } from "./components/MailFlowPanel";
import type { DatasetId } from "./neural/datasets";
import type { ActivationType, SerializedNetwork } from "./neural/mlpEngine";
import type { NeuralSnapshot, WorkerRequest } from "./neural/neuralWorker";
import { WarmEffects } from "./components/WarmEffects";
import {
  DebugOverlay,
  LeftTranscriptPanel,
  RightVaultPanel,
  Tier2Modal,
  TopBar,
} from "./components/HudPanels";
import {
  BootSequenceOverlay,
  CommandPalette,
  GestureWizardModal,
  IdleAmbientOverlay,
  LiveCaptionsBar,
  NotificationDrawer,
} from "./components/Overlays";
import { playUiSound } from "./utils/uiSounds";

const SCENES: HudScene[] = ["core", "earth", "solar", "model", "math", "neural", "mail", "telemetry", "harness", "alerts"];

function CameraRig({
  yaw,
  pitch,
  rotDelta,
  zoomFactor,
  rollDelta,
  reduceMotion,
}: {
  yaw: number;
  pitch: number;
  rotDelta: React.MutableRefObject<{ theta: number; phi: number }>;
  zoomFactor: React.MutableRefObject<number>;
  rollDelta: React.MutableRefObject<number>;
  reduceMotion: boolean;
}) {
  const { camera } = useThree();
  const groupRef = useRef<THREE.Group>(null);

  useFrame(() => {
    const lerpAlpha = reduceMotion ? 0.02 : 0.08;
    camera.position.x = THREE.MathUtils.lerp(camera.position.x, yaw * 0.65, lerpAlpha);
    camera.position.y = THREE.MathUtils.lerp(camera.position.y, 0.35 - pitch * 0.45, lerpAlpha);
    if (Math.abs(zoomFactor.current - 1) > 0.001) {
      camera.position.z = THREE.MathUtils.clamp(camera.position.z * zoomFactor.current, 2.2, 16);
      zoomFactor.current = 1;
    }
    if (Math.abs(rotDelta.current.theta) > 0.0001 || Math.abs(rotDelta.current.phi) > 0.0001) {
      camera.position.applyAxisAngle(new THREE.Vector3(0, 1, 0), rotDelta.current.theta * 0.3);
      rotDelta.current.theta = 0;
      rotDelta.current.phi = 0;
    }
    if (Math.abs(rollDelta.current) > 0.0001) {
      camera.rotation.z += rollDelta.current * 0.3;
      rollDelta.current = 0;
    }
    camera.lookAt(0, 0, 0);
  });

  return <group ref={groupRef} />;
}

export function App() {
  const [themeName, setThemeName] = useState<ThemeName>("FORGE");
  const [scene, setScene] = useState<HudScene>("core");
  const [focusTarget, setFocusTarget] = useState("");
  const [assistantState, setAssistantState] = useState<AssistantState>("SLEEP");
  const [language, setLanguage] = useState("auto");
  const [audioLevel, setAudioLevel] = useState(0);
  const [telemetry, setTelemetry] = useState<TelemetrySnapshot | null>(null);
  const [timings, setTimings] = useState<TurnTimings>({
    wake_ms: 0,
    vad_ms: 0,
    stt_ms: 0,
    llm_ttft_ms: 0,
    tts_first_chunk_ms: 0,
    total_ms: 0,
  });
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [streamingReply, setStreamingReply] = useState("");
  const [inputText, setInputText] = useState("");
  const [mathData, setMathData] = useState<MathPayload | null>(null);
  const [tier2, setTier2] = useState<Tier2Confirm | null>(null);
  const [autoSendBanner, setAutoSendBanner] = useState<{ action_id: string; recipient: string; subject: string; delay_sec: number } | null>(null);

  const [devMode, setDevMode] = useState(false);
  const [hudConfig, setHudConfig] = useState<HudConfig>({
    boot_sequence: false,
    ambient_idle_sec: 90,
    ui_sounds: true,
    reduce_motion: false,
    high_contrast: false,
    live_captions: true,
    performance_governor: true,
  });
  const [showBoot, setShowBoot] = useState(false);
  const [ambientOn, setAmbientOn] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [alertsOpen, setAlertsOpen] = useState(false);
  const [privacyScreen, setPrivacyScreen] = useState(false);
  const [ownerLock, setOwnerLock] = useState(true);
  const [focusMode, setFocusMode] = useState(false);
  const [reduceMotion, setReduceMotion] = useState(false);
  const [uiSounds, setUiSounds] = useState(true);
  const [liveCaptions, setLiveCaptions] = useState(true);
  const [panelsVisible, setPanelsVisible] = useState(true);
  const [debugOn, setDebugOn] = useState(false);
  const [gesturesOn, setGesturesOn] = useState(false);
  const [airDrawOn, setAirDrawOn] = useState(false);
  const [glbUrl, setGlbUrl] = useState<string | null>(null);
  const [neuralSnap, setNeuralSnap] = useState<NeuralSnapshot | null>(null);
  const [lossHistory, setLossHistory] = useState<number[]>([]);
  const [neuralSelected, setNeuralSelected] = useState<SelectedNeuralEntity | null>(null);
  const [showGradients, setShowGradients] = useState(false);
  const [connectMode, setConnectMode] = useState(false);
  const [flyMode, setFlyMode] = useState(false);
  const [clusterZoom, setClusterZoom] = useState(true);
  const [gradCheckText, setGradCheckText] = useState("");
  const [benchText, setBenchText] = useState("");
  const [explainText, setExplainText] = useState("");
  const [digitProbs, setDigitProbs] = useState<number[] | null>(null);
  const [mailState, setMailState] = useState<MailFlowState | null>(null);
  const [selectedMailStage, setSelectedMailStage] = useState("");
  const [rewireDraft, setRewireDraft] = useState<{ category: string; currentLevel: string } | null>(null);
  const neuralWorkerRef = useRef<Worker | null>(null);
  const pendingExportActionRef = useRef<"json" | "py" | null>(null);
  const sceneRef = useRef<HudScene>("core");
  const tier2Ref = useRef<Tier2Confirm | null>(null);
  const [gestureStatus, setGestureStatus] = useState<GestureTelemetry>({
    active: false,
    hands: 0,
    mode: "off",
    fps: 0,
    holisticYaw: 0,
    holisticPitch: 0,
    cursor: null,
    dwellProgress: 0,
    landmarks: [],
  });

  const palette = THEMES[themeName];
  const wsRef = useRef<WebSocket | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const debugCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const airCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const trackerRef = useRef<HolisticGestureTracker | null>(null);
  const prevAirPt = useRef<{ x: number; y: number } | null>(null);
  const lastActivityRef = useRef<number>(Date.now());
  const bootShownRef = useRef(false);

  const rotDelta = useRef({ theta: 0, phi: 0 });
  const zoomFactor = useRef(1);
  const rollDelta = useRef(0);

  // Adaptive GPU/VRAM Performance Governor
  const quality = useMemo<RenderQuality>(() => {
    if (reduceMotion) return "ECO";
    if (!hudConfig.performance_governor) return "HIGH";
    const gpuUtil = telemetry?.gpu?.gpu_util_percent ?? 0;
    const vramPct = telemetry?.gpu?.vram_percent ?? 0;
    if (gpuUtil >= 85 || vramPct >= 92) return "ECO";
    if (gpuUtil >= 55 || vramPct >= 82) return "BALANCED";
    return "HIGH";
  }, [reduceMotion, hudConfig.performance_governor, telemetry]);

  useEffect(() => {
    sceneRef.current = scene;
  }, [scene]);

  useEffect(() => {
    fetch("/api/voice/owner-lock")
      .then((r) => r.json())
      .then((d) => {
        if (typeof d.owner_only_voice === "boolean") setOwnerLock(d.owner_only_voice);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    tier2Ref.current = tier2;
  }, [tier2]);

  const ensureNeuralWorker = useCallback(() => {
    if (neuralWorkerRef.current) return neuralWorkerRef.current;
    const worker = new Worker(new URL("./neural/neuralWorker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (ev) => {
      const msg = ev.data;
      if (msg.type === "snapshot") {
        const snap = msg.snapshot as NeuralSnapshot;
        setNeuralSnap(snap);
        if (snap.stepCount === 0) {
          setLossHistory([]);
        } else {
          setLossHistory((prev) => [...prev.slice(-119), snap.metrics.loss]);
        }
      } else if (msg.type === "grad_check_result") {
        const r = msg.report;
        setGradCheckText(
          `GRAD CHECK ${r.passed ? "PASS" : "WARN"} | maxRel=${Number(r.maxRelError).toExponential(2)} | weights=${r.checkedWeights} biases=${r.checkedBiases}`
        );
      } else if (msg.type === "benchmark_5k_result") {
        setBenchText(
          `5K BENCH: ${msg.nodes} neurons, ${msg.edges} edges | step=${msg.stepMs} ms | loss=${Number(msg.loss).toFixed(4)}`
        );
      } else if (msg.type === "predict_probe_result") {
        setDigitProbs(msg.output as number[]);
      } else if (msg.type === "export_json_result") {
        const netData = msg.data as SerializedNetwork;
        const mode = pendingExportActionRef.current;
        pendingExportActionRef.current = null;
        if (mode === "py") {
          fetch("/api/neural/export", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ network: netData, datasetId: neuralSnap?.datasetId ?? "xor" }),
          })
            .then((r) => r.text())
            .then((pyCode) => {
              const blob = new Blob([pyCode], { type: "text/x-python" });
              const a = document.createElement("a");
              a.href = URL.createObjectURL(blob);
              a.download = "oryon_neural_model.py";
              a.click();
            })
            .catch(() => {});
        } else {
          const blob = new Blob([JSON.stringify(netData, null, 2)], { type: "application/json" });
          const a = document.createElement("a");
          a.href = URL.createObjectURL(blob);
          a.download = "oryon_neural_model.json";
          a.click();
        }
      }
    };
    worker.postMessage({ type: "init", datasetId: "xor" } satisfies WorkerRequest);
    neuralWorkerRef.current = worker;
    return worker;
  }, [neuralSnap?.datasetId]);

  const dispatchNeuralCmd = useCallback(
    (cmd: WorkerRequest) => {
      const w = ensureNeuralWorker();
      w.postMessage(cmd);
    },
    [ensureNeuralWorker]
  );

  const refreshMailState = useCallback(() => {
    fetch("/api/mail/status")
      .then((r) => r.json())
      .then((d) => setMailState((prev) => ({ ...(prev ?? {}), ...d })))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (scene === "neural") ensureNeuralWorker();
    if (scene === "mail") refreshMailState();
  }, [scene, ensureNeuralWorker, refreshMailState]);

  // Sync CSS variables to active theme & reduce-motion preference
  useEffect(() => {
    const r = document.documentElement.style;
    r.setProperty("--bg", palette.bg);
    r.setProperty("--surface", palette.surface);
    r.setProperty("--primary", palette.primary);
    r.setProperty("--secondary", palette.secondary);
    r.setProperty("--accent", palette.accent);
    r.setProperty("--alert", palette.alert);
    r.setProperty("--text", palette.text);
    r.setProperty("--muted", palette.muted);
    r.setProperty("--glow", palette.ringGlow);
  }, [palette]);

  // Hydrate initial state over HTTP & connect WebSocket with auto-reconnect
  useEffect(() => {
    fetch("/api/state")
      .then((r) => r.json())
      .then((msg) => {
        if (msg.theme && THEMES[msg.theme as ThemeName]) setThemeName(msg.theme);
        if (msg.scene) setScene(msg.scene);
        if (msg.telemetry) setTelemetry(msg.telemetry);
        if (msg.timings) setTimings(msg.timings);
        if (typeof msg.privacy_screen === "boolean") setPrivacyScreen(msg.privacy_screen);
        if (typeof msg.dev_mode === "boolean") setDevMode(msg.dev_mode);
        if (msg.hud_config) {
          setHudConfig(msg.hud_config);
          setReduceMotion(Boolean(msg.hud_config.reduce_motion));
          setUiSounds(Boolean(msg.hud_config.ui_sounds));
          setLiveCaptions(Boolean(msg.hud_config.live_captions));
          if (msg.hud_config.high_contrast) setThemeName("CONTRAST");
          if (msg.hud_config.boot_sequence && !bootShownRef.current) {
            bootShownRef.current = true;
            setShowBoot(true);
          }
        }
      })
      .catch(() => {});

    let closed = false;
    let timer: number | undefined;
    const connect = () => {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${window.location.host}/ws`);
      wsRef.current = ws;
      ws.onclose = () => {
        if (!closed) timer = window.setTimeout(connect, 2000);
      };
      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        switch (msg.type) {
          case "hello":
            if (msg.theme && THEMES[msg.theme as ThemeName]) setThemeName(msg.theme);
            if (msg.scene) setScene(msg.scene);
            if (msg.telemetry) setTelemetry(msg.telemetry);
            if (msg.timings) setTimings(msg.timings);
            if (typeof msg.privacy_screen === "boolean") setPrivacyScreen(msg.privacy_screen);
            if (typeof msg.dev_mode === "boolean") setDevMode(msg.dev_mode);
            break;
          case "state":
            setAssistantState(msg.state);
            if (msg.state !== "SLEEP") {
              lastActivityRef.current = Date.now();
              setAmbientOn(false);
            }
            break;
          case "audio_level":
            setAudioLevel(msg.level ?? 0);
            break;
          case "telemetry":
            setTelemetry(msg);
            break;
          case "hud_theme":
            if (THEMES[msg.theme as ThemeName]) setThemeName(msg.theme);
            break;
          case "hud_scene":
            setScene(msg.scene);
            setFocusTarget(msg.target ?? "");
            break;
          case "privacy_screen":
            setPrivacyScreen(Boolean(msg.enabled));
            break;
          case "language":
            setLanguage(msg.language);
            break;
          case "transcript_user":
            lastActivityRef.current = Date.now();
            setAmbientOn(false);
            setTurns((prev) => [...prev.slice(-30), { id: `${Date.now()}u`, role: "user", text: msg.text, ts: Date.now() }]);
            setStreamingReply("");
            break;
          case "transcript_token":
            setStreamingReply((prev) => prev + msg.text);
            break;
          case "transcript_done":
            setStreamingReply("");
            if (msg.text) {
              setTurns((prev) => [...prev.slice(-30), { id: `${Date.now()}a`, role: "assistant", text: msg.text, ts: Date.now() }]);
            }
            if (msg.timings) setTimings(msg.timings);
            break;
          case "math_result":
            setMathData(msg);
            setScene("math");
            break;
          case "neural_action": {
            const w = ensureNeuralWorker();
            setScene("neural");
            if (msg.dataset) w.postMessage({ type: "set_dataset", datasetId: msg.dataset as DatasetId });
            if (msg.activation) w.postMessage({ type: "set_params", params: { activation: msg.activation as ActivationType["valueOf"] extends never ? never : "tanh" | "relu" | "leaky_relu" | "sigmoid" } });
            if (msg.learning_rate && Number(msg.learning_rate) > 0) w.postMessage({ type: "set_params", params: { learningRate: Number(msg.learning_rate) } });
            if (msg.action === "add_layer") w.postMessage({ type: "add_layer", size: Number(msg.layer_size) || 8 });
            if (msg.action === "remove_layer") w.postMessage({ type: "remove_layer" });
            if (msg.action === "play") w.postMessage({ type: "set_running", running: true });
            if (msg.action === "pause") w.postMessage({ type: "set_running", running: false });
            if (msg.action === "step") w.postMessage({ type: "step", steps: 1 });
            if (msg.action === "reset") w.postMessage({ type: "reset" });
            if (msg.action === "toggle_gradients") setShowGradients((v) => !v);
            if (msg.action === "benchmark") w.postMessage({ type: "benchmark_5k" });
            break;
          }
          case "alert":
            setAlerts((prev) => [
              { id: `${Date.now()}-${Math.random()}`, level: msg.level ?? "info", title: msg.title, message: msg.message, ts: Date.now() },
              ...prev.slice(0, 29),
            ]);
            break;
          case "tier2_confirm":
            setTier2({ action_id: msg.action_id, tool_name: msg.tool_name, args: msg.args, summary: msg.summary });
            break;
          case "mail_auto_window":
            setAutoSendBanner({ action_id: msg.action_id, recipient: msg.recipient, subject: msg.subject, delay_sec: msg.delay_sec });
            break;
          case "mail_auto_cancelled":
            setAutoSendBanner(null);
            break;
          case "mail_stage":
            setMailState((prev) => (prev ? { ...prev, activeStage: String(msg.stage ?? "") } : prev));
            if (sceneRef.current === "mail") refreshMailState();
            break;
          case "mail_rules_updated":
            refreshMailState();
            break;
          case "stop_speech":
          case "kill_switch":
            setTier2(null);
            setStreamingReply("");
            break;
        }
      };
    };
    connect();

    return () => {
      closed = true;
      if (timer) window.clearTimeout(timer);
      wsRef.current?.close();
    };
  }, []);

  const sendWs = useCallback((payload: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  }, []);

  // Track activity for ambient mode
  useEffect(() => {
    const touch = () => {
      lastActivityRef.current = Date.now();
      setAmbientOn(false);
    };
    window.addEventListener("mousemove", touch, { passive: true });
    window.addEventListener("keydown", touch, { passive: true });
    const timer = window.setInterval(() => {
      const idleMs = Date.now() - lastActivityRef.current;
      const limitMs = Math.max(20, hudConfig.ambient_idle_sec) * 1000;
      if (idleMs > limitMs && assistantState === "SLEEP" && !paletteOpen && !wizardOpen && !tier2) {
        setAmbientOn(true);
      }
    }, 5000);
    return () => {
      window.removeEventListener("mousemove", touch);
      window.removeEventListener("keydown", touch);
      window.clearInterval(timer);
    };
  }, [hudConfig.ambient_idle_sec, assistantState, paletteOpen, wizardOpen, tier2]);

  // Global HUD keyboard shortcuts: Ctrl+K palette, Ctrl+Space PTT, Ctrl+Shift+X stop, D/G/A/P/F
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.code === "Space") {
        e.preventDefault();
        fetch("/api/ptt", { method: "POST" }).catch(() => {});
        return;
      }
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "x") {
        e.preventDefault();
        sendWs({ type: "emergency_stop" });
        return;
      }
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "d" || e.key === "D") {
        if (devMode) setDebugOn((v) => !v);
      }
      if (e.key === "g" || e.key === "G") setGesturesOn((v) => !v);
      if (e.key === "a" || e.key === "A") setAirDrawOn((v) => !v);
      if (e.key === "p" || e.key === "P") {
        setPrivacyScreen((v) => {
          sendWs({ type: "set_privacy", enabled: !v });
          return !v;
        });
      }
      if (e.key === "f" || e.key === "F") setFocusMode((v) => !v);
      if (e.key === "Escape") sendWs({ type: "emergency_stop" });
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sendWs, devMode]);

  // Spatial Vision Tracker lifecycle
  useEffect(() => {
    if (!gesturesOn) {
      trackerRef.current?.stop();
      trackerRef.current = null;
      return;
    }
    const vid = videoRef.current ?? document.createElement("video");
    const tracker = new HolisticGestureTracker(vid, debugCanvasRef.current, {
      onRotate: (dTheta, dPhi) => {
        rotDelta.current.theta += dTheta;
        rotDelta.current.phi += dPhi;
      },
      onZoom: (factor) => {
        zoomFactor.current *= factor;
      },
      onRoll: (dRoll) => {
        rollDelta.current += dRoll;
      },
      onSwipeScene: (dir) => {
        setScene((cur) => {
          const idx = SCENES.indexOf(cur);
          return SCENES[(idx + dir + SCENES.length) % SCENES.length];
        });
      },
      onTogglePanels: () => setPanelsVisible((v) => !v),
      onEmergencyStop: () => {
        if (sceneRef.current === "neural" && neuralWorkerRef.current) {
          neuralWorkerRef.current.postMessage({ type: "set_running", running: false });
        }
        sendWs({ type: "emergency_stop" });
      },
      onConfirmTier2: () => {
        if (!tier2Ref.current && sceneRef.current === "neural" && neuralWorkerRef.current) {
          setNeuralSnap((cur) => {
            neuralWorkerRef.current?.postMessage({ type: "set_running", running: !(cur?.running ?? false) });
            return cur;
          });
          return;
        }
        sendWs({ type: "confirm_latest", approved: true });
        setTier2(null);
      },
      onDismissOverlay: () => {
        setDebugOn(false);
        setPaletteOpen(false);
        setWizardOpen(false);
        setAlertsOpen(false);
      },
      onHeadParallax: (yaw, pitch) => {
        setGestureStatus((s) => ({ ...s, holisticYaw: yaw, holisticPitch: pitch }));
      },
      onAirDrawPoint: (pt) => {
        const cvs = airCanvasRef.current;
        if (!cvs) return;
        const ctx = cvs.getContext("2d");
        if (!ctx) return;
        if (!pt) {
          prevAirPt.current = null;
          return;
        }
        const x = pt.x * cvs.width;
        const y = pt.y * cvs.height;
        if (prevAirPt.current) {
          ctx.strokeStyle = palette.primary;
          ctx.lineWidth = 3;
          ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(prevAirPt.current.x, prevAirPt.current.y);
          ctx.lineTo(x, y);
          ctx.stroke();
        }
        prevAirPt.current = { x, y };
      },
      onStatus: (st) => {
        if (st.hands > 0) {
          lastActivityRef.current = Date.now();
          setAmbientOn(false);
        }
        setGestureStatus({ active: true, ...st });
      },
    });
    trackerRef.current = tracker;
    tracker.start().catch((err) => {
      setAlerts((prev) => [
        { id: `${Date.now()}cam`, level: "warn", title: "VISION // Camera Unavailable", message: String(err), ts: Date.now() },
        ...prev,
      ]);
      setGesturesOn(false);
    });
    return () => tracker.stop();
  }, [gesturesOn, palette.primary, sendWs]);

  useEffect(() => {
    trackerRef.current?.setAirDraw(airDrawOn);
    if (!airDrawOn && airCanvasRef.current) {
      const ctx = airCanvasRef.current.getContext("2d");
      ctx?.clearRect(0, 0, airCanvasRef.current.width, airCanvasRef.current.height);
    }
  }, [airDrawOn]);

  const submitCommand = useCallback(
    (txt: string) => {
      const clean = txt.trim();
      if (!clean) return;
      playUiSound("click", themeName, uiSounds);
      sendWs({ type: "chat", text: clean, language, speak: true });
    },
    [themeName, uiSounds, sendWs, language],
  );

  const handleSend = () => {
    const txt = inputText.trim();
    if (!txt) return;
    setInputText("");
    submitCommand(txt);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (file && (file.name.endsWith(".glb") || file.name.endsWith(".gltf"))) {
      setGlbUrl(URL.createObjectURL(file));
      setScene("model");
    }
  };

  const latestCaption = streamingReply || (assistantState === "SPEAKING" ? turns[turns.length - 1]?.text ?? "" : "");

  return (
    <div
      className={reduceMotion ? "reduce-motion" : ""}
      onDragOver={(e) => e.preventDefault()}
      onDrop={handleDrop}
      style={{
        width: "100vw",
        height: "100vh",
        background: palette.bg,
        display: "flex",
        flexDirection: "column",
        position: "relative",
        overflow: "hidden",
      }}
    >
      {!debugOn && <video ref={videoRef} muted playsInline style={{ display: "none" }} />}

      <canvas
        ref={airCanvasRef}
        width={1280}
        height={720}
        style={{ position: "fixed", inset: 0, width: "100%", height: "100%", pointerEvents: "none", zIndex: 12 }}
      />

      {gestureStatus.cursor && (
        <div
          style={{
            position: "fixed",
            left: `${gestureStatus.cursor.x * 100}%`,
            top: `${gestureStatus.cursor.y * 100}%`,
            width: 24,
            height: 24,
            marginLeft: -12,
            marginTop: -12,
            borderRadius: "50%",
            border: `2px solid ${palette.secondary}`,
            boxShadow: `0 0 12px ${palette.primary}`,
            pointerEvents: "none",
            zIndex: 60,
            transform: `scale(${1 + gestureStatus.dwellProgress * 0.5})`,
          }}
        />
      )}

      {/* 3D Holographic Viewport */}
      <div style={{ position: "fixed", inset: 0, zIndex: 1 }}>
        <Canvas dpr={quality === "ECO" ? 1 : [1, 1.5]} camera={{ position: [0, 0.35, 6.2], fov: 50 }}>
          <color attach="background" args={[palette.bg]} />
          <ambientLight intensity={0.4} />
          <CameraRig
            yaw={gestureStatus.holisticYaw}
            pitch={gestureStatus.holisticPitch}
            rotDelta={rotDelta}
            zoomFactor={zoomFactor}
            rollDelta={rollDelta}
            reduceMotion={reduceMotion}
          />
          {scene === "earth" ? (
            <EarthHologramScene palette={palette} focusTarget={focusTarget} />
          ) : scene === "solar" ? (
            <SolarSystemScene palette={palette} focusTarget={focusTarget} />
          ) : scene === "model" ? (
            <ModelLabScene palette={palette} glbUrl={glbUrl} />
          ) : scene === "math" ? (
            <MathLabScene palette={palette} mathData={mathData} />
          ) : scene === "neural" ? (
            <NeuralLabScene
              palette={palette}
              snapshot={neuralSnap}
              showGradients={showGradients}
              connectMode={connectMode}
              flyMode={flyMode}
              clusterZoom={clusterZoom}
              reduceMotion={reduceMotion}
              selected={neuralSelected}
              onSelect={setNeuralSelected}
              onConnectPair={(srcGlobal, dstGlobal) =>
                dispatchNeuralCmd({ type: "toggle_edge", srcGlobal, dstGlobal })
              }
              onSetWeight={(edgeIndex, weight, recordUndo) =>
                dispatchNeuralCmd({ type: "set_weight", edgeIndex, weight, recordUndo })
              }
            />
          ) : scene === "mail" ? (
            <MailFlowScene
              palette={palette}
              mailState={mailState}
              privacyScreen={privacyScreen}
              reduceMotion={reduceMotion}
              onSelectCategoryRewire={(category, currentLevel) => setRewireDraft({ category, currentLevel })}
              onSelectStageNode={setSelectedMailStage}
            />
          ) : (
            <CoreReactorScene palette={palette} audioLevel={audioLevel} assistantState={assistantState} />
          )}
          <OrbitControls enableDamping dampingFactor={0.05} />
          <WarmEffects intensity={0.7} quality={quality} />
        </Canvas>
      </div>

      {/* Top HUD Bar */}
      <TopBar
        palette={palette}
        themeName={themeName}
        onThemeChange={(t) => {
          playUiSound("click", t, uiSounds);
          setThemeName(t);
          sendWs({ type: "set_theme", theme: t });
        }}
        assistantState={assistantState}
        language={language}
        onLanguageChange={(l) => {
          playUiSound("click", themeName, uiSounds);
          setLanguage(l);
          sendWs({ type: "set_language", language: l });
        }}
        telemetry={telemetry}
        quality={quality}
        gesturesOn={gesturesOn}
        onToggleGestures={() => setGesturesOn((v) => !v)}
        airDrawOn={airDrawOn}
        onToggleAirDraw={() => setAirDrawOn((v) => !v)}
        privacyScreen={privacyScreen}
        onTogglePrivacy={() => {
          playUiSound("chime", themeName, uiSounds);
          setPrivacyScreen((v) => {
            sendWs({ type: "set_privacy", enabled: !v });
            return !v;
          });
        }}
        ownerLock={ownerLock}
        onToggleOwnerLock={() => {
          playUiSound("click", themeName, uiSounds);
          const next = !ownerLock;
          setOwnerLock(next);
          fetch("/api/voice/owner-lock", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ enabled: next }),
          }).catch(() => {});
        }}
        focusMode={focusMode}
        onToggleFocus={() => setFocusMode((v) => !v)}
        alertsCount={alerts.length}
        onToggleAlertsDrawer={() => setAlertsOpen((v) => !v)}
        onOpenPalette={() => setPaletteOpen(true)}
        onOpenWizard={() => setWizardOpen(true)}
        debugOn={debugOn}
        devMode={devMode}
        onToggleDebug={() => setDebugOn((v) => !v)}
        onEmergencyStop={() => {
          playUiSound("alert", themeName, uiSounds);
          sendWs({ type: "emergency_stop" });
        }}
      />

      {/* Side Panels */}
      {panelsVisible && !focusMode && (
        <div className="hud-panels-wrap">
          <div style={{ pointerEvents: "auto", display: "flex", minHeight: 0 }}>
            <LeftTranscriptPanel
              palette={palette}
              turns={turns}
              streamingReply={streamingReply}
              inputText={inputText}
              onInputChange={setInputText}
              onSend={handleSend}
              onPushToTalk={() => fetch("/api/ptt", { method: "POST" }).catch(() => {})}
              mathData={mathData}
              privacyScreen={privacyScreen}
            />
          </div>
          <div style={{ pointerEvents: "auto", display: "flex", minHeight: 0 }}>
            {scene === "neural" ? (
              <aside
                className="hud-panel hud-bracket hud-side-panel"
                style={{
                  width: "clamp(260px, 25vw, 340px)",
                  minWidth: 0,
                  display: "flex",
                  flexDirection: "column",
                  padding: 12,
                  gap: 10,
                  zIndex: 15,
                  overflowY: "auto",
                }}
              >
                <NeuralLabPanel
                  palette={palette}
                  snapshot={neuralSnap}
                  lossHistory={lossHistory}
                  selected={neuralSelected}
                  showGradients={showGradients}
                  onToggleGradients={() => setShowGradients((v) => !v)}
                  connectMode={connectMode}
                  onToggleConnectMode={() => setConnectMode((v) => !v)}
                  flyMode={flyMode}
                  onToggleFlyMode={() => setFlyMode((v) => !v)}
                  clusterZoom={clusterZoom}
                  onToggleClusterZoom={() => setClusterZoom((v) => !v)}
                  gradCheckText={gradCheckText}
                  benchText={benchText}
                  explainText={explainText}
                  digitProbs={digitProbs}
                  privacyScreen={privacyScreen}
                  onWorkerCmd={dispatchNeuralCmd}
                  onRunExplain={() => {
                    if (!neuralSnap) return;
                    setExplainText("Analyzing exact network telemetry...");
                    fetch("/api/neural/explain", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({
                        language,
                        metrics: {
                          ...neuralSnap.metrics,
                          layers: neuralSnap.layers,
                          learningRate: neuralSnap.params.learningRate,
                          activation: neuralSnap.params.activation,
                          outputActivation: neuralSnap.params.outputActivation,
                          optimizer: neuralSnap.params.optimizer,
                          lossFn: neuralSnap.params.loss,
                          datasetId: neuralSnap.datasetId,
                        },
                      }),
                    })
                      .then((r) => r.json())
                      .then((d) => setExplainText(String(d.explanation ?? "")))
                      .catch(() => setExplainText("Explain service unavailable."));
                  }}
                  onExportPython={() => {
                    pendingExportActionRef.current = "py";
                    dispatchNeuralCmd({ type: "export_json" });
                  }}
                  onDownloadJson={() => {
                    pendingExportActionRef.current = "json";
                    dispatchNeuralCmd({ type: "export_json" });
                  }}
                  onPredictDigitVec={(vec) => dispatchNeuralCmd({ type: "predict_probe", input: vec })}
                />
              </aside>
            ) : scene === "mail" ? (
              <aside
                className="hud-panel hud-bracket hud-side-panel"
                style={{
                  width: "clamp(260px, 25vw, 340px)",
                  minWidth: 0,
                  display: "flex",
                  flexDirection: "column",
                  padding: 12,
                  gap: 10,
                  zIndex: 15,
                  overflowY: "auto",
                }}
              >
                <MailFlowPanel
                  palette={palette}
                  mailState={mailState}
                  privacyScreen={privacyScreen}
                  selectedStage={selectedMailStage}
                  rewireDraft={rewireDraft}
                  onClearRewire={() => setRewireDraft(null)}
                  onRefreshMail={refreshMailState}
                  onOpenTriageInNeuralLab={(net) => {
                    setScene("neural");
                    sendWs({ type: "set_scene", scene: "neural" });
                    dispatchNeuralCmd({ type: "load_json", data: net });
                  }}
                />
              </aside>
            ) : (
              <RightVaultPanel
                palette={palette}
                scene={scene}
                telemetry={telemetry}
                timings={timings}
                alerts={alerts}
                privacyScreen={privacyScreen}
                onRunCompare={async (prompt) => {
                  const res = await fetch("/api/harness/compare", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ prompt }),
                  });
                  return res.json();
                }}
              />
            )}
          </div>
        </div>
      )}

      {liveCaptions && <LiveCaptionsBar palette={palette} text={latestCaption} privacyScreen={privacyScreen} />}

      {/* Bottom Scene Dock */}
      <footer
        className="hud-panel"
        style={{
          display: "flex",
          justifyContent: "center",
          flexWrap: "wrap",
          gap: 8,
          padding: "8px 14px",
          zIndex: 20,
          marginTop: "auto",
        }}
      >
        {SCENES.map((s) => (
          <button
            key={s}
            className="hud-btn hud-dwell-target"
            data-active={scene === s}
            onClick={() => {
              playUiSound("click", themeName, uiSounds);
              setScene(s);
              sendWs({ type: "set_scene", scene: s });
            }}
          >
            {s}
          </button>
        ))}
        <button className="hud-btn hud-dwell-target" onClick={() => setPanelsVisible((v) => !v)}>
          {panelsVisible ? "HIDE HUD" : "SHOW HUD"}
        </button>
      </footer>

      {devMode && debugOn && (
        <DebugOverlay
          palette={palette}
          gesture={gestureStatus}
          timings={timings}
          videoRef={videoRef}
          debugCanvasRef={debugCanvasRef}
        />
      )}

      {autoSendBanner && (
        <div
          className="hud-panel hud-bracket"
          style={{
            position: "fixed",
            bottom: 98,
            left: "50%",
            transform: "translateX(-50%)",
            padding: "8px 14px",
            zIndex: 45,
            display: "flex",
            alignItems: "center",
            gap: 12,
            borderColor: palette.secondary,
          }}
        >
          <span className={`font-mono-hud ${privacyScreen ? "privacy-blur" : ""}`} style={{ fontSize: 12 }}>
            AUTO-SEND ({autoSendBanner.delay_sec}s): {autoSendBanner.recipient} — {autoSendBanner.subject}
          </span>
          <button
            className="hud-btn hud-btn-danger"
            onClick={() => {
              fetch(`/api/mail/cancel?action_id=${encodeURIComponent(autoSendBanner.action_id)}`, { method: "POST" }).catch(() => {});
              setAutoSendBanner(null);
            }}
          >
            CANCEL AUTO-REPLY
          </button>
        </div>
      )}

      {tier2 && (
        <Tier2Modal
          palette={palette}
          confirm={tier2}
          onDecision={(approved) => {
            playUiSound(approved ? "confirm" : "alert", themeName, uiSounds);
            sendWs({ type: "confirm_action", action_id: tier2.action_id, approved });
            setTier2(null);
          }}
        />
      )}

      {showBoot && (
        <BootSequenceOverlay
          palette={palette}
          onDone={() => {
            playUiSound("boot", themeName, uiSounds);
            setShowBoot(false);
          }}
        />
      )}

      {ambientOn && (
        <IdleAmbientOverlay
          palette={palette}
          privacyScreen={privacyScreen}
          onWake={() => {
            lastActivityRef.current = Date.now();
            setAmbientOn(false);
          }}
        />
      )}

      {paletteOpen && (
        <CommandPalette
          palette={palette}
          scenes={SCENES}
          onClose={() => setPaletteOpen(false)}
          onSelectScene={(s) => {
            setScene(s);
            sendWs({ type: "set_scene", scene: s });
          }}
          onSelectTheme={(t) => {
            setThemeName(t);
            sendWs({ type: "set_theme", theme: t });
          }}
          onRunCommand={submitCommand}
          onTogglePrivacy={() => {
            setPrivacyScreen((v) => {
              sendWs({ type: "set_privacy", enabled: !v });
              return !v;
            });
          }}
          onToggleFocus={() => setFocusMode((v) => !v)}
          onToggleReduceMotion={() => setReduceMotion((v) => !v)}
          onToggleSounds={() => setUiSounds((v) => !v)}
          onToggleCaptions={() => setLiveCaptions((v) => !v)}
          onOpenWizard={() => setWizardOpen(true)}
          onEnterAmbient={() => setAmbientOn(true)}
        />
      )}

      {wizardOpen && (
        <GestureWizardModal
          palette={palette}
          gesture={gestureStatus}
          gesturesOn={gesturesOn}
          onEnableGestures={() => setGesturesOn(true)}
          onClose={() => setWizardOpen(false)}
        />
      )}

      {alertsOpen && (
        <NotificationDrawer
          palette={palette}
          alerts={alerts}
          privacyScreen={privacyScreen}
          onClear={() => setAlerts([])}
          onClose={() => setAlertsOpen(false)}
        />
      )}
    </div>
  );
}

export default App;
