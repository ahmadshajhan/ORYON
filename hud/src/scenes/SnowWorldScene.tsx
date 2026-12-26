import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Environment, Stars, useGLTF } from "@react-three/drei";
import * as THREE from "three";
import { clone as skeletonClone } from "three/examples/jsm/utils/SkeletonUtils.js";
import { MainCharacterGLB, type WorldCollider } from "../components/MainCharacterGLB";
import { D3dAnimatedActor } from "../components/D3dAnimatedActor";
import {
  CourtyardFurnitureAndEquipment,
  FallenLeaves,
  HERO_CHAIR_SIT_POS,
  HERO_CHAIR_YAW,
  InteractiveVehicles,
  OrbitalSpaceStation,
  STATION_DOCK_POS,
  STATION_HERO_CHAIR,
  STATION_HERO_STAND,
  STATION_HERO_TELESCOPE,
} from "../components/WorldPropsAndStation";
import {
  BARN_POS,
  CLIMB_PALM_POS,
  CLOUD_DECK_Y,
  COCONUT_BASKET_POS,
  COCONUT_PALM_SPOTS,
  EARTH_ORBIT_CENTER,
  EARTH_ORBIT_RADIUS,
  EAST_FARM_POS,
  FISHING_SPOT,
  GIANT_MUSH_LEFT_POS,
  GIANT_MUSH_RIGHT_POS,
  LAKE_CENTER,
  LAKE_RADIUS,
  OPEN_BARN_POS,
  ROCKET_PAD_POS,
  ROCKS_LEFT_POS,
  ROCKS_RIGHT_POS,
  SILO_POS,
  SMALL_BARN_POS,
  SPACE_BASE_Y,
  WEST_FARM_POS,
  WINDMILL_POS,
  WORLD_FOOTPRINTS,
} from "./worldLayout";
import type { CharacterCommand, CppRigState } from "../components/OryonCharacter3D";
import type { AssistantState, RenderQuality } from "../types";
import type { ThemePalette } from "../theme";

export type TimeOfDayMode = "day" | "sunset" | "night" | "auto";
export type WeatherMode = "snow" | "rain" | "clear";

const WINDMILL_URL = "/models/d3d/quaternius_cc0-tower-windmill-1426.glb";
const BARN_URL = "/models/d3d/quaternius_cc0-barn-666.glb";
const SILO_URL = "/models/d3d/quaternius_cc0-silo-house-1341.glb";
const XMAS_TREE_URL = "/models/d3d/the_iop-christmas-tree-2994.glb";
const STAR_URL = "/models/d3d/markczsk-star-5431.glb";
const ROCKS_URL = "/models/d3d/legendsvr-rocks-303.glb";
const GIANT_MUSH_URL = "/models/d3d/plaggy_cc0-mushroom-559.glb";
const COCONUT_PALM_URL = "/models/d3d/coconut_palm.glb";
const WHEAT_URL = "/models/d3d/quaternius_cc0-wheat-1478.glb";
const LILYPAD_URL = "/models/d3d/quaternius_cc0-lilypad-1147.glb";
const FROG_URL = "/models/d3d/quaternius_cc0-frog-1060.glb";
const CHICK_URL = "/models/d3d/quaternius_cc0-chick-816.glb";
const OPEN_BARN_URL = "/models/d3d/quaternius_cc0-open-barn-1193.glb";
const SMALL_BARN_URL = "/models/d3d/quaternius_cc0-small-barn-1346.glb";
const FISH_URL = "/models/d3d/quaternius_cc0-puffer-fish-1265.glb";

export interface RlHudStats {
  score: number;
  orbs: number;
  goal: string;
}

export interface SnowWorldSceneProps {
  palette: ThemePalette;
  assistantState: AssistantState;
  audioLevel: number;
  quality: RenderQuality;
  reduceMotion: boolean;
  characterCommand: CharacterCommand | null;
  spaceAltitude: number;
  onSpaceAltitudeChange: (alt: number) => void;
  grabTarget: [number, number, number] | null;
  cppRigRef?: React.MutableRefObject<CppRigState | null>;
  doorOpen?: boolean;
  timeOfDay?: TimeOfDayMode;
  weather?: WeatherMode;
  poseOverride?: "auto" | "sit" | "wave";
  rlMode?: boolean;
  spawnedAssetUrl?: string | null;
  worldTask?: {
    id: number;
    mode: WorldTaskMode;
    planet?: PlanetId;
    autoReturn?: boolean;
    targetObj?: { id: string; x: number; z: number; r: number };
  } | null;
  onRlStats?: (stats: RlHudStats) => void;
  onStationViewChange?: (inStation: boolean) => void;
  onObservingMoonChange?: (observing: boolean) => void;
  onToggleDoor?: () => void;
  onActivatePortal: (portal: string) => void;
}

const BAR_URL = "/models/d3d/steampunk_bar.glb";
const ROCKET_URL = "/models/d3d/rocket_ship.glb";
const TREE_URL = "/models/d3d/blendertimer-tree-11.glb";
const WILLOW_URL = "/models/d3d/quaternius_cc0-willow-tree-1483.glb";
const BUSH_URL = "/models/d3d/quaternius_cc0-bush-765.glb";
const GRASS_URL = "/models/d3d/quaternius_cc0-grass-1070.glb";
const FLOWER_URL = "/models/d3d/blendertimer-flower-12.glb";
const LOG_URL = "/models/d3d/blendertimer-log-14.glb";
const PICKAXE_URL = "/models/d3d/pickaxe.glb";
const POTION_URL = "/models/d3d/pixellabs-potion-3620.glb";

export type WorldTaskMode =
  | "none"
  | "dig"
  | "plant"
  | "climb"
  | "drop_coconuts"
  | "pick_coconuts"
  | "fish"
  | "sit_chair"
  | "stand_up"
  | "drive_car"
  | "space_station"
  | "observe_moon"
  | "stop_and_return"
  | "goto_object"
  | "rocket_trip"
  | "rocket_land";
export type PlanetId = "earth" | "moon" | "mars" | "saturn";

const PLANET_DEFS: Record<PlanetId, { pos: [number, number, number]; r: number; color: string; emissive: string; ring?: boolean; label: string }> = {
  earth: { pos: [-19.5, SPACE_BASE_Y + 12.0, -34.0], r: 3.0, color: "#2563EB", emissive: "#1D4ED8", label: "EARTH ORBIT" },
  moon: { pos: [6.8, SPACE_BASE_Y + 5.8, -26.5], r: 2.35, color: "#E2E8F0", emissive: "#64748B", label: "MOON" },
  mars: { pos: [22.0, SPACE_BASE_Y + 5.2, -36.0], r: 2.8, color: "#DC2626", emissive: "#991B1B", label: "MARS" },
  saturn: { pos: [-24.0, SPACE_BASE_Y + 6.0, -35.0], r: 3.2, color: "#F59E0B", emissive: "#B45309", ring: true, label: "SATURN" },
};

const GARDEN_PLOTS: [number, number, number][] = [
  [-11.8, 0.03, 3.6],
  [-13.4, 0.03, 4.8],
  [-11.6, 0.03, 6.2],
  [-13.2, 0.03, 7.6],
];
const TOOL_RACK_POS: [number, number, number] = [-10.4, 0.0, 4.6];

// Derived directly from single-source-of-truth worldLayout.ts (validated 0 overlaps!)
const EXCLUSIONS: [number, number, number][] = [
  [0, 7.0, 11.5],      // Grand Central Plaza
  [0, -1.5, 6.2],      // Entrance Avenue
  [7.6, 4.6, 2.2],     // Coconut Basket
  ...WORLD_FOOTPRINTS.map((f): [number, number, number] => [
    f.x,
    f.z,
    f.kind === "building" ? f.r + 2.4 : f.kind === "farm" ? f.r + 1.8 : f.kind === "water" ? f.r + 1.8 : f.r + 1.2,
  ]),
];

// Single-source-of-truth solid colliders so character never walks through objects!
const STATIC_COLLIDERS: WorldCollider[] = WORLD_FOOTPRINTS.filter((f) => f.kind !== "farm").map((f) => ({
  id: f.id === "palm_0" ? "hero_palm" : f.id,
  x: f.x,
  z: f.z,
  r: f.kind === "palm" ? 0.72 : f.kind === "water" ? 4.1 : f.r,
}));

function isClear(x: number, z: number, pad = 0): boolean {
  for (const [ex, ez, er] of EXCLUSIONS) {
    if (Math.hypot(x - ex, z - ez) < er + pad) return false;
  }
  return true;
}

function hash01(s: number): number {
  let x = (s ^ 61) ^ (s >>> 16);
  x = Math.imul(x, 9);
  x ^= x >>> 4;
  x = Math.imul(x, 0x27d4eb2d);
  x ^= x >>> 15;
  return (x >>> 0) / 4294967296;
}

const RL_ORB_SPOTS: [number, number, number][] = [
  [0.0, 0.85, 11.2],
  [5.2, 0.85, 8.8],
  [-5.2, 0.85, 8.8],
  [0.0, 0.85, 2.2],
  [10.8, 0.85, 2.2],
  [-10.8, 0.85, 2.2],
  [0.0, 0.85, -2.8],
  [16.0, 0.95, 5.0],
];

const RL_PATROL_ROUTE: { id: string; target: [number, number, number] }[] = [
  { id: "steampunk_bar", target: [0.0, 0.05, -2.0] },
  { id: "lake", target: [11.2, 0.05, 7.2] },
  { id: "rocket", target: [19.8, 0.05, -2.2] },
  { id: "center", target: [0.0, 0.05, 11.0] },
  { id: "youtube", target: [-16.5, 0.05, -4.0] },
  { id: "home", target: [0.0, 0.05, 6.8] },
];

const PORTAL_BADGES: { id: string; label: string; pos: [number, number, number]; accent: string }[] = [
  { id: "automation", label: "STEAMPUNK BAR HQ", pos: [0.0, 12.6, -14.5], accent: "#F59E0B" },
  { id: "youtube", label: "YOUTUBE", pos: [-27.0, 13.0, -11.0], accent: "#F87171" },
  { id: "mail", label: "MAIL HUB", pos: [31.0, 13.5, -12.0], accent: "#38BDF8" },
  { id: "whatsapp", label: "WHATSAPP", pos: [-22.0, 9.2, 12.0], accent: "#34D399" },
  { id: "games", label: "GAMES", pos: [28.0, 8.8, 13.0], accent: "#FBBF24" },
  { id: "space", label: "ROCKET PAD", pos: [23.8, 9.8, -3.8], accent: "#22D3EE" },
  { id: "fish", label: "LAKE · കുളം", pos: [15.6, 4.2, 7.2], accent: "#38BDF8" },
  { id: "sit_chair", label: "SEATING", pos: [-3.8, 1.85, 6.6], accent: "#34D399" },
];

function makeBadgeTex(text: string, color: string): THREE.CanvasTexture {
  const cvs = document.createElement("canvas");
  cvs.width = 280;
  cvs.height = 60;
  const ctx = cvs.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 280, 60);
    ctx.fillStyle = "rgba(4, 10, 22, 0.88)";
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.roundRect(10, 8, 260, 44, 22);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#F8FAFC";
    ctx.font = "bold 18px Orbitron, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, 140, 31);
  }
  const tex = new THREE.CanvasTexture(cvs);
  tex.needsUpdate = true;
  return tex;
}

