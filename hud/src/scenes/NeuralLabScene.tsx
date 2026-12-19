import { useEffect, useMemo, useRef, useState } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import type { NeuralSnapshot } from "../neural/neuralWorker";
import type { ThemePalette } from "../theme";

export interface SelectedNeuralEntity {
  kind: "node" | "edge";
  index: number;
  weight?: number;
  grad?: number;
  bias?: number;
  act?: number;
  layer?: number;
  localIdx?: number;
}

interface NeuralLabSceneProps {
  palette: ThemePalette;
  snapshot: NeuralSnapshot | null;
  showGradients: boolean;
  connectMode: boolean;
  flyMode: boolean;
  clusterZoom: boolean;
  reduceMotion: boolean;
  selected: SelectedNeuralEntity | null;
  onSelect: (sel: SelectedNeuralEntity | null) => void;
  onConnectPair: (srcGlobal: number, dstGlobal: number) => void;
  onSetWeight: (edgeIndex: number, weight: number, recordUndo: boolean) => void;
}

const TEMP_MAT = new THREE.Matrix4();
const TEMP_QUAT = new THREE.Quaternion();
const TEMP_POS = new THREE.Vector3();
const TEMP_SCALE = new THREE.Vector3();
const UP_VEC = new THREE.Vector3(0, 1, 0);
const TEMP_COLOR = new THREE.Color();

