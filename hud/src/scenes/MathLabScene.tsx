import { useMemo } from "react";
import { Html, Line } from "@react-three/drei";
import * as THREE from "three";
import type { MathPayload } from "../types";
import type { ThemePalette } from "../theme";

interface Props {
  palette: ThemePalette;
  mathData: MathPayload | null;
}

function VectorArrow({
  coords,
  color,
  label,
}: {
  coords: number[];
  color: string;
  label: string;
}) {
  const vec = useMemo(() => {
    const x = coords[0] ?? 0;
    const y = coords[1] ?? 0;
    const z = coords[2] ?? 0;
    return new THREE.Vector3(x, y, z);
  }, [coords]);

  const len = vec.length();
  const scale = len > 3.5 ? 3.5 / len : 1.0;
  const end: [number, number, number] = [vec.x * scale, vec.y * scale, vec.z * scale];

  return (
    <group>
      <Line points={[[0, 0, 0], end]} color={color} lineWidth={3} />
      <mesh position={end}>
        <sphereGeometry args={[0.09, 12, 12]} />
        <meshBasicMaterial color={color} />
      </mesh>
      <Html position={end} distanceFactor={8} style={{ pointerEvents: "none" }}>
        <div
          className="font-mono-hud"
          style={{
            color,
            background: "rgba(10, 8, 6, 0.85)",
            padding: "2px 6px",
            border: `1px solid ${color}`,
            borderRadius: "3px",
            fontSize: "11px",
            whiteSpace: "nowrap",
          }}
        >
          {label} ({coords.map((v) => Number(v.toFixed(2))).join(", ")})
        </div>
      </Html>
    </group>
  );
}

export function MathLabScene({ palette, mathData }: Props) {
  const surfaceGeo = useMemo(() => {
    if (!mathData || mathData.mode !== "3d" || !mathData.x || !mathData.y || !mathData.z) return null;
    const xs = mathData.x;
    const ys = mathData.y;
    const zs = mathData.z;
    const nx = xs.length;
    const ny = ys.length;
    const geo = new THREE.PlaneGeometry(4, 4, nx - 1, ny - 1);
    const pos = geo.attributes.position;
    let idx = 0;
    for (let j = 0; j < ny; j++) {
      for (let i = 0; i < nx; i++) {
        const xv = (xs[i] / Math.max(Math.abs(xs[0]), Math.abs(xs[nx - 1]), 1)) * 2.2;
        const yv = (ys[j] / Math.max(Math.abs(ys[0]), Math.abs(ys[ny - 1]), 1)) * 2.2;
        const zv = Math.max(-2.2, Math.min(2.2, (zs[j]?.[i] ?? 0) * 0.25));
        pos.setXYZ(idx++, xv, zv, yv);
      }
    }
    geo.computeVertexNormals();
    return geo;
  }, [mathData]);

  const curvePts = useMemo(() => {
    if (!mathData || mathData.mode !== "2d" || !mathData.points) return null;
    return mathData.points.map((p) => [p[0] * 0.45, Math.max(-2.5, Math.min(2.5, p[1] * 0.25)), 0] as [number, number, number]);
  }, [mathData]);

  return (
    <group>
      {/* Coordinate Axes */}
      <Line points={[[-3, 0, 0], [3, 0, 0]]} color="#FF3B3B" lineWidth={1.2} />
      <Line points={[[0, -3, 0], [0, 3, 0]]} color="#35E08A" lineWidth={1.2} />
      <Line points={[[0, 0, -3], [0, 0, 3]]} color="#FFC247" lineWidth={1.2} />
      <gridHelper args={[6, 12, palette.primary, "#2D231A"]} />

      {/* 3D Vectors */}
      {mathData?.vectors?.map((v, i) => (
        <VectorArrow key={i} coords={v.coords} color={v.color || palette.primary} label={v.label} />
      ))}

      {/* 3D Surface z=f(x,y) */}
      {surfaceGeo && (
        <mesh geometry={surfaceGeo}>
          <meshBasicMaterial color={palette.secondary} wireframe transparent opacity={0.85} />
        </mesh>
      )}

      {/* 2D Curve y=f(x) */}
      {curvePts && curvePts.length >= 2 && (
        <Line points={curvePts} color={palette.primary} lineWidth={2.5} />
      )}
    </group>
  );
}
