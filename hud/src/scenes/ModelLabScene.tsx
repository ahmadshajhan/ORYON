import { useEffect, useRef, useState } from "react";
import { useFrame } from "@react-three/fiber";
import { Html } from "@react-three/drei";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { ThemePalette } from "../theme";

interface Props {
  palette: ThemePalette;
  glbUrl?: string | null;
}

export function ModelLabScene({ palette, glbUrl }: Props) {
  const rootRef = useRef<THREE.Group>(null);
  const [loadedObj, setLoadedObj] = useState<THREE.Object3D | null>(null);
  const [presetIdx, setPresetIdx] = useState(0);

  useEffect(() => {
    if (!glbUrl) {
      setLoadedObj(null);
      return;
    }
    const loader = new GLTFLoader();
    loader.load(
      glbUrl,
      (gltf) => {
        const box = new THREE.Box3().setFromObject(gltf.scene);
        const size = new THREE.Vector3();
        box.getSize(size);
        const maxDim = Math.max(size.x, size.y, size.z, 0.001);
        const scale = 2.6 / maxDim;
        gltf.scene.scale.setScalar(scale);
        const center = new THREE.Vector3();
        box.getCenter(center);
        gltf.scene.position.sub(center.multiplyScalar(scale));
        setLoadedObj(gltf.scene);
      },
      undefined,
      () => setLoadedObj(null),
    );
  }, [glbUrl]);

  useFrame((_, delta) => {
    if (rootRef.current) rootRef.current.rotation.y += delta * 0.35;
  });

  return (
    <group ref={rootRef}>
      {loadedObj ? (
        <primitive object={loadedObj} />
      ) : presetIdx % 2 === 0 ? (
        /* Procedural Mark-VII Arc Turbine CAD Assembly */
        <group>
          <mesh>
            <torusKnotGeometry args={[0.95, 0.24, 140, 24]} />
            <meshBasicMaterial color={palette.primary} wireframe transparent opacity={0.85} />
          </mesh>
          <mesh rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[1.45, 1.45, 0.25, 36, 1, true]} />
            <meshBasicMaterial color={palette.secondary} wireframe transparent opacity={0.5} />
          </mesh>
        </group>
      ) : (
        <group>
          <mesh>
            <dodecahedronGeometry args={[1.2, 1]} />
            <meshBasicMaterial color={palette.secondary} wireframe transparent opacity={0.85} />
          </mesh>
          <mesh>
            <octahedronGeometry args={[0.68, 0]} />
            <meshBasicMaterial color={palette.accent} wireframe transparent opacity={0.9} />
          </mesh>
        </group>
      )}
      <Html position={[0, -2.0, 0]} center>
        <button
          className="hud-btn"
          onClick={() => setPresetIdx((i) => i + 1)}
          style={{ whiteSpace: "nowrap" }}
        >
          {loadedObj ? "GLB Loaded" : "Cycle CAD Core"}
        </button>
      </Html>
    </group>
  );
}
