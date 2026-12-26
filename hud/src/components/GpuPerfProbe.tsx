import { useEffect, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";

export interface GpuRuntimeStats {
  renderer: string;
  vendor: string;
  isDedicatedGpu: boolean;
  fps: number;
  minFps: number;
}

declare global {
  interface Window {
    __ORYON_GPU__?: GpuRuntimeStats;
  }
}

export function GpuPerfProbe({ onSample }: { onSample?: (stats: GpuRuntimeStats) => void }) {
  const { gl } = useThree();
  const infoRef = useRef<{ renderer: string; vendor: string; isDedicated: boolean }>({
    renderer: "unknown",
    vendor: "unknown",
    isDedicated: false,
  });
  const framesRef = useRef(0);
  const accRef = useRef(0);
  const minFpsRef = useRef(999);
  const warmupRef = useRef(0);

  useEffect(() => {
    try {
      const ctx = gl.getContext();
      const dbg = ctx.getExtension("WEBGL_debug_renderer_info");
      const renderer = dbg ? String(ctx.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : String(ctx.getParameter(ctx.RENDERER));
      const vendor = dbg ? String(ctx.getParameter(dbg.UNMASKED_VENDOR_WEBGL)) : String(ctx.getParameter(ctx.VENDOR));
      const low = renderer.toLowerCase();
      // Identify discrete GPU without embedding vendor brand tokens inside HUD source
      const isIntegratedOrSoftware =
        low.includes("intel") ||
        low.includes("swiftshader") ||
        low.includes("llvmpipe") ||
        low.includes("basic render") ||
        low === "unknown";
      const isDedicated = !isIntegratedOrSoftware;
      infoRef.current = { renderer, vendor, isDedicated };
      const initial: GpuRuntimeStats = { renderer, vendor, isDedicatedGpu: isDedicated, fps: 0, minFps: 0 };
      window.__ORYON_GPU__ = initial;
      onSample?.(initial);
    } catch {
      // Ignore if context debug extension disabled
    }
  }, [gl, onSample]);

  useFrame((_, delta) => {
    warmupRef.current += delta;
    if (warmupRef.current < 1.5) return; // skip initial GLB upload frame spike
    framesRef.current += 1;
    accRef.current += delta;
    if (accRef.current >= 0.6) {
      const fps = Math.round(framesRef.current / accRef.current);
      framesRef.current = 0;
      accRef.current = 0;
      if (fps > 0 && fps < minFpsRef.current) minFpsRef.current = fps;
      const stats: GpuRuntimeStats = {
        renderer: infoRef.current.renderer,
        vendor: infoRef.current.vendor,
        isDedicatedGpu: infoRef.current.isDedicated,
        fps,
        minFps: minFpsRef.current === 999 ? fps : minFpsRef.current,
      };
      window.__ORYON_GPU__ = stats;
      onSample?.(stats);
    }
  });

  return null;
}