export function NeuralLabScene({
  palette,
  snapshot,
  showGradients,
  connectMode,
  flyMode,
  clusterZoom,
  reduceMotion,
  selected,
  onSelect,
  onConnectPair,
  onSetWeight,
}: NeuralLabSceneProps) {
  const { camera } = useThree();
  const nodeMeshRef = useRef<THREE.InstancedMesh>(null);
  const edgeMeshRef = useRef<THREE.InstancedMesh>(null);
  const pulseRef = useRef<THREE.Points>(null);
  const connectStartRef = useRef<number | null>(null);
  const dragStateRef = useRef<{ edgeIdx: number; startY: number; startWeight: number } | null>(null);
  const [, setHoverTick] = useState(0);

  // Warm space starfield (zero blue/purple hues: ivory, ember, amber)
  const starsGeo = useMemo(() => {
    const count = 480;
    const pos = new Float32Array(count * 3);
    const col = new Float32Array(count * 3);
    const warmChoices = [
      new THREE.Color("#FFE8C8"),
      new THREE.Color("#FFAA5C"),
      new THREE.Color("#FF6B1A"),
      new THREE.Color("#FFF4E6"),
    ];
    for (let i = 0; i < count; i++) {
      const r = 14 + ((i * 73) % 100) * 0.22;
      const theta = ((i * 137.5) % 360) * (Math.PI / 180);
      const phi = Math.acos(1 - 2 * (((i * 29) % 97) / 97));
      pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
      pos[i * 3 + 2] = r * Math.cos(phi);
      const c = warmChoices[i % warmChoices.length];
      col[i * 3] = c.r;
      col[i * 3 + 1] = c.g;
      col[i * 3 + 2] = c.b;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
    return geo;
  }, []);

  // Optional keyboard WASD fly-through when flyMode enabled
  useEffect(() => {
    if (!flyMode) return;
    const onKey = (ev: KeyboardEvent) => {
      if ((ev.target as HTMLElement)?.tagName === "INPUT") return;
      const step = 0.45;
      if (ev.key === "w" || ev.key === "W" || ev.key === "ArrowUp") camera.position.z -= step;
      if (ev.key === "s" || ev.key === "S" || ev.key === "ArrowDown") camera.position.z += step;
      if (ev.key === "a" || ev.key === "A" || ev.key === "ArrowLeft") camera.position.x -= step;
      if (ev.key === "d" || ev.key === "D" || ev.key === "ArrowRight") camera.position.x += step;
      if (ev.key === "q" || ev.key === "Q") camera.position.y += step;
      if (ev.key === "e" || ev.key === "E") camera.position.y -= step;
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [flyMode, camera]);

  // Global pointer drag handler for live weight adjustment on clicked axon
  useEffect(() => {
    const onMove = (ev: PointerEvent) => {
      const ds = dragStateRef.current;
      if (!ds) return;
      const dy = ds.startY - ev.clientY;
      const nextW = Math.max(-4, Math.min(4, ds.startWeight + dy * 0.025));
      onSetWeight(ds.edgeIdx, nextW, false);
    };
    const onUp = () => {
      if (dragStateRef.current) {
        dragStateRef.current = null;
      }
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
  }, [onSetWeight]);

  // Semantic cluster fallback representation when network > 160 nodes and clusterZoom is active
  const useClusters = Boolean(
    snapshot && snapshot.nodePositions.length / 3 > 160 && clusterZoom
  );

  const layerSummaryNodes = useMemo(() => {
    if (!snapshot) return { count: 0, positions: new Float32Array(0), radii: new Float32Array(0) };
    if (!useClusters) {
      return {
        count: Math.min(5000, snapshot.nodePositions.length / 3),
        positions: snapshot.nodePositions,
        radii: null as Float32Array | null,
      };
    }
    const L = snapshot.layers.length;
    const positions = new Float32Array(L * 3);
    const radii = new Float32Array(L);
    const xSpan = Math.max(8, (L - 1) * 4.0);
    for (let l = 0; l < L; l++) {
      positions[l * 3] = L === 1 ? 0 : (l / (L - 1) - 0.5) * xSpan;
      positions[l * 3 + 1] = 0;
      positions[l * 3 + 2] = 0;
      radii[l] = Math.min(1.1, 0.25 + Math.log10(Math.max(1, snapshot.layers[l])) * 0.35);
    }
    return { count: L, positions, radii };
  }, [snapshot, useClusters]);

  const activeEdgeIndices = useMemo(() => {
    if (!snapshot || useClusters) return [] as number[];
    const ids: number[] = [];
    const maxRenderEdges = 1600;
    for (let e = 0; e < snapshot.edgeWeight.length && ids.length < maxRenderEdges; e++) {
      if (snapshot.edgeActive[e]) ids.push(e);
    }
    return ids;
  }, [snapshot, useClusters]);

  // Build pulse particle geometry for forward gold / backward crimson gradient wave
  const pulseCount = useClusters
    ? Math.max(24, (snapshot?.layers.length ?? 2) * 18)
    : Math.min(360, Math.max(32, activeEdgeIndices.length * 2));

  const pulseGeo = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const pos = new Float32Array(pulseCount * 3);
    const col = new Float32Array(pulseCount * 3);
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
    return geo;
  }, [pulseCount]);

  // Synchronize node & edge InstancedMesh transforms and warm colors
  useEffect(() => {
    if (!snapshot) return;
    const nodeMesh = nodeMeshRef.current;
    if (nodeMesh) {
      const nCount = layerSummaryNodes.count;
      nodeMesh.count = nCount;
      for (let i = 0; i < nCount; i++) {
        const x = layerSummaryNodes.positions[i * 3] ?? 0;
        const y = layerSummaryNodes.positions[i * 3 + 1] ?? 0;
        const z = layerSummaryNodes.positions[i * 3 + 2] ?? 0;
        const deleted = !useClusters && snapshot.nodeDeleted[i] === 1;
        const actMag = useClusters
          ? 0.65
          : Math.min(1, Math.abs(snapshot.nodeAct[i] ?? 0));
        const isSel = !useClusters && selected?.kind === "node" && selected.index === i;
        const isConnectSrc = connectStartRef.current === i;
        const baseScale = useClusters
          ? (layerSummaryNodes.radii?.[i] ?? 0.4)
          : deleted
            ? 0.04
            : 0.16 + actMag * 0.11 + (isSel || isConnectSrc ? 0.08 : 0);

        TEMP_POS.set(x, y, z);
        TEMP_QUAT.identity();
        TEMP_SCALE.set(baseScale, baseScale, baseScale);
        TEMP_MAT.compose(TEMP_POS, TEMP_QUAT, TEMP_SCALE);
        nodeMesh.setMatrixAt(i, TEMP_MAT);

        if (deleted) {
          TEMP_COLOR.set("#2A1812");
        } else if (isConnectSrc) {
          TEMP_COLOR.set("#FFF4DC");
        } else if (showGradients && !useClusters) {
          const dMag = Math.min(1, Math.abs(snapshot.nodeDelta[i] ?? 0) * 3.2);
          TEMP_COLOR.set("#4A140E").lerp(new THREE.Color("#FF3B30"), dMag);
        } else {
          // Dark ember -> warm ember -> gold -> white-hot cream
          if (actMag < 0.5) {
            TEMP_COLOR.set("#4D1E0B").lerp(new THREE.Color(palette.primary), actMag * 2);
          } else {
            TEMP_COLOR.set(palette.primary).lerp(new THREE.Color("#FFF2DC"), (actMag - 0.5) * 2);
          }
        }
        nodeMesh.setColorAt(i, TEMP_COLOR);
      }
      nodeMesh.instanceMatrix.needsUpdate = true;
      if (nodeMesh.instanceColor) nodeMesh.instanceColor.needsUpdate = true;
    }

    const edgeMesh = edgeMeshRef.current;
    if (edgeMesh) {
      if (useClusters) {
        const L = snapshot.layers.length;
        const segs = Math.max(0, L - 1);
        edgeMesh.count = segs;
        for (let l = 0; l < segs; l++) {
          const p0 = new THREE.Vector3(layerSummaryNodes.positions[l * 3], 0, 0);
          const p1 = new THREE.Vector3(layerSummaryNodes.positions[(l + 1) * 3], 0, 0);
          const mid = p0.clone().add(p1).multiplyScalar(0.5);
          const dir = p1.clone().sub(p0);
          const len = Math.max(0.01, dir.length());
          TEMP_QUAT.setFromUnitVectors(UP_VEC, dir.normalize());
          TEMP_SCALE.set(0.11, len, 0.11);
          TEMP_MAT.compose(mid, TEMP_QUAT, TEMP_SCALE);
          edgeMesh.setMatrixAt(l, TEMP_MAT);
          TEMP_COLOR.set(palette.secondary);
          edgeMesh.setColorAt(l, TEMP_COLOR);
        }
      } else {
        edgeMesh.count = activeEdgeIndices.length;
        const p0 = new THREE.Vector3();
        const p1 = new THREE.Vector3();
        const mid = new THREE.Vector3();
        const dir = new THREE.Vector3();
        for (let k = 0; k < activeEdgeIndices.length; k++) {
          const e = activeEdgeIndices[k];
          const src = snapshot.edgeSrc[e];
          const dst = snapshot.edgeDst[e];
          p0.set(snapshot.nodePositions[src * 3], snapshot.nodePositions[src * 3 + 1], snapshot.nodePositions[src * 3 + 2]);
          p1.set(snapshot.nodePositions[dst * 3], snapshot.nodePositions[dst * 3 + 1], snapshot.nodePositions[dst * 3 + 2]);
          mid.addVectors(p0, p1).multiplyScalar(0.5);
          dir.subVectors(p1, p0);
          const len = Math.max(0.001, dir.length());
          TEMP_QUAT.setFromUnitVectors(UP_VEC, dir.divideScalar(len));

          const w = snapshot.edgeWeight[e] ?? 0;
          const g = snapshot.edgeGrad[e] ?? 0;
          const isSel = selected?.kind === "edge" && selected.index === e;
          const radius = 0.01 + Math.min(2.5, Math.abs(w)) * 0.016 + (isSel ? 0.018 : 0);
          TEMP_SCALE.set(radius, len, radius);
          TEMP_MAT.compose(mid, TEMP_QUAT, TEMP_SCALE);
          edgeMesh.setMatrixAt(k, TEMP_MAT);

          if (isSel) {
            TEMP_COLOR.set("#FFF1DC");
          } else if (showGradients) {
            const gm = Math.min(1, Math.abs(g) * 4.5);
            TEMP_COLOR.set("#591C10").lerp(new THREE.Color(g >= 0 ? "#FF3B30" : "#7CE850"), gm);
          } else {
            // Positive = ember/gold, Negative = emerald viridian (#18E09F, hue ~160 deg)
            const mag = Math.min(1, Math.abs(w) / 1.5);
            if (w >= 0) {
              TEMP_COLOR.set("#5A2D12").lerp(new THREE.Color("#F5A623"), 0.25 + mag * 0.75);
            } else {
              TEMP_COLOR.set("#0E4A36").lerp(new THREE.Color("#18E09F"), 0.25 + mag * 0.75);
            }
          }
          edgeMesh.setColorAt(k, TEMP_COLOR);
        }
      }
      edgeMesh.instanceMatrix.needsUpdate = true;
      if (edgeMesh.instanceColor) edgeMesh.instanceColor.needsUpdate = true;
    }
  }, [snapshot, layerSummaryNodes, activeEdgeIndices, useClusters, showGradients, selected, palette]);

  // Animate forward data pulses & backprop error wave pulses cleanly
  useFrame(({ clock }) => {
    const pts = pulseRef.current;
    if (!pts || !snapshot) return;
    const t = clock.getElapsedTime();
    const speed = snapshot.running ? (reduceMotion ? 0.3 : 1.05) : 0.2;
    const posAttr = pts.geometry.getAttribute("position") as THREE.BufferAttribute;
    const colAttr = pts.geometry.getAttribute("color") as THREE.BufferAttribute;
    const fwdColor = new THREE.Color("#FFD166");
    const backColor = new THREE.Color("#FF3B30");

    if (useClusters) {
      const L = snapshot.layers.length;
      const segs = Math.max(1, L - 1);
      for (let i = 0; i < pulseCount; i++) {
        const seg = i % segs;
        const isBack = showGradients && i % 2 === 1;
        const prog = ((t * speed + i * 0.13) % 1 + 1) % 1;
        const u = isBack ? 1 - prog : prog;
        const x0 = layerSummaryNodes.positions[seg * 3] ?? 0;
        const x1 = layerSummaryNodes.positions[(seg + 1) * 3] ?? 0;
        posAttr.setXYZ(i, THREE.MathUtils.lerp(x0, x1, u), Math.sin(u * Math.PI + i) * 0.15, Math.cos(u * Math.PI + i) * 0.15);
        const c = isBack ? backColor : fwdColor;
        colAttr.setXYZ(i, c.r, c.g, c.b);
      }
    } else if (activeEdgeIndices.length > 0) {
      for (let i = 0; i < pulseCount; i++) {
        const e = activeEdgeIndices[i % activeEdgeIndices.length];
        const src = snapshot.edgeSrc[e];
        const dst = snapshot.edgeDst[e];
        const isBack = showGradients && i % 3 === 1;
        const prog = ((t * speed + (i * 0.19) % 1) % 1 + 1) % 1;
        const u = isBack ? 1 - prog : prog;
        const x = THREE.MathUtils.lerp(snapshot.nodePositions[src * 3], snapshot.nodePositions[dst * 3], u);
        const y = THREE.MathUtils.lerp(snapshot.nodePositions[src * 3 + 1], snapshot.nodePositions[dst * 3 + 1], u);
        const z = THREE.MathUtils.lerp(snapshot.nodePositions[src * 3 + 2], snapshot.nodePositions[dst * 3 + 2], u);
        posAttr.setXYZ(i, x, y, z);
        const c = isBack ? backColor : fwdColor;
        colAttr.setXYZ(i, c.r, c.g, c.b);
      }
    }
    posAttr.needsUpdate = true;
    colAttr.needsUpdate = true;
  });

  const handleNodeClick = (instanceId: number | undefined) => {
    if (instanceId === undefined || !snapshot || useClusters) return;
    if (connectMode) {
      if (connectStartRef.current === null) {
        connectStartRef.current = instanceId;
        setHoverTick((t) => t + 1);
      } else {
        const src = connectStartRef.current;
        connectStartRef.current = null;
        if (src !== instanceId) onConnectPair(src, instanceId);
        setHoverTick((t) => t + 1);
      }
      return;
    }

    let layer = 0;
    let remaining = instanceId;
    for (let l = 0; l < snapshot.layers.length; l++) {
      if (remaining < snapshot.layers[l]) {
        layer = l;
        break;
      }
      remaining -= snapshot.layers[l];
    }
    onSelect({
      kind: "node",
      index: instanceId,
      layer,
      localIdx: remaining,
      bias: snapshot.bias[instanceId] ?? 0,
      act: snapshot.nodeAct[instanceId] ?? 0,
      grad: snapshot.nodeDelta[instanceId] ?? 0,
    });
  };

  const handleEdgeDown = (instanceId: number | undefined, clientY: number) => {
    if (instanceId === undefined || !snapshot || useClusters) return;
    const edgeIdx = activeEdgeIndices[instanceId];
    if (edgeIdx === undefined) return;
    const w = snapshot.edgeWeight[edgeIdx] ?? 0;
    dragStateRef.current = { edgeIdx, startY: clientY, startWeight: w };
    onSelect({
      kind: "edge",
      index: edgeIdx,
      weight: w,
      grad: snapshot.edgeGrad[edgeIdx] ?? 0,
    });
  };

  return (
    <group>
      {/* Warm background starfield */}
      <points geometry={starsGeo}>
        <pointsMaterial size={0.07} vertexColors transparent opacity={0.75} depthWrite={false} />
      </points>

      <ambientLight intensity={0.65} />
      <pointLight position={[4, 5, 5]} intensity={1.8} color={palette.secondary} />
      <pointLight position={[-5, -3, -4]} intensity={1.1} color={palette.primary} />

      {/* Neurons */}
      <instancedMesh
        ref={nodeMeshRef}
        args={[undefined, undefined, 5000]}
        onClick={(e) => {
          e.stopPropagation();
          handleNodeClick(e.instanceId);
        }}
      >
        <sphereGeometry args={[1, 18, 18]} />
        <meshStandardMaterial roughness={0.25} metalness={0.35} emissive={palette.primary} emissiveIntensity={0.25} />
      </instancedMesh>

      {/* Axons */}
      <instancedMesh
        ref={edgeMeshRef}
        args={[undefined, undefined, 2000]}
        onPointerDown={(e) => {
          e.stopPropagation();
          handleEdgeDown(e.instanceId, e.clientY);
        }}
      >
        <cylinderGeometry args={[1, 1, 1, 8]} />
        <meshStandardMaterial roughness={0.35} metalness={0.2} transparent opacity={0.85} />
      </instancedMesh>

      {/* Forward / Backprop pulses */}
      <points ref={pulseRef} geometry={pulseGeo}>
        <pointsMaterial size={0.095} vertexColors transparent opacity={0.95} blending={THREE.AdditiveBlending} depthWrite={false} />
      </points>
    </group>
  );
}