function makeSkyTexture(mode: "day" | "sunset" | "night"): THREE.CanvasTexture {
  const cvs = document.createElement("canvas");
  cvs.width = 64;
  cvs.height = 512;
  const ctx = cvs.getContext("2d");
  if (ctx) {
    const g = ctx.createLinearGradient(0, 0, 0, 512);
    if (mode === "day") {
      g.addColorStop(0.0, "#1E4E8C");
      g.addColorStop(0.45, "#5B9BD5");
      g.addColorStop(0.75, "#A8D4F2");
      g.addColorStop(1.0, "#D8ECFA");
    } else if (mode === "sunset") {
      g.addColorStop(0.0, "#0F172A");
      g.addColorStop(0.40, "#1E3A5F");
      g.addColorStop(0.68, "#EA580C");
      g.addColorStop(0.88, "#FBBF24");
      g.addColorStop(1.0, "#FDE68A");
    } else {
      g.addColorStop(0.0, "#030712");
      g.addColorStop(0.45, "#0B1936");
      g.addColorStop(0.78, "#163554");
      g.addColorStop(1.0, "#1F4B66");
    }
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 64, 512);
  }
  const tex = new THREE.CanvasTexture(cvs);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function SkyDome({ mode, spaceAltitude }: { mode: "day" | "sunset" | "night"; spaceAltitude: number }) {
  const texDay = useMemo(() => makeSkyTexture("day"), []);
  const texSunset = useMemo(() => makeSkyTexture("sunset"), []);
  const texNight = useMemo(() => makeSkyTexture("night"), []);
  useEffect(() => () => {
    texDay.dispose();
    texSunset.dispose();
    texNight.dispose();
  }, [texDay, texSunset, texNight]);

  // Smooth atmosphere fade: daylight blue (0.0) -> stratosphere cobalt (0.4) -> pitch-black cosmos (0.85+)
  const atmOpacity = Math.max(0, 1.0 - Math.max(0, (spaceAltitude - 0.12) / 0.65));
  if (atmOpacity <= 0.01) return null;
  const activeTex = mode === "day" ? texDay : mode === "sunset" ? texSunset : texNight;
  return (
    <mesh position={[0, spaceAltitude * 28, 0]}>
      <sphereGeometry args={[210, 28, 20]} />
      <meshBasicMaterial map={activeTex} side={THREE.BackSide} depthWrite={false} fog={false} transparent opacity={atmOpacity} />
    </mesh>
  );
}

