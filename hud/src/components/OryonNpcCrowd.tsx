import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { useAnimations, useGLTF } from "@react-three/drei";
import * as THREE from "three";
import { clone as skeletonClone } from "three/examples/jsm/utils/SkeletonUtils.js";

const AVATAR_URL = "/models/oryon_avatar.glb";

interface NpcSpec {
  id: string;
  name: string;
  accent: string;
  jacket: string;
  hair: string;
  pants: string;
  waypoints: [number, number, number][];
  speed: number;
  startIdx: number;
}

const NPC_SPECS: NpcSpec[] = [
  {
    id: "maya",
    name: "MAYA",
    accent: "#34D399",
    jacket: "#0F766E",
    hair: "#3B2314",
    pants: "#1E293B",
    waypoints: [
      [-4.2, 0, 2.8],
      [-5.2, 0, -0.4],
      [-2.8, 0, -2.0],
      [-2.4, 0, 3.6],
    ],
    speed: 1.55,
    startIdx: 0,
  },
  {
    id: "arjun",
    name: "ARJUN",
    accent: "#FBBF24",
    jacket: "#B45309",
    hair: "#120D0A",
    pants: "#1F2937",
    waypoints: [
      [4.5, 0, 2.2],
      [4.8, 0, -0.8],
      [3.1, 0, -2.1],
      [3.2, 0, 4.1],
    ],
    speed: 1.45,
    startIdx: 2,
  },
  {
    id: "zara",
    name: "ZARA",
    accent: "#38BDF8",
    jacket: "#0284C7",
    hair: "#2D1810",
    pants: "#18181B",
    waypoints: [
      [-1.8, 0, 4.8],
      [1.8, 0, 5.2],
      [2.6, 0, 2.6],
      [-1.6, 0, 2.4],
    ],
    speed: 1.38,
    startIdx: 1,
  },
];

function makeNameTag(name: string, color: string): THREE.CanvasTexture {
  const cvs = document.createElement("canvas");
  cvs.width = 160;
  cvs.height = 44;
  const ctx = cvs.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 160, 44);
    ctx.fillStyle = "rgba(4, 10, 22, 0.72)";
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.roundRect(12, 6, 136, 32, 16);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#F1F5F9";
    ctx.font = "bold 16px Orbitron, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(name, 80, 23);
  }
  const tex = new THREE.CanvasTexture(cvs);
  tex.needsUpdate = true;
  return tex;
}

