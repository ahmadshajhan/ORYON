import { EffectComposer, Bloom } from "@react-three/postprocessing";

interface Props {
  intensity?: number;
}

export function WarmEffects({ intensity = 0.85 }: Props) {
  return (
    <EffectComposer multisampling={0}>
      <Bloom
        intensity={intensity}
        luminanceThreshold={0.22}
        luminanceSmoothing={0.4}
        mipmapBlur
      />
    </EffectComposer>
  );
}
