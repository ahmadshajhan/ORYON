import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import type { AssistantState } from "../types";
import type { ThemePalette } from "../theme";

export type CharacterActionMode = "idle" | "walk" | "run" | "portal_open" | "fly_space" | "grabbed";

export interface CppRigState {
  backend: string;
  head_yaw: number;
  head_pitch: number;
  head_roll: number;
  ear_l: number;
  ear_r: number;
  arm_l_x: number;
  arm_l_z: number;
  arm_r_x: number;
  arm_r_z: number;
  leg_l_x: number;
  leg_r_x: number;
  body_bob: number;
  body_lean: number;
  thruster: number;
  breath: number;
  mouth_open: number;
  mouth_width: number;
  tail_y: number[];
  tail_x: number[];
  sim_time: number;
}

export interface CharacterCommand {
  id: number;
  portal: string;
  target: [number, number, number];
  action: CharacterActionMode;
  label?: string;
}

interface OryonCharacter3DProps {
  assistantState: AssistantState;
  audioLevel: number;
  palette: ThemePalette;
  command: CharacterCommand | null;
  spaceAltitude: number;
  grabTarget: [number, number, number] | null;
  cppRigRef?: React.MutableRefObject<CppRigState | null>;
  heroPosRef?: React.MutableRefObject<THREE.Vector3>;
  onReachPortal?: (portal: string) => void;
  onClickCharacter?: () => void;
}