function OrbitalEarth() {
  const earthRef = useRef<THREE.Mesh>(null);
  const earthTex = useMemo(() => {
    const cvs = document.createElement("canvas");
    cvs.width = 512;
    cvs.height = 256;
    const ctx = cvs.getContext("2d");
    if (ctx) {
      const grad = ctx.createLinearGradient(0, 0, 0, 256);
      grad.addColorStop(0.0, "#1E40AF");
      grad.addColorStop(0.5, "#0284C7");
      grad.addColorStop(1.0, "#1E3A8A");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 512, 256);
      ctx.fillStyle = "#16A34A";
      const blobs = [
        [95, 92, 48, 28], [130, 148, 28, 36], [240, 82, 54, 24],
        [270, 140, 34, 42], [358, 96, 62, 32], [410, 176, 30, 18],
      ];
      for (const [cx, cy, rx, ry] of blobs) {
        ctx.beginPath();
        ctx.ellipse(cx, cy, rx, ry, 0.2, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.fillStyle = "rgba(241, 245, 249, 0.85)";
      ctx.fillRect(0, 0, 512, 18);
      ctx.fillRect(0, 238, 512, 18);
      ctx.fillStyle = "rgba(255, 255, 255, 0.35)";
      for (let i = 0; i < 24; i++) {
        ctx.beginPath();
        ctx.ellipse(hash01(i * 13) * 512, 25 + hash01(i * 17) * 206, 22 + hash01(i * 19) * 32, 8 + hash01(i * 23) * 10, 0, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    const tex = new THREE.CanvasTexture(cvs);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }, []);
  useEffect(() => () => earthTex.dispose(), [earthTex]);

  useFrame((state) => {
    if (earthRef.current) earthRef.current.rotation.y = state.clock.getElapsedTime() * 0.025;
  });

  return (
    <group position={EARTH_ORBIT_CENTER}>
      <mesh ref={earthRef}>
        <sphereGeometry args={[EARTH_ORBIT_RADIUS, 48, 36]} />
        <meshStandardMaterial map={earthTex} roughness={0.62} metalness={0.08} emissive="#0C4A6E" emissiveIntensity={0.28} />
      </mesh>
      {/* Glowing cyan upper-atmosphere horizon limb */}
      <mesh>
        <sphereGeometry args={[EARTH_ORBIT_RADIUS * 1.035, 36, 24]} />
        <meshBasicMaterial color="#38BDF8" transparent opacity={0.18} side={THREE.BackSide} depthWrite={false} />
      </mesh>
    </group>
  );
}

function MountainRing({ mode }: { mode: "day" | "sunset" | "night" }) {
  const peaks = useMemo(() => {
    const arr: { x: number; z: number; r: number; h: number; c: string }[] = [];
    for (let i = 0; i < 28; i++) {
      const a = (i / 28) * Math.PI * 2;
      const dist = 76 + hash01(i * 17 + 3) * 18;
      const r = 18 + hash01(i * 23 + 7) * 14;
      const h = 24 + hash01(i * 31 + 11) * 26;
      arr.push({
        x: Math.cos(a) * dist,
        z: Math.sin(a) * dist,
        r,
        h,
        c: i % 2 === 0 ? "#1D3B31" : "#224438",
      });
    }
    return arr;
  }, []);

  return (
    <group>
      {peaks.map((p, i) => (
        <mesh key={i} position={[p.x, p.h * 0.44 - 2.0, p.z]}>
          <coneGeometry args={[p.r, p.h, 7]} />
          <meshStandardMaterial
            color={mode === "night" ? "#10242A" : mode === "sunset" ? "#473930" : p.c}
            roughness={0.94}
          />
        </mesh>
      ))}
    </group>
  );
}

function PortalSign({ label, pos, accent, onClick }: { label: string; pos: [number, number, number]; accent: string; onClick: () => void }) {
  const tex = useMemo(() => makeBadgeTex(label, accent), [label, accent]);
  useEffect(() => () => tex.dispose(), [tex]);
  const sc: [number, number, number] = label === "SEATING" ? [1.75, 0.38, 1] : [2.45, 0.52, 1];
  return (
    <sprite position={pos} scale={sc} onClick={(e) => { e.stopPropagation(); onClick(); }}>
      <spriteMaterial map={tex} transparent depthWrite={false} />
    </sprite>
  );
}

function GroundedGLB({
  url,
  position,
  rotationY = 0,
  targetSize,
  axis = "height",
  hideSandBase = false,
  onClick,
}: {
  url: string;
  position: [number, number, number];
  rotationY?: number;
  targetSize?: number;
  axis?: "height" | "maxXZ";
  hideSandBase?: boolean;
  onClick?: () => void;
}) {
  const gltf = useGLTF(url);
  const { obj, sc, offset } = useMemo(() => {
    const c = skeletonClone(gltf.scene);
    c.traverse((m) => {
      if ((m as THREE.Mesh).isMesh) {
        const mesh = m as THREE.Mesh;
        const matName = Array.isArray(mesh.material)
          ? mesh.material.map((mm) => mm.name).join(",")
          : mesh.material?.name || "";
        if (hideSandBase && (mesh.name === "Cube002" || mesh.name === "Cube.002" || matName.includes("Material.002"))) {
          mesh.visible = false;
          return;
        }
        mesh.castShadow = true;
        mesh.receiveShadow = true;
      }
    });
    const box = new THREE.Box3();
    c.traverse((m) => {
      if ((m as THREE.Mesh).isMesh && m.visible) {
        box.expandByObject(m);
      }
    });
    if (box.isEmpty()) box.setFromObject(c);
    const sz = new THREE.Vector3();
    const ctr = new THREE.Vector3();
    box.getSize(sz);
    box.getCenter(ctr);
    let s = 1;
    if (targetSize) {
      const cur = axis === "height" ? sz.y : Math.max(sz.x, sz.z);
      if (cur > 0.001) s = targetSize / cur;
    }
    return { obj: c, sc: s, offset: [-ctr.x, -box.min.y, -ctr.z] as [number, number, number] };
  }, [gltf.scene, targetSize, axis, hideSandBase]);

  return (
    <group
      position={position}
      rotation={[0, rotationY, 0]}
      onClick={(e) => {
        if (onClick) {
          e.stopPropagation();
          onClick();
        }
      }}
    >
      <group scale={sc}>
        <group position={offset}>
          <primitive object={obj} />
        </group>
      </group>
    </group>
  );
}

// Dense, lush, non-overlapping forest built from REAL D:\3d trees, willows, bushes, grass, mushrooms, flowers & logs!
function EnchantedForest() {
  const items = useMemo(() => {
    const trees: { x: number; z: number; h: number; r: number; willow: boolean }[] = [];
    const bushes: { x: number; z: number; h: number; r: number }[] = [];
    const props: { x: number; z: number; h: number; r: number; kind: "grass" | "mush" | "flower" | "log" }[] = [];

    // 44 real trees encircling the entire village in 2 lush depth rings
    for (let i = 0; i < 120 && trees.length < 44; i++) {
      const ang = hash01(i * 19 + 3) * Math.PI * 2;
      const rad = 16.5 + hash01(i * 23 + 7) * 34.0;
      const x = Math.cos(ang) * rad;
      const z = Math.sin(ang) * rad - 2.0;
      if (Math.abs(x) < 10.5 && z > -2 && z < 34) continue; // Keep camera & Steampunk Bar sightline 100% unobstructed!
      if (!isClear(x, z, 2.6)) continue;
      if (trees.some((t) => Math.hypot(t.x - x, t.z - z) < 4.6)) continue;
      trees.push({ x, z, h: 6.2 + hash01(i * 31) * 5.2, r: hash01(i * 37) * Math.PI * 2, willow: i % 3 === 0 });
    }

    // 28 lush forest bushes bordering the clearing & clear paths
    for (let i = 0; i < 90 && bushes.length < 28; i++) {
      const ang = hash01(i * 41 + 9) * Math.PI * 2;
      const rad = 12.2 + hash01(i * 43 + 1) * 20.0;
      const x = Math.cos(ang) * rad;
      const z = Math.sin(ang) * rad + 2.0;
      if (Math.abs(x) < 9.5 && z > -4 && z < 26) continue;
      if (!isClear(x, z, 1.1)) continue;
      bushes.push({ x, z, h: 1.15 + hash01(i * 47) * 0.85, r: hash01(i * 53) * Math.PI * 2 });
    }

    // Grass tufts, glowing mushrooms, flowers & fallen logs
    for (let i = 0; i < 70 && props.length < 36; i++) {
      const ang = hash01(i * 59 + 5) * Math.PI * 2;
      const rad = 11.4 + hash01(i * 61 + 2) * 16.0;
      const x = Math.cos(ang) * rad;
      const z = Math.sin(ang) * rad + 3.0;
      if (Math.abs(x) < 8.5 && z > -6 && z < 20) continue;
      if (!isClear(x, z, 0.5)) continue;
      const pick = i % 4;
      const kind = pick === 0 ? "grass" : pick === 1 ? "mush" : pick === 2 ? "flower" : "log";
      props.push({
        x,
        z,
        h: kind === "grass" ? 0.65 : kind === "mush" ? 0.55 : kind === "flower" ? 0.62 : 0.72,
        r: hash01(i * 67) * Math.PI * 2,
        kind,
      });
    }
    return { trees, bushes, props };
  }, []);

  return (
    <group>
      {items.trees.map((t, i) => (
        <GroundedGLB
          key={`t-${i}`}
          url={t.willow ? WILLOW_URL : TREE_URL}
          position={[t.x, 0, t.z]}
          rotationY={t.r}
          targetSize={t.h}
        />
      ))}
      {items.bushes.map((b, i) => (
        <GroundedGLB key={`b-${i}`} url={BUSH_URL} position={[b.x, 0, b.z]} rotationY={b.r} targetSize={b.h} />
      ))}
      {items.props.map((p, i) => (
        <GroundedGLB
          key={`p-${i}`}
          url={p.kind === "grass" ? GRASS_URL : p.kind === "mush" ? FLOWER_URL : p.kind === "flower" ? FLOWER_URL : LOG_URL}
          position={[p.x, 0, p.z]}
          rotationY={p.r}
          targetSize={p.kind === "mush" ? 0.55 : p.h}
        />
      ))}
    </group>
  );
}

function FlowingLakeAndStream({
  isNight,
  caughtFishCount,
  onClickLake,
}: {
  isNight: boolean;
  caughtFishCount: number;
  onClickLake: () => void;
}) {
  const rippleRef = useRef<THREE.Mesh[]>([]);
  const fishRef = useRef<THREE.Group>(null);
  const fish2Ref = useRef<THREE.Group>(null);
  const leapFishRef = useRef<THREE.Group>(null);
  const foamRef = useRef<THREE.Mesh>(null);
  const waterTex = useMemo(() => {
    const cvs = document.createElement("canvas");
    cvs.width = 256;
    cvs.height = 256;
    const ctx = cvs.getContext("2d");
    if (ctx) {
      ctx.fillStyle = "#0284C7";
      ctx.fillRect(0, 0, 256, 256);
      for (let i = 0; i < 48; i++) {
        ctx.strokeStyle = `rgba(186, 230, 253, ${0.22 + (i % 4) * 0.1})`;
        ctx.lineWidth = 3;
        const y = (i * 256) / 48;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.bezierCurveTo(64, y + 12, 192, y - 12, 256, y);
        ctx.stroke();
      }
    }
    const tex = new THREE.CanvasTexture(cvs);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 3);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }, []);
  useEffect(() => () => waterTex.dispose(), [waterTex]);

  const [lx0, lz0] = LAKE_CENTER;

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    waterTex.offset.y = (t * 0.22) % 1;
    waterTex.offset.x = Math.sin(t * 0.4) * 0.06;
    rippleRef.current.forEach((m, i) => {
      if (!m) return;
      const ph = (t * 0.58 + i * 0.25) % 1.0;
      const sc = 0.55 + ph * 2.5;
      m.scale.set(sc, sc, 1);
      (m.material as THREE.MeshBasicMaterial).opacity = (1.0 - ph) * 0.55;
    });
    if (fishRef.current) {
      const a = t * 0.72;
      fishRef.current.position.set(lx0 + 0.6 + Math.cos(a) * 2.2, 0.12 + Math.sin(t * 3.0) * 0.03, lz0 + Math.sin(a) * 2.1);
      fishRef.current.rotation.y = -a + Math.PI;
    }
    if (fish2Ref.current) {
      const a2 = -t * 0.55 + 1.8;
      fish2Ref.current.position.set(lx0 + 0.9 + Math.cos(a2) * 3.0, 0.10 + Math.cos(t * 2.6) * 0.03, lz0 + Math.sin(a2) * 2.6);
      fish2Ref.current.rotation.y = -a2;
    }
    if (leapFishRef.current) {
      const cyc = (t * 0.35) % 1.0;
      if (cyc < 0.28) {
        const u = cyc / 0.28;
        leapFishRef.current.visible = true;
        leapFishRef.current.position.set(lx0 + 1.2 + (u - 0.5) * 1.8, 0.05 + Math.sin(u * Math.PI) * 1.35, lz0 - 0.6);
        leapFishRef.current.rotation.z = (0.5 - u) * 1.4;
      } else {
        leapFishRef.current.visible = false;
      }
    }
    if (foamRef.current) {
      const s = 0.9 + Math.sin(t * 8.0) * 0.16;
      foamRef.current.scale.set(s, s, 1);
    }
  });

  return (
    <group onClick={(e) => { e.stopPropagation(); onClickLake(); }}>
      {/* Prominent Crystal Emerald-Azure Lake RIGHT in the scenic foreground-right! */}
      <mesh position={[lx0, 0.03, lz0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <circleGeometry args={[LAKE_RADIUS, 56]} />
        <meshStandardMaterial map={waterTex} color={isNight ? "#0E7490" : "#38BDF8"} roughness={0.10} metalness={0.38} transparent opacity={0.94} />
      </mesh>
      {/* Glowing Deep Water Inner Basin */}
      <mesh position={[lx0 + 0.5, 0.02, lz0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[LAKE_RADIUS * 0.62, 40]} />
        <meshBasicMaterial color={isNight ? "#083344" : "#0369A1"} transparent opacity={0.55} />
      </mesh>
      {/* Smooth Stone Bank Rim */}
      <mesh position={[lx0, 0.08, lz0]} rotation={[Math.PI / 2, 0, 0]} castShadow receiveShadow>
        <torusGeometry args={[LAKE_RADIUS + 0.08, 0.34, 12, 56]} />
        <meshStandardMaterial color="#64748B" roughness={0.85} />
      </mesh>
      {/* Decorative River Boulders lining the lake bank */}
      {[
        [lx0 + 5.1, 0.28, lz0 + 1.8, 0.62],
        [lx0 + 4.4, 0.22, lz0 - 2.9, 0.55],
        [lx0 + 0.2, 0.24, lz0 + 5.2, 0.58],
        [lx0 - 2.9, 0.22, lz0 + 4.3, 0.50],
      ].map(([rx, ry, rz, rs], i) => (
        <mesh key={`lrock-${i}`} position={[rx, ry, rz]} scale={[1.2, 0.72, 1.0]} castShadow>
          <dodecahedronGeometry args={[rs, 0]} />
          <meshStandardMaterial color="#475569" roughness={0.9} />
        </mesh>
      ))}
      {/* Winding Upper Stream Channel flowing from the back forest down into the lake */}
      <mesh position={[16.2, 0.026, -1.6]} rotation={[-Math.PI / 2, 0, 0.06]} receiveShadow>
        <planeGeometry args={[3.2, 9.5]} />
        <meshStandardMaterial map={waterTex} color={isNight ? "#0E7490" : "#38BDF8"} roughness={0.12} metalness={0.35} transparent opacity={0.92} />
      </mesh>
      <mesh position={[17.8, 0.024, -10.5]} rotation={[-Math.PI / 2, 0, -0.34]} receiveShadow>
        <planeGeometry args={[3.0, 10.5]} />
        <meshStandardMaterial map={waterTex} color={isNight ? "#0E7490" : "#38BDF8"} roughness={0.12} metalness={0.35} transparent opacity={0.90} />
      </mesh>
      {/* Waterfall Cascade & Foam Splash entering the north side of the lake */}
      <mesh position={[16.5, 0.85, 1.9]} rotation={[0.35, 0, 0]}>
        <boxGeometry args={[2.2, 1.8, 0.22]} />
        <meshStandardMaterial map={waterTex} color="#BAE6FD" emissive="#38BDF8" emissiveIntensity={0.3} transparent opacity={0.86} />
      </mesh>
      <mesh ref={foamRef} position={[16.5, 0.07, 2.5]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.35, 1.15, 24]} />
        <meshBasicMaterial color="#E0F2FE" transparent opacity={0.72} depthWrite={false} />
      </mesh>
      {/* Arched Wooden Footbridge crossing the Stream */}
      <mesh position={[16.0, 0.30, -0.5]} rotation={[0, 0.06, 0]} castShadow receiveShadow>
        <boxGeometry args={[4.4, 0.16, 2.0]} />
        <meshStandardMaterial color="#78350F" roughness={0.82} />
      </mesh>
      {/* Wooden Fishing Pier extending RIGHT over the Crystal Lake + Posts + Warm Lanterns! */}
      <group position={[11.6, 0.24, lz0]}>
        <mesh castShadow receiveShadow>
          <boxGeometry args={[4.2, 0.14, 2.2]} />
          <meshStandardMaterial color="#92400E" roughness={0.80} />
        </mesh>
        {[-1.7, 1.7].map((px) =>
          [-0.9, 0.9].map((pz) => (
            <mesh key={`pp-${px}-${pz}`} position={[px, -0.1, pz]} castShadow>
              <cylinderGeometry args={[0.09, 0.11, 1.4, 8]} />
              <meshStandardMaterial color="#451A03" roughness={0.9} />
            </mesh>
          ))
        )}
        {/* Two Glowing Dock Lanterns */}
        {[-0.9, 0.9].map((lz, i) => (
          <group key={`lan-${i}`} position={[1.7, 0.72, lz]}>
            <mesh>
              <boxGeometry args={[0.24, 0.32, 0.24]} />
              <meshStandardMaterial color="#FEF08A" emissive="#F59E0B" emissiveIntensity={isNight ? 3.2 : 1.5} />
            </mesh>
            {isNight && <pointLight intensity={8} distance={9} color="#FDE68A" />}
          </group>
        ))}
        {/* Wooden Fish Bucket on the Pier showing caught fish! */}
        <group position={[1.0, 0.22, -0.62]}>
          <mesh castShadow>
            <cylinderGeometry args={[0.28, 0.22, 0.42, 12]} />
            <meshStandardMaterial color="#5C3A21" roughness={0.85} />
          </mesh>
          {caughtFishCount > 0 && (
            <mesh position={[0, 0.22, 0]}>
              <sphereGeometry args={[0.15, 10, 10]} />
              <meshStandardMaterial color="#38BDF8" emissive="#0284C7" emissiveIntensity={0.4} />
            </mesh>
          )}
        </group>
      </group>
      {/* Cattail Reeds along the lakeside */}
      {[
        [lx0 + 4.8, lz0 + 0.2],
        [lx0 + 4.5, lz0 + 0.8],
        [lx0 - 1.2, lz0 + 5.0],
        [lx0 - 0.8, lz0 + 5.2],
        [lx0 + 2.8, lz0 - 4.4],
        [lx0 + 3.2, lz0 - 4.2],
      ].map(([rx, rz], i) => (
        <group key={`reed-${i}`} position={[rx, 0, rz]}>
          <mesh position={[0, 0.6, 0]}>
            <cylinderGeometry args={[0.025, 0.035, 1.2, 6]} />
            <meshStandardMaterial color="#166534" roughness={0.85} />
          </mesh>
          <mesh position={[0, 1.15, 0]}>
            <cylinderGeometry args={[0.055, 0.055, 0.28, 8]} />
            <meshStandardMaterial color="#78350F" roughness={0.9} />
          </mesh>
        </group>
      ))}
      {/* Animated Expanding Ripples */}
      {[0, 1, 2, 3].map((i) => (
        <mesh
          key={`rip-${i}`}
          ref={(el) => { if (el) rippleRef.current[i] = el; }}
          position={[lx0 + ((i % 2) * 2 - 1) * 1.4, 0.06, lz0 + (i < 2 ? -1.1 : 1.3)]}
          rotation={[-Math.PI / 2, 0, 0]}
        >
          <ringGeometry args={[0.42, 0.54, 32]} />
          <meshBasicMaterial color="#E0F2FE" transparent opacity={0.45} depthWrite={false} />
        </mesh>
      ))}
      {/* Real Floating Lilypads + Swimming Fish + Leaping Fish + Shoreline Frog! */}
      <Suspense fallback={null}>
        {[
          [lx0 - 1.2, 0.08, lz0 - 2.3],
          [lx0 + 2.4, 0.08, lz0 - 1.5],
          [lx0 + 1.8, 0.08, lz0 + 2.5],
          [lx0 - 0.6, 0.08, lz0 + 3.1],
          [lx0 + 3.2, 0.08, lz0 + 0.6],
          [16.2, 0.08, -2.5],
          [16.8, 0.08, -7.8],
        ].map(([lx, ly, lz], i) => (
          <GroundedGLB key={`lp-${i}`} url={LILYPAD_URL} position={[lx, ly, lz]} rotationY={i * 1.1} targetSize={1.05} axis="maxXZ" />
        ))}
        <group ref={fishRef} position={[lx0 + 2.8, 0.12, lz0]}>
          <GroundedGLB url={FISH_URL} position={[0, 0, 0]} targetSize={0.55} />
        </group>
        <group ref={fish2Ref} position={[lx0 - 1.5, 0.10, lz0 + 1.5]}>
          <GroundedGLB url={FISH_URL} position={[0, 0, 0]} targetSize={0.45} />
        </group>
        <group ref={leapFishRef} position={[lx0 + 1.2, 0.1, lz0 - 0.6]} visible={false}>
          <GroundedGLB url={FISH_URL} position={[0, 0, 0]} targetSize={0.52} />
        </group>
        <D3dAnimatedActor
          url={FROG_URL}
          targetHeight={0.56}
          waypoints={[[lx0 - 4.2, 0.08, lz0 + 3.2], [lx0 - 3.6, 0.08, lz0 + 4.4], [lx0 - 2.6, 0.08, lz0 + 4.0]]}
          speed={1.05}
        />
      </Suspense>
    </group>
  );
}

interface CoconutState {
  id: number;
  state: "hanging" | "falling" | "ground" | "basket";
  x: number;
  y: number;
  z: number;
  vy: number;
  vx: number;
  vz: number;
}

function CoconutSystem({
  coconuts,
  setCoconuts,
  onClickPalm,
}: {
  coconuts: CoconutState[];
  setCoconuts: React.Dispatch<React.SetStateAction<CoconutState[]>>;
  onClickPalm: () => void;
}) {
  const meshRefs = useRef<(THREE.Mesh | null)[]>([]);
  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.05);
    let dirty = false;
    const next = coconuts.map((c) => {
      if (c.state !== "falling") return c;
      dirty = true;
      const ny = c.y + c.vy * dt;
      const nvy = c.vy - 13.5 * dt;
      const nx = c.x + c.vx * dt;
      const nz = c.z + c.vz * dt;
      if (ny <= 0.22) {
        if (Math.abs(nvy) > 2.2) {
          return { ...c, x: nx, y: 0.22, z: nz, vy: -nvy * 0.34, vx: c.vx * 0.5, vz: c.vz * 0.5 };
        }
        return { ...c, x: nx, y: 0.22, z: nz, vy: 0, vx: 0, vz: 0, state: "ground" as const };
      }
      return { ...c, x: nx, y: ny, z: nz, vy: nvy };
    });
    if (dirty) setCoconuts(next);
    next.forEach((c, i) => {
      const m = meshRefs.current[i];
      if (!m) return;
      m.position.set(c.x, c.y, c.z);
    });
  });

  return (
    <group>
      {/* Wooden Coconut Basket near the plaza */}
      <group position={COCONUT_BASKET_POS} onClick={(e) => { e.stopPropagation(); onClickPalm(); }}>
        <mesh position={[0, 0.28, 0]} castShadow receiveShadow>
          <cylinderGeometry args={[0.68, 0.52, 0.56, 16]} />
          <meshStandardMaterial color="#8B5A2B" roughness={0.86} />
        </mesh>
        <mesh position={[0, 0.56, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.66, 0.05, 8, 24]} />
          <meshStandardMaterial color="#5C3A21" roughness={0.82} />
        </mesh>
      </group>
      {/* Real 3D Coconuts (hanging on palm, falling with gravity, resting on ground, or stacked in basket!) */}
      {coconuts.map((c, i) => (
        <mesh
          key={c.id}
          ref={(el) => { meshRefs.current[i] = el; }}
          position={[c.x, c.y, c.z]}
          castShadow
          onClick={(e) => { e.stopPropagation(); onClickPalm(); }}
        >
          <sphereGeometry args={[0.21, 12, 12]} />
          <meshStandardMaterial color={c.state === "basket" ? "#4A2C16" : "#5C3A21"} roughness={0.85} />
        </mesh>
      ))}
    </group>
  );
}

