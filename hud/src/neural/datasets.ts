import { createMulberry32, type SampleBatch } from "./mlpEngine";

export type DatasetId = "xor" | "circles" | "moons" | "spiral" | "sine" | "digits";

export interface DatasetDescriptor {
  id: DatasetId;
  label: string;
  inputDim: number;
  outputDim: number;
  defaultLayers: number[];
  kind: "2d_classify" | "1d_regress" | "digits";
}

export const DATASETS: DatasetDescriptor[] = [
  { id: "xor", label: "XOR Quadrant", inputDim: 2, outputDim: 1, defaultLayers: [2, 6, 6, 1], kind: "2d_classify" },
  { id: "circles", label: "Concentric Rings", inputDim: 2, outputDim: 1, defaultLayers: [2, 8, 6, 1], kind: "2d_classify" },
  { id: "moons", label: "Twin Crescents", inputDim: 2, outputDim: 1, defaultLayers: [2, 8, 6, 1], kind: "2d_classify" },
  { id: "spiral", label: "Two Spirals", inputDim: 2, outputDim: 1, defaultLayers: [2, 12, 10, 6, 1], kind: "2d_classify" },
  { id: "sine", label: "Sine Wave", inputDim: 1, outputDim: 1, defaultLayers: [1, 10, 10, 1], kind: "1d_regress" },
  { id: "digits", label: "5x7 Digits (0-9)", inputDim: 35, outputDim: 10, defaultLayers: [35, 24, 16, 10], kind: "digits" },
];

// Clean 5x7 bitmaps for digits 0-9 used as base strokes + noisy jitter augmentation
const DIGIT_PATTERNS: string[][] = [
  ["01110", "10001", "10011", "10101", "11001", "10001", "01110"], // 0
  ["00100", "01100", "00100", "00100", "00100", "00100", "01110"], // 1
  ["01110", "10001", "00001", "00110", "01000", "10000", "11111"], // 2
  ["11110", "00001", "00001", "01110", "00001", "00001", "11110"], // 3
  ["00010", "00110", "01010", "10010", "11111", "00010", "00010"], // 4
  ["11111", "10000", "11110", "00001", "00001", "10001", "01110"], // 5
  ["01110", "10000", "10000", "11110", "10001", "10001", "01110"], // 6
  ["11111", "00001", "00010", "00100", "01000", "01000", "01000"], // 7
  ["01110", "10001", "10001", "01110", "10001", "10001", "01110"], // 8
  ["01110", "10001", "10001", "01111", "00001", "00001", "01110"], // 9
];

