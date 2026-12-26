import { Suspense, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { useGLTF } from "@react-three/drei";
import * as THREE from "three";
import { clone as skeletonClone } from "three/examples/jsm/utils/SkeletonUtils.js";

const CHAIR_URL = "/models/d3d/quaternius_cc0-chair-807.glb";
const TABLE_URL = "/models/d3d/quaternius_cc0-table-1411.glb";
const DESK_URL = "/models/d3d/quaternius_cc0-desk-910.glb";
const SOFA_URL = "/models/d3d/quaternius_cc0-sofa-1359.glb";
const BOOKCASE_URL = "/models/d3d/quaternius_cc0-bookcase-733.glb";
const BOTTLE_URL = "/models/d3d/quaternius_cc0-bottle-736.glb";
const PLANT_URL = "/models/d3d/quaternius_cc0-plant-1249.glb";
const BED_URL = "/models/d3d/quaternius_cc0-single-bed-684.glb";
const CONE_URL = "/models/d3d/quaternius_cc0-traffic-cone-1427.glb";
const SCALE_URL = "/models/d3d/gal-b-scale-5510.glb";
const LANTERN_URL = "/models/d3d/gal-b-lantern-4120.glb";
const SPORTS_CAR_URL = "/models/d3d/quaternius_cc0-sports-car-1371.glb";
const SUV_URL = "/models/d3d/quaternius_cc0-suv-1402.glb";

export const HERO_CHAIR_POS: [number, number, number] = [-5.1, 0.05, 6.6];
export const HERO_CHAIR_SIT_POS: [number, number, number] = [-4.95, 0.0, 6.6];
export const HERO_CHAIR_YAW = Math.PI * 0.5; // Facing table (+X)

export const STATION_CENTER: [number, number, number] = [0, 22.0, -8.0];
export const STATION_HERO_STAND: [number, number, number] = [0.0, 22.05, -7.2];
export const STATION_HERO_TELESCOPE: [number, number, number] = [2.05, 22.05, -8.85];
export const STATION_HERO_CHAIR: [number, number, number] = [-2.2, 22.0, -8.6];
export const STATION_DOCK_POS: [number, number, number] = [8.2, 22.0, -8.0];

function hash01(s: number): number {
  let x = (s ^ 61) ^ (s >>> 16);
  x = Math.imul(x, 9);
  x ^= x >>> 4;
  x = Math.imul(x, 0x27d4eb2d);
  x ^= x >>> 15;
  return (x >>> 0) / 4294967296;
}

function PropGLB({
  url,
  position,
  rotationY = 0,
  targetSize,
  axis = "height",
  onClick,
}: {
  url: string;
  position: [number, number, number];
  rotationY?: number;
  targetSize: number;
  axis?: "height" | "maxXZ";
  onClick?: () => void;
}) {
  const gltf = useGLTF(url);
  const { obj, sc, offset } = useMemo(() => {
    const c = skeletonClone(gltf.scene);
    c.traverse((m) => {
      if ((m as THREE.Mesh).isMesh) {
        m.castShadow = true;
        m.receiveShadow = true;
      }
    });
    const box = new THREE.Box3().setFromObject(c);
    const sz = new THREE.Vector3();
    const ctr = new THREE.Vector3();
    box.getSize(sz);
    box.getCenter(ctr);
    const cur = axis === "height" ? sz.y : Math.max(sz.x, sz.z);
    const s = cur > 0.001 ? targetSize / cur : 1;
    return { obj: c, sc: s, offset: [-ctr.x, -box.min.y, -ctr.z] as [number, number, number] };
  }, [gltf.scene, targetSize, axis]);

  return (
    <group
      position={position}
      rotation={[0, rotationY, 0]}
      onClick={onClick ? (e) => { e.stopPropagation(); onClick(); } : undefined}
    >
      <group scale={sc}>
        <group position={offset}>
          <primitive object={obj} />
        </group>
      </group>
    </group>
  );
}

// Neatly arranged courtyard seating, dining table, utensils, containers, equipment bench & launchpad safety cones
export function CourtyardFurnitureAndEquipment({
  rocketPadPos,
  onClickChair,
  onClickEquipment,
}: {
  rocketPadPos: [number, number, number];
  onClickChair: () => void;
  onClickEquipment: () => void;
}) {
  return (
    <group>
      <Suspense fallback={null}>
        {/* Cozy Seating & Tea Table Set on the West Plaza Terrace */}
        <PropGLB url={TABLE_URL} position={[-3.8, 0.05, 6.6]} targetSize={0.86} />
        <PropGLB url={CHAIR_URL} position={HERO_CHAIR_POS} rotationY={HERO_CHAIR_YAW} targetSize={1.12} onClick={onClickChair} />
        <PropGLB url={CHAIR_URL} position={[-2.5, 0.05, 6.6]} rotationY={-Math.PI * 0.5} targetSize={1.12} onClick={onClickChair} />
        <PropGLB url={SOFA_URL} position={[-4.8, 0.05, 10.6]} rotationY={Math.PI} targetSize={1.08} />
        <PropGLB url={PLANT_URL} position={[-7.25, 0.05, 9.6]} targetSize={1.05} />

        {/* Real Bottle on Tabletop */}
        <PropGLB url={BOTTLE_URL} position={[-3.75, 0.90, 6.45]} targetSize={0.34} />

        {/* Neatly Organized Utensils: Ceramic Plates, Teacup, Kettle & Silver Cutlery on the Table */}
        <group position={[-3.8, 0.90, 6.6]}>
          {/* Plates */}
          {[-0.36, 0.36].map((px, i) => (
            <group key={`pl-${i}`} position={[px, 0.02, 0]}>
              <mesh castShadow receiveShadow>
                <cylinderGeometry args={[0.16, 0.13, 0.03, 18]} />
                <meshStandardMaterial color="#F8FAFC" roughness={0.35} />
              </mesh>
              <mesh position={[0.20, 0.01, 0]}>
                <boxGeometry args={[0.02, 0.01, 0.16]} />
                <meshStandardMaterial color="#CBD5E1" metalness={0.85} roughness={0.22} />
              </mesh>
            </group>
          ))}
          {/* Teacup + Saucer */}
          <mesh position={[-0.08, 0.055, 0.22]} castShadow>
            <cylinderGeometry args={[0.065, 0.05, 0.09, 14]} />
            <meshStandardMaterial color="#E0F2FE" roughness={0.3} />
          </mesh>
          {/* Warm Brass Kettle / Container */}
          <mesh position={[0.08, 0.11, -0.18]} castShadow>
            <sphereGeometry args={[0.11, 14, 12]} />
            <meshStandardMaterial color="#D97706" metalness={0.65} roughness={0.28} />
          </mesh>
          <mesh position={[0.08, 0.21, -0.18]}>
            <cylinderGeometry args={[0.04, 0.055, 0.06, 12]} />
            <meshStandardMaterial color="#B45309" metalness={0.7} roughness={0.3} />
          </mesh>
        </group>

        {/* Outdoor Equipment Desk, Bookcase, Vintage Scale, Lantern & Storage Crates beside Tool Rack */}
        <PropGLB url={DESK_URL} position={[-9.8, 0.0, 7.6]} rotationY={Math.PI * 0.5} targetSize={1.05} onClick={onClickEquipment} />
        <PropGLB url={BOOKCASE_URL} position={[-11.3, 0.0, 7.8]} rotationY={Math.PI * 0.5} targetSize={2.15} />
        <PropGLB url={SCALE_URL} position={[-9.8, 1.02, 7.35]} targetSize={0.42} />
        <PropGLB url={LANTERN_URL} position={[-9.8, 1.02, 7.9]} targetSize={0.46} />

        {/* Tidy Wooden Storage Crates & Barrel Containers */}
        <group position={[-10.8, 0.0, 3.2]}>
          <mesh position={[0, 0.32, 0]} castShadow receiveShadow>
            <boxGeometry args={[0.64, 0.64, 0.64]} />
            <meshStandardMaterial color="#8B5A2B" roughness={0.88} />
          </mesh>
          <mesh position={[0.68, 0.24, 0.12]} castShadow receiveShadow>
            <boxGeometry args={[0.48, 0.48, 0.48]} />
            <meshStandardMaterial color="#A16207" roughness={0.86} />
          </mesh>
          <mesh position={[0.05, 0.36, -0.78]} castShadow receiveShadow>
            <cylinderGeometry args={[0.30, 0.28, 0.72, 16]} />
            <meshStandardMaterial color="#5C3A21" roughness={0.85} />
          </mesh>
        </group>

        {/* Safety Cones neatly ringing the Rocket Launchpad */}
        {[0, 1, 2, 3, 4, 5].map((i) => {
          const a = (i / 6) * Math.PI * 2 + 0.35;
          return (
            <PropGLB
              key={`cone-${i}`}
              url={CONE_URL}
              position={[rocketPadPos[0] + Math.cos(a) * 4.55, 0.04, rocketPadPos[2] + Math.sin(a) * 4.55]}
              targetSize={0.72}
            />
          );
        })}
      </Suspense>
    </group>
  );
}

// Natural fallen autumn & forest leaves scattered gently across the ground under trees, palms & plaza edges
export function FallenLeaves({ count = 160 }: { count?: number }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const palette = useMemo(
    () => [
      new THREE.Color("#B45309"),
      new THREE.Color("#D97706"),
      new THREE.Color("#92400E"),
      new THREE.Color("#65A30D"),
      new THREE.Color("#A16207"),
      new THREE.Color("#4D7C0F"),
    ],
    []
  );

  const items = useMemo(() => {
    const arr: { x: number; z: number; ry: number; s: number; c: THREE.Color }[] = [];
    for (let i = 0; i < count; i++) {
      const a = hash01(i * 17 + 11) * Math.PI * 2;
      const r = 6.2 + hash01(i * 23 + 3) * 26.0;
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r + 2.0;
      // Avoid deep lake surface
      if (Math.hypot(x - 15.6, z - 7.2) < 5.6) continue;
      arr.push({
        x,
        z,
        ry: hash01(i * 29) * Math.PI * 2,
        s: 0.14 + hash01(i * 37) * 0.12,
        c: palette[i % palette.length],
      });
    }
    return arr;
  }, [count, palette]);

  useMemo(() => {
    // Wait until mount via useFrame first run
  }, []);

  const placedRef = useRef(false);
  useFrame((state) => {
    if (!ref.current) return;
    if (!placedRef.current) {
      items.forEach((lf, i) => {
        dummy.position.set(lf.x, 0.032, lf.z);
        dummy.rotation.set(-Math.PI / 2, lf.ry, (i % 5) * 0.08);
        dummy.scale.set(lf.s * 1.4, lf.s * 0.85, 0.015);
        dummy.updateMatrix();
        ref.current!.setMatrixAt(i, dummy.matrix);
        ref.current!.setColorAt(i, lf.c);
      });
      ref.current.instanceMatrix.needsUpdate = true;
      if (ref.current.instanceColor) ref.current.instanceColor.needsUpdate = true;
      placedRef.current = true;
    } else {
      // Very gentle breeze rustle on 1/8 of the leaves
      const t = state.clock.getElapsedTime();
      for (let i = 0; i < items.length; i += 8) {
        const lf = items[i];
        dummy.position.set(lf.x + Math.sin(t * 0.6 + i) * 0.03, 0.034 + Math.max(0, Math.sin(t * 1.4 + i) * 0.015), lf.z);
        dummy.rotation.set(-Math.PI / 2, lf.ry + Math.sin(t * 0.8 + i) * 0.08, 0.04);
        dummy.scale.set(lf.s * 1.4, lf.s * 0.85, 0.015);
        dummy.updateMatrix();
        ref.current.setMatrixAt(i, dummy.matrix);
      }
      ref.current.instanceMatrix.needsUpdate = true;
    }
  });

  return (
    <instancedMesh ref={ref} args={[undefined, undefined, items.length]}>
      <boxGeometry args={[1, 1, 1]} />
      <meshStandardMaterial roughness={0.88} />
    </instancedMesh>
  );
}

// Vehicles that subtly rev/glow when ORYON speaks, and drive smoothly around the plaza road when instructed!
export function InteractiveVehicles({
  isSpeaking,
  carDriving,
  isNight,
  onClickCar,
}: {
  isSpeaking: boolean;
  carDriving: boolean;
  isNight: boolean;
  onClickCar: () => void;
}) {
  const sportRef = useRef<THREE.Group>(null);
  const suvRef = useRef<THREE.Group>(null);
  const driveAngleRef = useRef(0);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = state.clock.getElapsedTime();
    if (sportRef.current) {
      if (carDriving) {
        driveAngleRef.current += dt * 0.85;
        const r = 10.6;
        // Clean scenic drive arc on the front courtyard road avoiding lake & Steampunk Bar
        const ang = Math.PI * 0.65 + Math.sin(driveAngleRef.current) * 0.45;
        const nx = Math.cos(ang) * r;
        const nz = 7.0 + Math.sin(ang) * r;
        sportRef.current.position.set(nx, Math.abs(Math.sin(t * 14)) * 0.025, nz);
        sportRef.current.rotation.y = Math.cos(driveAngleRef.current) >= 0 ? ang : ang + Math.PI;
      } else {
        sportRef.current.position.x = THREE.MathUtils.lerp(sportRef.current.position.x, -12.8, dt * 3);
        sportRef.current.position.z = THREE.MathUtils.lerp(sportRef.current.position.z, 14.5, dt * 3);
        sportRef.current.position.y = isSpeaking ? Math.abs(Math.sin(t * 12)) * 0.035 : 0;
        sportRef.current.rotation.y = THREE.MathUtils.lerp(sportRef.current.rotation.y, 1.92, dt * 3);
      }
    }
    if (suvRef.current) {
      suvRef.current.position.y = isSpeaking ? Math.abs(Math.sin(t * 9 + 1)) * 0.025 : 0;
    }
  });

  return (
    <group>
      <Suspense fallback={null}>
        <group ref={sportRef} position={[-12.8, 0, 14.5]} rotation={[0, 1.92, 0]} onClick={(e) => { e.stopPropagation(); onClickCar(); }}>
          <PropGLB url={SPORTS_CAR_URL} position={[0, 0, 0]} targetSize={4.6} axis="maxXZ" />
          {(isNight || isSpeaking || carDriving) && (
            <pointLight position={[0, 0.7, 2.3]} intensity={carDriving ? 22 : isSpeaking ? 12 : 8} distance={10} color="#FEF08A" />
          )}
        </group>
        <group ref={suvRef} position={[14.8, 0, 16.2]} rotation={[0, -1.92, 0]} onClick={(e) => { e.stopPropagation(); onClickCar(); }}>
          <PropGLB url={SUV_URL} position={[0, 0, 0]} targetSize={4.8} axis="maxXZ" />
          {(isNight || isSpeaking) && (
            <pointLight position={[0, 0.85, 2.4]} intensity={isSpeaking ? 10 : 7} distance={9} color="#E0F2FE" />
          )}
        </group>
      </Suspense>
    </group>
  );
}