// Realistic ground snow drifts & roof snow caps when weather === "snow"
function SnowAccumulation({ visible }: { visible: boolean }) {
  const drifts = useMemo(() => {
    const out: { x: number; z: number; sx: number; sy: number; sz: number }[] = [];
    for (let i = 0; i < 42; i++) {
      const a = hash01(i * 19 + 5) * Math.PI * 2;
      const r = 10.5 + hash01(i * 29 + 3) * 32;
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r - 1.5;
      // Keep lake & farms dark/blue!
      if (Math.hypot(x - LAKE_CENTER[0], z - LAKE_CENTER[1]) < LAKE_RADIUS + 1.4) continue;
      if (Math.hypot(x + 23, z + 24.5) < 6.8 || Math.hypot(x - 27.5, z + 28) < 6.8) continue;
      out.push({
        x,
        z,
        sx: 1.8 + hash01(i * 31) * 2.8,
        sy: 0.10 + hash01(i * 37) * 0.14,
        sz: 1.6 + hash01(i * 41) * 2.4,
      });
    }
    return out;
  }, []);

  if (!visible) return null;
  return (
    <group>
      {/* Subtle Frosty Snow Patches & Drifts resting cleanly on the ground */}
      {drifts.map((d, i) => (
        <mesh key={`sd-${i}`} position={[d.x, -0.02, d.z]} scale={[d.sx, d.sy, d.sz]} receiveShadow>
          <sphereGeometry args={[1, 14, 8]} />
          <meshStandardMaterial color="#DCE8F5" roughness={0.94} />
        </mesh>
      ))}
      {/* Plaza Rim Snow Ring */}
      <mesh position={[0, 0.04, 7.0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <ringGeometry args={[9.75, 11.4, 64]} />
        <meshStandardMaterial color="#DCE8F5" roughness={0.95} transparent opacity={0.72} />
      </mesh>
      {/* Clean Flush Roof Snow Caps matched to zero-overlap worldLayout.ts */}
      {[
        { pos: [BARN_POS[0], 6.22, BARN_POS[2]] as [number, number, number], sz: [7.0, 0.28, 6.2] as [number, number, number], rot: -0.65 },
        { pos: [OPEN_BARN_POS[0], 4.65, OPEN_BARN_POS[2]] as [number, number, number], sz: [5.6, 0.26, 5.0] as [number, number, number], rot: 0.5 },
        { pos: [SMALL_BARN_POS[0], 4.18, SMALL_BARN_POS[2]] as [number, number, number], sz: [5.0, 0.24, 4.6] as [number, number, number], rot: -0.35 },
      ].map((rc, i) => (
        <mesh key={`rc-${i}`} position={rc.pos} rotation={[0, rc.rot, 0]} castShadow receiveShadow>
          <boxGeometry args={rc.sz} />
          <meshStandardMaterial color="#E2EDF7" roughness={0.94} />
        </mesh>
      ))}
      {/* Silo Dome Snow Cap flush atop cylinder */}
      <mesh position={[SILO_POS[0], 8.8, SILO_POS[2]]}>
        <sphereGeometry args={[2.3, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.5]} />
        <meshStandardMaterial color="#E2EDF7" roughness={0.94} />
      </mesh>
      {/* Streetlight Lamp Snow Hats */}
      {[[-5.2, 0.2], [5.2, 0.2], [-8.8, 12.0], [8.8, 12.0]].map(([lx, lz], i) => (
        <mesh key={`slcap-${i}`} position={[lx, 4.42, lz]}>
          <sphereGeometry args={[0.26, 10, 8, 0, Math.PI * 2, 0, Math.PI * 0.5]} />
          <meshStandardMaterial color="#F1F5F9" roughness={0.92} />
        </mesh>
      ))}
    </group>
  );
}

function BackRidgeFarms() {
  const farmPatches: { x: number; z: number }[] = [
    { x: WEST_FARM_POS[0], z: WEST_FARM_POS[1] },
    { x: EAST_FARM_POS[0], z: EAST_FARM_POS[1] },
  ];
  return (
    <group>
      {farmPatches.map((fp, pi) => (
        <group key={`farm-${pi}`} position={[fp.x, 0, fp.z]}>
          {/* Dark Plowed Soil Field */}
          <mesh position={[0, 0.05, 0]} receiveShadow>
            <boxGeometry args={[10.5, 0.10, 7.6]} />
            <meshStandardMaterial color="#3E2723" roughness={0.95} />
          </mesh>
          {/* Wooden Perimeter Fence Posts & Rails */}
          {[-5.3, 5.3].map((fx, i) => (
            <mesh key={`fp-${i}`} position={[fx, 0.55, 0]} castShadow>
              <boxGeometry args={[0.14, 0.9, 7.8]} />
              <meshStandardMaterial color="#6D4C41" roughness={0.85} />
            </mesh>
          ))}
          {[-3.85, 3.85].map((fz, i) => (
            <mesh key={`fr-${i}`} position={[0, 0.55, fz]} castShadow>
              <boxGeometry args={[10.6, 0.9, 0.14]} />
              <meshStandardMaterial color="#6D4C41" roughness={0.85} />
            </mesh>
          ))}
          {/* Lush Rows of Real Golden Wheat Crops */}
          <Suspense fallback={null}>
            {[-3.2, -1.1, 1.1, 3.2].map((wx, xi) =>
              [-2.0, 0.0, 2.0].map((wz, zi) => (
                <GroundedGLB
                  key={`w-${pi}-${xi}-${zi}`}
                  url={WHEAT_URL}
                  position={[wx, 0.1, wz]}
                  rotationY={(xi + zi) * 0.6}
                  targetSize={1.35}
                />
              ))
            )}
          </Suspense>
        </group>
      ))}
      <Suspense fallback={null}>
        <GroundedGLB url={OPEN_BARN_URL} position={OPEN_BARN_POS} rotationY={0.5} targetSize={6.5} />
        <GroundedGLB url={SMALL_BARN_URL} position={SMALL_BARN_POS} rotationY={-0.35} targetSize={6.0} />
        <D3dAnimatedActor url={CHICK_URL} targetHeight={0.52} waypoints={[[-20.5, 0.1, -22.5], [-24.5, 0.1, -22.5], [-22.5, 0.1, -26.5]]} speed={1.0} />
        <D3dAnimatedActor url={CHICK_URL} targetHeight={0.52} waypoints={[[25.5, 0.1, -26.0], [29.5, 0.1, -26.0], [27.5, 0.1, -29.5]]} speed={0.95} />
      </Suspense>
    </group>
  );
}

function WeatherParticles({ mode, quality }: { mode: WeatherMode; quality: RenderQuality }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const count = mode === "clear" ? 0 : quality === "ECO" ? 260 : quality === "BALANCED" ? 560 : 880;
  const seeds = useMemo(() => {
    const a = new Float32Array(Math.max(1, count) * 4);
    for (let i = 0; i < count; i++) {
      a[i * 4 + 0] = (hash01(i * 11 + 2) - 0.5) * 68;
      a[i * 4 + 1] = hash01(i * 13 + 7) * 32;
      a[i * 4 + 2] = (hash01(i * 17 + 9) - 0.5) * 68;
      a[i * 4 + 3] = 0.65 + hash01(i * 19 + 3) * 1.3;
    }
    return a;
  }, [count]);

  useFrame((state) => {
    if (!ref.current || count === 0) return;
    const t = state.clock.getElapsedTime();
    const isRain = mode === "rain";
    for (let i = 0; i < count; i++) {
      const spd = isRain ? 18.0 * seeds[i * 4 + 3] : 2.15 * seeds[i * 4 + 3];
      let y: number;
      let swayX: number;
      let swayZ: number;
      if (isRain) {
        y = (((seeds[i * 4 + 1] - t * spd) % 32) + 32) % 32;
        swayX = -1.4 * (t % 1);
        swayZ = 0;
      } else {
        // Falling snow travels 32m -> 0.04m, then rests visibly on the ground before recycling!
        const cycle = 38.0;
        const posInCycle = (((seeds[i * 4 + 1] + t * spd) % cycle) + cycle) % cycle;
        if (posInCycle < 32.0) {
          y = 32.0 - posInCycle;
          swayX = Math.sin(t * 0.9 + i) * 1.1;
          swayZ = Math.cos(t * 0.75 + i) * 0.9;
        } else {
          // Settled resting snowflake on ground/plaza!
          y = 0.045;
          swayX = Math.sin(i * 1.7) * 0.8;
          swayZ = Math.cos(i * 1.3) * 0.8;
        }
      }
      dummy.position.set(seeds[i * 4 + 0] + swayX, y, seeds[i * 4 + 2] + swayZ);
      if (isRain) {
        dummy.rotation.set(0, 0, 0.12);
        dummy.scale.set(0.02, 0.95, 0.02);
      } else {
        dummy.rotation.set(0, 0, 0);
        const s = y < 0.08 ? 0.12 + 0.05 * seeds[i * 4 + 3] : 0.09 + 0.06 * seeds[i * 4 + 3];
        dummy.scale.set(s, y < 0.08 ? s * 0.45 : s, s);
      }
      dummy.updateMatrix();
      ref.current.setMatrixAt(i, dummy.matrix);
    }
    ref.current.instanceMatrix.needsUpdate = true;
  });

  if (count === 0) return null;
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, count]}>
      {mode === "rain" ? <boxGeometry args={[1, 1, 1]} /> : <sphereGeometry args={[1, 6, 6]} />}
      <meshBasicMaterial color={mode === "rain" ? "#93C5FD" : "#F0F9FF"} transparent opacity={mode === "rain" ? 0.58 : 0.92} />
    </instancedMesh>
  );
}

function Fireflies({ count, color }: { count: number; color: string }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const seeds = useMemo(() => {
    const a = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) {
      a[i * 4 + 0] = (hash01(i * 11 + 1) - 0.5) * 46;
      a[i * 4 + 1] = 0.8 + hash01(i * 13 + 2) * 7.5;
      a[i * 4 + 2] = (hash01(i * 17 + 3) - 0.5) * 46;
      a[i * 4 + 3] = hash01(i * 19 + 4) * 6.28;
    }
    return a;
  }, [count]);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.getElapsedTime();
    for (let i = 0; i < count; i++) {
      const ph = seeds[i * 4 + 3];
      dummy.position.set(
        seeds[i * 4 + 0] + Math.sin(t * 0.45 + ph) * 1.4,
        seeds[i * 4 + 1] + Math.cos(t * 0.65 + ph) * 0.6,
        seeds[i * 4 + 2] + Math.cos(t * 0.4 + ph) * 1.4
      );
      const s = 0.055 + 0.03 * Math.sin(t * 3.0 + ph);
      dummy.scale.set(s, s, s);
      dummy.updateMatrix();
      ref.current.setMatrixAt(i, dummy.matrix);
    }
    ref.current.instanceMatrix.needsUpdate = true;
  });

  return (
    <instancedMesh ref={ref} args={[undefined, undefined, count]}>
      <sphereGeometry args={[1, 6, 6]} />
      <meshBasicMaterial color={color} transparent opacity={0.85} />
    </instancedMesh>
  );
}

