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
  PlanSnapshot,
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
import { SnowWorldScene, type PlanetId, type RlHudStats, type TimeOfDayMode, type WeatherMode, type WorldTaskMode } from "./scenes/SnowWorldScene";
import { SPACE_BASE_Y } from "./scenes/worldLayout";
import { D3dLibraryDrawer } from "./components/D3dLibraryDrawer";
import { GpuPerfProbe, type GpuRuntimeStats } from "./components/GpuPerfProbe";
import { PlanBanner } from "./components/PlanBanner";
import type { CharacterCommand, CppRigState } from "./components/OryonCharacter3D";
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

const SCENES: HudScene[] = ["world", "core", "earth", "solar", "model", "math", "neural", "mail", "telemetry", "harness", "alerts"];

const PORTAL_COORDS: Record<string, [number, number, number]> = {
  center: [0, 0.05, 6.8],
  youtube: [-18.5, 0.05, -6.0],
  mail: [20.0, 0.05, -6.0],
  whatsapp: [-15.5, 0.05, 9.0],
  games: [16.5, 0.05, 10.5],
  automation: [0.0, 0.05, -2.5],
  desk: [0.0, 0.05, -2.5],
  pond: [12.3, 0.28, 7.2],
  garden: [-20.0, 0.05, -20.5],
  wave: [0.0, 0.05, 6.8],
  space: [0.0, SPACE_BASE_Y + 0.05, -7.2],
};