function loadRepeatTex(url: string, rx = 1, ry = 1, srgb = true): THREE.Texture {
  const tex = new THREE.TextureLoader().load(url);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(rx, ry);
  if (srgb) tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function RaccoonPawHand({ side }: { side: -1 | 1 }) {
  const fingers: { pos: [number, number, number]; rot: [number, number, number]; len: number }[] = [
    { pos: [side * -0.045, -0.015, 0.04], rot: [0.3, 0, side * -0.58], len: 0.036 },
    { pos: [side * -0.02, -0.056, 0.02], rot: [0.22, 0, side * -0.22], len: 0.048 },
    { pos: [side * 0.015, -0.062, 0.012], rot: [0.18, 0, side * 0.05], len: 0.052 },
    { pos: [side * 0.046, -0.052, -0.004], rot: [0.14, 0, side * 0.3], len: 0.044 },
  ];
  return (
    <group>
      {/* Plush Dark Charcoal Raccoon Paw */}
      <mesh scale={[1.1, 0.88, 0.72]}>
        <sphereGeometry args={[0.05, 16, 16]} />
        <meshPhysicalMaterial color="#4B505C" sheen={0.85} sheenColor="#CBD5E1" roughness={0.78} />
      </mesh>
      {fingers.map((f, idx) => (
        <mesh key={idx} position={f.pos} rotation={f.rot}>
          <capsuleGeometry args={[0.014, f.len, 6, 10]} />
          <meshPhysicalMaterial color="#4B505C" sheen={0.8} sheenColor="#CBD5E1" roughness={0.78} />
        </mesh>
      ))}
    </group>
  );
}

export function OryonCharacter3D({
  assistantState,
  audioLevel,
  palette,
  command,
  spaceAltitude,
  grabTarget,
  cppRigRef,
  heroPosRef,
  onReachPortal,
  onClickCharacter,
}: OryonCharacter3DProps) {
  const rootRef = useRef<THREE.Group>(null);
  const bodyRef = useRef<THREE.Group>(null);
  const headRef = useRef<THREE.Group>(null);
  const tailRef = useRef<THREE.Group>(null);
  const armLRef = useRef<THREE.Group>(null);
  const armRRef = useRef<THREE.Group>(null);
  const legLRef = useRef<THREE.Group>(null);
  const legRRef = useRef<THREE.Group>(null);
  const jawRef = useRef<THREE.Group>(null);
  const mouthOpenCavityRef = useRef<THREE.Mesh>(null);
  const eyeLRef = useRef<THREE.Group>(null);
  const eyeRRef = useRef<THREE.Group>(null);
  const jetpackRef = useRef<THREE.Group>(null);
  const flameLRef = useRef<THREE.Mesh>(null);
  const flameRRef = useRef<THREE.Mesh>(null);
  const magicRingRef = useRef<THREE.Mesh>(null);
  const voiceRingRef = useRef<THREE.Mesh>(null);
  const voiceRingMatRef = useRef<THREE.MeshBasicMaterial>(null);

  const posRef = useRef(new THREE.Vector3(0, 0, 1.35));
  const yawRef = useRef(0);
  const strideRef = useRef(0);
  const actionTimerRef = useRef(0);
  const reachRef = useRef(0);
  const lastCmdIdRef = useRef(0);
  const arrivedFiredRef = useRef(false);
  const blinkTimerRef = useRef(2.5);
  const blinkClosedRef = useRef(0);
  const mouthSmoothRef = useRef({ open: 0.14, width: 1.0 });

  const textures = useMemo(() => {
    const headUv = loadRepeatTex("/assets/raccoon_head_uv.jpg", 1, 1, true);
    const fur = loadRepeatTex("/assets/raccoon_fur.jpg", 2, 2, true);
    const furBump = loadRepeatTex("/assets/raccoon_fur_bump.jpg", 2, 2, false);
    const tailUv = loadRepeatTex("/assets/raccoon_tail_uv.jpg", 1, 1, true);
    const iris = loadRepeatTex("/assets/raccoon_iris.jpg", 1, 1, true);
    const emblem = new THREE.TextureLoader().load("/assets/raccoon_emblem.png");
    emblem.colorSpace = THREE.SRGBColorSpace;
    return { headUv, fur, furBump, tailUv, iris, emblem };
  }, []);

  useEffect(() => {
    return () => {
      Object.values(textures).forEach((t) => t.dispose());
    };
  }, [textures]);

  // Curved white hoodie drawstrings & happy mouth smile geometry
  const { drawCordL, drawCordR, smileCurve, browGeo, whiskerGeo } = useMemo(() => {
    const cL = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-0.075, 0.72, 0.175),
      new THREE.Vector3(-0.088, 0.62, 0.218),
      new THREE.Vector3(-0.095, 0.51, 0.228),
    ]);
    const cR = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.075, 0.72, 0.175),
      new THREE.Vector3(0.092, 0.61, 0.218),
      new THREE.Vector3(0.105, 0.5, 0.228),
    ]);
    const sm = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-0.068, 0.015, 0),
      new THREE.Vector3(-0.032, -0.008, 0.012),
      new THREE.Vector3(0, -0.015, 0.016),
      new THREE.Vector3(0.032, -0.008, 0.012),
      new THREE.Vector3(0.068, 0.015, 0),
    ]);
    const br = new THREE.CatmullRomCurve3([
      new THREE.Vector3(-0.065, -0.01, 0.01),
      new THREE.Vector3(0, 0.02, 0.025),
      new THREE.Vector3(0.065, -0.005, 0.01),
    ]);
    const wh = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0, 0, 0),
      new THREE.Vector3(0.12, -0.012, 0.01),
      new THREE.Vector3(0.24, -0.038, 0.0),
    ]);
    return {
      drawCordL: new THREE.TubeGeometry(cL, 12, 0.01, 8, false),
      drawCordR: new THREE.TubeGeometry(cR, 12, 0.01, 8, false),
      smileCurve: new THREE.TubeGeometry(sm, 16, 0.0075, 8, false),
      browGeo: new THREE.TubeGeometry(br, 12, 0.011, 8, false),
      whiskerGeo: new THREE.TubeGeometry(wh, 8, 0.0032, 6, false),
    };
  }, []);

  useFrame((state, rawDelta) => {
    const dt = Math.min(rawDelta, 0.05);
    const t = state.clock.elapsedTime;
    const root = rootRef.current;
    if (!root) return;

    if (command && command.id !== lastCmdIdRef.current) {
      lastCmdIdRef.current = command.id;
      arrivedFiredRef.current = false;
      actionTimerRef.current = 1.4;
    }

    let mode: CharacterActionMode = "idle";
    if (grabTarget) {
      mode = "grabbed";
    } else if (spaceAltitude > 0.26) {
      mode = "fly_space";
    } else if (command) {
      const targetVec = new THREE.Vector3(...command.target);
      const dXZ = Math.hypot(targetVec.x - posRef.current.x, targetVec.z - posRef.current.z);
      if (dXZ > 0.14) {
        mode = command.action === "walk" ? "walk" : "run";
      } else {
        if (!arrivedFiredRef.current && command.portal && command.portal !== "center") {
          arrivedFiredRef.current = true;
          onReachPortal?.(command.portal);
        }
        if (actionTimerRef.current > 0) {
          mode = "portal_open";
          actionTimerRef.current = Math.max(0, actionTimerRef.current - dt);
        }
      }
    }

    // Kinematics
    if (mode === "grabbed" && grabTarget) {
      posRef.current.lerp(new THREE.Vector3(...grabTarget), 1 - Math.exp(-dt * 14));
      strideRef.current += dt * 9;
      reachRef.current = THREE.MathUtils.lerp(reachRef.current, 0.5, dt * 6);
    } else if (mode === "fly_space") {
      const desired = new THREE.Vector3(
        Math.sin(t * 1.15) * 0.55 - 0.65,
        spaceAltitude * 17.2 + Math.sin(t * 2.2) * 0.28,
        Math.cos(t * 0.9) * 0.35 + 1.05
      );
      posRef.current.lerp(desired, 1 - Math.exp(-dt * 4.8));
      yawRef.current = THREE.MathUtils.lerp(yawRef.current, 0.3 * Math.sin(t * 0.8), dt * 4);
      strideRef.current += dt * 3.5;
      reachRef.current = THREE.MathUtils.lerp(reachRef.current, 0.85, dt * 4);
    } else if ((mode === "walk" || mode === "run") && command) {
      const targetVec = new THREE.Vector3(...command.target);
      const dx = targetVec.x - posRef.current.x;
      const dz = targetVec.z - posRef.current.z;
      const dist = Math.hypot(dx, dz);
      const speed = mode === "run" ? 4.4 : 2.3;
      if (dist > 0.05) {
        const step = Math.min(dist, speed * dt);
        posRef.current.x += (dx / dist) * step;
        posRef.current.z += (dz / dist) * step;
        posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, targetVec.y, 1 - Math.exp(-dt * 10));
        const tgtYaw = Math.atan2(dx, dz);
        let diff = tgtYaw - yawRef.current;
        while (diff > Math.PI) diff -= Math.PI * 2;
        while (diff < -Math.PI) diff += Math.PI * 2;
        yawRef.current += diff * (1 - Math.exp(-dt * 12));
      }
      strideRef.current += dt * speed * 3.6;
      reachRef.current = THREE.MathUtils.lerp(reachRef.current, 0, dt * 6);
    } else if (mode === "portal_open") {
      reachRef.current = THREE.MathUtils.lerp(reachRef.current, 1.0, dt * 10);
      strideRef.current += dt * 2.0;
    } else {
      const baseY = command ? command.target[1] : 0.0;
      posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, baseY, dt * 6);
      let diff = 0.08 - yawRef.current;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      yawRef.current += diff * (1 - Math.exp(-dt * 3.2));
      reachRef.current = THREE.MathUtils.lerp(reachRef.current, 0, dt * 6);
    }

    root.position.copy(posRef.current);
    root.rotation.y = yawRef.current;
    if (heroPosRef) heroPosRef.current.copy(posRef.current);

    const isAssistantSpeaking = assistantState === "SPEAKING";
    const isUserSpeaking = assistantState === "LISTENING" && audioLevel > 0.04;
    const isThinking = assistantState === "THINKING";
    const stride = strideRef.current;

    const rig = cppRigRef?.current;
    const useCpp = Boolean(rig && rig.backend === "cpp_native" && mode !== "grabbed");

    if (bodyRef.current) {
      if (useCpp && rig) {
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, rig.body_lean, 1 - Math.exp(-dt * 14));
        bodyRef.current.position.y = THREE.MathUtils.lerp(bodyRef.current.position.y, rig.body_bob, 1 - Math.exp(-dt * 16));
      } else if (mode === "fly_space") {
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, 0.58, dt * 5);
        bodyRef.current.position.y = Math.sin(t * 3.2) * 0.06;
      } else if (mode === "run" || mode === "walk") {
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, mode === "run" ? 0.24 : 0.1, dt * 8);
        bodyRef.current.position.y = Math.abs(Math.sin(stride)) * 0.08;
      } else {
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, 0.02, dt * 6);
        bodyRef.current.position.y = Math.sin(t * 2.3) * 0.018;
      }
    }

    // Arms driven by live C++ robotics spring-damper solver when active!
    if (armLRef.current && armRRef.current) {
      if (useCpp && rig && (mode === "idle" || mode === "walk" || mode === "run" || mode === "fly_space")) {
        const k = 1 - Math.exp(-dt * 16);
        armLRef.current.rotation.x = THREE.MathUtils.lerp(armLRef.current.rotation.x, rig.arm_l_x, k);
        armLRef.current.rotation.z = THREE.MathUtils.lerp(armLRef.current.rotation.z, rig.arm_l_z, k);
        armRRef.current.rotation.x = THREE.MathUtils.lerp(armRRef.current.rotation.x, rig.arm_r_x, k);
        armRRef.current.rotation.z = THREE.MathUtils.lerp(armRRef.current.rotation.z, rig.arm_r_z, k);
      } else if (mode === "fly_space") {
        armLRef.current.rotation.set(-2.35, 0, -0.35);
        armRRef.current.rotation.set(-2.35, 0, 0.35);
      } else if (mode === "portal_open") {
        armRRef.current.rotation.set(-1.35, -0.15, 0.25);
        armLRef.current.rotation.set(0.2, 0, -0.42);
      } else if (mode === "walk" || mode === "run") {
        const amp = mode === "run" ? 0.92 : 0.52;
        armLRef.current.rotation.set(Math.sin(stride) * amp, 0, -0.32);
        armRRef.current.rotation.set(-Math.sin(stride) * amp, 0, 0.32);
      } else if (mode === "grabbed") {
        armLRef.current.rotation.set(-2.1 + Math.sin(t * 14) * 0.35, 0, -0.52);
        armRRef.current.rotation.set(-2.1 - Math.sin(t * 14) * 0.35, 0, 0.52);
      } else {
        // Right arm (viewer left) extended warmly outward & forward; left arm visible cleanly beside hip pocket
        const talkGesture = isAssistantSpeaking
          ? Math.sin(t * 9.0) * (0.18 + audioLevel * 0.25)
          : isUserSpeaking
            ? -0.14 + Math.sin(t * 5.0) * 0.06
            : Math.sin(t * 1.9) * 0.05;
        armLRef.current.rotation.x = THREE.MathUtils.lerp(armLRef.current.rotation.x, -0.92 + talkGesture, dt * 9);
        armLRef.current.rotation.z = THREE.MathUtils.lerp(armLRef.current.rotation.z, isUserSpeaking ? -0.74 : -0.62, dt * 8);
        armRRef.current.rotation.x = THREE.MathUtils.lerp(armRRef.current.rotation.x, isAssistantSpeaking ? -0.34 - Math.cos(t * 7.4) * 0.14 : -0.22, dt * 8);
        armRRef.current.rotation.z = THREE.MathUtils.lerp(armRRef.current.rotation.z, 0.44, dt * 7);
      }
    }

    if (legLRef.current && legRRef.current) {
      if (useCpp && rig) {
        const k = 1 - Math.exp(-dt * 16);
        legLRef.current.rotation.x = THREE.MathUtils.lerp(legLRef.current.rotation.x, rig.leg_l_x, k);
        legRRef.current.rotation.x = THREE.MathUtils.lerp(legRRef.current.rotation.x, rig.leg_r_x, k);
      } else if (mode === "fly_space") {
        legLRef.current.rotation.set(0.32 + Math.sin(t * 2.5) * 0.07, 0, -0.1);
        legRRef.current.rotation.set(0.42 - Math.sin(t * 2.5) * 0.07, 0, 0.1);
      } else if (mode === "walk" || mode === "run") {
        const amp = mode === "run" ? 0.85 : 0.48;
        legLRef.current.rotation.set(-Math.sin(stride) * amp, 0, -0.06);
        legRRef.current.rotation.set(Math.sin(stride) * amp, 0, 0.06);
      } else if (mode === "grabbed") {
        legLRef.current.rotation.set(Math.sin(t * 16) * 0.5, 0, -0.2);
        legRRef.current.rotation.set(-Math.sin(t * 16) * 0.5, 0, 0.2);
      } else {
        legLRef.current.rotation.set(-0.04, 0.14, -0.12);
        legRRef.current.rotation.set(0.04, -0.14, 0.12);
      }
    }

    // Lush fluffy striped tail driven by C++ 4-segment spring-damper chain!
    if (tailRef.current) {
      if (useCpp && rig && rig.tail_y?.length >= 2) {
        const k = 1 - Math.exp(-dt * 14);
        tailRef.current.rotation.y = THREE.MathUtils.lerp(tailRef.current.rotation.y, rig.tail_y[0], k);
        tailRef.current.rotation.x = THREE.MathUtils.lerp(tailRef.current.rotation.x, rig.tail_x?.[0] ?? 0.16, k);
      } else {
        const wagSpeed = mode === "fly_space" || mode === "run" ? 7.5 : 2.8;
        tailRef.current.rotation.y = -0.92 + Math.sin(t * wagSpeed) * 0.22;
        tailRef.current.rotation.x = 0.16 + Math.cos(t * wagSpeed * 0.7) * 0.08;
      }
    }

    // Rocket Raccoon Space Jetpack Boosters visibility & plasma flames
    const showJetpack = spaceAltitude > 0.2 || mode === "fly_space";
    if (jetpackRef.current) {
      jetpackRef.current.visible = showJetpack;
    }
    if (showJetpack && flameLRef.current && flameRRef.current) {
      const pulse = useCpp && rig ? Math.max(0.6, rig.thruster) : 0.85 + Math.sin(t * 28) * 0.25;
      flameLRef.current.scale.set(1, pulse, 1);
      flameRRef.current.scale.set(1, 1.15 - pulse * 0.2, 1);
    }

    // Head subtle inquisitive tilt & live 2-DOF C++ look-at servo tracking!
    if (headRef.current) {
      if (useCpp && rig) {
        const k = 1 - Math.exp(-dt * 16);
        headRef.current.rotation.y = THREE.MathUtils.lerp(headRef.current.rotation.y, rig.head_yaw, k);
        headRef.current.rotation.x = THREE.MathUtils.lerp(headRef.current.rotation.x, rig.head_pitch, k);
        headRef.current.rotation.z = THREE.MathUtils.lerp(headRef.current.rotation.z, rig.head_roll, k);
      } else {
        const targetPitch = isUserSpeaking
          ? -0.14 - audioLevel * 0.08
          : isThinking
            ? -0.06 + Math.sin(t * 2.6) * 0.05
            : assistantState === "LISTENING"
              ? -0.08
              : isAssistantSpeaking
                ? Math.sin(t * 8.4) * (0.045 + audioLevel * 0.06)
                : Math.sin(t * 1.4) * 0.025;
        const targetRoll = isUserSpeaking
          ? 0.14
          : isThinking
            ? Math.sin(t * 2.2) * 0.09
            : assistantState === "LISTENING"
              ? 0.1
              : -0.06 + Math.sin(t * 1.2) * 0.025;
        headRef.current.rotation.x = THREE.MathUtils.lerp(headRef.current.rotation.x, targetPitch, dt * 11);
        headRef.current.rotation.z = THREE.MathUtils.lerp(headRef.current.rotation.z, targetRoll, dt * 9);
      }
    }

    // Blink
    blinkTimerRef.current -= dt;
    if (blinkTimerRef.current <= 0) {
      blinkClosedRef.current = 0.13;
      blinkTimerRef.current = 2.5 + ((Math.sin(t * 7.3) + 1) * 1.1);
    }
    let blinkScale = 1.0;
    if (blinkClosedRef.current > 0) {
      blinkClosedRef.current = Math.max(0, blinkClosedRef.current - dt);
      blinkScale = 0.08;
    }
    if (eyeLRef.current && eyeRRef.current) {
      eyeLRef.current.scale.y = THREE.MathUtils.lerp(eyeLRef.current.scale.y, blinkScale, dt * 32);
      eyeRRef.current.scale.y = THREE.MathUtils.lerp(eyeRRef.current.scale.y, blinkScale, dt * 32);
    }

    // Only articulate ORYON's mouth when ORYON is speaking (never mimic the user's mic!)
    if (isAssistantSpeaking) {
      const f1 = 0.5 + 0.5 * Math.sin(t * 20.0);
      const f2 = 0.5 + 0.5 * Math.cos(t * 12.7 + 0.6);
      const en = Math.max(0.28, Math.min(1.0, audioLevel * 1.6 + 0.25));
      mouthSmoothRef.current.open = THREE.MathUtils.lerp(mouthSmoothRef.current.open, 0.14 + en * (0.48 + 0.52 * f1), 1 - Math.exp(-dt * 30));
      mouthSmoothRef.current.width = THREE.MathUtils.lerp(mouthSmoothRef.current.width, 0.78 + 0.44 * f2, 1 - Math.exp(-dt * 24));
    } else if (isUserSpeaking) {
      // Attentive closed-grin listening expression
      mouthSmoothRef.current.open = THREE.MathUtils.lerp(mouthSmoothRef.current.open, 0.14, 1 - Math.exp(-dt * 12));
      mouthSmoothRef.current.width = THREE.MathUtils.lerp(mouthSmoothRef.current.width, 1.06, 1 - Math.exp(-dt * 12));
    } else {
      mouthSmoothRef.current.open = THREE.MathUtils.lerp(mouthSmoothRef.current.open, 0.22, 1 - Math.exp(-dt * 8));
      mouthSmoothRef.current.width = THREE.MathUtils.lerp(mouthSmoothRef.current.width, 1.0, 1 - Math.exp(-dt * 8));
    }

    // Reactive 3D ground voice halo (emerald=user speaking, amber=thinking, cyan=ORYON speaking)
    if (voiceRingRef.current && voiceRingMatRef.current) {
      if (isUserSpeaking) {
        const s = 1.05 + audioLevel * 0.85 + Math.sin(t * 10) * 0.04;
        voiceRingRef.current.scale.setScalar(s);
        voiceRingMatRef.current.color.set("#34D399");
        voiceRingMatRef.current.opacity = Math.min(0.95, 0.45 + audioLevel * 0.55);
      } else if (isAssistantSpeaking) {
        const s = 1.08 + audioLevel * 0.95 + Math.cos(t * 12) * 0.05;
        voiceRingRef.current.scale.setScalar(s);
        voiceRingMatRef.current.color.set(palette.accent);
        voiceRingMatRef.current.opacity = Math.min(0.95, 0.45 + audioLevel * 0.55);
      } else if (isThinking) {
        const s = 1.02 + Math.sin(t * 6.5) * 0.14;
        voiceRingRef.current.scale.setScalar(s);
        voiceRingMatRef.current.color.set("#FBBF24");
        voiceRingMatRef.current.opacity = 0.5 + 0.28 * Math.sin(t * 6.5);
      } else {
        voiceRingRef.current.scale.setScalar(1.0 + Math.sin(t * 2.0) * 0.04);
        voiceRingMatRef.current.color.set(palette.primary);
        voiceRingMatRef.current.opacity = 0.22;
      }
      voiceRingRef.current.rotation.z = t * (isThinking ? 2.4 : isAssistantSpeaking ? 1.4 : 0.4);
    }

    if (jawRef.current && mouthOpenCavityRef.current) {
      const mo = mouthSmoothRef.current.open;
      const mw = mouthSmoothRef.current.width;
      jawRef.current.position.y = -0.108 - mo * 0.044;
      jawRef.current.scale.set(mw, 1, 1);
      mouthOpenCavityRef.current.scale.set(mw, Math.max(0.25, mo * 2.2), 1);
      mouthOpenCavityRef.current.position.y = -0.1 - mo * 0.016;
    }

    if (magicRingRef.current) {
      magicRingRef.current.visible = mode === "portal_open" && reachRef.current > 0.15;
      magicRingRef.current.scale.setScalar(0.35 + reachRef.current * 0.95);
      magicRingRef.current.rotation.z = t * 4.5;
    }
  });

  return (
    <group
      ref={rootRef}
      scale={1.08}
      onClick={(e) => {
        e.stopPropagation();
        onClickCharacter?.();
      }}
    >
      {/* Subtle Moonlit Ground Rim Shadow Ring + Live Voice-Reactive Halo */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
        <ringGeometry args={[0.32, 0.46, 36]} />
        <meshBasicMaterial color={palette.primary} transparent opacity={0.35} side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={voiceRingRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, 0]}>
        <ringGeometry args={[0.52, 0.64, 48]} />
        <meshBasicMaterial ref={voiceRingMatRef} color={palette.primary} transparent opacity={0.25} side={THREE.DoubleSide} />
      </mesh>

      <group ref={bodyRef} position={[0, 0, 0]}>
        {/* Lush Fluffy Furry Raccoon Legs & 3-Toed Charcoal Feet */}
        <group ref={legLRef} position={[-0.13, 0.34, 0.02]}>
          <mesh position={[-0.02, -0.09, 0]} scale={[1.15, 1.0, 1.08]}>
            <capsuleGeometry args={[0.095, 0.11, 8, 16]} />
            <meshPhysicalMaterial
              map={textures.fur}
              bumpMap={textures.furBump}
              bumpScale={0.022}
              sheen={1.0}
              sheenColor="#E2E8F0"
              sheenRoughness={0.65}
              roughness={0.86}
            />
          </mesh>
          <mesh position={[-0.03, -0.26, 0.05]} scale={[1.05, 0.55, 1.35]}>
            <sphereGeometry args={[0.088, 16, 14]} />
            <meshPhysicalMaterial color="#373C47" sheen={0.75} sheenColor="#CBD5E1" roughness={0.78} />
          </mesh>
        </group>

        <group ref={legRRef} position={[0.13, 0.34, 0.02]}>
          <mesh position={[0.02, -0.09, 0]} scale={[1.15, 1.0, 1.08]}>
            <capsuleGeometry args={[0.095, 0.11, 8, 16]} />
            <meshPhysicalMaterial
              map={textures.fur}
              bumpMap={textures.furBump}
              bumpScale={0.022}
              sheen={1.0}
              sheenColor="#E2E8F0"
              sheenRoughness={0.65}
              roughness={0.86}
            />
          </mesh>
          <mesh position={[0.03, -0.26, 0.05]} scale={[1.05, 0.55, 1.35]}>
            <sphereGeometry args={[0.088, 16, 14]} />
            <meshPhysicalMaterial color="#373C47" sheen={0.75} sheenColor="#CBD5E1" roughness={0.78} />
          </mesh>
        </group>

        {/* Big Lush Striped Fluffy Raccoon Tail Visible Beside Left Hip */}
        <group ref={tailRef} position={[-0.18, 0.34, -0.14]} rotation={[0.16, -0.92, 0.1]}>
          {[
            { p: [0, 0, -0.1], s: 0.135, c: "#64748B" },
            { p: [0, 0.03, -0.24], s: 0.165, c: "#1E222A" },
            { p: [0, 0.08, -0.39], s: 0.185, c: "#CBD5E1" },
            { p: [0, 0.15, -0.54], s: 0.175, c: "#1E222A" },
            { p: [0, 0.22, -0.68], s: 0.14, c: "#CBD5E1" },
            { p: [0, 0.27, -0.79], s: 0.095, c: "#1E222A" },
          ].map((seg, i) => (
            <mesh key={i} position={seg.p as [number, number, number]}>
              <sphereGeometry args={[seg.s, 18, 18]} />
              <meshPhysicalMaterial
                map={textures.fur}
                bumpMap={textures.furBump}
                bumpScale={0.028}
                color={seg.c}
                sheen={1.0}
                sheenColor="#F1F5F9"
                sheenRoughness={0.62}
                roughness={0.88}
              />
            </mesh>
          ))}
        </group>

        {/* Cozy Charcoal Fleece Hoodie Torso + Ribbed Hem + Rolled Neck Hood */}
        <mesh position={[0, 0.56, 0]}>
          <cylinderGeometry args={[0.165, 0.22, 0.4, 24]} />
          <meshStandardMaterial color="#202531" bumpMap={textures.furBump} bumpScale={0.01} roughness={0.88} />
        </mesh>
        {/* Soft Ribbed Hoodie Waistband */}
        <mesh position={[0, 0.36, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.205, 0.026, 12, 28]} />
          <meshStandardMaterial color="#181C26" roughness={0.85} />
        </mesh>
        {/* Tucked Plush Hood Behind Collar */}
        <mesh position={[0, 0.74, -0.055]} rotation={[0.42, 0, 0]} scale={[1.15, 0.65, 0.9]}>
          <torusGeometry args={[0.175, 0.068, 16, 28]} />
          <meshStandardMaterial color="#1D222D" bumpMap={textures.furBump} bumpScale={0.01} roughness={0.88} />
        </mesh>
        {/* Kangaroo Hoodie Pocket */}
        <mesh position={[0, 0.46, 0.192]} rotation={[0.12, 0, 0]}>
          <boxGeometry args={[0.22, 0.125, 0.04]} />
          <meshStandardMaterial color="#282E3D" roughness={0.88} />
        </mesh>

        {/* Actual Raccoon White Emblem Printed on Hoodie Chest + White Drawstrings */}
        <mesh position={[0, 0.6, 0.188]} rotation={[-0.12, 0, 0]}>
          <planeGeometry args={[0.145, 0.145]} />
          <meshBasicMaterial map={textures.emblem} transparent alphaTest={0.12} />
        </mesh>
        <mesh geometry={drawCordL}>
          <meshStandardMaterial color="#F1F5F9" roughness={0.65} />
        </mesh>
        <mesh geometry={drawCordR}>
          <meshStandardMaterial color="#F1F5F9" roughness={0.65} />
        </mesh>
        <mesh position={[-0.095, 0.502, 0.228]}>
          <sphereGeometry args={[0.018, 12, 12]} />
          <meshStandardMaterial color="#FFFFFF" roughness={0.5} />
        </mesh>
        <mesh position={[0.105, 0.492, 0.228]}>
          <sphereGeometry args={[0.018, 12, 12]} />
          <meshStandardMaterial color="#FFFFFF" roughness={0.5} />
        </mesh>

        {/* Twin Rocket Raccoon Jetpack Boosters (Ignites when ascending toward Space!) */}
        <group ref={jetpackRef} position={[0, 0.58, -0.24]} visible={false}>
          <mesh position={[-0.1, 0, 0]}>
            <cylinderGeometry args={[0.048, 0.062, 0.28, 16]} />
            <meshStandardMaterial color="#475569" metalness={0.8} roughness={0.25} />
          </mesh>
          <mesh position={[0.1, 0, 0]}>
            <cylinderGeometry args={[0.048, 0.062, 0.28, 16]} />
            <meshStandardMaterial color="#475569" metalness={0.8} roughness={0.25} />
          </mesh>
          <mesh ref={flameLRef} position={[-0.1, -0.22, 0]} rotation={[Math.PI, 0, 0]}>
            <coneGeometry args={[0.055, 0.26, 12]} />
            <meshBasicMaterial color="#38BDF8" transparent opacity={0.88} />
          </mesh>
          <mesh ref={flameRRef} position={[0.1, -0.22, 0]} rotation={[Math.PI, 0, 0]}>
            <coneGeometry args={[0.055, 0.26, 12]} />
            <meshBasicMaterial color="#F59E0B" transparent opacity={0.88} />
          </mesh>
        </group>

        {/* Cozy Fleece Hoodie Arms & Welcoming Raccoon Paws */}
        <group ref={armLRef} position={[-0.195, 0.68, 0.03]}>
          <mesh position={[0, -0.11, 0]}>
            <capsuleGeometry args={[0.058, 0.16, 8, 14]} />
            <meshStandardMaterial color="#202531" roughness={0.88} />
          </mesh>
          {/* Ribbed sleeve cuff */}
          <mesh position={[0, -0.21, 0]}>
            <cylinderGeometry args={[0.054, 0.058, 0.045, 16]} />
            <meshStandardMaterial color="#181C26" roughness={0.85} />
          </mesh>
          <group position={[0, -0.26, 0.02]}>
            <RaccoonPawHand side={-1} />
          </group>
        </group>

        <group ref={armRRef} position={[0.195, 0.68, 0.01]}>
          <mesh position={[0, -0.11, 0]}>
            <capsuleGeometry args={[0.058, 0.16, 8, 14]} />
            <meshStandardMaterial color="#202531" roughness={0.88} />
          </mesh>
          <mesh position={[0, -0.21, 0]}>
            <cylinderGeometry args={[0.054, 0.058, 0.045, 16]} />
            <meshStandardMaterial color="#181C26" roughness={0.85} />
          </mesh>
          <group position={[0, -0.26, 0.02]}>
            <RaccoonPawHand side={1} />
          </group>
          <mesh ref={magicRingRef} position={[0, -0.31, 0.15]} rotation={[Math.PI / 2, 0, 0]} visible={false}>
            <torusGeometry args={[0.22, 0.02, 12, 32]} />
            <meshBasicMaterial color="#38BDF8" />
          </mesh>
        </group>

        {/* Expressive Furry Raccoon Head (UV-Mapped Fur/Bandit Mask, Ears, Whiskers, Snout & Smiling Lip-Sync!) */}
        <group ref={headRef} position={[0, 1.0, 0.03]}>
          {/* phiStart = -Math.PI/2 guarantees u=0.5 centers front face +Z */}
          <mesh scale={[1.15, 0.9, 0.94]}>
            <sphereGeometry args={[0.31, 48, 36, -Math.PI / 2, Math.PI * 2, 0, Math.PI]} />
            <meshPhysicalMaterial
              map={textures.headUv}
              bumpMap={textures.furBump}
              bumpScale={0.02}
              sheen={1.0}
              sheenColor="#F1F5F9"
              sheenRoughness={0.62}
              roughness={0.86}
            />
          </mesh>

          {/* Flared Cheek Fur Tufts Left & Right (Raccoon silhouette!) */}
          {[-1, 1].map((side) => (
            <group key={side} position={[side * 0.34, -0.05, -0.02]}>
              <mesh position={[side * 0.04, 0.02, 0]} rotation={[0, 0, side * -0.95]}>
                <coneGeometry args={[0.048, 0.13, 10]} />
                <meshPhysicalMaterial map={textures.fur} color="#CBD5E1" sheen={1} roughness={0.86} />
              </mesh>
              <mesh position={[side * 0.02, -0.04, 0.01]} rotation={[0, 0, side * -1.2]}>
                <coneGeometry args={[0.04, 0.11, 10]} />
                <meshPhysicalMaterial map={textures.fur} color="#E2E8F0" sheen={1} roughness={0.86} />
              </mesh>
            </group>
          ))}

          {/* Fluffy Forehead Fur Tuft */}
          {[
            [0, 0.3, 0.04, 0, 0, 0.1],
            [-0.04, 0.29, 0.05, 0.1, 0, 0.32],
            [0.04, 0.29, 0.03, -0.1, 0, -0.25],
          ].map(([fx, fy, fz, rx, ry, rz], idx) => (
            <mesh key={idx} position={[fx, fy, fz]} rotation={[rx, ry, rz]}>
              <coneGeometry args={[0.036, 0.12, 8]} />
              <meshPhysicalMaterial map={textures.fur} color="#64748B" roughness={0.85} />
            </mesh>
          ))}

          {/* Dual-Tone Pointed Raccoon Ears with Cream Trim & Plush Pink Inner Pad */}
          {[-1, 1].map((side) => (
            <group key={side} position={[side * 0.23, 0.24, -0.02]} rotation={[0.08, side * 0.16, side * -0.44]}>
              {/* Outer Fluffy Fur Ear */}
              <mesh scale={[1.0, 1.0, 0.45]}>
                <coneGeometry args={[0.12, 0.22, 16]} />
                <meshPhysicalMaterial map={textures.fur} bumpMap={textures.furBump} bumpScale={0.02} color="#475569" roughness={0.86} />
              </mesh>
              {/* Soft White Fur Rim */}
              <mesh position={[0, -0.005, 0.015]} scale={[0.84, 0.84, 0.4]}>
                <coneGeometry args={[0.11, 0.2, 14]} />
                <meshStandardMaterial color="#F1F5F9" roughness={0.85} />
              </mesh>
              {/* Velvety Rose Pink Inner Ear */}
              <mesh position={[0, -0.015, 0.024]} scale={[0.62, 0.68, 0.3]}>
                <coneGeometry args={[0.095, 0.17, 14]} />
                <meshStandardMaterial color="#F4A2A2" roughness={0.9} />
              </mesh>
            </group>
          ))}

          {/* Protruding Soft White Muzzle + Glossy Button Nose + Delicate White Whiskers */}
          <mesh position={[0, -0.075, 0.245]} scale={[1.38, 0.92, 0.92]}>
            <sphereGeometry args={[0.12, 24, 20]} />
            <meshPhysicalMaterial
              map={textures.fur}
              color="#F1F5F9"
              sheen={1.0}
              sheenColor="#FFFFFF"
              roughness={0.86}
            />
          </mesh>
          {/* Cute Glossy Dark Oval Raccoon Nose */}
          <mesh position={[0, -0.022, 0.35]} scale={[1.25, 0.82, 0.88]}>
            <sphereGeometry args={[0.032, 18, 16]} />
            <meshPhysicalMaterial color="#111827" clearcoat={0.9} clearcoatRoughness={0.1} roughness={0.2} />
          </mesh>

          {/* Left & Right Fine White Whiskers */}
          {[-1, 1].map((side) => (
            <group key={side} position={[side * 0.12, -0.07, 0.27]} scale={[side, 1, 1]}>
              <mesh geometry={whiskerGeo} rotation={[0, -0.25, 0.12]}>
                <meshBasicMaterial color="#F8FAFC" />
              </mesh>
              <mesh geometry={whiskerGeo} position={[0, -0.015, -0.005]} rotation={[0, -0.22, -0.05]}>
                <meshBasicMaterial color="#E2E8F0" />
              </mesh>
              <mesh geometry={whiskerGeo} position={[0, -0.03, -0.01]} rotation={[0, -0.2, -0.2]}>
                <meshBasicMaterial color="#CBD5E1" />
              </mesh>
            </group>
          ))}

          {/* Expressive Charcoal Eyebrow Arcs */}
          <mesh geometry={browGeo} position={[-0.125, 0.125, 0.245]} rotation={[0, -0.18, 0.15]}>
            <meshStandardMaterial color="#111827" roughness={0.6} />
          </mesh>
          <mesh geometry={browGeo} position={[0.125, 0.125, 0.245]} rotation={[0, 0.18, -0.15]}>
            <meshStandardMaterial color="#111827" roughness={0.6} />
          </mesh>

          {/* Big Glossy Warm Amber Raccoon Eyes with Crisp Specular Catchlights */}
          <group ref={eyeLRef} position={[-0.128, 0.035, 0.24]} rotation={[0.02, -0.2, 0.06]}>
            <mesh scale={[1.18, 1.05, 0.65]}>
              <sphereGeometry args={[0.068, 22, 22]} />
              <meshPhysicalMaterial color="#FFFFFF" clearcoat={0.85} roughness={0.14} />
            </mesh>
            <mesh position={[0.008, -0.002, 0.038]}>
              <sphereGeometry args={[0.044, 20, 20]} />
              <meshBasicMaterial map={textures.iris} />
            </mesh>
          </group>

          <group ref={eyeRRef} position={[0.128, 0.035, 0.24]} rotation={[0.02, 0.2, -0.06]}>
            <mesh scale={[1.18, 1.05, 0.65]}>
              <sphereGeometry args={[0.068, 22, 22]} />
              <meshPhysicalMaterial color="#FFFFFF" clearcoat={0.85} roughness={0.14} />
            </mesh>
            <mesh position={[-0.008, -0.002, 0.038]}>
              <sphereGeometry args={[0.044, 20, 20]} />
              <meshBasicMaterial map={textures.iris} />
            </mesh>
          </group>

          {/* Cheerful Articulated Smile + Oral Cavity & Happy Pink Tongue Lip-Sync */}
          <group position={[0, -0.02, 0.305]}>
            <mesh geometry={smileCurve} position={[0, -0.072, 0.015]}>
              <meshStandardMaterial color="#1F2937" roughness={0.4} />
            </mesh>
            <mesh ref={mouthOpenCavityRef} position={[0, -0.1, 0]}>
              <sphereGeometry args={[0.042, 16, 14]} />
              <meshBasicMaterial color="#4C0519" />
            </mesh>
            <group ref={jawRef} position={[0, -0.118, 0.005]}>
              <mesh position={[0, 0.016, 0.01]} scale={[1.15, 0.55, 0.7]}>
                <sphereGeometry args={[0.028, 12, 12]} />
                <meshStandardMaterial color="#FB7185" roughness={0.45} />
              </mesh>
              <mesh geometry={smileCurve} position={[0, 0, 0.004]}>
                <meshStandardMaterial color="#F1F5F9" roughness={0.8} />
              </mesh>
            </group>
          </group>
        </group>
      </group>
    </group>
  );
}