function Clouds({ visible, tint }: { visible: boolean; tint: string }) {
  const grp = useRef<THREE.Group>(null);
  useFrame((state) => {
    if (grp.current && visible) grp.current.position.x = Math.sin(state.clock.getElapsedTime() * 0.035) * 12;
  });
  if (!visible) return null;
  return (
    <group ref={grp}>
      {[[-28, CLOUD_DECK_Y, -54, 4.8], [8, CLOUD_DECK_Y + 6, -64, 5.4], [34, CLOUD_DECK_Y - 2, -48, 4.2], [-14, CLOUD_DECK_Y + 2, -32, 3.8], [16, CLOUD_DECK_Y + 4, -22, 4.4]].map(([x, y, z, s], i) => (
        <group key={i} position={[x, y, z]} scale={[s * 2.5, s * 0.72, s]}>
          <mesh><sphereGeometry args={[1, 12, 8]} /><meshBasicMaterial color={tint} transparent opacity={0.78} /></mesh>
          <mesh position={[0.7, -0.1, 0]} scale={0.78}><sphereGeometry args={[1, 10, 8]} /><meshBasicMaterial color={tint} transparent opacity={0.72} /></mesh>
          <mesh position={[-0.68, -0.12, 0]} scale={0.72}><sphereGeometry args={[1, 10, 8]} /><meshBasicMaterial color={tint} transparent opacity={0.72} /></mesh>
        </group>
      ))}
    </group>
  );
}

function DirtParticles({ active, origin }: { active: boolean; origin: [number, number, number] }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  useFrame((state) => {
    if (!ref.current) return;
    ref.current.visible = active;
    if (!active) return;
    const t = state.clock.getElapsedTime();
    for (let i = 0; i < 16; i++) {
      const ph = ((t * 2.2 + i * 0.27) % 1.0);
      const a = (i / 16) * Math.PI * 2;
      dummy.position.set(
        origin[0] + Math.cos(a) * ph * 1.1,
        origin[1] + 0.35 + (ph * 1.3 - ph * ph * 1.8),
        origin[2] + Math.sin(a) * ph * 1.1
      );
      const s = 0.07 * (1.0 - ph * 0.5);
      dummy.scale.set(s, s, s);
      dummy.updateMatrix();
      ref.current.setMatrixAt(i, dummy.matrix);
    }
    ref.current.instanceMatrix.needsUpdate = true;
  });
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, 16]}>
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial color="#78350F" roughness={0.95} />
    </instancedMesh>
  );
}

function GrowingPlantedTree({ pos, kind, plantedAt }: { pos: [number, number, number]; kind: number; plantedAt: number }) {
  const grp = useRef<THREE.Group>(null);
  useFrame((state) => {
    if (!grp.current) return;
    const elapsed = state.clock.getElapsedTime() - plantedAt;
    const grow = Math.min(1.0, Math.max(0.06, elapsed / 3.2));
    grp.current.scale.setScalar(grow);
  });
  const url = kind % 3 === 0 ? TREE_URL : kind % 3 === 1 ? WILLOW_URL : FLOWER_URL;
  const targetH = kind % 3 === 2 ? 1.25 : 4.2;
  return (
    <group ref={grp} position={pos} scale={0.06}>
      <GroundedGLB url={url} position={[0, 0, 0]} targetSize={targetH} />
    </group>
  );
}

function SolarSystemPlanets({ targetPlanet }: { targetPlanet: PlanetId }) {
  const refs = useRef<Record<string, THREE.Group | null>>({});
  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    Object.values(refs.current).forEach((g, idx) => {
      if (g) g.rotation.y = t * (0.18 + idx * 0.05);
    });
  });
  return (
    <group>
      {(Object.entries(PLANET_DEFS) as [PlanetId, (typeof PLANET_DEFS)[PlanetId]][]).map(([id, def]) => (
        <group key={id} position={def.pos}>
          <group ref={(el) => { refs.current[id] = el; }}>
            <mesh>
              <sphereGeometry args={[def.r, 28, 24]} />
              <meshStandardMaterial color={def.color} emissive={def.emissive} emissiveIntensity={id === targetPlanet ? 0.65 : 0.35} roughness={0.55} />
            </mesh>
            {def.ring && (
              <mesh rotation={[1.25, 0.2, 0]}>
                <torusGeometry args={[def.r * 1.65, 0.38, 12, 64]} />
                <meshBasicMaterial color="#FDE68A" transparent opacity={0.78} />
              </mesh>
            )}
          </group>
          <PortalSign label={def.label} pos={[0, def.r + 1.4, 0]} accent={def.color} onClick={() => {}} />
        </group>
      ))}
    </group>
  );
}

function AnimatedRocket({
  rocketStage,
  targetPlanet,
  dockAtStation,
  onClick,
}: {
  rocketStage: "idle" | "to_pad" | "launch" | "orbit" | "docked" | "return";
  targetPlanet: PlanetId;
  dockAtStation: boolean;
  onClick: () => void;
}) {
  const ref = useRef<THREE.Group>(null);
  const flameRef = useRef<THREE.Mesh>(null);
  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = state.clock.getElapsedTime();
    if (!ref.current) return;
    const pl = PLANET_DEFS[targetPlanet];
    let tgt: [number, number, number] = [ROCKET_PAD_POS[0], 0.08, ROCKET_PAD_POS[2]];
    if (rocketStage === "docked" || (dockAtStation && (rocketStage === "launch" || rocketStage === "orbit"))) {
      tgt = [STATION_DOCK_POS[0] + 1.8, STATION_DOCK_POS[1] - 0.6 + Math.sin(t * 1.4) * 0.12, STATION_DOCK_POS[2]];
    } else if (rocketStage === "launch" || rocketStage === "orbit") {
      tgt = [pl.pos[0] + pl.r + 2.5, pl.pos[1] - 2.0 + Math.sin(t * 1.8) * 0.4, pl.pos[2] + 6.5];
    }
    ref.current.position.x = THREE.MathUtils.lerp(ref.current.position.x, tgt[0], dt * 1.6);
    ref.current.position.y = THREE.MathUtils.lerp(ref.current.position.y, tgt[1], dt * 1.6);
    ref.current.position.z = THREE.MathUtils.lerp(ref.current.position.z, tgt[2], dt * 1.6);
    if (flameRef.current) {
      flameRef.current.visible = rocketStage === "launch" || rocketStage === "orbit" || rocketStage === "return";
      flameRef.current.scale.set(1, (0.85 + Math.sin(t * 42) * 0.3) * 1.8, 1);
    }
  });
  return (
    <group ref={ref} position={[ROCKET_PAD_POS[0], 0.08, ROCKET_PAD_POS[2]]} onClick={(e) => { e.stopPropagation(); onClick(); }}>
      <Suspense fallback={null}>
        <GroundedGLB url={ROCKET_URL} position={[0, 0, 0]} targetSize={8.2} axis="height" />
      </Suspense>
      <mesh ref={flameRef} position={[0, -1.2, 0]} rotation={[Math.PI, 0, 0]} visible={false}>
        <coneGeometry args={[0.95, 3.4, 16]} />
        <meshBasicMaterial color="#F59E0B" transparent opacity={0.9} />
      </mesh>
    </group>
  );
}

function EnergyOrbs({ heroPosRef, onCollect }: { heroPosRef: React.MutableRefObject<THREE.Vector3>; onCollect: () => void }) {
  const refs = useRef<(THREE.Mesh | null)[]>([]);
  const respawn = useRef<number[]>(RL_ORB_SPOTS.map(() => 0));
  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = state.clock.getElapsedTime();
    const hp = heroPosRef.current;
    for (let i = 0; i < RL_ORB_SPOTS.length; i++) {
      const m = refs.current[i];
      if (!m) continue;
      if (respawn.current[i] > 0) {
        respawn.current[i] = Math.max(0, respawn.current[i] - dt);
        m.visible = false;
        continue;
      }
      m.visible = true;
      const [bx, by, bz] = RL_ORB_SPOTS[i];
      m.position.set(bx, by + Math.sin(t * 2.8 + i) * 0.16, bz);
      m.rotation.y = t * 1.9 + i;
      if (Math.hypot(hp.x - bx, hp.z - bz) < 1.1 && Math.abs(hp.y - by) < 1.8) {
        respawn.current[i] = 14.0;
        m.visible = false;
        onCollect();
      }
    }
  });
  return (
    <group>
      {RL_ORB_SPOTS.map((p, i) => (
        <mesh key={i} ref={(el) => { refs.current[i] = el; }} position={p}>
          <octahedronGeometry args={[0.24, 0]} />
          <meshStandardMaterial
            color={i % 2 === 0 ? "#22D3EE" : "#FBBF24"}
            emissive={i % 2 === 0 ? "#06B6D4" : "#F59E0B"}
            emissiveIntensity={2.8}
          />
        </mesh>
      ))}
    </group>
  );
}