export function generateDataset(
  id: DatasetId,
  count = 200,
  noise = 0.08,
  seed = 101
): SampleBatch {
  const rng = createMulberry32(seed);
  const randn = () => {
    const u1 = Math.max(1e-7, rng());
    return Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * rng());
  };

  if (id === "digits") {
    const inputDim = 35;
    const outputDim = 10;
    const inputs = new Float32Array(count * inputDim);
    const targets = new Float32Array(count * outputDim);
    for (let s = 0; s < count; s++) {
      const digit = s % 10;
      const rows = DIGIT_PATTERNS[digit];
      targets[s * outputDim + digit] = 1;
      for (let r = 0; r < 7; r++) {
        for (let c = 0; c < 5; c++) {
          const base = rows[r][c] === "1" ? 0.92 : 0.04;
          const jitter = randn() * noise * 0.6;
          inputs[s * inputDim + r * 5 + c] = Math.max(0, Math.min(1, base + jitter));
        }
      }
    }
    return { inputs, targets, count, inputDim, outputDim };
  }

  if (id === "sine") {
    const inputs = new Float32Array(count);
    const targets = new Float32Array(count);
    for (let s = 0; s < count; s++) {
      const x = ((s / Math.max(1, count - 1)) * 2 - 1) * 1.0;
      inputs[s] = x;
      targets[s] = Math.sin(x * Math.PI) * 0.8 + randn() * noise * 0.5;
    }
    return { inputs, targets, count, inputDim: 1, outputDim: 1 };
  }

  const inputs = new Float32Array(count * 2);
  const targets = new Float32Array(count);
  const half = Math.floor(count / 2);

  for (let s = 0; s < count; s++) {
    let x = 0;
    let y = 0;
    let label = -1;

    if (id === "xor") {
      const q = s % 4;
      const sx = q === 0 || q === 2 ? 1 : -1;
      const sy = q === 0 || q === 1 ? 1 : -1;
      x = sx * (0.2 + rng() * 0.75) + randn() * noise * 0.4;
      y = sy * (0.2 + rng() * 0.75) + randn() * noise * 0.4;
      label = x * y >= 0 ? 1 : -1;
    } else if (id === "circles") {
      const inner = s < half;
      const radius = inner ? rng() * 0.45 : 0.65 + rng() * 0.35;
      const ang = rng() * Math.PI * 2;
      x = Math.cos(ang) * radius + randn() * noise * 0.4;
      y = Math.sin(ang) * radius + randn() * noise * 0.4;
      label = inner ? 1 : -1;
    } else if (id === "moons") {
      const upper = s < half;
      const idx = upper ? s : s - half;
      const t = (idx / Math.max(1, half)) * Math.PI;
      if (upper) {
        x = Math.cos(t) * 0.72 - 0.22 + randn() * noise * 0.45;
        y = Math.sin(t) * 0.72 - 0.12 + randn() * noise * 0.45;
        label = 1;
      } else {
        x = 0.22 - Math.cos(t) * 0.72 + randn() * noise * 0.45;
        y = 0.18 - Math.sin(t) * 0.72 + randn() * noise * 0.45;
        label = -1;
      }
    } else if (id === "spiral") {
      const armA = s < half;
      const idx = armA ? s : s - half;
      const n = Math.max(1, half);
      const r = (idx / n) * 0.92;
      const theta = ((1.75 * idx) / n) * 2 * Math.PI + (armA ? 0 : Math.PI);
      x = r * Math.sin(theta) + randn() * noise * 0.22;
      y = r * Math.cos(theta) + randn() * noise * 0.22;
      label = armA ? 1 : -1;
    }

    inputs[s * 2] = x;
    inputs[s * 2 + 1] = y;
    targets[s] = label;
  }

  return { inputs, targets, count, inputDim: 2, outputDim: 1 };
}

export function sliceMiniBatch(
  dataset: SampleBatch,
  batchSize: number,
  rng: () => number
): SampleBatch {
  if (batchSize >= dataset.count) return dataset;
  const inputs = new Float32Array(batchSize * dataset.inputDim);
  const targets = new Float32Array(batchSize * dataset.outputDim);
  for (let i = 0; i < batchSize; i++) {
    const idx = Math.floor(rng() * dataset.count);
    inputs.set(
      dataset.inputs.subarray(idx * dataset.inputDim, (idx + 1) * dataset.inputDim),
      i * dataset.inputDim
    );
    targets.set(
      dataset.targets.subarray(idx * dataset.outputDim, (idx + 1) * dataset.outputDim),
      i * dataset.outputDim
    );
  }
  return {
    inputs,
    targets,
    count: batchSize,
    inputDim: dataset.inputDim,
    outputDim: dataset.outputDim,
  };
}

export function rasterizeCanvasTo35(
  pixels: Uint8ClampedArray,
  width: number,
  height: number
): Float32Array {
  const out = new Float32Array(35);
  const cellW = width / 5;
  const cellH = height / 7;
  for (let r = 0; r < 7; r++) {
    for (let c = 0; c < 5; c++) {
      const x0 = Math.floor(c * cellW);
      const x1 = Math.max(x0 + 1, Math.floor((c + 1) * cellW));
      const y0 = Math.floor(r * cellH);
      const y1 = Math.max(y0 + 1, Math.floor((r + 1) * cellH));
      let sum = 0;
      let n = 0;
      for (let y = y0; y < y1; y++) {
        for (let x = x0; x < x1; x++) {
          const p = (y * width + x) * 4;
          const lum = (pixels[p] + pixels[p + 1] + pixels[p + 2]) / (3 * 255);
          sum += lum;
          n += 1;
        }
      }
      out[r * 5 + c] = n > 0 ? Math.min(1, sum / n) : 0;
    }
  }
  return out;
}