function SingleCitizen({
  spec,
  heroPosRef,
  onGreet,
}: {
  spec: NpcSpec;
  heroPosRef?: React.MutableRefObject<THREE.Vector3>;
  onGreet?: (name: string) => void;
}) {
  const gltf = useGLTF(AVATAR_URL);
  const cloned = useMemo(() => {
    const sc = skeletonClone(gltf.scene);
    // Apply distinct cloned materials per citizen so they look unique with zero extra GLB bytes!
    sc.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const m = obj as THREE.Mesh;
        m.castShadow = true;
        m.receiveShadow = true;
        const orig = m.material as THREE.MeshStandardMaterial;
        if (orig && orig.clone) {
          const clonedMat = orig.clone();
          if (orig.name === "Jacket_Slate") clonedMat.color.set(spec.jacket);
          else if (orig.name === "Hair_Dark") clonedMat.color.set(spec.hair);
          else if (orig.name === "Trousers_Dark") clonedMat.color.set(spec.pants);
          else if (orig.name === "Emblem_Cyan") {
            clonedMat.color.set(spec.accent);
            clonedMat.emissive.set(spec.accent);
          }
          m.material = clonedMat;
        }
      }
    });
    return sc;
  }, [gltf.scene, spec.jacket, spec.hair, spec.pants, spec.accent]);

  const groupRef = useRef<THREE.Group>(null);
  const animRef = useRef<THREE.Group>(null);
  const { actions } = useAnimations(gltf.animations, animRef);

  const wpIdxRef = useRef(spec.startIdx);
  const posRef = useRef(new THREE.Vector3(...spec.waypoints[spec.startIdx]));
  const yawRef = useRef(0);
  const pauseRef = useRef(0.5);
  const waveRef = useRef(0);
  const curAnimRef = useRef("");

  const tagTex = useMemo(() => makeNameTag(spec.name, spec.accent), [spec.name, spec.accent]);
  useEffect(() => () => tagTex.dispose(), [tagTex]);

  const setAnim = (name: string) => {
    const next = actions?.[name] ?? actions?.["Idle"];
    if (!next || curAnimRef.current === name) return;
    const prev = actions?.[curAnimRef.current];
    if (prev && prev !== next) prev.fadeOut(0.25);
    next.reset().fadeIn(0.25).play();
    curAnimRef.current = name;
  };

  useEffect(() => {
    setAnim("Idle");
  }, [actions]);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.05);
    const grp = groupRef.current;
    if (!grp) return;

    if (waveRef.current > 0) waveRef.current = Math.max(0, waveRef.current - dt);

    // Friendly wave when hero (ORYON) walks close!
    const hero = heroPosRef?.current;
    if (hero && hero.distanceTo(posRef.current) < 2.25) {
      const dxH = hero.x - posRef.current.x;
      const dzH = hero.z - posRef.current.z;
      const tgtYaw = Math.atan2(dxH, dzH);
      let d = tgtYaw - yawRef.current;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      yawRef.current += d * Math.min(1, dt * 8);
      setAnim("Wave");
      grp.position.copy(posRef.current);
      grp.rotation.y = yawRef.current;
      return;
    }

    if (waveRef.current > 0) {
      setAnim("Wave");
    } else if (pauseRef.current > 0) {
      pauseRef.current -= dt;
      setAnim("Idle");
    } else {
      const wp = spec.waypoints[wpIdxRef.current];
      const dx = wp[0] - posRef.current.x;
      const dz = wp[2] - posRef.current.z;
      const dist = Math.hypot(dx, dz);
      if (dist < 0.16) {
        pauseRef.current = 1.6 + (wpIdxRef.current % 3) * 0.9;
        wpIdxRef.current = (wpIdxRef.current + 1) % spec.waypoints.length;
        setAnim("Idle");
      } else {
        const step = Math.min(dist, spec.speed * dt);
        posRef.current.x += (dx / dist) * step;
        posRef.current.z += (dz / dist) * step;
        const tgtYaw = Math.atan2(dx, dz);
        let d = tgtYaw - yawRef.current;
        while (d > Math.PI) d -= Math.PI * 2;
        while (d < -Math.PI) d += Math.PI * 2;
        yawRef.current += d * Math.min(1, dt * 8);
        setAnim("Walk");
      }
    }

    grp.position.copy(posRef.current);
    grp.rotation.y = yawRef.current;
  });

  return (
    <group
      ref={groupRef}
      scale={0.96}
      onClick={(e) => {
        e.stopPropagation();
        waveRef.current = 2.6;
        onGreet?.(spec.name);
      }}
    >
      <group ref={animRef}>
        <primitive object={cloned} />
      </group>
      <sprite position={[0, 2.02, 0]} scale={[0.92, 0.25, 1]}>
        <spriteMaterial map={tagTex} transparent depthWrite={false} />
      </sprite>
    </group>
  );
}

export function OryonNpcCrowd({
  heroPosRef,
  onGreet,
}: {
  heroPosRef?: React.MutableRefObject<THREE.Vector3>;
  onGreet?: (name: string) => void;
}) {
  return (
    <group>
      {NPC_SPECS.map((spec) => (
        <SingleCitizen key={spec.id} spec={spec} heroPosRef={heroPosRef} onGreet={onGreet} />
      ))}
    </group>
  );
}