export function SnowWorldScene({
  palette: _palette,
  assistantState,
  audioLevel,
  quality,
  reduceMotion,
  characterCommand,
  spaceAltitude,
  onSpaceAltitudeChange,
  grabTarget,
  cppRigRef,
  timeOfDay = "auto",
  weather = "snow",
  rlMode = false,
  spawnedAssetUrl = null,
  worldTask = null,
  onRlStats,
  onStationViewChange,
  onObservingMoonChange,
  onActivatePortal,
}: SnowWorldSceneProps) {
  const [autoPhase, setAutoPhase] = useState(0.50);
  const heroPosRef = useRef(new THREE.Vector3(0, 0.05, 6.8));
  const rlScoreRef = useRef(0);
  const rlOrbsRef = useRef(0);
  const rlIdxRef = useRef(0);
  const rlTimerRef = useRef(0);
  const [rlCmd, setRlCmd] = useState<CharacterCommand | null>(null);
  const rlCmdIdRef = useRef(9000);
  const isSpeaking = assistantState === "SPEAKING";

  // Interactive Pickaxe Digging, Tree Planting, Coconut Climbing, Fishing & Rocket State Machine
  const [holdingTool, setHoldingTool] = useState(false);
  const [swinging, setSwinging] = useState(false);
  const [climbing, setClimbing] = useState(false);
  const [fishing, setFishing] = useState(false);
  const [fishCaught, setFishCaught] = useState(false);
  const [caughtFishCount, setCaughtFishCount] = useState(0);
  const [carryingCoconut, setCarryingCoconut] = useState(false);
  const [sitting, setSitting] = useState(false);
  const [sitTarget, setSitTarget] = useState<[number, number, number] | null>(null);
  const [sitYaw, setSitYaw] = useState(HERO_CHAIR_YAW);
  const [insideStation, setInsideStation] = useState(false);
  const [observingMoon, setObservingMoon] = useState(false);
  const [stationPos, setStationPos] = useState<[number, number, number]>(STATION_HERO_STAND);
  const [carDriving, setCarDriving] = useState(false);
  const [waving, setWaving] = useState(false);
  const [plantedTrees, setPlantedTrees] = useState<{ idx: number; plantedAt: number }[]>([]);
  const [coconuts, setCoconuts] = useState<CoconutState[]>(() => [
    { id: 1, state: "hanging", x: CLIMB_PALM_POS[0] + 0.35, y: 7.55, z: CLIMB_PALM_POS[2] + 0.3, vy: 0, vx: 0, vz: 0 },
    { id: 2, state: "hanging", x: CLIMB_PALM_POS[0] - 0.38, y: 7.45, z: CLIMB_PALM_POS[2] + 0.15, vy: 0, vx: 0, vz: 0 },
    { id: 3, state: "hanging", x: CLIMB_PALM_POS[0] + 0.08, y: 7.62, z: CLIMB_PALM_POS[2] - 0.38, vy: 0, vx: 0, vz: 0 },
  ]);
  const [rocketStage, setRocketStage] = useState<"idle" | "to_pad" | "launch" | "orbit" | "docked" | "return">("idle");
  const [dockAtStation, setDockAtStation] = useState(false);
  const [targetPlanet, setTargetPlanet] = useState<PlanetId>("earth");
  const [taskCmd, setTaskCmd] = useState<CharacterCommand | null>(null);
  const taskClockRef = useRef(0);
  const pendingStationModeRef = useRef<"none" | "station" | "moon">("none");
  const taskStageRef = useRef<
    | "none"
    | "dig_go"
    | "dig_swing"
    | "plant_go"
    | "plant_dig"
    | "climb_go"
    | "climb_up"
    | "climb_top"
    | "climb_down"
    | "pick_go"
    | "pick_basket"
    | "fish_go"
    | "fish_wait"
    | "fish_reel"
    | "return_home"
    | "rocket_go"
    | "rocket_up"
    | "rocket_orbit"
    | "rocket_down"
  >("none");
  const lastTaskIdRef = useRef(0);
  const lastCharCmdIdRef = useRef(0);
  const dropCoconutsRef = useRef(false);
  const autoReturnRef = useRef(false);
  const simTimeRef = useRef(0);

  const clearAllTools = () => {
    setHoldingTool(false);
    setSwinging(false);
    setClimbing(false);
    setFishing(false);
    setFishCaught(false);
    setCarryingCoconut(false);
    setSitting(false);
    setSitTarget(null);
    setObservingMoon(false);
    onObservingMoonChange?.(false);
    setWaving(false);
  };

  const leaveStation = () => {
    setInsideStation(false);
    setDockAtStation(false);
    onStationViewChange?.(false);
    setObservingMoon(false);
    onObservingMoonChange?.(false);
  };

  // Whenever a direct navigation command arrives (pond/garden/wave/desk/center), cancel active tool/task cleanly!
  useEffect(() => {
    if (!characterCommand || characterCommand.id === lastCharCmdIdRef.current) return;
    lastCharCmdIdRef.current = characterCommand.id;
    clearAllTools();
    if (characterCommand.portal !== "space") {
      leaveStation();
      setCarDriving(false);
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
    }
    taskStageRef.current = "none";
    setTaskCmd(null);
    if (characterCommand.portal === "wave") {
      setWaving(true);
      window.setTimeout(() => setWaving(false), 3200);
    }
  }, [characterCommand]);

  useEffect(() => {
    if (!worldTask || worldTask.id === lastTaskIdRef.current) return;
    lastTaskIdRef.current = worldTask.id;
    taskClockRef.current = 0;
    clearAllTools();

    if (worldTask.mode === "stop_and_return" || worldTask.mode === "stand_up") {
      if (worldTask.mode === "stop_and_return") {
        leaveStation();
        setCarDriving(false);
        setRocketStage("idle");
        onSpaceAltitudeChange(0);
        taskStageRef.current = "return_home";
        setTaskCmd({ id: 7000 + worldTask.id, portal: "center", target: [0, 0.05, 6.8], action: "walk" });
      } else if (insideStation) {
        setStationPos(STATION_HERO_STAND);
      }
    } else if (worldTask.mode === "sit_chair") {
      if (insideStation) {
        setStationPos(STATION_HERO_CHAIR);
        setSitYaw(Math.PI * 0.25);
        setSitting(true);
      } else {
        setRocketStage("idle");
        onSpaceAltitudeChange(0);
        setSitTarget(HERO_CHAIR_SIT_POS);
        setSitYaw(HERO_CHAIR_YAW);
        setSitting(true);
      }
    } else if (worldTask.mode === "drive_car") {
      leaveStation();
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
      setCarDriving((v) => !v);
    } else if (worldTask.mode === "space_station" || worldTask.mode === "observe_moon") {
      const wantMoon = worldTask.mode === "observe_moon";
      setTargetPlanet("moon");
      setDockAtStation(true);
      autoReturnRef.current = false;
      if (insideStation || spaceAltitude > 0.45) {
        // Already in space! Move cleanly inside the Space Station right to the Telescope or Command Deck
        setRocketStage("docked");
        setInsideStation(true);
        onStationViewChange?.(true);
        onSpaceAltitudeChange(1.0);
        setStationPos(wantMoon ? STATION_HERO_TELESCOPE : STATION_HERO_STAND);
        setObservingMoon(wantMoon);
        onObservingMoonChange?.(wantMoon);
        taskStageRef.current = "none";
      } else {
        // On Earth: visibly run to rocket, board it, launch into orbit, dock at Space Station, step inside!
        pendingStationModeRef.current = wantMoon ? "moon" : "station";
        setRocketStage("to_pad");
        taskStageRef.current = "rocket_go";
        setTaskCmd({
          id: 7000 + worldTask.id,
          portal: "rocket_pad",
          target: [ROCKET_PAD_POS[0] - 2.2, 0.05, ROCKET_PAD_POS[2] + 1.4],
          action: "run",
        });
      }
    } else if (worldTask.mode === "dig") {
      leaveStation();
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
      setHoldingTool(true);
      taskStageRef.current = "dig_go";
      setTaskCmd({ id: 7000 + worldTask.id, portal: "dig", target: GARDEN_PLOTS[0], action: "run" });
    } else if (worldTask.mode === "plant") {
      leaveStation();
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
      setHoldingTool(true);
      const plotIdx = plantedTrees.length % GARDEN_PLOTS.length;
      taskStageRef.current = "plant_go";
      setTaskCmd({ id: 7000 + worldTask.id, portal: `plant_${plotIdx}`, target: GARDEN_PLOTS[plotIdx], action: "run" });
    } else if (worldTask.mode === "goto_object" && worldTask.targetObj) {
      leaveStation();
      setCarDriving(false);
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
      const o = worldTask.targetObj;
      const stopR = o.r + 0.55 + 0.15;
      const dx = heroPosRef.current.x - o.x;
      const dz = heroPosRef.current.z - o.z;
      const dist = Math.hypot(dx, dz) || 1.0;
      const tx = o.x + (dx / dist) * stopR;
      const tz = o.z + (dz / dist) * stopR;
      taskStageRef.current = "return_home";
      setTaskCmd({ id: 7000 + worldTask.id, portal: o.id, target: [tx, 0.05, tz], action: "walk" });
    } else if (worldTask.mode === "climb" || worldTask.mode === "drop_coconuts") {
      leaveStation();
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
      dropCoconutsRef.current = worldTask.mode === "drop_coconuts";
      if (worldTask.mode === "drop_coconuts") {
        setCoconuts((prev) =>
          prev.some((c) => c.state === "hanging")
            ? prev
            : [
                { id: 1, state: "hanging", x: CLIMB_PALM_POS[0] + 0.35, y: 7.55, z: CLIMB_PALM_POS[2] + 0.3, vy: 0, vx: 0, vz: 0 },
                { id: 2, state: "hanging", x: CLIMB_PALM_POS[0] - 0.38, y: 7.45, z: CLIMB_PALM_POS[2] + 0.15, vy: 0, vx: 0, vz: 0 },
                { id: 3, state: "hanging", x: CLIMB_PALM_POS[0] + 0.08, y: 7.62, z: CLIMB_PALM_POS[2] - 0.38, vy: 0, vx: 0, vz: 0 },
              ]
        );
      }
      taskStageRef.current = "climb_go";
      setTaskCmd({
        id: 7000 + worldTask.id,
        portal: "climb",
        // Stop cleanly at palm trunk surface (palm r=0.42 + hero r=0.55 = 0.97m), zero clipping!
        target: [CLIMB_PALM_POS[0] - 0.97, 0.05, CLIMB_PALM_POS[2]],
        action: "run",
      });
    } else if (worldTask.mode === "pick_coconuts") {
      leaveStation();
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
      const groundTarget = coconuts.find((c) => c.state === "ground");
      if (!groundTarget) {
        setCoconuts((prev) =>
          prev.map((c, idx) =>
            c.state === "hanging"
              ? { ...c, state: "falling", vx: (idx - 1) * 0.9, vy: 1.0, vz: 0.9 + idx * 0.3 }
              : c
          )
        );
        taskStageRef.current = "pick_go";
        setTaskCmd({
          id: 7000 + worldTask.id,
          portal: "pick_coco",
          target: [CLIMB_PALM_POS[0] - 0.6, 0.05, CLIMB_PALM_POS[2] + 1.4],
          action: "run",
        });
      } else {
        taskStageRef.current = "pick_go";
        setTaskCmd({
          id: 7000 + worldTask.id,
          portal: "pick_coco",
          target: [groundTarget.x, 0.05, groundTarget.z],
          action: "run",
        });
      }
    } else if (worldTask.mode === "fish") {
      leaveStation();
      setRocketStage("idle");
      onSpaceAltitudeChange(0);
      taskStageRef.current = "fish_go";
      setTaskCmd({
        id: 7000 + worldTask.id,
        portal: "fish_pier",
        target: [FISHING_SPOT[0], FISHING_SPOT[1], FISHING_SPOT[2]],
        action: "walk",
      });
    } else if (worldTask.mode === "rocket_trip") {
      leaveStation();
      setTargetPlanet(worldTask.planet ?? "earth");
      setDockAtStation(true);
      pendingStationModeRef.current = "station";
      autoReturnRef.current = Boolean(worldTask.autoReturn);
      setRocketStage("to_pad");
      taskStageRef.current = "rocket_go";
      setTaskCmd({
        id: 7000 + worldTask.id,
        portal: "rocket_pad",
        target: [ROCKET_PAD_POS[0] - 2.2, 0.05, ROCKET_PAD_POS[2] + 1.4],
        action: "run",
      });
    } else if (worldTask.mode === "rocket_land") {
      leaveStation();
      setRocketStage("return");
      taskStageRef.current = "rocket_down";
      onSpaceAltitudeChange(0);
    }
  }, [worldTask, plantedTrees.length, insideStation, spaceAltitude, onSpaceAltitudeChange]);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = state.clock.getElapsedTime();
    simTimeRef.current = t;
    if (timeOfDay === "auto" && !reduceMotion) {
      const ph = (t / 120.0 + 0.48) % 1.0;
      if (Math.abs(ph - autoPhase) > 0.02) setAutoPhase(ph);
    }

    // Advance interactive Task State Machine
    const hp = heroPosRef.current;
    if (taskStageRef.current === "return_home") {
      if (Math.hypot(hp.x - 0, hp.z - 6.8) < 0.45) {
        taskStageRef.current = "none";
        setTaskCmd(null);
      }
    } else if (taskStageRef.current === "dig_go") {
      if (Math.hypot(hp.x - GARDEN_PLOTS[0][0], hp.z - GARDEN_PLOTS[0][2]) < 0.75) {
        taskStageRef.current = "dig_swing";
        taskClockRef.current = 0;
        setSwinging(true);
      }
    } else if (taskStageRef.current === "dig_swing") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 4.2) {
        setSwinging(false);
        setHoldingTool(false); // Put pickaxe away cleanly when done!
        taskStageRef.current = "none";
      }
    } else if (taskStageRef.current === "plant_go") {
      const pIdx = plantedTrees.length % GARDEN_PLOTS.length;
      if (Math.hypot(hp.x - GARDEN_PLOTS[pIdx][0], hp.z - GARDEN_PLOTS[pIdx][2]) < 0.8) {
        taskStageRef.current = "plant_dig";
        taskClockRef.current = 0;
        setSwinging(true);
      }
    } else if (taskStageRef.current === "plant_dig") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 2.4) {
        setSwinging(false);
        setHoldingTool(false);
        setPlantedTrees((prev) => {
          const nextIdx = prev.length % GARDEN_PLOTS.length;
          return [...prev.slice(-3), { idx: nextIdx, plantedAt: simTimeRef.current }];
        });
        taskStageRef.current = "none";
      }
    } else if (taskStageRef.current === "climb_go") {
      if (Math.hypot(hp.x - (CLIMB_PALM_POS[0] - 0.97), hp.z - CLIMB_PALM_POS[2]) < 1.15) {
        taskStageRef.current = "climb_up";
        taskClockRef.current = 0;
        setClimbing(true);
        // Surface-hugging vertical climb beside trunk (0.97m offset, zero trunk center clipping!)
        setTaskCmd({ id: 7900, portal: "climb_top", target: [CLIMB_PALM_POS[0] - 0.97, 6.9, CLIMB_PALM_POS[2]], action: "walk" });
      }
    } else if (taskStageRef.current === "climb_up") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 2.1) {
        taskStageRef.current = "climb_top";
        taskClockRef.current = 0;
        setClimbing(false);
        // Drop coconuts with real gravity physics when shaking the palm crown!
        if (dropCoconutsRef.current) {
          setCoconuts((prev) =>
            prev.map((c, idx) =>
              c.state === "hanging"
                ? { ...c, state: "falling", vx: (idx - 1) * 1.15, vy: 1.4, vz: 1.1 + idx * 0.3 }
                : c
            )
          );
        }
      }
    } else if (taskStageRef.current === "climb_top") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 2.2) {
        taskStageRef.current = "climb_down";
        taskClockRef.current = 0;
        setClimbing(true);
        setTaskCmd({
          id: 7901,
          portal: "climb_down",
          target: [CLIMB_PALM_POS[0] - 0.97, 0.05, CLIMB_PALM_POS[2]],
          action: "walk",
        });
      }
    } else if (taskStageRef.current === "climb_down") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 1.9) {
        setClimbing(false);
        taskStageRef.current = "none";
        setTaskCmd({ id: 7902, portal: "center", target: [0, 0.05, 6.8], action: "walk" });
      }
    } else if (taskStageRef.current === "pick_go") {
      if (taskCmd && Math.hypot(hp.x - taskCmd.target[0], hp.z - taskCmd.target[2]) < 1.1) {
        taskStageRef.current = "pick_basket";
        taskClockRef.current = 0;
        setCarryingCoconut(true);
        // Pick up fallen coconuts
        setCoconuts((prev) => prev.map((c) => (c.state === "ground" || c.state === "falling" ? { ...c, state: "basket" as const } : c)));
        setTaskCmd({
          id: 7910,
          portal: "basket",
          target: [COCONUT_BASKET_POS[0] - 0.8, 0.05, COCONUT_BASKET_POS[2] + 0.2],
          action: "walk",
        });
      }
    } else if (taskStageRef.current === "pick_basket") {
      if (Math.hypot(hp.x - (COCONUT_BASKET_POS[0] - 0.8), hp.z - (COCONUT_BASKET_POS[2] + 0.2)) < 0.9) {
        setCarryingCoconut(false);
        // Stack coconuts neatly inside the wooden basket!
        setCoconuts((prev) =>
          prev.map((c, idx) =>
            c.state === "basket"
              ? {
                  ...c,
                  x: COCONUT_BASKET_POS[0] + (idx - 1) * 0.22,
                  y: 0.56 + (idx === 1 ? 0.14 : 0),
                  z: COCONUT_BASKET_POS[2] + ((idx % 2) - 0.5) * 0.18,
                  vx: 0,
                  vy: 0,
                  vz: 0,
                }
              : c
          )
        );
        taskStageRef.current = "none";
        setTaskCmd({ id: 7911, portal: "center", target: [0, 0.05, 6.8], action: "walk" });
      }
    } else if (taskStageRef.current === "fish_go") {
      if (Math.hypot(hp.x - FISHING_SPOT[0], hp.z - FISHING_SPOT[2]) < 1.1) {
        taskStageRef.current = "fish_wait";
        taskClockRef.current = 0;
        setFishing(true);
        setFishCaught(false);
      }
    } else if (taskStageRef.current === "fish_wait") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 3.2) {
        taskStageRef.current = "fish_reel";
        taskClockRef.current = 0;
        setFishCaught(true);
        setCaughtFishCount((n) => n + 1);
      }
    } else if (taskStageRef.current === "fish_reel") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 3.5) {
        setFishCaught(false);
        taskClockRef.current = 0;
        taskStageRef.current = "fish_wait"; // Keep fishing gently until user says stop/return!
      }
    } else if (taskStageRef.current === "rocket_go") {
      if (Math.hypot(hp.x - (ROCKET_PAD_POS[0] - 2.2), hp.z - (ROCKET_PAD_POS[2] + 1.4)) < 1.5) {
        taskStageRef.current = "rocket_up";
        taskClockRef.current = 0;
        setRocketStage("launch");
        onSpaceAltitudeChange(1.0);
      }
    } else if (taskStageRef.current === "rocket_up") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 3.2) {
        taskStageRef.current = "rocket_orbit";
        taskClockRef.current = 0;
        if (dockAtStation && pendingStationModeRef.current !== "none") {
          setRocketStage("docked");
          setInsideStation(true);
          onStationViewChange?.(true);
          const wantMoon = pendingStationModeRef.current === "moon";
          setStationPos(wantMoon ? STATION_HERO_TELESCOPE : STATION_HERO_STAND);
          setObservingMoon(wantMoon);
          onObservingMoonChange?.(wantMoon);
          pendingStationModeRef.current = "none";
          if (!autoReturnRef.current) taskStageRef.current = "none";
        } else {
          setRocketStage("orbit");
        }
      }
    } else if (taskStageRef.current === "rocket_orbit" && autoReturnRef.current) {
      taskClockRef.current += dt;
      if (taskClockRef.current > 4.2) {
        leaveStation();
        taskStageRef.current = "rocket_down";
        taskClockRef.current = 0;
        setRocketStage("return");
        onSpaceAltitudeChange(0.0);
      }
    } else if (taskStageRef.current === "rocket_down") {
      taskClockRef.current += dt;
      if (taskClockRef.current > 3.2) {
        taskStageRef.current = "none";
        setRocketStage("idle");
        setTaskCmd({ id: 9800 + Math.floor(t * 10), portal: "center", target: [0, 0.05, 6.8], action: "walk" });
      }
    }

    if (rlMode) {
      const wp = RL_PATROL_ROUTE[rlIdxRef.current];
      const d = Math.hypot(heroPosRef.current.x - wp.target[0], heroPosRef.current.z - wp.target[2]);
      if (rlCmd === null || rlCmd.portal !== wp.id) {
        setRlCmd({ id: ++rlCmdIdRef.current, portal: wp.id, target: wp.target, action: "walk" });
        onRlStats?.({ score: rlScoreRef.current, orbs: rlOrbsRef.current, goal: wp.id.toUpperCase() });
      } else if (d < 0.75) {
        rlTimerRef.current += dt;
        if (rlTimerRef.current > 1.8) {
          rlTimerRef.current = 0;
          rlScoreRef.current += 25;
          rlIdxRef.current = (rlIdxRef.current + 1) % RL_PATROL_ROUTE.length;
          const next = RL_PATROL_ROUTE[rlIdxRef.current];
          setRlCmd({ id: ++rlCmdIdRef.current, portal: next.id, target: next.target, action: "run" });
          onRlStats?.({ score: rlScoreRef.current, orbs: rlOrbsRef.current, goal: next.id.toUpperCase() });
        }
      }
    }

    // Expose live read-only world telemetry for automated Phase 4/6 E2E checks
    (window as unknown as Record<string, unknown>).__ORYON_WORLD__ = {
      heroPos: [Number(hp.x.toFixed(2)), Number(hp.y.toFixed(2)), Number(hp.z.toFixed(2))],
      spaceAltitude: Number(spaceAltitude.toFixed(2)),
      spaceBaseY: SPACE_BASE_Y,
      taskStage: taskStageRef.current,
      rocketStage,
      climbing,
      sitting,
      fishing,
      holdingTool,
      carryingCoconut,
      insideStation,
      observingMoon,
    };
  });

  const effMode: "day" | "sunset" | "night" = useMemo(() => {
    if (spaceAltitude > 0.45) return "night";
    if (timeOfDay !== "auto") return timeOfDay;
    if (autoPhase < 0.42) return "day";
    if (autoPhase < 0.65) return "sunset";
    return "night";
  }, [timeOfDay, autoPhase, spaceAltitude]);

  const isNight = effMode === "night";
  const inSpace = spaceAltitude > 0.45;
  const fogHex = effMode === "day" ? "#9ECBF0" : effMode === "sunset" ? "#C07B56" : "#10223A";
  const activeCmd = rlMode ? rlCmd : taskStageRef.current !== "none" ? taskCmd : characterCommand;
  const hiddenInRocket = (rocketStage === "launch" || rocketStage === "orbit" || rocketStage === "return") && !insideStation;

  return (
    <group>
      <color attach="background" args={[spaceAltitude > 0.45 ? "#02050E" : effMode === "night" ? "#081224" : effMode === "sunset" ? "#603B38" : "#6BA8E5"]} />
      <SkyDome mode={effMode} spaceAltitude={spaceAltitude} />
      {!inSpace && <fog attach="fog" args={[fogHex, 42, 140]} />}
      <Environment preset={effMode === "day" ? "park" : effMode === "sunset" ? "sunset" : "night"} />

      {/* Rich Forest Valley Floor + Softer Realistic Winter Snow Tint + 360° Mountain Ring */}
      <group visible={!insideStation}>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} receiveShadow>
        <circleGeometry args={[128, 64]} />
        <meshStandardMaterial
          color={
            weather === "snow"
              ? isNight
                ? "#334155"
                : "#95AEC7"
              : isNight
              ? "#162A22"
              : effMode === "sunset"
              ? "#3A5A3A"
              : "#35663C"
          }
          roughness={0.94}
        />
      </mesh>
      {!inSpace && <SnowAccumulation visible={weather === "snow"} />}
      <MountainRing mode={effMode} />
      </group>

      {/* Grand Central Plaza + Entrance Avenue + Concrete Rocket Launchpad */}
      <mesh position={[0, 0.025, 7.0]} receiveShadow>
        <cylinderGeometry args={[9.5, 9.6, 0.05, 64]} />
        <meshStandardMaterial color={isNight ? "#242C38" : "#4A5260"} roughness={0.78} metalness={0.08} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.06, 7.0]}>
        <ringGeometry args={[9.35, 9.65, 64]} />
        <meshBasicMaterial color="#F59E0B" transparent opacity={0.85} />
      </mesh>
      <mesh position={[0, 0.02, -1.5]} receiveShadow>
        <boxGeometry args={[6.2, 0.04, 10.2]} />
        <meshStandardMaterial color={isNight ? "#1E2530" : "#3A4250"} roughness={0.82} />
      </mesh>
      <mesh position={[ROCKET_PAD_POS[0], 0.04, ROCKET_PAD_POS[2]]} receiveShadow>
        <cylinderGeometry args={[4.4, 4.6, 0.08, 36]} />
        <meshStandardMaterial color="#2D3644" roughness={0.76} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[ROCKET_PAD_POS[0], 0.09, ROCKET_PAD_POS[2]]}>
        <ringGeometry args={[3.9, 4.25, 36]} />
        <meshBasicMaterial color="#22D3EE" transparent opacity={0.8} />
      </mesh>

      {/* Rich Cinematic Movie Lighting */}
      <hemisphereLight
        args={[effMode === "day" ? "#DBEAFE" : effMode === "sunset" ? "#FDBA74" : "#3B628E", "#1F3528", effMode === "day" ? 1.4 : effMode === "sunset" ? 1.1 : 0.78]}
      />
      <ambientLight intensity={effMode === "day" ? 0.38 : 0.30} />
      <directionalLight
        position={effMode === "day" ? [24, 38, 22] : effMode === "sunset" ? [-26, 12, 16] : [-18, 22, -16]}
        intensity={effMode === "day" ? 2.6 : effMode === "sunset" ? 2.1 : 1.15}
        color={effMode === "day" ? "#FFF8EB" : effMode === "sunset" ? "#FFB076" : "#9CC6FF"}
        castShadow
        shadow-mapSize-width={quality === "HIGH" ? 2048 : 1024}
        shadow-mapSize-height={quality === "HIGH" ? 2048 : 1024}
      />
      <pointLight position={[0, 6.2, -5.5]} intensity={isNight ? 38 : 16} distance={26} color="#F59E0B" />
      <pointLight position={[ROCKET_PAD_POS[0], 4.5, ROCKET_PAD_POS[2]]} intensity={isNight ? 24 : 9} distance={16} color="#22D3EE" />

      {/* Clouds, Stars, Snow/Rain Weather, Fireflies, Curved Earth Below & Solar System Planets */}
      <Clouds visible={!isNight && spaceAltitude < 0.7} tint={weather === "rain" ? "#94A3B8" : effMode === "sunset" ? "#FFE4C2" : "#FFFFFF"} />
      {(isNight || spaceAltitude > 0.18) && (
        <group position={[0, spaceAltitude * (SPACE_BASE_Y - 20), 0]}>
          <Stars radius={160} depth={80} count={quality === "ECO" ? 1200 : 3200} factor={4.0} saturation={0.45} fade speed={0.4} />
        </group>
      )}
      {!inSpace && <WeatherParticles mode={weather} quality={quality} />}
      {!inSpace && <Fireflies count={quality === "ECO" ? 40 : 80} color={isNight ? "#7DD3FC" : "#FDE68A"} />}
      {spaceAltitude > 0.25 && <OrbitalEarth />}
      {spaceAltitude > 0.25 && <SolarSystemPlanets targetPlanet={targetPlanet} />}
      {spaceAltitude > 0.25 && (
        <OrbitalSpaceStation
          observingMoon={observingMoon}
          isSpeaking={isSpeaking}
          onClickStation={() => onActivatePortal("space_station")}
          onClickTelescope={() => onActivatePortal("observe_moon")}
          onClickChair={() => onActivatePortal("sit_chair")}
        />
      )}

      {/* === 1-6. Ground Village (hidden inside Space Station so ZERO trees/buildings leak into orbit!) === */}
      <group visible={!insideStation}>
      {/* === 1. HERO CENTERPIECE: Steampunk Bar HQ nestled in the Forest Clearing === */}
      <Suspense fallback={null}>
        <GroundedGLB url={BAR_URL} position={[0, 0, -14.5]} targetSize={26.0} axis="maxXZ" onClick={() => onActivatePortal("automation")} />
      </Suspense>

      {/* === 2. LUSH ENCHANTED FOREST + REAL KERALA COCONUT PALMS (sand island hidden so trunks plant cleanly on snow!) === */}
      <Suspense fallback={null}>
        <EnchantedForest />
        {COCONUT_PALM_SPOTS.map(([px, py, pz, ph], i) => (
          <GroundedGLB
            key={`cpalm-${i}`}
            url={COCONUT_PALM_URL}
            position={[px, py, pz]}
            rotationY={i * 0.9}
            targetSize={ph}
            hideSandBase={true}
            onClick={i === 0 ? () => onActivatePortal("climb") : undefined}
          />
        ))}
      </Suspense>

      {/* === 2B. Prominent Crystal Lake, Pier, Waterfall, Lilypads, Fish, Frog, Coconuts & Back-Ridge Wheat Farms === */}
      <FlowingLakeAndStream isNight={isNight} caughtFishCount={caughtFishCount} onClickLake={() => onActivatePortal("fish")} />
      <CoconutSystem coconuts={coconuts} setCoconuts={setCoconuts} onClickPalm={() => onActivatePortal("drop_coconuts")} />
      <BackRidgeFarms />

      {/* === 3. Cleanly Separated App Buildings in Forest Clearings + Parked Cars + Streetlights === */}
      <Suspense fallback={null}>
        <GroundedGLB url="/models/d3d/quaternius_cc0-big-building-745.glb" position={[-27.0, 0, -11.0]} rotationY={Math.PI * 0.45} targetSize={11.0} onClick={() => onActivatePortal("youtube")} />
        <GroundedGLB url="/models/d3d/quaternius_cc0-large-building-741.glb" position={[31.0, 0, -12.0]} rotationY={-Math.PI * 0.45} targetSize={11.5} onClick={() => onActivatePortal("mail")} />
        <GroundedGLB url="/models/d3d/quaternius_cc0-small-building-742.glb" position={[-22.0, 0, 12.0]} rotationY={Math.PI * 0.35} targetSize={7.6} onClick={() => onActivatePortal("whatsapp")} />
        <GroundedGLB url="/models/d3d/quaternius_cc0-house-1085.glb" position={[28.0, 0, 13.0]} rotationY={-Math.PI * 0.35} targetSize={7.2} onClick={() => onActivatePortal("games")} />
        <GroundedGLB url="/models/d3d/tiny_cabin_fantasy_textured_for_challenge.glb" position={[-18.0, 0, 22.0]} rotationY={0.7} targetSize={6.2} />
        <GroundedGLB url={XMAS_TREE_URL} position={[22.5, 0, 21.5]} targetSize={7.2} />
        <GroundedGLB url={STAR_URL} position={[22.5, 7.25, 21.5]} targetSize={0.95} />
        <GroundedGLB url={WINDMILL_URL} position={WINDMILL_POS} rotationY={0.6} targetSize={13.5} />
        <GroundedGLB url={BARN_URL} position={BARN_POS} rotationY={-0.65} targetSize={9.0} />
        <GroundedGLB url={SILO_URL} position={SILO_POS} rotationY={-0.4} targetSize={10.5} />
        <GroundedGLB url={ROCKS_URL} position={ROCKS_LEFT_POS} rotationY={0.5} targetSize={2.8} />
        <GroundedGLB url={ROCKS_URL} position={ROCKS_RIGHT_POS} rotationY={2.1} targetSize={3.1} />
        <GroundedGLB url={GIANT_MUSH_URL} position={GIANT_MUSH_LEFT_POS} targetSize={1.35} />
        <GroundedGLB url={GIANT_MUSH_URL} position={GIANT_MUSH_RIGHT_POS} rotationY={1.2} targetSize={1.15} />
        {[[-5.2, 0.2], [5.2, 0.2], [-8.8, 12.0], [8.8, 12.0]].map(([lx, lz], i) => (
          <GroundedGLB key={i} url="/models/d3d/quaternius_cc0-streetlight-1393.glb" position={[lx, 0, lz]} targetSize={4.5} />
        ))}
      </Suspense>

      {/* === 3B. Courtyard Chairs, Table, Utensils, Desk, Bookcase, Cones, Fallen Leaves & Moving Vehicles === */}
      <CourtyardFurnitureAndEquipment
        rocketPadPos={ROCKET_PAD_POS}
        onClickChair={() => onActivatePortal("sit_chair")}
        onClickEquipment={() => onActivatePortal("dig")}
      />
      {!inSpace && <FallenLeaves count={160} />}
      <InteractiveVehicles
        isSpeaking={isSpeaking}
        carDriving={carDriving}
        isNight={isNight}
        onClickCar={() => onActivatePortal("drive_car")}
      />

      {/* === 4. Dynamic On-Demand Asset from Full D:\3d (140 GLBs!) === */}
      {spawnedAssetUrl && (
        <Suspense fallback={null}>
          <GroundedGLB url={spawnedAssetUrl} position={[0, 0, 20.0]} targetSize={5.0} />
        </Suspense>
      )}

      {/* === Tool Rack & Garden Soil Plots (REAL D:\3d Pickaxe, Potion, Logs & Growing Trees!) === */}
      <group>
        <Suspense fallback={null}>
          <GroundedGLB url={LOG_URL} position={TOOL_RACK_POS} rotationY={0.4} targetSize={0.95} />
          {!holdingTool && (
            <GroundedGLB url={PICKAXE_URL} position={[TOOL_RACK_POS[0] + 0.35, 0.02, TOOL_RACK_POS[2] + 0.2]} rotationY={0.6} targetSize={1.25} onClick={() => onActivatePortal("dig")} />
          )}
          <GroundedGLB url={POTION_URL} position={[TOOL_RACK_POS[0] - 0.55, 0.02, TOOL_RACK_POS[2] + 0.15]} targetSize={0.72} />
        </Suspense>
        {GARDEN_PLOTS.map((gp, i) => (
          <mesh key={`soil-${i}`} position={gp} onClick={(e) => { e.stopPropagation(); onActivatePortal("plant"); }}>
            <cylinderGeometry args={[0.72, 0.86, 0.14, 16]} />
            <meshStandardMaterial color="#451A03" roughness={0.95} />
          </mesh>
        ))}
        <Suspense fallback={null}>
          {plantedTrees.map((pt, i) => (
            <GrowingPlantedTree key={`pt-${i}-${pt.plantedAt}`} pos={GARDEN_PLOTS[pt.idx]} kind={i} plantedAt={pt.plantedAt} />
          ))}
        </Suspense>
        <DirtParticles active={swinging} origin={[heroPosRef.current.x, 0.08, heroPosRef.current.z]} />
      </group>

      {/* === 6. Portal Signs & RL Orbs === */}
      {PORTAL_BADGES.map((b) => (
        <PortalSign key={b.id} label={b.label} pos={b.pos} accent={b.accent} onClick={() => onActivatePortal(b.id)} />
      ))}
      <EnergyOrbs
        heroPosRef={heroPosRef}
        onCollect={() => {
          rlScoreRef.current += 10;
          rlOrbsRef.current += 1;
          onRlStats?.({ score: rlScoreRef.current, orbs: rlOrbsRef.current, goal: rlMode ? RL_PATROL_ROUTE[rlIdxRef.current].id.toUpperCase() : "FREE ROAM" });
        }}
      />
      </group>

      {/* === 5. Rocket Ship (always visible — on Earth launchpad OR docked right at Orbital Space Station!) === */}
      <AnimatedRocket rocketStage={rocketStage} targetPlanet={targetPlanet} dockAtStation={dockAtStation} onClick={() => onActivatePortal("rocket_trip")} />

      {/* === 7. PRIMARY HERO: pixellabs-glb-3347.glb === */}
      <Suspense fallback={null}>
        <MainCharacterGLB
          assistantState={assistantState}
          audioLevel={audioLevel}
          command={activeCmd}
          spaceAltitude={spaceAltitude}
          grabTarget={grabTarget}
          cppRigRef={cppRigRef}
          heroPosRef={heroPosRef}
          colliders={STATIC_COLLIDERS}
          holdingTool={holdingTool}
          swinging={swinging}
          climbing={climbing}
          fishing={fishing}
          fishCaught={fishCaught}
          carryingCoconut={carryingCoconut}
          sitting={sitting}
          sitTarget={sitTarget}
          sitYaw={sitYaw}
          observingMoon={observingMoon}
          insideStation={insideStation}
          stationPos={stationPos}
          waving={waving}
          wearingSantaHat={true}
          hiddenInRocket={hiddenInRocket}
          onClickCharacter={() => onActivatePortal("wave")}
        />
      </Suspense>

      {/* === 8. AI ROBOT ASSISTANT & SECONDARY RACCOON === */}
      <Suspense fallback={null}>
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-robot-1296.glb" label="ORYON BOT" accent="#22D3EE" targetHeight={1.65} followRef={heroPosRef} followOffset={[2.4, 0, -0.3]} speed={2.8} spaceAltitude={spaceAltitude} isSpeaking={isSpeaking} />
      </Suspense>

      {/* === 9. Ground Raccoon, Citizens & Enchanted Forest/Farm Wildlife (hidden inside Space Station) === */}
      <group visible={!insideStation}>
      <Suspense fallback={null}>
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-raccoon-1287.glb" label="RACCOON" accent="#FBBF24" targetHeight={0.72} followRef={heroPosRef} followOffset={[-2.2, 0, 0.2]} speed={2.9} spaceAltitude={0} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-george-1063.glb" label="GEORGE" accent="#34D399" targetHeight={1.72} waypoints={[[-6.2, 0.05, 5.2], [-7.5, 0.05, 8.8], [-4.5, 0.05, 11.2]]} speed={1.55} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-leela-1117.glb" label="LEELA" accent="#F472B6" targetHeight={1.68} waypoints={[[6.2, 0.05, 5.2], [7.5, 0.05, 8.8], [4.5, 0.05, 11.2]]} speed={1.55} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-fox-1058.glb" targetHeight={0.68} waypoints={[[-13.5, 0, 6.5], [-13.5, 0, 1.5], [-11.5, 0, 4.0]]} speed={2.1} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-husky-1095.glb" targetHeight={0.78} waypoints={[[6.8, 0, 14.5], [10.2, 0, 15.8], [8.5, 0, 12.2]]} speed={2.0} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-stag-1373.glb" targetHeight={1.65} waypoints={[[-14.0, 0, -21.0], [-18.5, 0, -16.0], [-15.0, 0, -12.0]]} speed={1.6} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-white-horse-1081.glb" targetHeight={1.72} waypoints={[[15.5, 0, -21.0], [19.5, 0, -16.5], [16.5, 0, -12.5]]} speed={1.8} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-cow-882.glb" targetHeight={1.45} waypoints={[[25.0, 0, -22.5], [29.0, 0, -22.5], [27.0, 0, -20.5]]} speed={0.85} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-deer-908.glb" targetHeight={1.38} waypoints={[[-20.0, 0, -18.5], [-24.0, 0, -15.5], [-21.5, 0, -13.5]]} speed={1.35} />
        <D3dAnimatedActor url="/models/d3d/quaternius_cc0-chicken-817.glb" targetHeight={0.55} waypoints={[[-19.5, 0.1, -21.5], [-22.5, 0.1, -21.5], [-21.0, 0.1, -23.5]]} speed={0.9} />
      </Suspense>
      </group>
    </group>
  );
}

useGLTF.preload(BAR_URL);
useGLTF.preload(ROCKET_URL);
useGLTF.preload(TREE_URL);
useGLTF.preload(WILLOW_URL);
