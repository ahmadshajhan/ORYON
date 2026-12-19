import { useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Html } from "@react-three/drei";
import * as THREE from "three";
import type { ThemePalette } from "../theme";

interface PlanetSpec {
  name: string;
  dist: number;
  size: number;
  speed: number;
  color: string;
  hasRings?: boolean;
}

const PLANETS: PlanetSpec[] = [
  { name: "Mercury", dist: 1.0, size: 0.07, speed: 1.4, color: "#B8A99A" },
  { name: "Venus", dist: 1.45, size: 0.11, speed: 1.05, color: "#FFC247" },
  { name: "Earth", dist: 1.95, size: 0.12, speed: 0.85, color: "#35E08A" },
  { name: "Mars", dist: 2.45, size: 0.09, speed: 0.68, color: "#FF5A36" },
  { name: "Jupiter", dist: 3.3, size: 0.27, speed: 0.42, color: "#E8A054" },
  { name: "Saturn", dist: 4.35, size: 0.22, speed: 0.31, color: "#FFD27D", hasRings: true },
  { name: "Uranus", dist: 5.2, size: 0.15, speed: 0.22, color: "#B6F23C" },
  { name: "Neptune", dist: 5.9, size: 0.14, speed: 0.17, color: "#FF8C3B" },
];

interface Props {
  palette: ThemePalette;
  focusTarget?: string;
}

export function SolarSystemScene({ palette, focusTarget }: Props) {
  const [compactScale, setCompactScale] = useState(true);
  const planetRefs = useRef<Array<THREE.Group | null>>([]);
  const mult = compactScale ? 1.0 : 1.35;

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    PLANETS.forEach((p, idx) => {
      const grp = planetRefs.current[idx];
      if (!grp) return;
      const a = t * p.speed + idx * 1.1;
      const r = p.dist * mult;
      grp.position.set(Math.cos(a) * r, 0, Math.sin(a) * r);
    });
  });

  return (
    <group>
      {/* Sun Core */}
      <mesh onClick={() => setCompactScale((v) => !v)}>
        <sphereGeometry args={[0.48, 32, 32]} />
        <meshBasicMaterial color={palette.secondary} />
      </mesh>
      <mesh>
        <sphereGeometry args={[0.56, 24, 24]} />
        <meshBasicMaterial color={palette.primary} wireframe transparent opacity={0.45} />
      </mesh>

      {/* Orbit Rings & Planets */}
      {PLANETS.map((p, idx) => {
        const focused = focusTarget && p.name.toLowerCase().includes(focusTarget.toLowerCase());
        const r = p.dist * mult;
        return (
          <group key={p.name}>
            <mesh rotation={[Math.PI / 2, 0, 0]}>
              <torusGeometry args={[r, focused ? 0.012 : 0.005, 8, 96]} />
              <meshBasicMaterial
                color={focused ? palette.secondary : palette.primary}
                transparent
                opacity={focused ? 0.85 : 0.3}
              />
            </mesh>
            <group
              position={[Math.cos(idx * 1.1) * r, 0, Math.sin(idx * 1.1) * r]}
              ref={(el) => {
                planetRefs.current[idx] = el;
              }}
            >
              <mesh>
                <sphereGeometry args={[p.size * (focused ? 1.35 : 1), 20, 20]} />
                <meshBasicMaterial color={p.color} />
              </mesh>
              {p.hasRings && (
                <mesh rotation={[Math.PI / 2.6, 0.25, 0]}>
                  <ringGeometry args={[p.size * 1.45, p.size * 2.4, 48]} />
                  <meshBasicMaterial color={palette.secondary} side={THREE.DoubleSide} transparent opacity={0.75} />
                </mesh>
              )}
              <Html center position={[0, p.size + 0.14, 0]} style={{ pointerEvents: "none" }}>
                <div
                  className="font-hud"
                  style={{
                    fontSize: focused ? "12px" : "9px",
                    color: focused ? palette.secondary : palette.text,
                    background: "rgba(10, 8, 6, 0.72)",
                    padding: "1px 5px",
                    border: `1px solid ${focused ? palette.primary : "rgba(255,194,71,0.2)"}`,
                    borderRadius: "3px",
                    whiteSpace: "nowrap",
                  }}
                >
                  {p.name}
                </div>
              </Html>
            </group>
          </group>
        );
      })}
    </group>
  );
}