// Detailed Orbital Space Station with Interior Console, Zero-G Chair, Sleep Pod, Science Rack, Docking Airlock & Moon Telescope!
export function OrbitalSpaceStation({
  observingMoon,
  isSpeaking,
  onClickStation,
  onClickTelescope,
  onClickChair,
}: {
  observingMoon: boolean;
  isSpeaking: boolean;
  onClickStation: () => void;
  onClickTelescope: () => void;
  onClickChair: () => void;
}) {
  const dishRef = useRef<THREE.Group>(null);
  const scopeRef = useRef<THREE.Group>(null);
  const pulseMatRef = useRef<THREE.MeshBasicMaterial>(null);

  useFrame((state) => {
    const t = state.clock.getElapsedTime();
    if (dishRef.current) dishRef.current.rotation.y = t * 0.45;
    if (scopeRef.current) {
      scopeRef.current.rotation.x = observingMoon ? -0.36 + Math.sin(t * 1.1) * 0.02 : -0.28;
    }
    if (pulseMatRef.current) {
      pulseMatRef.current.opacity = observingMoon ? 0.55 + Math.sin(t * 6) * 0.25 : 0.18;
    }
  });

  return (
    <group position={STATION_CENTER}>
      {/* Full Dark Cosmos Enclosure behind/below Station so ZERO village trees or sky ever leak in! */}
      <mesh position={[0, 1.0, 0]}>
        <sphereGeometry args={[48, 28, 20]} />
        <meshBasicMaterial color="#030712" side={THREE.BackSide} depthWrite={false} fog={false} />
      </mesh>
      {/* Solid Under-Deck Skirt blocking any stray view downward */}
      <mesh position={[0, -0.45, 0]}>
        <boxGeometry args={[14.0, 0.65, 9.6]} />
        <meshStandardMaterial color="#0F172A" metalness={0.75} roughness={0.35} />
      </mesh>
      {/* Open-front Orbital Habitat Floor Deck */}
      <mesh position={[0, -0.1, 0]} receiveShadow onClick={(e) => { e.stopPropagation(); onClickStation(); }}>
        <boxGeometry args={[12.4, 0.22, 8.2]} />
        <meshStandardMaterial color="#1E293B" metalness={0.62} roughness={0.38} />
      </mesh>
      {/* Glowing Cyan Floor Grid Strips */}
      <mesh position={[0, 0.02, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[2.1, 2.26, 48]} />
        <meshBasicMaterial color={isSpeaking ? "#34D399" : "#22D3EE"} transparent opacity={0.65} />
      </mesh>
      {/* Curved Titanium Back/Ceiling Hull Shell (open toward front camera so interior is crisp!) */}
      <mesh position={[0, 3.6, -4.0]} receiveShadow>
        <boxGeometry args={[12.6, 7.2, 0.28]} />
        <meshStandardMaterial color="#334155" metalness={0.58} roughness={0.42} transparent opacity={0.28} />
      </mesh>
      {/* Panoramic Observatory Viewport Frame overlooking Earth & Moon! */}
      <mesh position={[0, 3.6, -4.18]}>
        <boxGeometry args={[11.8, 5.2, 0.12]} />
        <meshStandardMaterial color="#0EA5E9" emissive="#0284C7" emissiveIntensity={0.22} transparent opacity={0.14} />
      </mesh>
      {/* Ceiling Arc Ribs */}
      {[-4.2, -1.4, 1.4, 4.2].map((rx, i) => (
        <mesh key={`rib-${i}`} position={[rx, 4.4, 0]} rotation={[0, Math.PI / 2, 0]}>
          <torusGeometry args={[4.4, 0.16, 10, 32, Math.PI]} />
          <meshStandardMaterial color="#64748B" metalness={0.72} roughness={0.32} />
        </mesh>
      ))}
      {/* Left & Right Bulkhead Rings */}
      <mesh position={[-6.2, 2.2, 0]}>
        <boxGeometry args={[0.25, 4.6, 8.2]} />
        <meshStandardMaterial color="#475569" metalness={0.65} roughness={0.38} />
      </mesh>
      <mesh position={[6.2, 2.2, 0]}>
        <boxGeometry args={[0.25, 4.6, 8.2]} />
        <meshStandardMaterial color="#475569" metalness={0.65} roughness={0.38} />
      </mesh>

      {/* Docking Airlock Tunnel on Right Side (connects straight to Rocket Ship!) */}
      <mesh position={[7.4, 1.8, 0]} rotation={[0, 0, Math.PI / 2]}>
        <cylinderGeometry args={[1.35, 1.35, 2.4, 24]} />
        <meshStandardMaterial color="#94A3B8" metalness={0.7} roughness={0.3} />
      </mesh>
      <mesh position={[6.32, 1.8, 0]} rotation={[0, Math.PI / 2, 0]}>
        <torusGeometry args={[1.28, 0.12, 10, 28]} />
        <meshBasicMaterial color="#22D3EE" />
      </mesh>

      {/* Twin Exterior Solar Array Wings */}
      {[-1, 1].map((side) => (
        <group key={`wing-${side}`} position={[side * 10.2, 2.0, -0.5]}>
          <mesh>
            <boxGeometry args={[7.2, 0.12, 2.8]} />
            <meshStandardMaterial color="#0C4A6E" emissive="#0369A1" emissiveIntensity={0.45} metalness={0.8} roughness={0.22} />
          </mesh>
          <mesh position={[-side * 3.8, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
            <cylinderGeometry args={[0.14, 0.14, 1.6, 10]} />
            <meshStandardMaterial color="#CBD5E1" metalness={0.8} roughness={0.28} />
          </mesh>
        </group>
      ))}

      {/* Rotating Comms Dish on Roof */}
      <group ref={dishRef} position={[0, 8.95, 0]}>
        <mesh rotation={[0.6, 0, 0]}>
          <sphereGeometry args={[1.1, 18, 12, 0, Math.PI * 2, 0, 1.1]} />
          <meshStandardMaterial color="#E2E8F0" metalness={0.6} roughness={0.35} side={THREE.DoubleSide} />
        </mesh>
      </group>

      {/* Bright Interior Warm/Cyan Lighting */}
      <pointLight position={[0, 4.2, 1.2]} intensity={32} distance={18} color="#E0F2FE" />
      <pointLight position={[-2.2, 2.5, -1.0]} intensity={16} distance={12} color="#FDE68A" />
      <pointLight position={[2.8, 2.6, -1.6]} intensity={18} distance={12} color="#38BDF8" />

      {/* REAL D:\3d Interior Equipment inside the Space Station */}
      <Suspense fallback={null}>
        {/* Command Console Desk + Glowing Holographic Monitors */}
        <PropGLB url={DESK_URL} position={[-0.6, 0.02, -2.1]} targetSize={1.08} />
        <mesh position={[-0.6, 1.48, -2.25]}>
          <boxGeometry args={[2.1, 0.68, 0.06]} />
          <meshBasicMaterial color={isSpeaking ? "#34D399" : "#22D3EE"} transparent opacity={0.48} />
        </mesh>
        {/* Sleek Sci-Fi Zero-G Pilot Chair (replaces wooden village chair!) */}
        <group position={[-2.2, 0.02, -0.6]} rotation={[0, Math.PI * 0.25, 0]} onClick={(e) => { e.stopPropagation(); onClickChair(); }}>
          <mesh position={[0, 0.24, 0]}>
            <cylinderGeometry args={[0.10, 0.28, 0.48, 16]} />
            <meshStandardMaterial color="#64748B" metalness={0.82} roughness={0.28} />
          </mesh>
          <mesh position={[0, 0.50, 0]} castShadow>
            <boxGeometry args={[0.68, 0.14, 0.64]} />
            <meshStandardMaterial color="#1E293B" metalness={0.5} roughness={0.45} />
          </mesh>
          <mesh position={[0, 0.96, -0.26]} rotation={[-0.12, 0, 0]} castShadow>
            <boxGeometry args={[0.66, 0.88, 0.14]} />
            <meshStandardMaterial color="#0F172A" metalness={0.55} roughness={0.4} />
          </mesh>
          <mesh position={[0, 1.38, -0.22]}>
            <boxGeometry args={[0.54, 0.10, 0.10]} />
            <meshBasicMaterial color="#22D3EE" />
          </mesh>
        </group>
        {/* Crew Sleep Pod */}
        <PropGLB url={BED_URL} position={[-4.5, 0.02, 0.8]} rotationY={Math.PI * 0.5} targetSize={0.92} />
        {/* Science Rack tucked cleanly left so Earth shines through viewport! */}
        <PropGLB url={BOOKCASE_URL} position={[-5.45, 0.02, -1.2]} rotationY={Math.PI * 0.5} targetSize={2.05} />
        <PropGLB url={BOTTLE_URL} position={[-0.1, 1.08, -2.0]} targetSize={0.34} />
        <PropGLB url={SCALE_URL} position={[-1.1, 1.08, -2.0]} targetSize={0.36} />
      </Suspense>

      {/* Brass & Titanium Observatory Telescope aimed STRAIGHT OUTWARD at the Moon (zero clipping with hero hat!) */}
      <group
        position={[2.45, 0.02, -2.72]}
        onClick={(e) => { e.stopPropagation(); onClickTelescope(); }}
      >
        {/* Tripod legs */}
        {[0, 2.094, 4.188].map((a, i) => (
          <mesh key={`leg-${i}`} position={[Math.cos(a) * 0.34, 0.62, Math.sin(a) * 0.34]} rotation={[Math.sin(a) * 0.38, 0, -Math.cos(a) * 0.38]} castShadow>
            <cylinderGeometry args={[0.032, 0.04, 1.38, 8]} />
            <meshStandardMaterial color="#94A3B8" metalness={0.8} roughness={0.3} />
          </mesh>
        ))}
        {/* Telescope Optical Tube aimed outward (-Z, tilted up toward Moon!) */}
        <group ref={scopeRef} position={[0, 1.30, 0]} rotation={[0.16, -0.18, 0]}>
          <mesh rotation={[Math.PI / 2, 0, 0]} castShadow>
            <cylinderGeometry args={[0.14, 0.19, 1.55, 20]} />
            <meshStandardMaterial color="#E2E8F0" metalness={0.78} roughness={0.22} />
          </mesh>
          <mesh position={[0, 0, -0.78]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.21, 0.21, 0.16, 20]} />
            <meshStandardMaterial color="#F59E0B" metalness={0.85} roughness={0.22} />
          </mesh>
          <mesh position={[0, 0, 0.78]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.07, 0.10, 0.22, 14]} />
            <meshStandardMaterial color="#334155" metalness={0.8} roughness={0.3} />
          </mesh>
          {/* Optical sight beam extending STRAIGHT OUTWARD (-Z) toward the Moon! */}
          <mesh position={[0, 0, -4.6]} rotation={[-Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.05, 0.55, 7.6, 16, 1, true]} />
            <meshBasicMaterial ref={pulseMatRef} color="#38BDF8" transparent opacity={0.26} depthWrite={false} side={THREE.DoubleSide} />
          </mesh>
        </group>
      </group>
    </group>
  );
}

useGLTF.preload(CHAIR_URL);
useGLTF.preload(TABLE_URL);
useGLTF.preload(DESK_URL);
useGLTF.preload(SOFA_URL);
useGLTF.preload(BOOKCASE_URL);
useGLTF.preload(BOTTLE_URL);
useGLTF.preload(PLANT_URL);
useGLTF.preload(BED_URL);
useGLTF.preload(CONE_URL);
useGLTF.preload(SCALE_URL);
useGLTF.preload(LANTERN_URL);
useGLTF.preload(SPORTS_CAR_URL);
useGLTF.preload(SUV_URL);
