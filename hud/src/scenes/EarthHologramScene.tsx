import { useMemo, useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Html } from "@react-three/drei";
import * as THREE from "three";
import type { ThemePalette } from "../theme";

interface CityPin {
  name: string;
  lat: number;
  lon: number;
  note: string;
}

const CITIES: CityPin[] = [
  { name: "Kochi", lat: 9.93, lon: 76.27, note: "Kerala Core Node" },
  { name: "Thiruvananthapuram", lat: 8.52, lon: 76.94, note: "South Terminal" },
  { name: "Bengaluru", lat: 12.97, lon: 77.59, note: "Tech Cluster" },
  { name: "Mumbai", lat: 19.07, lon: 72.88, note: "West Coast Hub" },
  { name: "Dubai", lat: 25.20, lon: 55.27, note: "Gulf Gateway" },
  { name: "London", lat: 51.51, lon: -0.13, note: "GMT Prime" },
  { name: "Tokyo", lat: 35.68, lon: 139.65, note: "East Pacific" },
  { name: "New York", lat: 40.71, lon: -74.01, note: "Atlantic Sector" },
];

// Compact offline landmass approximation boxes/ellipses (lat, lon, rLat, rLon)
const LAND_BLOBS: Array<[number, number, number, number]> = [
  [52, -105, 22, 32],   // North America
  [22, -98, 12, 12],    // Mexico / Central America
  [-14, -60, 26, 17],   // South America
  [49, 14, 13, 24],     // Europe
  [18, 20, 24, 22],     // North/Central Africa
  [-18, 24, 17, 13],    // Southern Africa
  [56, 85, 20, 56],     // North Asia / Siberia
  [33, 102, 16, 26],    // East Asia
  [20, 78, 13, 9],      // India & Kerala peninsula
  [24, 46, 12, 14],     // Middle East
  [-24, 134, 13, 19],   // Australia
  [73, -42, 10, 16],    // Greenland
  [-81, 0, 9, 180],     // Antarctica
];

function isLand(lat: number, lon: number): boolean {
  for (const [cLat, cLon, rLat, rLon] of LAND_BLOBS) {
    const dLat = (lat - cLat) / rLat;
    let dLon = lon - cLon;
    if (dLon > 180) dLon -= 360;
    if (dLon < -180) dLon += 360;
    const nLon = dLon / rLon;
    const jitter = Math.sin(lat * 0.37 + lon * 0.23) * 0.14;
    if (dLat * dLat + nLon * nLon < 1.0 + jitter) return true;
  }
  return false;
}

function latLonToVec3(lat: number, lon: number, radius: number): THREE.Vector3 {
  const phi = (90 - lat) * (Math.PI / 180);
  const theta = (lon + 180) * (Math.PI / 180);
  return new THREE.Vector3(
    -radius * Math.sin(phi) * Math.cos(theta),
    radius * Math.cos(phi),
    radius * Math.sin(phi) * Math.sin(theta),
  );
}

interface Props {
  palette: ThemePalette;
  focusTarget?: string;
}

export function EarthHologramScene({ palette, focusTarget }: Props) {
  const globeRef = useRef<THREE.Group>(null);
  const [selectedCity, setSelectedCity] = useState<CityPin | null>(CITIES[0]);

  const { landGeo, sunDir } = useMemo(() => {
    const now = new Date();
    const utcHours = now.getUTCHours() + now.getUTCMinutes() / 60;
    const subSolarLon = (12 - utcHours) * 15;
    const sunVec = latLonToVec3(12, subSolarLon, 1).normalize();

    const pts: number[] = [];
    const cols: number[] = [];
    const dayCol = new THREE.Color(palette.secondary);
    const nightCol = new THREE.Color(palette.primary).multiplyScalar(0.32);

    const samples = 11000;
    const golden = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < samples; i++) {
      const y = 1 - (i / (samples - 1)) * 2;
      const r = Math.sqrt(Math.max(0, 1 - y * y));
      const theta = golden * i;
      const x = Math.cos(theta) * r;
      const z = Math.sin(theta) * r;

      const lat = Math.asin(y) * (180 / Math.PI);
      const lon = Math.atan2(z, -x) * (180 / Math.PI) - 180;
      const normLon = ((lon + 540) % 360) - 180;

      if (!isLand(lat, normLon)) continue;

      const pos = latLonToVec3(lat, normLon, 1.85);
      pts.push(pos.x, pos.y, pos.z);

      const dot = pos.clone().normalize().dot(sunVec);
      const c = dot > 0 ? dayCol : nightCol;
      cols.push(c.r, c.g, c.b);
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
    geo.setAttribute("color", new THREE.Float32BufferAttribute(cols, 3));
    return { landGeo: geo, sunDir: sunVec };
  }, [palette.primary, palette.secondary]);

  useFrame((_, delta) => {
    if (!globeRef.current) return;
    if (!focusTarget) {
      globeRef.current.rotation.y += delta * 0.11;
    }
  });

  return (
    <group ref={globeRef}>
      {/* Warm Holographic Ocean Grid Wireframe (NO blue) */}
      <mesh>
        <sphereGeometry args={[1.82, 32, 24]} />
        <meshBasicMaterial color={palette.primary} wireframe transparent opacity={0.14} />
      </mesh>

      {/* Dotted Landmass with Day-Night Terminator */}
      <points geometry={landGeo}>
        <pointsMaterial size={0.03} vertexColors transparent opacity={0.95} />
      </points>

      {/* Terminator Ring */}
      <mesh quaternion={new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), sunDir)}>
        <torusGeometry args={[1.89, 0.008, 8, 96]} />
        <meshBasicMaterial color={palette.secondary} transparent opacity={0.45} />
      </mesh>

      {/* Orbital Telemetry Ring */}
      <mesh rotation={[Math.PI / 2.3, 0.2, 0]}>
        <torusGeometry args={[2.35, 0.012, 8, 96]} />
        <meshBasicMaterial color={palette.accent} transparent opacity={0.4} />
      </mesh>

      {/* City Light Markers */}
      {CITIES.map((city) => {
        const pos = latLonToVec3(city.lat, city.lon, 1.9);
        const isSel =
          selectedCity?.name === city.name ||
          (focusTarget && city.name.toLowerCase().includes(focusTarget.toLowerCase()));
        return (
          <group key={city.name} position={pos}>
            <mesh onClick={() => setSelectedCity(city)}>
              <sphereGeometry args={[isSel ? 0.055 : 0.035, 12, 12]} />
              <meshBasicMaterial color={isSel ? palette.accent : palette.secondary} />
            </mesh>
            {isSel && (
              <Html distanceFactor={8} style={{ pointerEvents: "none" }}>
                <div
                  className="hud-panel px-2 py-1 text-xs whitespace-nowrap"
                  style={{
                    borderColor: palette.primary,
                    color: palette.text,
                    background: "rgba(18, 13, 9, 0.9)",
                    padding: "4px 8px",
                    borderRadius: "4px",
                  }}
                >
                  <div className="font-hud" style={{ color: palette.secondary, fontSize: "10px" }}>
                    {city.name}
                  </div>
                  <div style={{ fontSize: "10px", color: palette.muted }}>
                    {city.lat.toFixed(2)}°, {city.lon.toFixed(2)}° — {city.note}
                  </div>
                </div>
              </Html>
            )}
          </group>
        );
      })}
    </group>
  );
}
