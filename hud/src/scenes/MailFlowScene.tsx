import { useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import type { ThemePalette } from "../theme";

export interface MailEventItem {
  id: number;
  ts: number;
  stage: string;
  level: string;
  sender?: string;
  subject?: string;
  detail?: string;
}

export interface MailFlowState {
  mode: string;
  paused: boolean;
  needs_reauth: boolean;
  rules: {
    default_level?: string;
    category_levels?: Record<string, string>;
  };
  events: MailEventItem[];
  activeStage?: string;
  pending_auto_sends?: Array<{ action_id: string; recipient: string; subject: string; delay_sec: number }>;
}

interface MailFlowSceneProps {
  palette: ThemePalette;
  mailState: MailFlowState | null;
  privacyScreen: boolean;
  reduceMotion: boolean;
  onSelectCategoryRewire: (category: string, currentLevel: string) => void;
  onSelectStageNode: (stageId: string) => void;
}

interface GraphNode {
  id: string;
  label: string;
  kind: "category" | "stage" | "policy";
  pos: [number, number, number];
}

const CATEGORIES = [
  "personal",
  "meeting_ack",
  "newsletter",
  "financial",
  "legal",
  "security_codes",
  "medical",
];

const STAGES = [
  "ingest",
  "sanitize",
  "classify",
  "policy",
  "draft",
  "review",
  "send",
  "archive",
];

const LEVELS = ["L0", "L1", "L2", "L3", "L4"];

export function MailFlowScene({
  palette,
  mailState,
  reduceMotion,
  onSelectCategoryRewire,
  onSelectStageNode,
}: MailFlowSceneProps) {
  const pulseRef = useRef<THREE.Points>(null);

  const { nodes, edges } = useMemo(() => {
    const nodeList: GraphNode[] = [];
    // Input layer: Categories (x = -4.2)
    CATEGORIES.forEach((c, idx) => {
      nodeList.push({
        id: `cat:${c}`,
        label: c,
        kind: "category",
        pos: [-4.2, (CATEGORIES.length - 1) * 0.35 - idx * 0.7, 0.25],
      });
    });

    // Pipeline stage spine (x = -2.2 .. +2.6)
    STAGES.forEach((s, idx) => {
      nodeList.push({
        id: `stage:${s}`,
        label: s,
        kind: "stage",
        pos: [-2.1 + idx * 0.68, Math.sin(idx * 0.7) * 0.4, 0],
      });
    });

    // Output layer: Autonomy Levels L0-L4 (x = +4.2)
    LEVELS.forEach((lvl, idx) => {
      nodeList.push({
        id: `lvl:${lvl}`,
        label: lvl,
        kind: "policy",
        pos: [4.2, (LEVELS.length - 1) * 0.42 - idx * 0.84, -0.25],
      });
    });

    const nodeById = new Map(nodeList.map((n) => [n.id, n]));
    const catLevels = mailState?.rules?.category_levels ?? {};
    const defLvl = mailState?.rules?.default_level ?? "L2";

    const edgeList: Array<{
      id: string;
      from: GraphNode;
      to: GraphNode;
      kind: "spine" | "rewire" | "route";
      category?: string;
      level?: string;
      thickness: number;
    }> = [];

    // Category -> Ingest
    const ingestNode = nodeById.get("stage:ingest")!;
    CATEGORIES.forEach((c) => {
      const n = nodeById.get(`cat:${c}`)!;
      edgeList.push({
        id: `in:${c}`,
        from: n,
        to: ingestNode,
        kind: "route",
        category: c,
        thickness: 0.025,
      });
    });

    // Sequential Pipeline Spine
    for (let i = 0; i < STAGES.length - 1; i++) {
      edgeList.push({
        id: `spine:${STAGES[i]}->${STAGES[i + 1]}`,
        from: nodeById.get(`stage:${STAGES[i]}`)!,
        to: nodeById.get(`stage:${STAGES[i + 1]}`)!,
        kind: "spine",
        thickness: 0.04,
      });
    }

    // Category -> Autonomy Level axons (clickable to rewire!)
    CATEGORIES.forEach((c) => {
      const lvl = catLevels[c] ?? defLvl;
      const from = nodeById.get(`cat:${c}`)!;
      const to = nodeById.get(`lvl:${lvl}`) ?? nodeById.get("lvl:L2")!;
      edgeList.push({
        id: `rule:${c}->${lvl}`,
        from,
        to,
        kind: "rewire",
        category: c,
        level: lvl,
        thickness: lvl === "L3" || lvl === "L4" ? 0.036 : 0.022,
      });
    });

    return { nodes: nodeList, edges: edgeList };
  }, [mailState]);

  const stageCounts = useMemo(() => {
    const map: Record<string, number> = {};
    for (const ev of mailState?.events ?? []) {
      map[ev.stage] = (map[ev.stage] ?? 0) + 1;
    }
    return map;
  }, [mailState]);

  const pulseCount = Math.max(24, edges.length * 3);
  const pulseGeo = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(pulseCount * 3), 3));
    geo.setAttribute("color", new THREE.BufferAttribute(new Float32Array(pulseCount * 3), 3));
    return geo;
  }, [pulseCount]);

  useFrame(({ clock }) => {
    const pts = pulseRef.current;
    if (!pts || edges.length === 0) return;
    const t = clock.getElapsedTime();
    const speed = mailState?.paused ? 0.12 : reduceMotion ? 0.25 : 0.75;
    const posAttr = pts.geometry.getAttribute("position") as THREE.BufferAttribute;
    const colAttr = pts.geometry.getAttribute("color") as THREE.BufferAttribute;

    const cGold = new THREE.Color("#FFD166");
    const cViridian = new THREE.Color("#18E09F");
    const cRed = new THREE.Color("#FF3B30");

    for (let i = 0; i < pulseCount; i++) {
      const edge = edges[i % edges.length];
      const u = ((t * speed + i * 0.17) % 1 + 1) % 1;
      const x = THREE.MathUtils.lerp(edge.from.pos[0], edge.to.pos[0], u);
      const y = THREE.MathUtils.lerp(edge.from.pos[1], edge.to.pos[1], u);
      const z = THREE.MathUtils.lerp(edge.from.pos[2], edge.to.pos[2], u);
      posAttr.setXYZ(i, x, y, z);
      const col =
        edge.category === "financial" || edge.category === "legal" || edge.category === "security_codes" || edge.category === "medical"
          ? cRed
          : edge.level === "L3" || edge.level === "L4"
            ? cViridian
            : cGold;
      colAttr.setXYZ(i, col.r, col.g, col.b);
    }
    posAttr.needsUpdate = true;
    colAttr.needsUpdate = true;
  });

  const activeStage = mailState?.activeStage ?? "";

  return (
    <group>
      <ambientLight intensity={0.7} />
      <pointLight position={[4, 4, 5]} intensity={1.7} color={palette.secondary} />
      <pointLight position={[-4, -2, 4]} intensity={1.1} color={palette.primary} />

      {/* Neurons for Categories, Stages, and Autonomy Policy */}
      {nodes.map((n) => {
        const hitCount = n.kind === "stage" ? stageCounts[n.label] ?? 0 : 0;
        const isActive = n.kind === "stage" && activeStage === n.label;
        const isLocked =
          n.label === "financial" || n.label === "legal" || n.label === "security_codes" || n.label === "medical";
        const color =
          n.kind === "policy"
            ? n.label === "L0"
              ? "#FF3B30"
              : n.label === "L3" || n.label === "L4"
                ? "#18E09F"
                : palette.secondary
            : n.kind === "category"
              ? isLocked
                ? "#FF3B30"
                : palette.primary
              : isActive
                ? "#FFF1DC"
                : hitCount > 0
                  ? palette.secondary
                  : "#8B4B24";

        const radius =
          n.kind === "stage"
            ? 0.22 + Math.min(0.12, hitCount * 0.012) + (isActive ? 0.07 : 0)
            : 0.19;

        return (
          <mesh
            key={n.id}
            position={n.pos}
            onClick={(e) => {
              e.stopPropagation();
              if (n.kind === "stage") {
                onSelectStageNode(n.label);
              } else if (n.kind === "category") {
                const curLvl = mailState?.rules?.category_levels?.[n.label] ?? mailState?.rules?.default_level ?? "L2";
                onSelectCategoryRewire(n.label, curLvl);
              }
            }}
          >
            <sphereGeometry args={[radius, 18, 18]} />
            <meshStandardMaterial
              color={color}
              emissive={color}
              emissiveIntensity={isActive ? 0.95 : 0.4}
              roughness={0.25}
            />
          </mesh>
        );
      })}

      {/* Connecting Axons */}
      {edges.map((e) => {
        const p0 = new THREE.Vector3(...e.from.pos);
        const p1 = new THREE.Vector3(...e.to.pos);
        const mid = p0.clone().add(p1).multiplyScalar(0.5);
        const dir = p1.clone().sub(p0);
        const len = Math.max(0.01, dir.length());
        const quat = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());

        const color =
          e.kind === "spine"
            ? palette.secondary
            : e.level === "L0"
              ? "#FF3B30"
              : e.level === "L3" || e.level === "L4"
                ? "#18E09F"
                : palette.primary;

        return (
          <mesh
            key={e.id}
            position={[mid.x, mid.y, mid.z]}
            quaternion={quat}
            onClick={(ev) => {
              ev.stopPropagation();
              if (e.kind === "rewire" && e.category && e.level) {
                onSelectCategoryRewire(e.category, e.level);
              }
            }}
          >
            <cylinderGeometry args={[e.thickness, e.thickness, len, 8]} />
            <meshStandardMaterial
              color={color}
              transparent
              opacity={e.kind === "spine" ? 0.85 : 0.45}
              roughness={0.35}
            />
          </mesh>
        );
      })}

      {/* Animated message pulses */}
      <points ref={pulseRef} geometry={pulseGeo}>
        <pointsMaterial
          size={0.095}
          vertexColors
          transparent
          opacity={0.9}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </points>
    </group>
  );
}
