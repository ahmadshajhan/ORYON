import {
  FaceLandmarker,
  FilesetResolver,
  HandLandmarker,
  type NormalizedLandmark,
} from "@mediapipe/tasks-vision";

const VISION_WASM_PATH = "/api/vision/wasm";
const HAND_MODEL_PATH = "/api/vision/task/hand";
const FACE_MODEL_PATH = "/api/vision/task/face";

const WRIST = 0;
const THUMB_CMC = 1;
const THUMB_IP = 3;
const THUMB_TIP = 4;
const INDEX_MCP = 5;
const INDEX_PIP = 6;
const INDEX_TIP = 8;
const MIDDLE_MCP = 9;
const MIDDLE_PIP = 10;
const MIDDLE_TIP = 12;
const RING_PIP = 14;
const RING_TIP = 16;
const PINKY_PIP = 18;
const PINKY_TIP = 20;

const PINCH_ON = 0.32;
const PINCH_OFF = 0.45;

class OneEuroFilter {
  private minCutoff: number;
  private beta: number;
  private dCutoff: number;
  private xPrev: number | null = null;
  private dxPrev = 0;
  private tPrev: number | null = null;

  constructor(minCutoff = 1.2, beta = 0.08, dCutoff = 1.0) {
    this.minCutoff = minCutoff;
    this.beta = beta;
    this.dCutoff = dCutoff;
  }

  private alpha(cutoff: number, dt: number): number {
    const r = 2 * Math.PI * cutoff * dt;
    return r / (r + 1);
  }

  filter(x: number, tMs: number): number {
    if (this.xPrev === null || this.tPrev === null) {
      this.xPrev = x;
      this.tPrev = tMs;
      return x;
    }
    const dt = Math.max(0.004, (tMs - this.tPrev) / 1000);
    this.tPrev = tMs;
    const dx = (x - this.xPrev) / dt;
    const aD = this.alpha(this.dCutoff, dt);
    const edx = aD * dx + (1 - aD) * this.dxPrev;
    this.dxPrev = edx;
    const cutoff = this.minCutoff + this.beta * Math.abs(edx);
    const a = this.alpha(cutoff, dt);
    const filtered = a * x + (1 - a) * this.xPrev;
    this.xPrev = filtered;
    return filtered;
  }

  reset(): void {
    this.xPrev = null;
    this.dxPrev = 0;
    this.tPrev = null;
  }
}

export interface HolisticCallbacks {
  onRotate: (dTheta: number, dPhi: number) => void;
  onZoom: (factor: number) => void;
  onRoll: (dRoll: number) => void;
  onSwipeScene: (dir: -1 | 1) => void;
  onTogglePanels: () => void;
  onEmergencyStop: () => void;
  onConfirmTier2: () => void;
  onDismissOverlay: () => void;
  onHeadParallax: (yaw: number, pitch: number) => void;
  onAirDrawPoint: (pt: { x: number; y: number } | null) => void;
  onGrabCharacter?: (pt: { x: number; y: number } | null) => void;
  onSpaceClimb?: (delta: number) => void;
  onGestureFeedback?: (label: string) => void;
  onStatus: (status: {
    hands: number;
    mode: string;
    fps: number;
    holisticYaw: number;
    holisticPitch: number;
    cursor: { x: number; y: number } | null;
    dwellProgress: number;
    landmarks: NormalizedLandmark[][];
  }) => void;
}

interface Pt {
  x: number;
  y: number;
}

function dist2d(a: Pt, b: Pt): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

export class HolisticGestureTracker {
  private video: HTMLVideoElement;
  private debugCanvas: HTMLCanvasElement | null;
  private callbacks: HolisticCallbacks;
  private handLandmarker: HandLandmarker | null = null;
  private faceLandmarker: FaceLandmarker | null = null;
  private stream: MediaStream | null = null;
  private running = false;
  private disposed = false;
  private rafId = 0;
  private lastProcessMs = 0;
  private lastVideoTime = -1;
  private fps = 0;
  private airDrawEnabled = false;

