import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { useAnimations, useGLTF } from "@react-three/drei";
import * as THREE from "three";
import { clone as skeletonClone } from "three/examples/jsm/utils/SkeletonUtils.js";
import type { AssistantState } from "../types";
import type { CharacterActionMode, CharacterCommand, CppRigState } from "./OryonCharacter3D";

export interface OryonAvatar3DProps {
  assistantState: AssistantState;
  audioLevel: number;
  command: CharacterCommand | null;
  spaceAltitude: number;
  cppRigRef?: React.MutableRefObject<CppRigState | null>;
  heroPosRef?: React.MutableRefObject<THREE.Vector3>;
  poseOverride?: "auto" | "sit" | "wave";
  onReachPortal?: (portal: string) => void;
  onClickAvatar?: () => void;
}

const AVATAR_URL = "/models/oryon_avatar.glb";

export function OryonAvatar3D({
  assistantState,
  audioLevel,
  command,
  spaceAltitude,
  cppRigRef,
  heroPosRef,
  poseOverride = "auto",
  onReachPortal,
  onClickAvatar,
}: OryonAvatar3DProps) {
  const gltf = useGLTF(AVATAR_URL);
  const clonedScene = useMemo(() => skeletonClone(gltf.scene), [gltf.scene]);
  const rootRef = useRef<THREE.Group>(null);
  const avatarGroupRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const ringMatRef = useRef<THREE.MeshBasicMaterial>(null);

  const { actions } = useAnimations(gltf.animations, avatarGroupRef);
  const activeActionRef = useRef<string>("");
  const posRef = useRef(new THREE.Vector3(0, 0, 1.35));
  const yawRef = useRef(0);
  const lastCmdIdRef = useRef(0);
  const modeRef = useRef<CharacterActionMode>("idle");
  const arrivedFiredRef = useRef(false);
  const waveTimerRef = useRef(0);

  // Locate skinned bones for real-time lip-sync, gaze tracking & blinking
  const bones = useMemo(() => {
    const map: Record<string, THREE.Object3D | undefined> = {};
    clonedScene.traverse((obj) => {
      if ((obj as THREE.Bone).isBone || obj.name === "Jaw" || obj.name === "Head" || obj.name === "Neck" || obj.name === "Spine") {
        map[obj.name] = obj;
      }
      if ((obj as THREE.Mesh).isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
    });
    return {
      head: map["Head"],
      neck: map["Neck"],
      jaw: map["Jaw"],
      spine: map["Spine"],
      eyeL: clonedScene.getObjectByName("Av_Eye_W_-1"),
      eyeR: clonedScene.getObjectByName("Av_Eye_W_1"),
      irisL: clonedScene.getObjectByName("Av_Eye_I_-1"),
      irisR: clonedScene.getObjectByName("Av_Eye_I_1"),
    };
  }, [clonedScene]);

  // Trigger smooth NLA crossfade when desired state changes
  const playAction = (name: string, fade = 0.25) => {
    if (!actions) return;
    const next = actions[name] ?? actions["Idle"];
    if (!next || activeActionRef.current === name) return;
    const prev = actions[activeActionRef.current];
    if (prev && prev !== next) {
      prev.fadeOut(fade);
    }
    next.reset().fadeIn(fade).play();
    activeActionRef.current = name;
  };

  useEffect(() => {
    playAction("Idle", 0.1);
  }, [actions]);

  useEffect(() => {
    if (poseOverride === "wave") {
      waveTimerRef.current = 2.6;
    }
  }, [poseOverride]);

  useEffect(() => {
    if (command && command.id !== lastCmdIdRef.current) {
      lastCmdIdRef.current = command.id;
      arrivedFiredRef.current = false;
      modeRef.current = command.action;
      if (command.portal === "wave") {
        waveTimerRef.current = 2.6;
      }
    }
  }, [command]);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = state.clock.getElapsedTime();
    const root = rootRef.current;
    if (!root) return;

    const rig = cppRigRef?.current;
    const isSpeaking = assistantState === "SPEAKING";
    const isUserSpeaking = assistantState === "LISTENING" || assistantState === "FOLLOW_UP";
    const isThinking = assistantState === "THINKING";

    if (waveTimerRef.current > 0) waveTimerRef.current = Math.max(0, waveTimerRef.current - dt);

    // Smooth locomotion toward active target
    const targetArr = command ? command.target : ([0, 0, 1.35] as [number, number, number]);
    const targetY = spaceAltitude > 0.25 ? spaceAltitude * 20.0 + Math.sin(t * 1.8) * 0.28 : targetArr[1];
    const dx = targetArr[0] - posRef.current.x;
    const dz = targetArr[2] - posRef.current.z;
    const dist = Math.hypot(dx, dz);

    let desiredAnim = "Idle";
    if (spaceAltitude > 0.25) {
      posRef.current.x = THREE.MathUtils.lerp(posRef.current.x, targetArr[0], dt * 2.5);
      posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, targetY, dt * 3.0);
      posRef.current.z = THREE.MathUtils.lerp(posRef.current.z, targetArr[2], dt * 2.5);
      yawRef.current = THREE.MathUtils.lerp(yawRef.current, Math.sin(t * 0.5) * 0.22, dt * 3.0);
      desiredAnim = isSpeaking ? "Talk" : "Idle";
    } else if (dist > 0.14 && command && command.portal !== "wave") {
      const speed = modeRef.current === "run" ? 4.4 : 2.3;
      const step = Math.min(dist, speed * dt);
      posRef.current.x += (dx / dist) * step;
      posRef.current.z += (dz / dist) * step;
      posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, targetArr[1], dt * 8.0);
      const tgtYaw = Math.atan2(dx, dz);
      let diff = tgtYaw - yawRef.current;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      yawRef.current += diff * Math.min(1, dt * 10);
      desiredAnim = modeRef.current === "run" ? "Run" : "Walk";
    } else {
      posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, targetArr[1], dt * 8.0);
      if (command && !arrivedFiredRef.current && command.portal !== "center" && command.portal !== "wave") {
        arrivedFiredRef.current = true;
        onReachPortal?.(command.portal);
      }
      if (poseOverride === "sit" || command?.portal === "desk") {
        yawRef.current = THREE.MathUtils.lerp(yawRef.current, Math.PI, dt * 6);
        desiredAnim = "Sit";
      } else if (waveTimerRef.current > 0) {
        desiredAnim = "Wave";
      } else if (isSpeaking) {
        desiredAnim = "Talk";
      } else {
        // Face forward gently when idle so user sees expressive face & lip-sync
        yawRef.current = THREE.MathUtils.lerp(yawRef.current, 0, dt * 3.5);
        desiredAnim = "Idle";
      }
    }

    playAction(desiredAnim, 0.22);

    root.position.copy(posRef.current);
    root.rotation.y = yawRef.current;
    if (heroPosRef) heroPosRef.current.copy(posRef.current);

    // Layer live procedural voice/attention motion directly on top of Blender bones!
    if (bones.head) {
      const lookX = rig ? rig.head_yaw * 0.65 : state.pointer.x * 0.35;
      const lookY = rig ? rig.head_pitch * 0.55 : -state.pointer.y * 0.22;
      const nod = isSpeaking ? Math.sin(t * 7.8) * (0.04 + audioLevel * 0.08) : 0;
      const tilt = isThinking ? Math.sin(t * 2.2) * 0.14 : isUserSpeaking ? 0.09 : 0;
      bones.head.rotation.y = THREE.MathUtils.lerp(bones.head.rotation.y, lookX, dt * 10);
      bones.head.rotation.x = THREE.MathUtils.lerp(bones.head.rotation.x, lookY + nod, dt * 10);
      bones.head.rotation.z = THREE.MathUtils.lerp(bones.head.rotation.z, tilt, dt * 8);
    }

    // Real-time lip-sync strictly driven while ORYON speaks!
    if (bones.jaw) {
      const mouthOpen = isSpeaking
        ? Math.min(0.42, 0.08 + Math.max(audioLevel, 0.18) * (0.28 + 0.22 * Math.sin(t * 18.0)))
        : isUserSpeaking
          ? 0.03
          : 0.0;
      bones.jaw.rotation.x = THREE.MathUtils.lerp(bones.jaw.rotation.x, mouthOpen, dt * 24);
    }

    // Subtle natural eye blink every ~4.1 seconds
    const blinkPhase = t % 4.1;
    const eyeScaleY = blinkPhase > 3.96 ? 0.12 : 1.0;
    if (bones.eyeL) bones.eyeL.scale.y = THREE.MathUtils.lerp(bones.eyeL.scale.y, eyeScaleY, dt * 28);
    if (bones.eyeR) bones.eyeR.scale.y = THREE.MathUtils.lerp(bones.eyeR.scale.y, eyeScaleY, dt * 28);

    // Reactive ground voice halo
    if (ringRef.current && ringMatRef.current) {
      const targetColor = isUserSpeaking
        ? "#34D399"
        : isThinking
          ? "#FBBF24"
          : isSpeaking
            ? "#22D3EE"
            : "#38BDF8";
      ringMatRef.current.color.set(targetColor);
      ringMatRef.current.opacity = isUserSpeaking || isThinking || isSpeaking ? 0.72 + audioLevel * 0.25 : 0.26;
      const sc = 1.0 + (isSpeaking ? audioLevel * 0.26 : 0.0) + Math.sin(t * 2.8) * 0.03;
      ringRef.current.scale.set(sc, sc, 1);
    }
  });

  return (
    <group
      ref={rootRef}
      onClick={(e) => {
        e.stopPropagation();
        waveTimerRef.current = 2.6;
        onClickAvatar?.();
      }}
    >
      <group ref={avatarGroupRef}>
        <primitive object={clonedScene} />
      </group>
      <mesh ref={ringRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]}>
        <ringGeometry args={[0.48, 0.56, 48]} />
        <meshBasicMaterial ref={ringMatRef} color="#38BDF8" transparent opacity={0.28} depthWrite={false} />
      </mesh>
    </group>
  );
}

useGLTF.preload(AVATAR_URL);