function CameraRig({
  scene,
  spaceAltitude,
  insideView,
  inStation,
  observingMoon,
  yaw,
  pitch,
  rotDelta,
  zoomFactor,
  rollDelta,
  reduceMotion,
}: {
  scene: HudScene;
  spaceAltitude: number;
  insideView: boolean;
  inStation: boolean;
  observingMoon: boolean;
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
    if (scene === "world") {
      if (inStation && observingMoon) {
        camera.position.x = THREE.MathUtils.lerp(camera.position.x, 1.55 + yaw * 0.25, lerpAlpha);
        camera.position.y = THREE.MathUtils.lerp(camera.position.y, SPACE_BASE_Y + 1.85 - pitch * 0.15, lerpAlpha);
        camera.position.z = THREE.MathUtils.lerp(camera.position.z, -5.8, lerpAlpha);
        camera.lookAt(4.2, SPACE_BASE_Y + 2.1, -20.5);
        return;
      }
      if (inStation) {
        camera.position.x = THREE.MathUtils.lerp(camera.position.x, 0.2 + yaw * 0.65, lerpAlpha);
        camera.position.y = THREE.MathUtils.lerp(camera.position.y, SPACE_BASE_Y + 2.2 - pitch * 0.3, lerpAlpha);
        camera.position.z = THREE.MathUtils.lerp(camera.position.z, 2.2, lerpAlpha);
        camera.lookAt(0.0, SPACE_BASE_Y + 1.1, -9.2);
        return;
      }
      if (insideView) {
        camera.position.x = THREE.MathUtils.lerp(camera.position.x, 0.35 + yaw * 0.45, lerpAlpha);
        camera.position.y = THREE.MathUtils.lerp(camera.position.y, 1.85 - pitch * 0.25, lerpAlpha);
        camera.position.z = THREE.MathUtils.lerp(camera.position.z, -4.55, lerpAlpha);
        camera.lookAt(0, 1.32, -8.1);
        return;
      }
      const targetX = yaw * 1.4;
      const targetY = 5.0 + spaceAltitude * (SPACE_BASE_Y - 3.5) - pitch * 0.65;
      const targetZ = 21.0 + spaceAltitude * 2.5;
      camera.position.x = THREE.MathUtils.lerp(camera.position.x, targetX, lerpAlpha);
      camera.position.y = THREE.MathUtils.lerp(camera.position.y, targetY, lerpAlpha * 1.2);
      if (Math.abs(zoomFactor.current - 1) > 0.001) {
        camera.position.z = THREE.MathUtils.clamp(camera.position.z * zoomFactor.current, 6.0, 62);
        zoomFactor.current = 1;
      } else {
        camera.position.z = THREE.MathUtils.lerp(camera.position.z, targetZ, lerpAlpha * 0.5);
      }
      if (Math.abs(rotDelta.current.theta) > 0.0001) {
        camera.position.applyAxisAngle(new THREE.Vector3(0, 1, 0), rotDelta.current.theta * 0.25);
        rotDelta.current.theta = 0;
        rotDelta.current.phi = 0;
      }
      camera.lookAt(0, 2.4 + spaceAltitude * (SPACE_BASE_Y - 2.4), -6.5);
      return;
    }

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
  const [themeName, setThemeName] = useState<ThemeName>("POLAR_NIGHT");
  const [scene, setScene] = useState<HudScene>("world");
  const [characterCmd, setCharacterCmd] = useState<CharacterCommand | null>(null);
  const [spaceAltitude, setSpaceAltitude] = useState(0);
  const [doorOpen, setDoorOpen] = useState(false);
  const [timeOfDay, setTimeOfDay] = useState<TimeOfDayMode>("auto");
  const [weather, setWeather] = useState<WeatherMode>("snow");
  const [poseOverride, setPoseOverride] = useState<"auto" | "sit" | "wave">("auto");
  const [rlMode, setRlMode] = useState(false);
  const [insideView, setInsideView] = useState(false);
  const [inStation, setInStation] = useState(false);
  const [observingMoon, setObservingMoon] = useState(false);
  const [rlStats, setRlStats] = useState<RlHudStats>({ score: 0, orbs: 0, goal: "FREE ROAM" });
  const [d3dOpen, setD3dOpen] = useState(false);
  const [spawnedAssetUrl, setSpawnedAssetUrl] = useState<string | null>(null);
  const [worldTask, setWorldTask] = useState<{
    id: number;
    mode: WorldTaskMode;
    planet?: PlanetId;
    autoReturn?: boolean;
    targetObj?: { id: string; x: number; z: number; r: number };
  } | null>(null);
  const taskIdRef = useRef(1);
  const [grabTarget, setGrabTarget] = useState<[number, number, number] | null>(null);
  const [gestureBanner, setGestureBanner] = useState("");
  const gestureBannerTimerRef = useRef<number | null>(null);
  const cmdCounterRef = useRef(1);
  const [focusTarget, setFocusTarget] = useState("");
  const [assistantState, setAssistantState] = useState<AssistantState>("LOADING");
  const [statusDetail, setStatusDetail] = useState("Connecting to ORYON core...");
  const [activePlan, setActivePlan] = useState<PlanSnapshot | null>(null);
  const [gpuStats, setGpuStats] = useState<GpuRuntimeStats | null>(null);
  const [language, setLanguage] = useState("auto");
  const [audioLevel, setAudioLevel] = useState(0);
  const [audioSource, setAudioSource] = useState<"user" | "assistant" | "idle">("idle");
  const [cppRigLive, setCppRigLive] = useState(false);
  const cppRigRef = useRef<CppRigState | null>(null);
  const lastLookSendRef = useRef(0);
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
  const [panelsVisible, setPanelsVisible] = useState(false);
  const [moreScenesOpen, setMoreScenesOpen] = useState(false);
  const [debugOn, setDebugOn] = useState(false);
  const [gesturesOn, setGesturesOn] = useState(true);
  const [gestureErr, setGestureErr] = useState("");
  const lastPortalAtRef = useRef(0);
  const palettePrimaryRef = useRef("#38BDF8");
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
  const sceneRef = useRef<HudScene>("world");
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
    r.setProperty("--glass-bg", palette.glassBg);
    r.setProperty("--btn-bg", palette.btnBg);
    r.setProperty("--edge-light", palette.edgeLight);
    r.setProperty("--primary", palette.primary);
    r.setProperty("--secondary", palette.secondary);
    r.setProperty("--accent", palette.accent);
    r.setProperty("--alert", palette.alert);
    r.setProperty("--text", palette.text);
    r.setProperty("--muted", palette.muted);
    r.setProperty("--glow", palette.ringGlow);
    r.setProperty("--glass-shadow", palette.isLight ? "rgba(15, 23, 42, 0.14)" : "rgba(4, 9, 20, 0.78)");
    r.setProperty("--scroll-track", palette.isLight ? "rgba(148, 163, 184, 0.22)" : "#0d1624");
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
      ws.onopen = () => {
        setStatusDetail("Connected. Initializing voice & 3D world...");
      };
      ws.onclose = () => {
        if (!closed) {
          setAssistantState("ERROR");
          setStatusDetail("Connection to ORYON core lost — retrying...");
          timer = window.setTimeout(connect, 2000);
        }
      };
      ws.onerror = () => {
        if (!closed) {
          setAssistantState("ERROR");
          setStatusDetail("WebSocket error — check C:\\Assistant\\data\\startup.log");
        }
      };
      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        switch (msg.type) {
          case "hello":
            if (msg.state) setAssistantState(msg.state);
            if (msg.status_detail) setStatusDetail(String(msg.status_detail));
            if (msg.theme && THEMES[msg.theme as ThemeName]) setThemeName(msg.theme);
            if (msg.scene) setScene(msg.scene);
            if (msg.telemetry) setTelemetry(msg.telemetry);
            if (msg.timings) setTimings(msg.timings);
            if (typeof msg.privacy_screen === "boolean") setPrivacyScreen(msg.privacy_screen);
            if (typeof msg.dev_mode === "boolean") setDevMode(msg.dev_mode);
            break;
          case "state":
            setAssistantState(msg.state);
            if (msg.detail) setStatusDetail(String(msg.detail));
            else if (msg.reason) setStatusDetail(String(msg.reason));
            if (msg.state !== "SLEEP" && msg.state !== "LOADING") {
              lastActivityRef.current = Date.now();
              setAmbientOn(false);
            }
            break;
          case "world_rig":
            cppRigRef.current = msg as CppRigState;
            setCppRigLive((prev) => (prev ? prev : msg.backend === "cpp_native"));
            break;
          case "audio_level": {
            const lv = Number(msg.level ?? 0);
            setAudioLevel(lv);
            if (msg.source === "user" || msg.source === "assistant" || msg.source === "idle") {
              setAudioSource(msg.source);
            } else {
              setAudioSource(lv > 0.02 ? "assistant" : "idle");
            }
            break;
          }
          case "telemetry":
            setTelemetry(msg);
            break;
          case "hud_theme":
            if (THEMES[msg.theme as ThemeName]) setThemeName(msg.theme);
            break;
          case "hud_scene":
            setScene(msg.scene);
            setFocusTarget(msg.target ?? "");
            if (msg.target === "space") setSpaceAltitude(1.0);
            else if (msg.target === "village") setSpaceAltitude(0.0);
            break;
          case "world_interact": {
            const act = String(msg.action ?? "").toLowerCase();
            if (act === "door") {
              setDoorOpen((prev) => (typeof msg.open === "boolean" ? msg.open : !prev));
            } else if (act === "time") {
              const md = String(msg.mode ?? "auto").toLowerCase() as TimeOfDayMode;
              if (["day", "sunset", "night", "auto"].includes(md)) setTimeOfDay(md);
            } else if (act === "weather") {
              const wm = String(msg.mode ?? "snow").toLowerCase() as WeatherMode;
              if (["snow", "rain", "clear"].includes(wm)) setWeather(wm);
            } else if (act === "desk") {
              setDoorOpen(true);
              setSpaceAltitude(0);
              setPoseOverride("sit");
              setCharacterCmd({ id: ++cmdCounterRef.current, portal: "desk", target: PORTAL_COORDS.desk, action: "walk" });
            } else if (act === "pond" || act === "garden") {
              setSpaceAltitude(0);
              setPoseOverride("auto");
              setCharacterCmd({ id: ++cmdCounterRef.current, portal: act, target: PORTAL_COORDS[act], action: "walk" });
            } else if (act === "wave") {
              setPoseOverride("wave");
              setCharacterCmd({ id: ++cmdCounterRef.current, portal: "wave", target: PORTAL_COORDS.center, action: "idle" });
            } else if (act === "rl") {
              setRlMode((prev) => (typeof msg.enabled === "boolean" ? msg.enabled : !prev));
            } else if (act === "inside") {
              setInsideView((prev) => (typeof msg.enabled === "boolean" ? msg.enabled : !prev));
              setDoorOpen(true);
            } else if (
              act === "dig" ||
              act === "plant" ||
              act === "climb" ||
              act === "drop_coconuts" ||
              act === "pick_coconuts" ||
              act === "fish" ||
              act === "sit_chair" ||
              act === "stand_up" ||
              act === "drive_car" ||
              act === "space_station" ||
              act === "observe_moon" ||
              act === "stop_and_return" ||
              act === "rocket_land"
            ) {
              setRlMode(false);
              setInsideView(false);
              setWorldTask({ id: ++taskIdRef.current, mode: act as WorldTaskMode });
            } else if (act === "goto_object" && msg.target) {
              setRlMode(false);
              setInsideView(false);
              setWorldTask({
                id: ++taskIdRef.current,
                mode: "goto_object",
                targetObj: {
                  id: String(msg.target),
                  x: Number(msg.x ?? 0),
                  z: Number(msg.z ?? 0),
                  r: Number(msg.r ?? 1),
                },
              });
            } else if (act === "rocket_trip") {
              setRlMode(false);
              setWorldTask({
                id: ++taskIdRef.current,
                mode: "rocket_trip",
                planet: (msg.planet ?? "earth") as PlanetId,
                autoReturn: Boolean(msg.auto_return),
              });
            }
            break;
          }
          case "character_action": {
            const p = String(msg.portal ?? "center");
            const coords = PORTAL_COORDS[p] ?? PORTAL_COORDS.center;
            const act = String(msg.action ?? "run");
            if (p === "space" || act === "fly_space") {
              setSpaceAltitude(1.0);
              setCharacterCmd({
                id: ++cmdCounterRef.current,
                portal: "space",
                target: PORTAL_COORDS.space,
                action: "fly_space",
                label: msg.label,
              });
            } else {
              if (msg.action === "village_home") {
                setSpaceAltitude(0.0);
                setInsideView(false);
              }
              setCharacterCmd({
                id: ++cmdCounterRef.current,
                portal: p,
                target: coords,
                action: act === "walk" ? "walk" : "run",
                label: msg.label,
              });
            }
            break;
          }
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
          case "plan_update":
            setActivePlan({
              heard: String(msg.heard ?? ""),
              language: String(msg.language ?? "en"),
              mode: (msg.mode ?? "planning") as PlanSnapshot["mode"],
              steps: Array.isArray(msg.steps) ? msg.steps : [],
              ack_text: String(msg.ack_text ?? ""),
              clarify_question: String(msg.clarify_question ?? ""),
              confidence: Number(msg.confidence ?? 0),
              source: String(msg.source ?? "semantic"),
            });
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

  // Track activity for ambient mode (disabled when ambient_idle_sec <= 0 so ORYON never sleeps)
  useEffect(() => {
    if (hudConfig.ambient_idle_sec <= 0) {
      setAmbientOn(false);
      return;
    }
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
    const onPtr = (e: PointerEvent) => {
      const now = performance.now();
      if (now - lastLookSendRef.current < 60) return;
      lastLookSendRef.current = now;
      const nx = (e.clientX / Math.max(1, window.innerWidth)) * 2 - 1;
      const ny = (e.clientY / Math.max(1, window.innerHeight)) * 2 - 1;
      sendWs({ type: "world_look", x: nx, y: ny });
    };
    window.addEventListener("pointermove", onPtr, { passive: true });
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointermove", onPtr);
    };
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
        if (tier2Ref.current) {
          sendWs({ type: "confirm_action", action_id: tier2Ref.current.action_id, approved: true });
          setTier2(null);
        }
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
          ctx.strokeStyle = palettePrimaryRef.current;
          ctx.lineWidth = 3;
          ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(prevAirPt.current.x, prevAirPt.current.y);
          ctx.lineTo(x, y);
          ctx.stroke();
        }
        prevAirPt.current = { x, y };
      },
      onGrabCharacter: (pt) => {
        if (!pt) {
          setGrabTarget(null);
          return;
        }
        const gx = (pt.x - 0.5) * 9.0;
        const gy = Math.max(0.2, (1 - pt.y) * 5.0) + spaceAltitude * 17.0;
        const gz = 1.4;
        setGrabTarget([gx, gy, gz]);
      },
      onSpaceClimb: (delta) => {
        setSpaceAltitude((prev) => Math.max(0, Math.min(1, prev + delta)));
      },
      onGestureFeedback: (label) => {
        setGestureBanner(label);
        if (gestureBannerTimerRef.current) window.clearTimeout(gestureBannerTimerRef.current);
        gestureBannerTimerRef.current = window.setTimeout(() => setGestureBanner(""), 1500);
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
    setGestureErr("");
    tracker.start().catch((err) => {
      const name = err instanceof Error ? err.name : "";
      const msg = err instanceof Error ? err.message : String(err);
      if (name === "AbortError") {
        // Transient navigation/load interruption — keep tracker enabled
        return;
      }
      console.warn("Hand tracker error:", name, msg, err);
      if (name === "NotAllowedError" || name === "PermissionDeniedError" || msg.includes("Permission")) {
        setGestureErr("Allow Camera permission in browser");
      } else if (name === "NotFoundError" || name === "DevicesNotFoundError") {
        setGestureErr("No webcam detected");
      } else if (name === "NotReadableError" || name === "TrackStartError") {
        setGestureErr("Camera busy (close other app/tab)");
      } else {
        setGestureErr(name ? `${name}: ${msg.slice(0, 48)}` : msg.slice(0, 56));
      }
      setGesturesOn(false);
    });
    return () => tracker.stop();
  }, [gesturesOn, sendWs]);

  useEffect(() => {
    palettePrimaryRef.current = palette.primary;
  }, [palette.primary]);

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
      {/* Live mirrored Camera + Hand Skeleton PiP so video decoding never stalls & tracking is visible */}
      {!debugOn && (
        <div
          style={{
            position: "fixed",
            right: 16,
            bottom: 92,
            width: gesturesOn ? 156 : 1,
            height: gesturesOn ? 114 : 1,
            borderRadius: 12,
            overflow: "hidden",
            border: gesturesOn ? `1px solid ${gestureStatus.hands > 0 ? "#34D399" : palette.primary}` : "none",
            background: "rgba(5, 10, 20, 0.85)",
            boxShadow: gesturesOn ? "0 8px 28px rgba(0,0,0,0.55)" : "none",
            opacity: gesturesOn ? 0.94 : 0.001,
            pointerEvents: "none",
            zIndex: 24,
          }}
        >
          <video
            ref={videoRef}
            muted
            playsInline
            autoPlay
            style={{ width: "100%", height: "100%", objectFit: "cover", transform: "scaleX(-1)" }}
          />
          <canvas
            ref={debugCanvasRef}
            width={156}
            height={114}
            style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}
          />
          {gesturesOn && (
            <div
              className="font-mono-hud"
              style={{
                position: "absolute",
                left: 6,
                right: 6,
                bottom: 4,
                fontSize: 9,
                color: gestureStatus.hands > 0 ? "#34D399" : "#E2E8F0",
                textShadow: "0 1px 4px #000",
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>{gestureStatus.hands > 0 ? `${gestureStatus.hands}H ${gestureStatus.mode}` : "MP HOLISTIC"}</span>
              <span>{gestureStatus.fps > 0 ? `${gestureStatus.fps} FPS` : "INIT"}</span>
            </div>
          )}
        </div>
      )}
      {!gesturesOn && gestureErr && (
        <div
          className="hud-panel font-mono-hud"
          style={{
            position: "fixed",
            right: 16,
            bottom: 92,
            padding: "6px 10px",
            fontSize: 10,
            color: "#FBBF24",
            zIndex: 24,
            cursor: "pointer",
          }}
          onClick={() => setGesturesOn(true)}
          title="Click to retry camera"
        >
          CAM: {gestureErr} (click retry)
        </div>
      )}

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
        <Canvas dpr={quality === "ECO" ? 1 : [1, 1.5]} camera={{ position: [0, 3.5, 10.6], fov: 50 }} gl={{ powerPreference: "high-performance", antialias: true }}>
          <GpuPerfProbe onSample={setGpuStats} />
          <color attach="background" args={[palette.bg]} />
          <ambientLight intensity={0.4} />
          <CameraRig
            scene={scene}
            spaceAltitude={spaceAltitude}
            insideView={insideView}
            inStation={inStation}
            observingMoon={observingMoon}
            yaw={gestureStatus.holisticYaw}
            pitch={gestureStatus.holisticPitch}
            rotDelta={rotDelta}
            zoomFactor={zoomFactor}
            rollDelta={rollDelta}
            reduceMotion={reduceMotion}
          />
          {scene === "world" ? (
            <SnowWorldScene
              palette={palette}
              assistantState={assistantState}
              audioLevel={audioLevel}
              quality={quality}
              reduceMotion={reduceMotion}
              characterCommand={characterCmd}
              spaceAltitude={spaceAltitude}
              onSpaceAltitudeChange={setSpaceAltitude}
              grabTarget={grabTarget}
              cppRigRef={cppRigRef}
              doorOpen={doorOpen}
              timeOfDay={timeOfDay}
              weather={weather}
              poseOverride={poseOverride}
              rlMode={rlMode}
              spawnedAssetUrl={spawnedAssetUrl}
              worldTask={worldTask}
              onRlStats={setRlStats}
              onStationViewChange={setInStation}
              onObservingMoonChange={setObservingMoon}
              onToggleDoor={() => setDoorOpen((v) => !v)}
              onActivatePortal={(portal) => {
                const nowMs = Date.now();
                if (nowMs - lastPortalAtRef.current < 900) return;
                lastPortalAtRef.current = nowMs;
                playUiSound("click", themeName, uiSounds);
                const coords = PORTAL_COORDS[portal] ?? PORTAL_COORDS.center;
                if (portal === "desk") {
                  setDoorOpen(true);
                  setSpaceAltitude(0);
                  setPoseOverride("sit");
                  setCharacterCmd({ id: ++cmdCounterRef.current, portal: "desk", target: coords, action: "walk" });
                  return;
                }
                if (portal === "pond" || portal === "garden") {
                  setSpaceAltitude(0);
                  setPoseOverride("auto");
                  setCharacterCmd({ id: ++cmdCounterRef.current, portal, target: coords, action: "walk" });
                  return;
                }
                if (portal === "wave") {
                  setPoseOverride("wave");
                  setCharacterCmd({ id: ++cmdCounterRef.current, portal: "wave", target: coords, action: "idle" });
                  return;
                }
                if (
                  portal === "dig" ||
                  portal === "plant" ||
                  portal === "climb" ||
                  portal === "drop_coconuts" ||
                  portal === "pick_coconuts" ||
                  portal === "fish" ||
                  portal === "sit_chair" ||
                  portal === "stand_up" ||
                  portal === "drive_car" ||
                  portal === "space_station" ||
                  portal === "observe_moon" ||
                  portal === "stop_and_return"
                ) {
                  setRlMode(false);
                  setInsideView(false);
                  setWorldTask({ id: ++taskIdRef.current, mode: portal });
                  return;
                }
                if (portal === "rocket_trip" || portal === "space") {
                  setRlMode(false);
                  setWorldTask({ id: ++taskIdRef.current, mode: "rocket_trip", planet: "saturn", autoReturn: true });
                  return;
                }
                setPoseOverride("auto");
                setCharacterCmd({
                  id: ++cmdCounterRef.current,
                  portal,
                  target: coords,
                  action: "run",
                });
                if (portal === "youtube") submitCommand("open youtube");
                else if (portal === "whatsapp") submitCommand("open whatsapp");
                else if (portal === "mail") {
                  setScene("mail");
                  sendWs({ type: "set_scene", scene: "mail" });
                } else if (portal === "games") submitCommand("open steam");
                else if (portal === "automation") submitCommand("system status check");
              }}
            />
          ) : scene === "earth" ? (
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
          <OrbitControls
            enableDamping
            dampingFactor={0.05}
            enabled={scene !== "world" || !grabTarget}
            target={scene === "world" ? [0, 1.35 + spaceAltitude * (SPACE_BASE_Y - 1.0), -1.6] : [0, 0, 0]}
          />
          <WarmEffects intensity={palette.isLight ? 0.25 : 0.42} quality={quality} />
        </Canvas>
      </div>

      {/* Compact Unified Blender World Controls */}
      {scene === "world" && (
        <div
          className="hud-panel font-hud"
          style={{
            position: "fixed",
            top: 84,
            left: "50%",
            transform: "translateX(-50%)",
            display: "flex",
            gap: 4,
            padding: "4px 8px",
            zIndex: 45,
            fontSize: 9,
            alignItems: "center",
            borderRadius: 999,
            whiteSpace: "nowrap",
            flexWrap: "nowrap",
            maxWidth: "98vw",
            overflowX: "auto",
            background: "rgba(4, 10, 22, 0.76)",
            backdropFilter: "blur(8px)",
            border: `1px solid ${palette.primary}44`,
          }}
        >
          {[
            { label: doorOpen ? "CLOSE" : "DOOR", onClick: () => setDoorOpen((v) => !v) },
            { label: insideView ? "OUT" : "INSIDE", onClick: () => { setInsideView((v) => !v); setDoorOpen(true); } },
            { label: rlMode ? "STOP RL" : "RL", onClick: () => { setRlMode((v) => !v); setInsideView(false); } },
            { label: "DESK", onClick: () => { setRlMode(false); setDoorOpen(true); setSpaceAltitude(0); setPoseOverride("sit"); setCharacterCmd({ id: ++cmdCounterRef.current, portal: "desk", target: PORTAL_COORDS.desk, action: "walk" }); } },
            { label: "POND", onClick: () => { setRlMode(false); setInsideView(false); setSpaceAltitude(0); setPoseOverride("auto"); setCharacterCmd({ id: ++cmdCounterRef.current, portal: "pond", target: PORTAL_COORDS.pond, action: "walk" }); } },
            { label: "FARM", onClick: () => { setRlMode(false); setInsideView(false); setSpaceAltitude(0); setPoseOverride("auto"); setCharacterCmd({ id: ++cmdCounterRef.current, portal: "garden", target: PORTAL_COORDS.garden, action: "walk" }); } },
            { label: "WAVE", onClick: () => { setRlMode(false); setPoseOverride("wave"); setCharacterCmd({ id: ++cmdCounterRef.current, portal: "wave", target: PORTAL_COORDS.center, action: "idle" }); } },
            { label: `${weather.toUpperCase()}`, onClick: () => setWeather((w) => (w === "snow" ? "rain" : w === "rain" ? "clear" : "snow")) },
            { label: "DIG", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "dig" }); } },
            { label: "PALM", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "drop_coconuts" }); } },
            { label: "COCO", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "pick_coconuts" }); } },
            { label: "FISH", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "fish" }); } },
            { label: "SIT", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "sit_chair" }); } },
            { label: "CAR", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "drive_car" }); } },
            { label: "STATION", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "space_station" }); } },
            { label: "MOON", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "observe_moon" }); } },
            { label: "RETURN", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "stop_and_return" }); } },
            { label: "PLANT", onClick: () => { setRlMode(false); setInsideView(false); setWorldTask({ id: ++taskIdRef.current, mode: "plant" }); } },
            { label: "TRIP", onClick: () => { setRlMode(false); setWorldTask({ id: ++taskIdRef.current, mode: "rocket_trip", planet: "saturn", autoReturn: true }); } },
            { label: d3dOpen ? "HIDE" : "D:\\3d", onClick: () => setD3dOpen((v) => !v) },
            { label: spaceAltitude > 0.3 ? "GROUND" : "SPACE", onClick: () => {
              setRlMode(false);
              setInsideView(false);
              setSpaceAltitude((v) => {
                const next = v > 0.3 ? 0 : 1;
                setCharacterCmd({
                  id: ++cmdCounterRef.current,
                  portal: next > 0.5 ? "space" : "center",
                  target: next > 0.5 ? PORTAL_COORDS.space : PORTAL_COORDS.center,
                  action: next > 0.5 ? "fly_space" : "run",
                });
                return next;
              });
            } },
          ].map((btn) => (
            <button
              key={btn.label}
              onClick={btn.onClick}
              style={{
                padding: "2px 6px",
                borderRadius: 999,
                background: (btn.label === "STOP RL" || btn.label === "OUT") ? "rgba(52, 211, 153, 0.25)" : "rgba(56, 189, 248, 0.12)",
                color: "#E2E8F0",
                border: (btn.label === "STOP RL" || btn.label === "OUT") ? "1px solid #34D399" : "1px solid rgba(56, 189, 248, 0.32)",
                cursor: "pointer",
                fontSize: 9,
              }}
            >
              {btn.label}
            </button>
          ))}
          <span style={{ opacity: 0.4 }}>|</span>
          <span style={{ color: "#34D399", fontSize: 10, padding: "0 4px" }}>
            RL {rlStats.score} · {rlStats.orbs} ORBS
          </span>
          <span style={{ opacity: 0.4 }}>|</span>
          {(["day", "sunset", "night", "auto"] as TimeOfDayMode[]).map((m) => (
            <button
              key={m}
              onClick={() => setTimeOfDay(m)}
              style={{
                padding: "3px 7px",
                borderRadius: 999,
                background: timeOfDay === m ? `${palette.primary}33` : "transparent",
                color: timeOfDay === m ? palette.primary : "#94A3B8",
                border: timeOfDay === m ? `1px solid ${palette.primary}` : "1px solid transparent",
                cursor: "pointer",
                fontSize: 10,
                textTransform: "uppercase",
              }}
            >
              {m}
            </button>
          ))}
        </div>
      )}

      {/* Lunar Telescope Observation Overlay */}
      {scene === "world" && observingMoon && (
        <div
          className="hud-panel font-mono-hud"
          style={{
            position: "fixed",
            left: 20,
            bottom: 112,
            padding: "10px 14px",
            zIndex: 42,
            fontSize: 11,
            color: "#E0F2FE",
            borderRadius: 12,
            border: "1px solid rgba(56, 189, 248, 0.55)",
            background: "rgba(4, 14, 30, 0.78)",
            backdropFilter: "blur(8px)",
            pointerEvents: "none",
          }}
        >
          <div style={{ color: "#38BDF8", fontWeight: 700, marginBottom: 4 }}>◎ LUNAR TELESCOPE LOCK</div>
          <div>TARGET: MOON · DIST: 384,400 KM</div>
          <div>MODE: ORBITAL STATION OBSERVATORY</div>
          <div>OPTICS: 120× MAG · CRATER LOCK OK</div>
        </div>
      )}

      {/* Gesture Feedback Badge */}
      <D3dLibraryDrawer
        open={d3dOpen}
        onClose={() => setD3dOpen(false)}
        activeUrl={spawnedAssetUrl}
        onSpawn={(url) => setSpawnedAssetUrl(url)}
      />
      {gestureBanner && (
        <div
          className="hud-panel font-hud"
          style={{
            position: "fixed",
            top: 86,
            left: "50%",
            transform: "translateX(-50%)",
            padding: "6px 16px",
            zIndex: 55,
            fontSize: 12,
            color: palette.primary,
            borderColor: palette.primary,
          }}
        >
          HANDS // {gestureBanner}
        </div>
      )}

      {/* Always-visible plain-words status chip when loading, doing, or in error */}
      {(assistantState === "LOADING" || assistantState === "ERROR" || assistantState === "DOING") && (
        <div
          className="hud-panel font-mono-hud"
          style={{
            position: "fixed",
            left: 16,
            top: 122,
            padding: "5px 12px",
            zIndex: 48,
            fontSize: 10,
            color: assistantState === "ERROR" ? "#FCA5A5" : assistantState === "LOADING" ? "#FDE68A" : "#7DD3FC",
            borderRadius: 10,
            border: `1px solid ${assistantState === "ERROR" ? "#EF4444" : assistantState === "LOADING" ? "#F59E0B" : "#38BDF8"}`,
            background: "rgba(4, 10, 22, 0.85)",
            pointerEvents: "none",
          }}
        >
          <strong>{assistantState}</strong> · {statusDetail || assistantState}
        </div>
      )}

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
        statusDetail={statusDetail}
        gpuLabel={gpuStats?.renderer ?? ""}
        liveFps={gpuStats?.fps ?? 0}
        isDedicatedGpu={Boolean(gpuStats?.isDedicatedGpu)}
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
        onToggleFocus={() => setPanelsVisible((v) => !v)}
        alertsCount={alerts.length}
        onToggleAlertsDrawer={() => setAlertsOpen((v) => !v)}
        onOpenPalette={() => setPaletteOpen(true)}
        onOpenWizard={() => setWizardOpen(true)}
        debugOn={debugOn}
        devMode={devMode}
        onToggleDebug={() => setDebugOn((v) => !v)}
        handsDetected={gestureStatus.hands}
        audioLevel={audioLevel}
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

      {/* Compact Floating Obsidian Prompt Pill + Live Voice Visualizer & Quick Chips (Full-Bleed 3D Mode) */}
      {!panelsVisible && !focusMode && (
        <div
          style={{
            position: "fixed",
            bottom: 64,
            left: "50%",
            transform: "translateX(-50%)",
            width: "min(620px, 94vw)",
            zIndex: 22,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 7,
            pointerEvents: "none",
          }}
        >
          {activePlan && activePlan.heard && (
            <PlanBanner
              plan={activePlan}
              palette={palette}
              privacyScreen={privacyScreen}
              onStop={() => submitCommand("stop")}
            />
          )}

          {(streamingReply || turns.length > 0) && (
            <div
              className="hud-panel"
              style={{
                width: "100%",
                padding: "8px 14px",
                fontSize: 12.5,
                lineHeight: 1.4,
                pointerEvents: "auto",
                borderColor: assistantState === "SPEAKING" ? palette.accent : palette.edgeLight,
                display: "flex",
                justifyContent: "space-between",
                alignItems: "baseline",
                gap: 10,
              }}
            >
              <div>
                <span className="font-hud" style={{ fontSize: 10, color: palette.primary, marginRight: 8 }}>
                  ORYON
                </span>
                <span className={privacyScreen ? "privacy-blur" : ""}>
                  {streamingReply || turns[turns.length - 1]?.text}
                </span>
              </div>
              {timings.total_ms > 0 && !streamingReply && (
                <span
                  className="font-mono-hud"
                  style={{ fontSize: 9.5, color: palette.muted, whiteSpace: "nowrap", flexShrink: 0 }}
                >
                  {timings.stt_ms > 0 ? `STT ${Math.round(timings.stt_ms)}ms · ` : ""}
                  {Math.round(timings.total_ms)}ms
                </span>
              )}
            </div>
          )}

          {/* Live Voice Equalizer & Status Pill */}
          <div
            className="hud-panel"
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "5px 14px",
              borderRadius: 999,
              borderColor:
                audioSource === "user" && audioLevel > 0.03
                  ? "#34D399"
                  : assistantState === "SPEAKING"
                    ? palette.accent
                    : assistantState === "THINKING"
                      ? "#FBBF24"
                      : "rgba(255,255,255,0.1)",
              boxShadow:
                audioSource === "user" && audioLevel > 0.03
                  ? "0 0 18px rgba(52, 211, 153, 0.35)"
                  : assistantState === "SPEAKING"
                    ? `0 0 18px ${palette.ringGlow}`
                    : undefined,
              transition: "border-color 120ms ease, box-shadow 120ms ease",
              pointerEvents: "auto",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 2.5, height: 18 }}>
              {Array.from({ length: 12 }).map((_, i) => {
                const wave = Math.sin((i + 1) * 0.85 + audioLevel * 14);
                const active = audioLevel > 0.03 || assistantState === "SPEAKING" || assistantState === "THINKING";
                const h =
                  assistantState === "THINKING"
                    ? 6 + Math.abs(Math.sin(i * 0.7)) * 8
                    : active
                      ? Math.max(4, Math.min(18, 4 + (audioLevel * 18) * (0.45 + 0.55 * Math.abs(wave))))
                      : 3;
                const barColor =
                  audioSource === "user" && audioLevel > 0.03
                    ? "#34D399"
                    : assistantState === "SPEAKING"
                      ? palette.accent
                      : assistantState === "THINKING"
                        ? "#FBBF24"
                        : "rgba(148,163,184,0.45)";
                return (
                  <span
                    key={i}
                    className={assistantState === "THINKING" ? "oryon-think-bar" : ""}
                    style={{
                      width: 3,
                      height: h,
                      borderRadius: 99,
                      background: barColor,
                      transition: "height 60ms linear, background 120ms ease",
                      animationDelay: `${i * 0.06}s`,
                    }}
                  />
                );
              })}
            </div>
            <span
              className="font-mono-hud"
              style={{
                fontSize: 10,
                letterSpacing: "0.06em",
                color:
                  audioSource === "user" && audioLevel > 0.03
                    ? "#34D399"
                    : assistantState === "SPEAKING"
                      ? palette.accent
                      : assistantState === "THINKING"
                        ? "#FBBF24"
                        : palette.muted,
                whiteSpace: "nowrap",
              }}
            >
              {audioSource === "user" && audioLevel > 0.03
                ? "HEARING YOU..."
                : assistantState === "SPEAKING"
                  ? "ORYON SPEAKING"
                  : assistantState === "THINKING"
                    ? "THINKING..."
                    : assistantState === "LISTENING"
                      ? "LISTENING • SPEAK ANYTIME"
                      : "READY • SPEAK OR TAP MIC"}
            </span>
            {cppRigLive && (
              <span
                className="font-mono-hud"
                style={{
                  fontSize: 9,
                  color: "#38BDF8",
                  borderLeft: "1px solid rgba(56,189,248,0.3)",
                  paddingLeft: 8,
                  whiteSpace: "nowrap",
                }}
              >
                C++ RIG
              </span>
            )}
          </div>

          {/* One-Click Quick Command Chips */}
          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 5, pointerEvents: "auto" }}>
            {[
              { label: "TIME", cmd: "what time is it" },
              { label: "BAT", cmd: "battery status" },
              { label: "YT", cmd: "open youtube" },
              { label: "WA", cmd: "open whatsapp" },
              { label: "MAIL", cmd: "open gmail" },
              { label: "SHOT", cmd: "take screenshot" },
              { label: "VOL+", cmd: "volume up" },
              { label: "VOL-", cmd: "volume down" },
              { label: "STATUS", cmd: "system status" },
            ].map((q) => (
              <button
                key={q.label}
                className="hud-btn hud-dwell-target"
                style={{ padding: "3px 9px", fontSize: 9 }}
                onClick={() => submitCommand(q.cmd)}
              >
                {q.label}
              </button>
            ))}
          </div>

          <div
            className="hud-panel"
            style={{
              width: "min(500px, 92vw)",
              display: "flex",
              alignItems: "center",
              gap: 6,
              padding: "6px 8px 6px 14px",
              borderRadius: 999,
              pointerEvents: "auto",
            }}
          >
            <input
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") handleSend();
              }}
              placeholder="Ask ORYON (Malayalam / English)..."
              style={{
                flex: 1,
                minWidth: 0,
                background: "transparent",
                border: "none",
                color: palette.text,
                fontSize: 13,
                outline: "none",
                fontFamily: "inherit",
              }}
            />
            <button className="hud-btn hud-dwell-target" onClick={handleSend}>
              SEND
            </button>
            <button
              className="hud-btn hud-dwell-target"
              data-active={assistantState === "LISTENING" && audioLevel > 0.03}
              onClick={() => fetch("/api/ptt", { method: "POST" }).catch(() => {})}
              title="Voice Wake (Ctrl+Space)"
            >
              {audioSource === "user" && audioLevel > 0.03 ? "LIVE" : "MIC"}
            </button>
          </div>
        </div>
      )}

      {liveCaptions && (panelsVisible || focusMode) && <LiveCaptionsBar palette={palette} text={latestCaption} privacyScreen={privacyScreen} />}

      {/* Sleek Single-Row Floating Bottom Capsule Dock */}
      <footer
        className="hud-panel"
        style={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 6,
          padding: "6px 12px",
          borderRadius: 999,
          width: "fit-content",
          maxWidth: "96vw",
          alignSelf: "center",
          marginTop: "auto",
          marginBottom: 10,
          zIndex: 24,
        }}
      >
        {(["world", "earth", "solar", "mail", "neural", "math", "model"] as HudScene[]).map((s) => (
          <button
            key={s}
            className="hud-btn hud-dwell-target"
            data-active={scene === s}
            onClick={() => {
              playUiSound("click", themeName, uiSounds);
              setScene(s);
              if (["mail", "neural", "math"].includes(s)) setPanelsVisible(true);
              else if (s === "world") setPanelsVisible(false);
              sendWs({ type: "set_scene", scene: s });
            }}
          >
            {s === "world" ? "VILLAGE" : s}
          </button>
        ))}
        {scene === "world" && (
          <button
            className="hud-btn hud-dwell-target"
            data-active={spaceAltitude > 0.4}
            onClick={() => {
              playUiSound("click", themeName, uiSounds);
              const nextAlt = spaceAltitude > 0.4 ? 0.0 : 1.0;
              setSpaceAltitude(nextAlt);
              setCharacterCmd({
                id: ++cmdCounterRef.current,
                portal: nextAlt > 0.4 ? "space" : "center",
                target: nextAlt > 0.4 ? PORTAL_COORDS.space : PORTAL_COORDS.center,
                action: nextAlt > 0.4 ? "fly_space" : "walk",
              });
            }}
          >
            {spaceAltitude > 0.4 ? "RETURN TO VILLAGE" : "ASCEND TO SPACE"}
          </button>
        )}
        <button className="hud-btn hud-dwell-target" data-active={moreScenesOpen} onClick={() => setMoreScenesOpen((v) => !v)}>
          MORE
        </button>
        {moreScenesOpen &&
          (["core", "telemetry", "harness", "alerts"] as HudScene[]).map((s) => (
            <button
              key={s}
              className="hud-btn hud-dwell-target"
              data-active={scene === s}
              onClick={() => {
                playUiSound("click", themeName, uiSounds);
                setScene(s);
                setPanelsVisible(true);
                sendWs({ type: "set_scene", scene: s });
              }}
            >
              {s}
            </button>
          ))}
        <button className="hud-btn hud-dwell-target" onClick={() => setPanelsVisible((v) => !v)}>
          {panelsVisible ? "CLEAN" : "HUD"}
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