  private filters = new Map<string, { x: OneEuroFilter; y: OneEuroFilter }>();
  private pinchMap = new Map<string, boolean>();
  private prevSpinGrab: Pt | null = null;
  private prevZoomDist: number | null = null;
  private prevTwistAngle: number | null = null;

  private palmHoldStart = 0;
  private palmFired = false;
  private thumbsHoldStart = 0;
  private thumbsFired = false;

  private frameCount = 0;
  private lastWristX: number | null = null;
  private lastWristY: number | null = null;
  private swipeStartX = 0;
  private swipeStartY = 0;
  private lastWristT = 0;
  private lastSwipeAt = 0;

  private dwellTarget: HTMLElement | null = null;
  private dwellStart = 0;
  private lastYaw = 0;
  private lastPitch = 0;

  constructor(
    video: HTMLVideoElement,
    debugCanvas: HTMLCanvasElement | null,
    callbacks: HolisticCallbacks,
  ) {
    this.video = video;
    this.debugCanvas = debugCanvas;
    this.callbacks = callbacks;
  }

  setAirDraw(enabled: boolean): void {
    this.airDrawEnabled = enabled;
    if (!enabled) this.callbacks.onAirDrawPoint(null);
  }

  async start(): Promise<void> {
    this.disposed = false;
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
    } catch {
      stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
    }
    if (this.disposed) {
      stream.getTracks().forEach((t) => t.stop());
      return;
    }
    this.stream = stream;
    this.video.muted = true;
    this.video.playsInline = true;
    if (this.video.srcObject !== stream) {
      this.video.srcObject = stream;
    }
    await new Promise<void>((resolve) => {
      if (this.video.readyState >= 1) {
        resolve();
        return;
      }
      const onMeta = () => {
        this.video.removeEventListener("loadedmetadata", onMeta);
        resolve();
      };
      this.video.addEventListener("loadedmetadata", onMeta, { once: true });
      window.setTimeout(() => {
        this.video.removeEventListener("loadedmetadata", onMeta);
        resolve();
      }, 1500);
    });
    if (this.disposed) {
      this.stop();
      return;
    }
    try {
      await this.video.play();
    } catch (err) {
      const name = err instanceof Error ? err.name : "";
      if (name === "AbortError" && !this.disposed) {
        await new Promise((r) => window.setTimeout(r, 120));
        if (!this.disposed) {
          await this.video.play().catch(() => {});
        }
      } else if (!this.disposed) {
        throw err;
      }
    }
    if (this.disposed) {
      this.stop();
      return;
    }

    const fileset = await FilesetResolver.forVisionTasks(VISION_WASM_PATH);
    if (this.disposed) return;

