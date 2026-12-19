import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import type { AssistantState } from "../types";
import type { ThemePalette } from "../theme";

interface Props {
  palette: ThemePalette;
  audioLevel: number;
  assistantState: AssistantState;
}

export function CoreReactorScene({ palette, audioLevel, assistantState }: Props) {
  const outerRef = useRef<THREE.Group>(null);
  const midRef = useRef<THREE.Group>(null);
  const innerRef = useRef<THREE.Mesh>(null);
  const particlesRef = useRef<THREE.Points>(null);

  const particleGeo = useMemo(() => {
    const count = 420;
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      const r = 1.9 + Math.random() * 2.4;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
      pos[i * 3 + 2] = r * Math.cos(phi);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return geo;
  }, []);

  const segGeos = useMemo(() => {
    const buildArc = (radius: number, start: number, end: number) => {
      const pts: THREE.Vector3[] = [];
      const steps = 28;
      for (let i = 0; i <= steps; i++) {
        const a = start + (i / steps) * (end - start);
        pts.push(new THREE.Vector3(Math.cos(a) * radius, Math.sin(a) * radius, 0));
      }
      return new THREE.BufferGeometry().setFromPoints(pts);
    };
    const arcs: THREE.BufferGeometry[] = [];
    for (let i = 0; i < 6; i++) {
      const a0 = (i / 6) * Math.PI * 2 + 0.08;
      const a1 = ((i + 1) / 6) * Math.PI * 2 - 0.08;
      arcs.push(buildArc(1.68, a0, a1));
    }
    return arcs;
  }, []);

  useFrame(({ clock }, delta) => {
    const t = clock.getElapsedTime();
    const speedMult =
      assistantState === "THINKING"
        ? 2.4
        : assistantState === "LISTENING"
          ? 1.7
          : assistantState === "SPEAKING"
            ? 1.5 + audioLevel * 2.0
            : 0.55;

    if (outerRef.current) {
      outerRef.current.rotation.z += delta * 0.35 * speedMult;
      outerRef.current.rotation.x = Math.sin(t * 0.4) * 0.25;
    }
    if (midRef.current) {
      midRef.current.rotation.z -= delta * 0.65 * speedMult;
      midRef.current.rotation.y += delta * 0.45 * speedMult;
    }
    if (innerRef.current) {
      const pulse = 1 + audioLevel * 0.45 + Math.sin(t * (assistantState === "THINKING" ? 7 : 3)) * 0.06;
      innerRef.current.scale.setScalar(pulse);
    }
    if (particlesRef.current) {
      particlesRef.current.rotation.y += delta * 0.14 * speedMult;
    }
  });

  const activeColor =
    assistantState === "LISTENING"
      ? palette.accent
      : assistantState === "THINKING"
        ? palette.secondary
        : assistantState === "SPEAKING"
          ? palette.primary
          : palette.primary;

  return (
    <group>
      {/* Core Iron-Man Reactor Icosahedron */}
      <mesh ref={innerRef}>
        <icosahedronGeometry args={[0.72, 2]} />
        <meshBasicMaterial color={activeColor} wireframe transparent opacity={0.85} />
      </mesh>

      {/* Inner bright plasma sphere */}
      <mesh>
        <sphereGeometry args={[0.32 + audioLevel * 0.16, 24, 24]} />
        <meshBasicMaterial color={palette.secondary} transparent opacity={0.9} />
      </mesh>

      {/* Segmented Outer Arc Ring */}
      <group ref={outerRef}>
        {segGeos.map((geo, idx) => (
          <line key={idx}>
            <primitive object={geo} attach="geometry" />
            <lineBasicMaterial color={palette.secondary} transparent opacity={0.85} />
          </line>
        ))}
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[2.05, 0.015, 12, 96]} />
          <meshBasicMaterial color={activeColor} transparent opacity={0.55} />
        </mesh>
      </group>

      {/* Gyroscopic Gimbal Rings */}
      <group ref={midRef}>
        <mesh rotation={[0.6, 0.2, 0]}>
          <torusGeometry args={[1.32, 0.02, 12, 72]} />
          <meshBasicMaterial color={activeColor} transparent opacity={0.75} />
        </mesh>
        <mesh rotation={[-0.7, 0.9, 0.3]}>
          <torusGeometry args={[1.1, 0.015, 12, 64]} />
          <meshBasicMaterial color={palette.secondary} transparent opacity={0.65} />
        </mesh>
      </group>

      {/* Warm Orbital Dust */}
      <points ref={particlesRef} geometry={particleGeo}>
        <pointsMaterial color={palette.secondary} size={0.032} transparent opacity={0.7} />
      </points>
    </group>
  );
}
