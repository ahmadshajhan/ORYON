import { useCallback, useEffect, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { THEMES, type ThemeName } from "./theme";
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
} from "./types";
import { HolisticGestureTracker } from "./vision/holisticTracker";
import { CoreReactorScene } from "./scenes/CoreReactorScene";
import { EarthHologramScene } from "./scenes/EarthHologramScene";
import { SolarSystemScene } from "./scenes/SolarSystemScene";
import { ModelLabScene } from "./scenes/ModelLabScene";
import { MathLabScene } from "./scenes/MathLabScene";
import { WarmEffects } from "./components/WarmEffects";
import {
  DebugOverlay,
  LeftTranscriptPanel,
  RightVaultPanel,
  Tier2Modal,
  TopBar,
} from "./components/HudPanels";

const SCENES: HudScene[] = ["core", "earth", "solar", "model", "math", "telemetry", "harness", "alerts"];

function CameraRig({
  yaw,
  pitch,
  rotDelta,
  zoomFactor,
  rollDelta,
}: {
  yaw: number;
  pitch: number;
  rotDelta: React.MutableRefObject<{ theta: number; phi: number }>;
  zoomFactor: React.MutableRefObject<number>;
  rollDelta: React.MutableRefObject<number>;
}) {
  const { camera } = useThree();
  const groupRef = useRef<THREE.Group>(null);

  useFrame(() => {
    // Apply holistic head parallax subtly to camera position
    camera.position.x = THREE.MathUtils.lerp(camera.position.x, yaw * 0.65, 0.08);
    camera.position.y = THREE.MathUtils.lerp(camera.position.y, 0.35 - pitch * 0.45, 0.08);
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
  const [panelsVisible, setPanelsVisible] = useState(true);
  const [debugOn, setDebugOn] = useState(false);
  const [gesturesOn, setGesturesOn] = useState(false);
  const [airDrawOn, setAirDrawOn] = useState(false);
  const [glbUrl, setGlbUrl] = useState<string | null>(null);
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

  const rotDelta = useRef({ theta: 0, phi: 0 });
  const zoomFactor = useRef(1);
  const rollDelta = useRef(0);

  // Sync CSS variables to active theme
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
          break;
        case "state":
          setAssistantState(msg.state);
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
        case "language":
          setLanguage(msg.language);
          break;
        case "transcript_user":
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
        case "alert":
          setAlerts((prev) => [
            { id: `${Date.now()}-${Math.random()}`, level: msg.level ?? "info", title: msg.title, message: msg.message, ts: Date.now() },
            ...prev.slice(0, 19),
          ]);
          break;
        case "tier2_confirm":
          setTier2({ action_id: msg.action_id, tool_name: msg.tool_name, args: msg.args, summary: msg.summary });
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

  // Keyboard shortcuts: D debug, G gestures, A air draw, Escape stop
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "d" || e.key === "D") setDebugOn((v) => !v);
      if (e.key === "g" || e.key === "G") setGesturesOn((v) => !v);
      if (e.key === "a" || e.key === "A") setAirDrawOn((v) => !v);
      if (e.key === "Escape") sendWs({ type: "emergency_stop" });
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sendWs]);

  // MediaPipe Holistic / Hand Tracker lifecycle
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
          const next = SCENES[(idx + dir + SCENES.length) % SCENES.length];
          return next;
        });
      },
      onTogglePanels: () => setPanelsVisible((v) => !v),
      onEmergencyStop: () => sendWs({ type: "emergency_stop" }),
      onConfirmTier2: () => {
        sendWs({ type: "confirm_latest", approved: true });
        setTier2(null);
      },
      onDismissOverlay: () => setDebugOn(false),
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
      onStatus: (st) => setGestureStatus({ active: true, ...st }),
    });
    trackerRef.current = tracker;
    tracker.start().catch((err) => {
      setAlerts((prev) => [
        { id: `${Date.now()}cam`, level: "warn", title: "Camera / MediaPipe", message: String(err), ts: Date.now() },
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

  const handleSend = () => {
    const txt = inputText.trim();
    if (!txt) return;
    setInputText("");
    sendWs({ type: "chat", text: txt, language, speak: true });
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (file && (file.name.endsWith(".glb") || file.name.endsWith(".gltf"))) {
      setGlbUrl(URL.createObjectURL(file));
      setScene("model");
    }
  };

  return (
    <div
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
      {/* Hidden video element if debug overlay is closed */}
      {!debugOn && <video ref={videoRef} muted playsInline style={{ display: "none" }} />}

      {/* Air-draw canvas layer */}
      <canvas
        ref={airCanvasRef}
        width={1280}
        height={720}
        style={{ position: "fixed", inset: 0, width: "100%", height: "100%", pointerEvents: "none", zIndex: 12 }}
      />

      {/* Dwell Cursor Indicator */}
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
        <Canvas dpr={[1, 1.5]} camera={{ position: [0, 0.35, 6.2], fov: 50 }}>
          <color attach="background" args={[palette.bg]} />
          <ambientLight intensity={0.4} />
          <CameraRig
            yaw={gestureStatus.holisticYaw}
            pitch={gestureStatus.holisticPitch}
            rotDelta={rotDelta}
            zoomFactor={zoomFactor}
            rollDelta={rollDelta}
          />
          {scene === "earth" ? (
            <EarthHologramScene palette={palette} focusTarget={focusTarget} />
          ) : scene === "solar" ? (
            <SolarSystemScene palette={palette} focusTarget={focusTarget} />
          ) : scene === "model" ? (
            <ModelLabScene palette={palette} glbUrl={glbUrl} />
          ) : scene === "math" ? (
            <MathLabScene palette={palette} mathData={mathData} />
          ) : (
            <CoreReactorScene palette={palette} audioLevel={audioLevel} assistantState={assistantState} />
          )}
          <OrbitControls enableDamping dampingFactor={0.05} />
          <WarmEffects intensity={0.7} />
        </Canvas>
      </div>

      {/* Top HUD Bar */}
      <TopBar
        palette={palette}
        themeName={themeName}
        onThemeChange={(t) => {
          setThemeName(t);
          sendWs({ type: "set_theme", theme: t });
        }}
        assistantState={assistantState}
        language={language}
        onLanguageChange={(l) => {
          setLanguage(l);
          sendWs({ type: "set_language", language: l });
        }}
        telemetry={telemetry}
        gesturesOn={gesturesOn}
        onToggleGestures={() => setGesturesOn((v) => !v)}
        airDrawOn={airDrawOn}
        onToggleAirDraw={() => setAirDrawOn((v) => !v)}
        debugOn={debugOn}
        onToggleDebug={() => setDebugOn((v) => !v)}
        onEmergencyStop={() => sendWs({ type: "emergency_stop" })}
      />

      {/* Side Panels */}
      {panelsVisible && (
        <div
          style={{
            flex: 1,
            display: "flex",
            justifyContent: "space-between",
            padding: 12,
            gap: 12,
            minHeight: 0,
            pointerEvents: "none",
          }}
        >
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
            />
          </div>
          <div style={{ pointerEvents: "auto", display: "flex", minHeight: 0 }}>
            <RightVaultPanel
              palette={palette}
              scene={scene}
              telemetry={telemetry}
              timings={timings}
              alerts={alerts}
              onRunCompare={async (prompt) => {
                const res = await fetch("/api/harness/compare", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ prompt, models: ["gemma4:e4b", "gemma4:e2b"] }),
                });
                return res.json();
              }}
            />
          </div>
        </div>
      )}

      {/* Bottom Scene Dock */}
      <footer
        className="hud-panel"
        style={{
          display: "flex",
          justifyContent: "center",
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

      {debugOn && (
        <DebugOverlay
          palette={palette}
          gesture={gestureStatus}
          timings={timings}
          videoRef={videoRef}
          debugCanvasRef={debugCanvasRef}
        />
      )}

      {tier2 && (
        <Tier2Modal
          palette={palette}
          confirm={tier2}
          onDecision={(approved) => {
            sendWs({ type: "confirm_action", action_id: tier2.action_id, approved });
            setTier2(null);
          }}
        />
      )}
    </div>
  );
}

export default App;