    let hand: HandLandmarker;
    try {
      hand = await HandLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: HAND_MODEL_PATH, delegate: "GPU" },
        runningMode: "VIDEO",
        numHands: 2,
        minHandDetectionConfidence: 0.5,
        minHandPresenceConfidence: 0.5,
        minTrackingConfidence: 0.5,
      });
    } catch {
      hand = await HandLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: HAND_MODEL_PATH, delegate: "CPU" },
        runningMode: "VIDEO",
        numHands: 2,
        minHandDetectionConfidence: 0.5,
        minHandPresenceConfidence: 0.5,
        minTrackingConfidence: 0.5,
      });
    }
    if (this.disposed) {
      hand.close();
      return;
    }
    this.handLandmarker = hand;

    // Optional Holistic Face parallax (GPU with CPU fallback)
    try {
      const face = await FaceLandmarker.createFromOptions(fileset, {
        baseOptions: { modelAssetPath: FACE_MODEL_PATH, delegate: "GPU" },
        runningMode: "VIDEO",
        numFaces: 1,
      });
      if (this.disposed) {
        face.close();
        return;
      }
      this.faceLandmarker = face;
    } catch {
      try {
        const face = await FaceLandmarker.createFromOptions(fileset, {
          baseOptions: { modelAssetPath: FACE_MODEL_PATH, delegate: "CPU" },
          runningMode: "VIDEO",
          numFaces: 1,
        });
        if (this.disposed) {
          face.close();
          return;
        }
        this.faceLandmarker = face;
      } catch {
        this.faceLandmarker = null;
      }
    }

    if (this.disposed) return;
    this.running = true;
    this.loop();
  }

  stop(): void {
    this.disposed = true;
    this.running = false;
    cancelAnimationFrame(this.rafId);
    this.handLandmarker?.close();
    this.faceLandmarker?.close();
    this.handLandmarker = null;
    this.faceLandmarker = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.video.srcObject = null;
    this.filters.clear();
    this.pinchMap.clear();
    this.callbacks.onAirDrawPoint(null);
    this.callbacks.onStatus({
      hands: 0,
      mode: "off",
      fps: 0,
      holisticYaw: 0,
      holisticPitch: 0,
      cursor: null,
      dwellProgress: 0,
      landmarks: [],
    });
  }

  private smoothPt(key: string, pt: Pt, nowMs: number): Pt {
    let pair = this.filters.get(key);
    if (!pair) {
      pair = { x: new OneEuroFilter(1.2, 0.08), y: new OneEuroFilter(1.2, 0.08) };
      this.filters.set(key, pair);
    }
    return { x: pair.x.filter(pt.x, nowMs), y: pair.y.filter(pt.y, nowMs) };
  }

  private loop = () => {
    if (!this.running) return;
    this.rafId = requestAnimationFrame(this.loop);

    const now = performance.now();
    // Cap vision inference at ~30 FPS so GPU stays cool alongside CORE & VOICE
    if (now - this.lastProcessMs < 32) return;
    if (!this.handLandmarker || this.video.readyState < 2) return;
    if (this.video.currentTime === this.lastVideoTime) return;

    const dt = now - this.lastProcessMs;
    if (dt > 0) this.fps = Math.round(1000 / dt);
    this.lastProcessMs = now;
    this.lastVideoTime = this.video.currentTime;

    this.frameCount += 1;
    // Run FaceLandmarker every 3rd frame to keep HandLandmarker FPS snappy on laptop hardware
    if (this.faceLandmarker && this.frameCount % 3 === 1) {
      try {
        const fRes = this.faceLandmarker.detectForVideo(this.video, now);
        const face = fRes.faceLandmarks?.[0];
        if (face && face[1]) {
          // Nose tip landmark #1 mirrored
          const yaw = ((1 - face[1].x) - 0.5) * 2.0;
          const pitch = (face[1].y - 0.5) * 2.0;
          this.lastYaw = this.lastYaw * 0.75 + yaw * 0.25;
          this.lastPitch = this.lastPitch * 0.75 + pitch * 0.25;
          this.callbacks.onHeadParallax(this.lastYaw, this.lastPitch);
        }
      } catch {
        // Skip transient face inference frame error
      }
    }

    try {
      const hRes = this.handLandmarker.detectForVideo(this.video, now);
      const lms = hRes.landmarks ?? [];
      const labels = (hRes.handedness ?? []).map((h, i) => h[0]?.categoryName ?? `H${i}`);
      this.processHands(lms, labels, now);
      this.drawDebug(lms);
    } catch {
      // Skip transient hand inference frame error so rAF loop stays alive
    }
  };

  private isFingerExtended(lm: NormalizedLandmark[], tip: number, pip: number): boolean {
    return dist2d(lm[WRIST], lm[tip]) > dist2d(lm[WRIST], lm[pip]) * 1.15;
  }

  private processHands(landmarks: NormalizedLandmark[][], labels: string[], now: number): void {
    const pinchedPts: Pt[] = [];
    let mode = "idle";
    let cursor: Pt | null = null;
    let dwellProgress = 0;

    let anyOpenPalm = false;
    let anyThumbsUp = false;

    landmarks.forEach((lm, idx) => {
      const label = labels[idx];
      const scale = Math.max(1e-5, dist2d(lm[WRIST], lm[MIDDLE_MCP]));
      const pinchRatio = dist2d(lm[THUMB_TIP], lm[INDEX_TIP]) / scale;
      const wasPinching = this.pinchMap.get(label) ?? false;
      const isPinching = wasPinching ? pinchRatio < PINCH_OFF : pinchRatio < PINCH_ON;
      this.pinchMap.set(label, isPinching);

      const rawMid = {
        x: 1 - (lm[THUMB_TIP].x + lm[INDEX_TIP].x) / 2,
        y: (lm[THUMB_TIP].y + lm[INDEX_TIP].y) / 2,
      };
      const smoothGrab = this.smoothPt(`grab_${label}`, rawMid, now);
      if (isPinching) pinchedPts.push(smoothGrab);

      const idxExt = this.isFingerExtended(lm, INDEX_TIP, INDEX_PIP);
      const midExt = this.isFingerExtended(lm, MIDDLE_TIP, MIDDLE_PIP);
      const ringExt = this.isFingerExtended(lm, RING_TIP, RING_PIP);
      const pinkExt = this.isFingerExtended(lm, PINKY_TIP, PINKY_PIP);
      const thumbUp = lm[THUMB_TIP].y < lm[THUMB_IP].y - 0.04 && lm[THUMB_TIP].y < lm[INDEX_MCP].y;

      // Open palm (4+ fingers open, not pinching) -> Emergency STOP hold
      if (!isPinching && idxExt && midExt && ringExt && pinkExt) {
        anyOpenPalm = true;
      }

      // Thumbs up -> confirm pending Tier 2
      if (!isPinching && thumbUp && !idxExt && !midExt && !ringExt && !pinkExt) {
        anyThumbsUp = true;
      }

      let fistGrabPt: Pt | null = null;
      // Closed fist drag (3+ curled fingers) -> grab & move ORYON character in 3D space
      if (!isPinching && !idxExt && !midExt && !ringExt && !thumbUp) {
        mode = "grab_oryon";
        fistGrabPt = this.smoothPt(`fist_${label}`, { x: 1 - lm[MIDDLE_MCP].x, y: lm[MIDDLE_MCP].y }, now);
        this.callbacks.onGrabCharacter?.(fistGrabPt);
        this.callbacks.onGestureFeedback?.("GRAB // MOVING ORYON");
      } else if (idx === 0 && !isPinching) {
        this.callbacks.onGrabCharacter?.(null);
      }

      // Index point cursor + dwell press
      if (!isPinching && idxExt && !midExt && !ringExt && !pinkExt) {
        const ptr = this.smoothPt(`ptr_${label}`, { x: 1 - lm[INDEX_TIP].x, y: lm[INDEX_TIP].y }, now);
        cursor = ptr;
        mode = "point";
        dwellProgress = this.evaluateDwell(ptr, now);
      } else {
        this.dwellTarget = null;
        this.dwellStart = 0;
      }

      // Swipe / fling detection from primary wrist motion (responsive thresholds + displacement guard)
      if (idx === 0) {
        const wx = 1 - lm[WRIST].x;
        const wy = lm[WRIST].y;
        if (this.lastWristX !== null && this.lastWristY !== null && now - this.lastSwipeAt > 500) {
          const dt = Math.max(0.016, (now - this.lastWristT) / 1000);
          const vx = (wx - this.lastWristX) / dt;
          const vy = (wy - this.lastWristY) / dt;
          const dx = wx - this.swipeStartX;
          const dy = wy - this.swipeStartY;
          if (Math.abs(vx) > 0.55 && Math.abs(dx) >= 0.11 && Math.abs(vx) > Math.abs(vy) * 1.15 && !isPinching) {
            this.lastSwipeAt = now;
            this.swipeStartX = wx;
            this.swipeStartY = wy;
            this.callbacks.onSwipeScene(vx > 0 ? 1 : -1);
            mode = vx > 0 ? "swipe_right" : "swipe_left";
            this.callbacks.onGestureFeedback?.(vx > 0 ? "SWIPE -> NEXT TAB" : "<- SWIPE PREV TAB");
          } else if (vy > 0.7 && dy >= 0.11 && Math.abs(vy) > Math.abs(vx) * 1.2 && !isPinching) {
            this.lastSwipeAt = now;
            this.swipeStartX = wx;
            this.swipeStartY = wy;
            this.callbacks.onTogglePanels();
            mode = "swipe_down";
            this.callbacks.onGestureFeedback?.("TOGGLE HUD");
          } else if (vy < -0.65 && dy <= -0.11 && !isPinching && landmarks.length === 1) {
            this.lastSwipeAt = now;
            this.swipeStartX = wx;
            this.swipeStartY = wy;
            this.callbacks.onSpaceClimb?.(0.35);
            mode = "sky_ascend";
            this.callbacks.onGestureFeedback?.("SKY FLIGHT -> SPACE");
          }
          // Reset anchor when hand changes direction or slows
          if (Math.abs(vx) < 0.15 && Math.abs(vy) < 0.15) {
            this.swipeStartX = wx;
            this.swipeStartY = wy;
          }
        } else if (this.lastWristX === null) {
          this.swipeStartX = wx;
          this.swipeStartY = wy;
        }
        this.lastWristX = wx;
        this.lastWristY = wy;
        this.lastWristT = now;
      }
    });

    if (landmarks.length === 0) {
      this.lastWristX = null;
      this.lastWristY = null;
      this.callbacks.onGrabCharacter?.(null);
    }

    // Hold timers: STOP palm only when hand is held STEADY for 1500ms (never fires during waving/swiping!)
    const handStill =
      this.lastWristX !== null &&
      this.lastWristY !== null &&
      Math.hypot(this.lastWristX - this.swipeStartX, this.lastWristY - this.swipeStartY) < 0.08;
    if (anyOpenPalm && handStill) {
      mode = "stop_palm";
      if (this.palmHoldStart === 0) this.palmHoldStart = now;
      if (!this.palmFired && now - this.palmHoldStart >= 1500) {
        this.palmFired = true;
        this.callbacks.onGestureFeedback?.("STOP");
        this.callbacks.onEmergencyStop();
      }
    } else {
      this.palmHoldStart = 0;
      this.palmFired = false;
    }

    // Hold timers: Thumbs up confirm
    if (anyThumbsUp) {
      mode = "thumbs_up";
      if (this.thumbsHoldStart === 0) this.thumbsHoldStart = now;
      if (!this.thumbsFired && now - this.thumbsHoldStart >= 500) {
        this.thumbsFired = true;
        this.callbacks.onConfirmTier2();
      }
    } else {
      this.thumbsHoldStart = 0;
      this.thumbsFired = false;
    }

    // Pinch transforms / air draw
    if (pinchedPts.length === 1) {
      const g = pinchedPts[0];
      if (this.airDrawEnabled) {
        mode = "air_draw";
        this.callbacks.onAirDrawPoint(g);
      } else {
        mode = "spin";
        if (this.prevSpinGrab) {
          this.callbacks.onRotate((g.x - this.prevSpinGrab.x) * 5.0, (g.y - this.prevSpinGrab.y) * 5.0);
        }
        this.prevSpinGrab = g;
      }
      this.prevZoomDist = null;
      this.prevTwistAngle = null;
    } else if (pinchedPts.length >= 2) {
      mode = "two_hand_scale_twist";
      const [p1, p2] = pinchedPts;
      const dist = Math.max(0.02, dist2d(p1, p2));
      const angle = Math.atan2(p2.y - p1.y, p2.x - p1.x);
      if (this.prevZoomDist !== null) {
        const factor = this.prevZoomDist / dist;
        if (Math.abs(factor - 1) > 0.004) {
          this.callbacks.onZoom(factor);
          // Spreading two pinched hands wide zooms out & climbs toward the cosmos!
          const spreadDelta = (dist - this.prevZoomDist) * 2.2;
          if (Math.abs(spreadDelta) > 0.01) {
            this.callbacks.onSpaceClimb?.(spreadDelta);
            if (spreadDelta > 0.025) this.callbacks.onGestureFeedback?.("ZOOM SKY -> SPACE");
          }
        }
      }
      if (this.prevTwistAngle !== null) {
        let dAng = angle - this.prevTwistAngle;
        if (dAng > Math.PI) dAng -= Math.PI * 2;
        if (dAng < -Math.PI) dAng += Math.PI * 2;
        this.callbacks.onRoll(dAng);
      }
      this.prevZoomDist = dist;
      this.prevTwistAngle = angle;
      this.prevSpinGrab = null;
      this.callbacks.onAirDrawPoint(null);
    } else {
      this.prevSpinGrab = null;
      this.prevZoomDist = null;
      this.prevTwistAngle = null;
      if (this.airDrawEnabled) this.callbacks.onAirDrawPoint(null);
    }

    this.callbacks.onStatus({
      hands: landmarks.length,
      mode,
      fps: this.fps,
      holisticYaw: this.lastYaw,
      holisticPitch: this.lastPitch,
      cursor,
      dwellProgress,
      landmarks,
    });
  }

  private evaluateDwell(pt: Pt, now: number): number {
    const px = pt.x * window.innerWidth;
    const py = pt.y * window.innerHeight;
    const el = document.elementFromPoint(px, py) as HTMLElement | null;
    const btn = el?.closest("button, .hud-dwell-target") as HTMLElement | null;
    if (!btn) {
      this.dwellTarget = null;
      this.dwellStart = 0;
      return 0;
    }
    if (this.dwellTarget !== btn) {
      this.dwellTarget = btn;
      this.dwellStart = now;
      return 0;
    }
    const elapsed = now - this.dwellStart;
    const pct = Math.min(1, elapsed / 650);
    if (pct >= 1) {
      btn.click();
      this.dwellStart = now + 450; // cooldown before re-click
      return 0;
    }
    return pct;
  }

  private drawDebug(landmarks: NormalizedLandmark[][]): void {
    const canvas = this.debugCanvas;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const HAND_CONNS: Array<[number, number]> = [
      [0, 1], [1, 2], [2, 3], [3, 4],
      [0, 5], [5, 6], [6, 7], [7, 8],
      [5, 9], [9, 10], [10, 11], [11, 12],
      [9, 13], [13, 14], [14, 15], [15, 16],
      [13, 17], [17, 18], [18, 19], [19, 20],
      [0, 17],
    ];
    ctx.strokeStyle = "#38BDF8";
    ctx.fillStyle = "#FFC247";
    ctx.lineWidth = 1.6;
    for (const lm of landmarks) {
      for (const [a, b] of HAND_CONNS) {
        if (lm[a] && lm[b]) {
          ctx.beginPath();
          ctx.moveTo((1 - lm[a].x) * canvas.width, lm[a].y * canvas.height);
          ctx.lineTo((1 - lm[b].x) * canvas.width, lm[b].y * canvas.height);
          ctx.stroke();
        }
      }
      for (const p of lm) {
        const x = (1 - p.x) * canvas.width;
        const y = p.y * canvas.height;
        ctx.beginPath();
        ctx.arc(x, y, 2.5, 0, Math.PI * 2);
        ctx.fill();
      }
      const thumb = lm[THUMB_TIP];
      const idx = lm[INDEX_TIP];
      ctx.strokeStyle = "#FF6B1A";
      ctx.beginPath();
      ctx.moveTo((1 - thumb.x) * canvas.width, thumb.y * canvas.height);
      ctx.lineTo((1 - idx.x) * canvas.width, idx.y * canvas.height);
      ctx.stroke();
      ctx.strokeStyle = "#38BDF8";
    }
  }
}
