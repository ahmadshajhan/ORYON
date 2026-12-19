import { EffectComposer, Bloom } from "@react-three/postprocessing";
import type { RenderQuality } from "../types";

interface Props {
  intensity?: number;
  quality?: RenderQuality;
}

export function WarmEffects({ intensity = 0.85, quality = "HIGH" }: Props) {
  if (quality === "ECO") {
    return null;
  }
  const scaled = quality === "BALANCED" ? intensity * 0.55 : intensity;
  return (
    <EffectComposer multisampling={0}>
      <Bloom
        intensity={scaled}
        luminanceThreshold={0.22}
        luminanceSmoothing={0.4}
        mipmapBlur={quality === "HIGH"}
      />
    </EffectComposer>
  );
}
