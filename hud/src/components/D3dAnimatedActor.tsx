import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { useAnimations, useGLTF } from "@react-three/drei";
import * as THREE from "three";
import { clone as skeletonClone } from "three/examples/jsm/utils/SkeletonUtils.js";

function findClipName(available: string[], candidates: string[]): string | undefined {
  for (const c of candidates) {
    const exact = available.find((n) => n.toLowerCase() === c.toLowerCase());
    if (exact) return exact;
  }
  for (const c of candidates) {
    const partial = available.find((n) => n.toLowerCase().includes(c.toLowerCase()));
    if (partial) return partial;
  }
  return available[0];
}

function makeLabelTex(text: string, color: string): THREE.CanvasTexture {
  const cvs = document.createElement("canvas");
  cvs.width = 180;
  cvs.height = 44;
  const ctx = cvs.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 180, 44);
    ctx.fillStyle = "rgba(4, 10, 22, 0.78)";
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.roundRect(10, 6, 160, 32, 16);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#F1F5F9";
    ctx.font = "bold 14px Orbitron, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, 90, 23);
  }
  const tex = new THREE.CanvasTexture(cvs);
  tex.needsUpdate = true;
  return tex;
}

export interface D3dAnimatedActorProps {
  url: string;
  label?: string;
  accent?: string;
  targetHeight?: number;
  waypoints?: [number, number, number][];
  followRef?: React.MutableRefObject<THREE.Vector3>;
  followOffset?: [number, number, number];
  speed?: number;
  spaceAltitude?: number;
  isSpeaking?: boolean;
  onClick?: () => void;
}

export function D3dAnimatedActor({
  url,
  label,
  accent = "#22D3EE",
  targetHeight = 1.65,
  waypoints,
  followRef,
  followOffset = [1.8, 0, 0.5],
  speed = 1.8,
  spaceAltitude = 0,
  isSpeaking = false,
  onClick,
}: D3dAnimatedActorProps) {
  const gltf = useGLTF(url);
  const { sceneObj, normScale, yOffset } = useMemo(() => {
    const cloned = skeletonClone(gltf.scene);
    cloned.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
    const box = new THREE.Box3().setFromObject(cloned);
    const size = new THREE.Vector3();
    box.getSize(size);
    const sc = size.y > 0.01 ? targetHeight / size.y : 1;
    const offY = -box.min.y * sc;
    return { sceneObj: cloned, normScale: sc, yOffset: offY };
  }, [gltf.scene, targetHeight]);

  const rootRef = useRef<THREE.Group>(null);
  const animRef = useRef<THREE.Group>(null);
  const { actions, names } = useAnimations(gltf.animations, animRef);

  const curClipRef = useRef("");
  const wpIdxRef = useRef(0);
  const pauseRef = useRef(0.4);
  const waveRef = useRef(0);
  const posRef = useRef(
    new THREE.Vector3(
      ...(waypoints?.[0] ?? [followOffset[0], 0, 3.2 + followOffset[2]])
    )
  );
  const yawRef = useRef(0);

  const labelTex = useMemo(
    () => (label ? makeLabelTex(label, accent) : null),
    [label, accent]
  );
  useEffect(() => () => labelTex?.dispose(), [labelTex]);

  const play = (candidates: string[]) => {
    if (!actions || names.length === 0) return;
    const pick = findClipName(names, candidates);
    if (!pick || curClipRef.current === pick) return;
    const prev = actions[curClipRef.current];
    const next = actions[pick];
    if (prev && prev !== next) prev.fadeOut(0.22);
    if (next) {
      next.reset().fadeIn(0.22).play();
      curClipRef.current = pick;
    }
  };

  useEffect(() => {
    play(["Idle"]);
  }, [actions, names]);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = state.clock.getElapsedTime();
    const grp = rootRef.current;
    if (!grp) return;

    if (waveRef.current > 0) waveRef.current = Math.max(0, waveRef.current - dt);

    let tx = posRef.current.x;
    let ty = 0;
    let tz = posRef.current.z;
    let hasGoal = false;

    if (followRef) {
      tx = followRef.current.x + followOffset[0];
      tz = followRef.current.z + followOffset[2];
      ty = spaceAltitude > 0.25 ? spaceAltitude * 17.5 + 0.5 + Math.sin(t * 2.2) * 0.25 : 0;
      hasGoal = true;
    } else if (waypoints && waypoints.length > 0) {
      const wp = waypoints[wpIdxRef.current];
      tx = wp[0];
      ty = wp[1];
      tz = wp[2];
      hasGoal = pauseRef.current <= 0;
      if (pauseRef.current > 0) pauseRef.current -= dt;
    }

    const dx = tx - posRef.current.x;
    const dz = tz - posRef.current.z;
    const dist = Math.hypot(dx, dz);

    if (spaceAltitude > 0.25 && followRef) {
      posRef.current.lerp(new THREE.Vector3(tx, ty, tz), Math.min(1, dt * 3.5));
      yawRef.current = THREE.MathUtils.lerp(yawRef.current, Math.sin(t * 0.7) * 0.3, dt * 4);
      play(isSpeaking ? ["Wave", "Dance", "Jump", "Idle"] : ["Jump_Loop", "Jump", "Idle"]);
    } else if (waveRef.current > 0) {
      play(["Hello", "Wave", "Dance", "Idle"]);
    } else if (hasGoal && dist > 0.35) {
      const step = Math.min(dist, speed * dt);
      posRef.current.x += (dx / dist) * step;
      posRef.current.z += (dz / dist) * step;
      posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, ty, Math.min(1, dt * 8));
      const tgtYaw = Math.atan2(dx, dz);
      let diff = tgtYaw - yawRef.current;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      yawRef.current += diff * Math.min(1, dt * 8);
      play(dist > 4.0 ? ["Run", "Gallop", "Walk"] : ["Walk", "Run"]);
    } else {
      if (waypoints && waypoints.length > 0 && pauseRef.current <= 0) {
        pauseRef.current = 1.8 + (wpIdxRef.current % 3) * 0.8;
        wpIdxRef.current = (wpIdxRef.current + 1) % waypoints.length;
      }
      posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, ty, Math.min(1, dt * 8));
      play(isSpeaking ? ["Wave", "Hello", "Dance", "Idle"] : ["Idle"]);
    }

    grp.position.copy(posRef.current);
    grp.rotation.y = yawRef.current;
  });

  return (
    <group
      ref={rootRef}
      onClick={(e) => {
        e.stopPropagation();
        waveRef.current = 2.6;
        onClick?.();
      }}
    >
      <group ref={animRef} scale={normScale} position={[0, yOffset, 0]}>
        <primitive object={sceneObj} />
      </group>
      {labelTex && (
        <sprite position={[0, targetHeight + 0.45, 0]} scale={[1.15, 0.28, 1]}>
          <spriteMaterial map={labelTex} transparent depthWrite={false} />
        </sprite>
      )}
    </group>
  );
}
