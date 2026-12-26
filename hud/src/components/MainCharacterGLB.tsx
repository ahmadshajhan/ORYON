import { Suspense, useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { useGLTF } from "@react-three/drei";
import * as THREE from "three";
import { clone as skeletonClone } from "three/examples/jsm/utils/SkeletonUtils.js";
import type { AssistantState } from "../types";
import type { CharacterCommand, CppRigState } from "./OryonCharacter3D";
import { SPACE_BASE_Y } from "../scenes/worldLayout";

export interface WorldCollider {
  id: string;
  x: number;
  z: number;
  r: number;
}

export interface MainCharacterGLBProps {
  url?: string;
  assistantState: AssistantState;
  audioLevel: number;
  command: CharacterCommand | null;
  spaceAltitude: number;
  grabTarget: [number, number, number] | null;
  cppRigRef?: React.MutableRefObject<CppRigState | null>;
  heroPosRef?: React.MutableRefObject<THREE.Vector3>;
  colliders?: WorldCollider[];
  holdingTool?: boolean;
  swinging?: boolean;
  climbing?: boolean;
  fishing?: boolean;
  fishCaught?: boolean;
  carryingCoconut?: boolean;
  sitting?: boolean;
  sitTarget?: [number, number, number] | null;
  sitYaw?: number;
  observingMoon?: boolean;
  insideStation?: boolean;
  stationPos?: [number, number, number];
  waving?: boolean;
  wearingSantaHat?: boolean;
  hiddenInRocket?: boolean;
  onReachPortal?: (portal: string) => void;
  onClickCharacter?: () => void;
}

const DEFAULT_MAIN_URL = "/models/d3d/main_char.glb";
const PICKAXE_URL = "/models/d3d/pickaxe.glb";
const FISH_URL = "/models/d3d/quaternius_cc0-puffer-fish-1265.glb";

function HeldFishingRod({ fishCaught }: { fishCaught: boolean }) {
  const rodRef = useRef<THREE.Group>(null);
  const bobberRef = useRef<THREE.Mesh>(null);
  const lineRef = useRef<THREE.Mesh>(null);
  const fishRef = useRef<THREE.Group>(null);
  const gltf = useGLTF(FISH_URL);
  const { fishObj, fishScale } = useMemo(() => {
    const c = skeletonClone(gltf.scene);
    const box = new THREE.Box3().setFromObject(c);
    const sz = new THREE.Vector3();
    box.getSize(sz);
    const maxD = Math.max(sz.x, sz.y, sz.z);
    return { fishObj: c, fishScale: maxD > 0.001 ? 0.55 / maxD : 1 };
  }, [gltf.scene]);

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (rodRef.current) {
      rodRef.current.rotation.x = fishCaught ? -0.45 + Math.sin(t * 9) * 0.08 : 0.25 + Math.sin(t * 2.2) * 0.03;
    }
    if (bobberRef.current) {
      bobberRef.current.position.y = fishCaught ? -0.55 + Math.sin(t * 14) * 0.06 : -2.15 + Math.sin(t * 5.2) * 0.08;
    }
    if (lineRef.current) {
      const len = fishCaught ? 0.95 : 2.55;
      lineRef.current.scale.set(1, len, 1);
      lineRef.current.position.y = -len * 0.5 + 0.42;
    }
    if (fishRef.current) {
      fishRef.current.visible = fishCaught;
      fishRef.current.rotation.z = Math.sin(t * 16) * 0.35;
    }
  });

  return (
    <group ref={rodRef} position={[0.42, 0.98, 0.36]}>
      {/* Fishing pole */}
      <mesh position={[0, 0.35, 1.35]} rotation={[Math.PI * 0.42, 0, 0]} castShadow>
        <cylinderGeometry args={[0.015, 0.038, 3.0, 8]} />
        <meshStandardMaterial color="#78350F" roughness={0.78} />
      </mesh>
      {/* Reel */}
      <mesh position={[0, 0.02, 0.25]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[0.06, 0.06, 0.06, 12]} />
        <meshStandardMaterial color="#94A3B8" metalness={0.75} roughness={0.3} />
      </mesh>
      {/* Fishing line + bobber + caught fish */}
      <group position={[0, 0.72, 2.75]}>
        <mesh ref={lineRef} position={[0, -0.85, 0]}>
          <cylinderGeometry args={[0.008, 0.008, 1.0, 6]} />
          <meshBasicMaterial color="#E2E8F0" transparent opacity={0.85} />
        </mesh>
        <mesh ref={bobberRef} position={[0, -2.15, 0]}>
          <sphereGeometry args={[0.09, 10, 10]} />
          <meshStandardMaterial color="#EF4444" emissive="#B91C1C" emissiveIntensity={0.45} />
        </mesh>
        <group ref={fishRef} position={[0, -0.68, 0]} visible={false}>
          <group scale={fishScale}>
            <primitive object={fishObj} />
          </group>
        </group>
      </group>
    </group>
  );
}

function HeldCoconut() {
  return (
    <mesh position={[0.38, 0.92, 0.42]} castShadow>
      <sphereGeometry args={[0.19, 12, 12]} />
      <meshStandardMaterial color="#5C3A21" roughness={0.88} />
    </mesh>
  );
}

// Cozy Pixar-style plush Santa / Christmas Hat measured squarely onto main_char.glb's head dome (raw top z=1.35 -> scaled y=1.38)
function SantaHat({ movingRef, speaking }: { movingRef: React.MutableRefObject<boolean>; speaking: boolean }) {
  const pomRef = useRef<THREE.Mesh>(null);
  useFrame((state) => {
    if (!pomRef.current) return;
    const t = state.clock.getElapsedTime();
    const mv = movingRef.current;
    const bob = mv ? 0.045 : speaking ? 0.032 : 0.012;
    pomRef.current.position.y = 0.24 + Math.sin(t * (mv ? 10 : 3.2)) * bob;
    pomRef.current.position.x = 0.27 + Math.cos(t * (mv ? 8 : 2.5)) * (bob * 0.6);
  });

  return (
    <group position={[0.0, 1.29, -0.02]} rotation={[-0.14, 0, -0.09]}>
      {/* Fluffy white faux-fur brim hugging the yellow head dome */}
      <mesh position={[0, 0.02, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[1.15, 0.92, 0.85]} castShadow>
        <torusGeometry args={[0.295, 0.072, 12, 32]} />
        <meshStandardMaterial color="#F8FAFC" roughness={0.95} metalness={0.0} />
      </mesh>
      {/* Subtle fur puff spheres along the front brim for plush sculpted texture */}
      {Array.from({ length: 12 }).map((_, i) => {
        const a = (i / 12) * Math.PI * 2;
        return (
          <mesh key={i} position={[Math.cos(a) * 0.335, 0.022 + (i % 2) * 0.012, Math.sin(a) * 0.268]}>
            <sphereGeometry args={[0.068, 8, 8]} />
            <meshStandardMaterial color="#F1F5F9" roughness={0.96} />
          </mesh>
        );
      })}
      {/* Crimson velvet lower cone */}
      <mesh position={[0.01, 0.20, -0.02]} rotation={[0.08, 0, -0.18]} scale={[1.12, 1.0, 0.9]} castShadow>
        <coneGeometry args={[0.31, 0.42, 24]} />
        <meshStandardMaterial color="#B91C1C" roughness={0.78} metalness={0.02} />
      </mesh>
      {/* Soft drooping mid-bend segment curving over to the right side */}
      <mesh position={[0.13, 0.33, -0.04]} rotation={[0.15, 0, -1.05]} castShadow>
        <coneGeometry args={[0.16, 0.34, 18]} />
        <meshStandardMaterial color="#DC2626" roughness={0.76} metalness={0.02} />
      </mesh>
      {/* Curved tail sleeve */}
      <mesh position={[0.24, 0.29, -0.05]} rotation={[0.1, 0, -2.05]} castShadow>
        <coneGeometry args={[0.09, 0.18, 12]} />
        <meshStandardMaterial color="#DC2626" roughness={0.76} />
      </mesh>
      {/* Jiggling fluffy white pom-pom at tip */}
      <mesh ref={pomRef} position={[0.27, 0.24, -0.06]} castShadow>
        <sphereGeometry args={[0.092, 14, 14]} />
        <meshStandardMaterial color="#FFFFFF" roughness={0.96} emissive="#E2E8F0" emissiveIntensity={0.08} />
      </mesh>
    </group>
  );
}

function HeldPickaxe({ swinging }: { swinging: boolean }) {
  const gltf = useGLTF(PICKAXE_URL);
  const { obj, sc } = useMemo(() => {
    const c = gltf.scene.clone(true);
    c.traverse((m) => {
      if ((m as THREE.Mesh).isMesh) m.castShadow = true;
    });
    const box = new THREE.Box3().setFromObject(c);
    const sz = new THREE.Vector3();
    box.getSize(sz);
    const maxD = Math.max(sz.x, sz.y, sz.z);
    return { obj: c, sc: maxD > 0.01 ? 1.15 / maxD : 1 };
  }, [gltf.scene]);

  const pivotRef = useRef<THREE.Group>(null);
  useFrame((state) => {
    if (!pivotRef.current) return;
    const t = state.clock.getElapsedTime();
    if (swinging) {
      pivotRef.current.rotation.x = -0.3 + Math.sin(t * 11.0) * 1.15;
    } else {
      pivotRef.current.rotation.x = THREE.MathUtils.lerp(pivotRef.current.rotation.x, 0.25, 0.12);
    }
  });

  return (
    <group ref={pivotRef} position={[0.48, 0.96, 0.22]} rotation={[0.25, 0.1, -0.3]}>
      <group scale={sc}>
        <primitive object={obj} />
      </group>
    </group>
  );
}

export function MainCharacterGLB({
  url = DEFAULT_MAIN_URL,
  assistantState,
  audioLevel,
  command,
  spaceAltitude,
  grabTarget,
  cppRigRef,
  heroPosRef,
  colliders = [],
  holdingTool = false,
  swinging = false,
  climbing = false,
  fishing = false,
  fishCaught = false,
  carryingCoconut = false,
  sitting = false,
  sitTarget = null,
  sitYaw = 0,
  observingMoon = false,
  insideStation = false,
  stationPos,
  waving = false,
  wearingSantaHat = true,
  hiddenInRocket = false,
  onReachPortal,
  onClickCharacter,
}: MainCharacterGLBProps) {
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
    const sc = size.y > 0.01 ? 1.82 / size.y : 1;
    return { sceneObj: cloned, normScale: sc, yOffset: -box.min.y * sc };
  }, [gltf.scene]);

  const rootRef = useRef<THREE.Group>(null);
  const bodyRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const ringMatRef = useRef<THREE.MeshBasicMaterial>(null);

  const posRef = useRef(new THREE.Vector3(0, 0.05, 6.8));
  const yawRef = useRef(0);
  const strideRef = useRef(0);
  const lastCmdIdRef = useRef(0);
  const arrivedFiredRef = useRef(false);
  const movingRef = useRef(false);

  useEffect(() => {
    if (command && command.id !== lastCmdIdRef.current) {
      lastCmdIdRef.current = command.id;
      arrivedFiredRef.current = false;
    }
  }, [command]);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = state.clock.getElapsedTime();
    const root = rootRef.current;
    if (!root) return;

    root.visible = !hiddenInRocket;
    if (hiddenInRocket) {
      if (heroPosRef) heroPosRef.current.set(23.8, spaceAltitude * SPACE_BASE_Y, -3.8);
      return;
    }

    const isSpeaking = assistantState === "SPEAKING";
    const isUserSpeaking = assistantState === "LISTENING" || assistantState === "FOLLOW_UP";
    const isThinking = assistantState === "THINKING";
    const rig = cppRigRef?.current;

    let moving = false;
    let speed = 0;

    if (insideStation && stationPos) {
      // Smoothly position inside the Orbital Space Station interior with gentle zero-G float when standing!
      const zeroGBob = !sitting && !observingMoon ? Math.sin(t * 1.45) * 0.14 : 0;
      posRef.current.x = THREE.MathUtils.lerp(posRef.current.x, stationPos[0], Math.min(1, dt * 8));
      posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, stationPos[1] + zeroGBob, Math.min(1, dt * 8));
      posRef.current.z = THREE.MathUtils.lerp(posRef.current.z, stationPos[2], Math.min(1, dt * 8));
      const wantYaw = observingMoon ? Math.PI : sitting ? sitYaw : 0;
      let diff = wantYaw - yawRef.current;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      yawRef.current += diff * Math.min(1, dt * 6);
    } else if (grabTarget) {
      posRef.current.lerp(new THREE.Vector3(...grabTarget), Math.min(1, dt * 12));
      moving = true;
      speed = 3.2;
    } else if (sitting && sitTarget) {
      const dx = sitTarget[0] - posRef.current.x;
      const dz = sitTarget[2] - posRef.current.z;
      const dist = Math.hypot(dx, dz);
      if (dist > 0.25) {
        moving = true;
        speed = 3.2;
        const step = Math.min(dist, speed * dt);
        posRef.current.x += (dx / dist) * step;
        posRef.current.z += (dz / dist) * step;
        posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, 0.05, dt * 8);
        const tgtYaw = Math.atan2(dx, dz);
        let diff = tgtYaw - yawRef.current;
        while (diff > Math.PI) diff -= Math.PI * 2;
        while (diff < -Math.PI) diff += Math.PI * 2;
        yawRef.current += diff * Math.min(1, dt * 10);
      } else {
        posRef.current.x = THREE.MathUtils.lerp(posRef.current.x, sitTarget[0], dt * 10);
        posRef.current.z = THREE.MathUtils.lerp(posRef.current.z, sitTarget[2], dt * 10);
        posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, sitTarget[1], dt * 8);
        let diff = sitYaw - yawRef.current;
        while (diff > Math.PI) diff -= Math.PI * 2;
        while (diff < -Math.PI) diff += Math.PI * 2;
        yawRef.current += diff * Math.min(1, dt * 8);
      }
    } else if (command) {
      const dx = command.target[0] - posRef.current.x;
      const dz = command.target[2] - posRef.current.z;
      const dist = Math.hypot(dx, dz);
      if (dist > 0.22) {
        moving = true;
        speed = command.action === "run" ? 5.2 : 2.8;
        const step = Math.min(dist, speed * dt);
        posRef.current.x += (dx / dist) * step;
        posRef.current.z += (dz / dist) * step;
        posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, command.target[1], dt * 8);
        const tgtYaw = Math.atan2(dx, dz);
        let diff = tgtYaw - yawRef.current;
        while (diff > Math.PI) diff -= Math.PI * 2;
        while (diff < -Math.PI) diff += Math.PI * 2;
        yawRef.current += diff * Math.min(1, dt * 10);
      } else {
        posRef.current.y = THREE.MathUtils.lerp(posRef.current.y, command.target[1], dt * 8);
        if (!arrivedFiredRef.current && command.portal && command.portal !== "center") {
          arrivedFiredRef.current = true;
          onReachPortal?.(command.portal);
        }
        if (fishing) {
          // Face east (+X) out toward the crystal lake!
          yawRef.current = THREE.MathUtils.lerp(yawRef.current, Math.PI * 0.5, dt * 6);
        } else if (observingMoon) {
          yawRef.current = THREE.MathUtils.lerp(yawRef.current, Math.PI, dt * 6);
        } else if (!swinging && !climbing) {
          yawRef.current = THREE.MathUtils.lerp(yawRef.current, 0, dt * 3.5);
        }
      }
    }

    // REAL SOLID COLLISION RESOLUTION — stops & slides around buildings, trees, palms, rocks, cars & lake!
    if (!grabTarget && !climbing && !fishing && !sitting && !insideStation && spaceAltitude < 0.35 && colliders.length > 0) {
      const heroR = 0.55;
      for (let pass = 0; pass < 2; pass++) {
        for (const c of colliders) {
          if (c.id === "hero_palm" && climbing) continue;
          const dx = posRef.current.x - c.x;
          const dz = posRef.current.z - c.z;
          const d = Math.hypot(dx, dz);
          const minD = c.r + heroR;
          if (d < minD) {
            if (d < 0.0001) {
              posRef.current.z += minD;
            } else {
              const push = minD - d;
              posRef.current.x += (dx / d) * push;
              posRef.current.z += (dz / d) * push;
            }
          }
        }
      }
      // Keep inside the valley floor
      const distOrigin = Math.hypot(posRef.current.x, posRef.current.z);
      if (distOrigin > 58) {
        posRef.current.x *= 58 / distOrigin;
        posRef.current.z *= 58 / distOrigin;
      }
    }

    root.position.copy(posRef.current);
    root.rotation.y = yawRef.current;
    movingRef.current = moving || swinging || climbing;
    if (heroPosRef) heroPosRef.current.copy(posRef.current);

    if (bodyRef.current) {
      if (climbing) {
        bodyRef.current.position.y = Math.sin(t * 10.0) * 0.08;
        bodyRef.current.rotation.z = Math.sin(t * 10.0) * 0.14;
        bodyRef.current.rotation.x = 0.22;
      } else if (observingMoon) {
        // Lean forward gently peering right through the brass telescope eyepiece toward the Moon!
        bodyRef.current.position.y = Math.sin(t * 1.8) * 0.025;
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, 0.18, dt * 6);
        bodyRef.current.rotation.z = THREE.MathUtils.lerp(bodyRef.current.rotation.z, Math.sin(t * 1.2) * 0.03, dt * 6);
      } else if (sitting && !moving) {
        // Relaxed seated posture right on the chair cushion!
        bodyRef.current.position.y = Math.sin(t * 1.9) * 0.015;
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, -0.08, dt * 8);
        bodyRef.current.rotation.z = THREE.MathUtils.lerp(bodyRef.current.rotation.z, isSpeaking ? Math.sin(t * 5.0) * 0.04 : 0, dt * 6);
      } else if (fishing) {
        bodyRef.current.position.y = Math.sin(t * 2.0) * 0.02;
        bodyRef.current.rotation.x = fishCaught ? -0.14 + Math.sin(t * 8) * 0.06 : 0.08;
        bodyRef.current.rotation.z = Math.sin(t * 1.4) * 0.03;
      } else if (swinging) {
        bodyRef.current.rotation.x = Math.max(0, Math.sin(t * 11.0)) * 0.34;
        bodyRef.current.position.y = Math.abs(Math.sin(t * 11.0)) * 0.04;
      } else if (moving) {
        strideRef.current += dt * speed * 3.2;
        bodyRef.current.position.y = Math.abs(Math.sin(strideRef.current)) * 0.11;
        bodyRef.current.rotation.z = Math.sin(strideRef.current) * 0.065;
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, speed > 3.5 ? 0.18 : 0.08, dt * 8);
      } else if (waving) {
        bodyRef.current.position.y = Math.abs(Math.sin(t * 4.5)) * 0.05;
        bodyRef.current.rotation.z = Math.sin(t * 8.0) * 0.14;
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, 0, dt * 6);
      } else {
        const talkBounce = isSpeaking ? Math.abs(Math.sin(t * 10.5)) * (0.04 + audioLevel * 0.06) : 0;
        const lookTilt = rig ? rig.head_roll * 0.5 : isThinking ? Math.sin(t * 2.2) * 0.06 : 0;
        const headNod = isSpeaking ? Math.sin(t * 8.2) * (0.03 + audioLevel * 0.05) : isUserSpeaking ? 0.06 : 0;
        bodyRef.current.position.y = Math.sin(t * 2.2) * 0.025 + talkBounce;
        bodyRef.current.rotation.x = THREE.MathUtils.lerp(bodyRef.current.rotation.x, headNod, dt * 10);
        bodyRef.current.rotation.z = THREE.MathUtils.lerp(bodyRef.current.rotation.z, lookTilt, dt * 8);
        const breath = 1.0 + Math.sin(t * 2.1) * 0.012 + (isSpeaking ? audioLevel * 0.025 : 0);
        bodyRef.current.scale.set(1, breath, 1);
      }
    }

    if (ringRef.current && ringMatRef.current) {
      const col = isUserSpeaking ? "#34D399" : isThinking ? "#FBBF24" : isSpeaking ? "#22D3EE" : fishing ? "#38BDF8" : swinging ? "#F59E0B" : "#38BDF8";
      ringMatRef.current.color.set(col);
      ringMatRef.current.opacity = isUserSpeaking || isThinking || isSpeaking || swinging || fishing ? 0.78 : 0.30;
      const sc = 1.0 + (isSpeaking ? audioLevel * 0.28 : 0.0) + Math.sin(t * 2.8) * 0.04;
      ringRef.current.scale.set(sc, sc, 1);
    }
  });

  return (
    <group
      ref={rootRef}
      onClick={(e) => {
        e.stopPropagation();
        onClickCharacter?.();
      }}
    >
      <group ref={bodyRef}>
        <group scale={normScale} position={[0, yOffset, 0]}>
          <primitive object={sceneObj} />
        </group>
        {wearingSantaHat && (
          <SantaHat movingRef={movingRef} speaking={assistantState === "SPEAKING"} />
        )}
        {holdingTool && !fishing && !climbing && (
          <Suspense fallback={null}>
            <HeldPickaxe swinging={swinging} />
          </Suspense>
        )}
        {fishing && (
          <Suspense fallback={null}>
            <HeldFishingRod fishCaught={fishCaught} />
          </Suspense>
        )}
        {carryingCoconut && <HeldCoconut />}
      </group>
      <mesh ref={ringRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]}>
        <ringGeometry args={[0.62, 0.74, 48]} />
        <meshBasicMaterial ref={ringMatRef} color="#38BDF8" transparent opacity={0.3} depthWrite={false} />
      </mesh>
    </group>
  );
}

useGLTF.preload(DEFAULT_MAIN_URL);
useGLTF.preload(PICKAXE_URL);
useGLTF.preload(FISH_URL);
