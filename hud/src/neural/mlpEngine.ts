export type ActivationType = "relu" | "leaky_relu" | "tanh" | "sigmoid" | "linear" | "softmax";
export type OptimizerType = "adam" | "sgd";
export type LossType = "mse" | "cross_entropy";

export interface HyperParams {
  learningRate: number;
  optimizer: OptimizerType;
  loss: LossType;
  activation: Exclude<ActivationType, "softmax">;
  outputActivation: ActivationType;
  l2: number;
  batchSize: number;
}

export interface SerializedEdge {
  srcLayer: number;
  srcIdx: number;
  dstLayer: number;
  dstIdx: number;
  weight: number;
  active: boolean;
}

export interface SerializedNetwork {
  version: number;
  seed: number;
  layers: number[];
  params: HyperParams;
  stepCount: number;
  biases: number[];
  nodeDeleted: boolean[];
  nodePositions: number[];
  edges: SerializedEdge[];
}

export interface TrainMetrics {
  step: number;
  loss: number;
  accuracy: number;
  gradNorm: number;
  stepMs: number;
  activeParams: number;
  histogram: { bins: number[]; min: number; max: number };
}

export interface GradCheckReport {
  maxAbsError: number;
  maxRelError: number;
  checkedWeights: number;
  checkedBiases: number;
  passed: boolean;
}

export interface SampleBatch {
  inputs: Float32Array;
  targets: Float32Array;
  count: number;
  inputDim: number;
  outputDim: number;
}

export function createMulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function randn(rng: () => number): number {
  const u1 = Math.max(1e-7, rng());
  const u2 = rng();
  return Math.sqrt(-2.0 * Math.log(u1)) * Math.cos(2.0 * Math.PI * u2);
}

function activateScalar(z: number, kind: ActivationType): number {
  switch (kind) {
    case "relu":
      return z > 0 ? z : 0;
    case "leaky_relu":
      return z > 0 ? z : 0.05 * z;
    case "tanh":
      return Math.tanh(z);
    case "sigmoid": {
      if (z >= 0) {
        const ez = Math.exp(-z);
        return 1 / (1 + ez);
      }
      const ez = Math.exp(z);
      return ez / (1 + ez);
    }
    case "linear":
    case "softmax":
      return z;
  }
}

function activateDerivFromZ(z: number, a: number, kind: ActivationType): number {
  switch (kind) {
    case "relu":
      return z > 0 ? 1 : 0;
    case "leaky_relu":
      return z > 0 ? 1 : 0.05;
    case "tanh":
      return 1 - a * a;
    case "sigmoid":
      return a * (1 - a);
    case "linear":
    case "softmax":
      return 1;
  }
}

function defaultNodeLayout(layers: number[]): Float32Array {
  const total = layers.reduce((s, n) => s + n, 0);
  const pos = new Float32Array(total * 3);
  const layerCount = layers.length;
  const xSpan = Math.max(8, (layerCount - 1) * 4.0);
  let offset = 0;
  for (let l = 0; l < layerCount; l++) {
    const n = layers[l];
    const x = layerCount === 1 ? 0 : (l / (layerCount - 1) - 0.5) * xSpan;
    const cols = n > 24 ? Math.ceil(Math.sqrt(n)) : 1;
    const rows = Math.ceil(n / cols);
    for (let i = 0; i < n; i++) {
      let y = 0;
      let z = 0;
      if (cols === 1) {
        const spacing = n > 12 ? 0.45 : 0.85;
        y = ((n - 1) * 0.5 - i) * spacing;
        z = Math.sin(i * 0.7 + l * 1.1) * 0.35;
      } else {
        const r = Math.floor(i / cols);
        const c = i % cols;
        const gridStep = n > 400 ? 0.22 : 0.42;
        y = ((rows - 1) * 0.5 - r) * gridStep;
        z = (c - (cols - 1) * 0.5) * gridStep;
      }
      const g = offset + i;
      pos[g * 3] = x;
      pos[g * 3 + 1] = y;
      pos[g * 3 + 2] = z;
    }
    offset += n;
  }
  return pos;
}

export class MlpEngine {
  layers: number[];
  layerOffsets: number[];
  totalNodes: number;
  seed: number;
  params: HyperParams;
  stepCount = 0;

  // Per-neuron typed arrays
  bias: Float32Array;
  biasGrad: Float32Array;
  biasM: Float32Array;
  biasV: Float32Array;
  nodeLayer: Int32Array;
  nodeDeleted: Uint8Array;
  nodePositions: Float32Array;
  nodeZ: Float32Array;
  nodeAct: Float32Array;
  nodeDelta: Float32Array;

  // Edge struct-of-arrays grouped by destination layer (1..L-1)
  edgeCount = 0;
  edgeSrc: Int32Array = new Int32Array(0);
  edgeDst: Int32Array = new Int32Array(0);
  edgeWeight: Float32Array = new Float32Array(0);
  edgeGrad: Float32Array = new Float32Array(0);
  edgeM: Float32Array = new Float32Array(0);
  edgeV: Float32Array = new Float32Array(0);
  edgeActive: Uint8Array = new Uint8Array(0);
  edgeLayerStart: Int32Array = new Int32Array(0);
  edgeLayerEnd: Int32Array = new Int32Array(0);

  // Undo/redo snapshots (JSON strings of SerializedNetwork)
  private undoStack: string[] = [];
  private redoStack: string[] = [];
  private readonly maxHistory = 40;

  lastMetrics: TrainMetrics = {
    step: 0,
    loss: 0,
    accuracy: 0,
    gradNorm: 0,
    stepMs: 0,
    activeParams: 0,
    histogram: { bins: new Array(16).fill(0), min: -2, max: 2 },
  };

  constructor(
    layers: number[] = [2, 8, 8, 1],
    params?: Partial<HyperParams>,
    seed = 42,
    sparseMaxFanIn = 0
  ) {
    this.layers = layers.slice();
    this.seed = seed;
    this.params = {
      learningRate: params?.learningRate ?? 0.03,
      optimizer: params?.optimizer ?? "adam",
      loss: params?.loss ?? (layers[layers.length - 1] > 1 ? "cross_entropy" : "mse"),
      activation: params?.activation ?? "tanh",
      outputActivation:
        params?.outputActivation ?? (layers[layers.length - 1] > 1 ? "softmax" : "tanh"),
      l2: params?.l2 ?? 0.0005,
      batchSize: params?.batchSize ?? 32,
    };

    this.layerOffsets = [];
    let total = 0;
    for (const sz of this.layers) {
      this.layerOffsets.push(total);
      total += sz;
    }
    this.totalNodes = total;

    this.bias = new Float32Array(total);
    this.biasGrad = new Float32Array(total);
    this.biasM = new Float32Array(total);
    this.biasV = new Float32Array(total);
    this.nodeLayer = new Int32Array(total);
    this.nodeDeleted = new Uint8Array(total);
    this.nodePositions = defaultNodeLayout(this.layers);
    this.nodeZ = new Float32Array(total);
    this.nodeAct = new Float32Array(total);
    this.nodeDelta = new Float32Array(total);

    for (let l = 0; l < this.layers.length; l++) {
      const start = this.layerOffsets[l];
      const count = this.layers[l];
      for (let i = 0; i < count; i++) {
        this.nodeLayer[start + i] = l;
      }
    }

    this.initConnections(sparseMaxFanIn);
  }

  private initConnections(sparseMaxFanIn = 0): void {
    const rng = createMulberry32(this.seed);
    const L = this.layers.length;
    const srcList: number[] = [];
    const dstList: number[] = [];
    const wList: number[] = [];

    this.edgeLayerStart = new Int32Array(L);
    this.edgeLayerEnd = new Int32Array(L);

    for (let l = 1; l < L; l++) {
      this.edgeLayerStart[l] = srcList.length;
      const inN = this.layers[l - 1];
      const outN = this.layers[l];
      const inStart = this.layerOffsets[l - 1];
      const outStart = this.layerOffsets[l];
      const fanIn = sparseMaxFanIn > 0 ? Math.min(inN, sparseMaxFanIn) : inN;
      const isRelu =
        l < L - 1 && (this.params.activation === "relu" || this.params.activation === "leaky_relu");
      const scale = isRelu ? Math.sqrt(2.0 / Math.max(1, fanIn)) : Math.sqrt(1.0 / Math.max(1, fanIn));

      for (let j = 0; j < outN; j++) {
        const dst = outStart + j;
        this.bias[dst] = isRelu ? 0.01 : 0.0;
        if (sparseMaxFanIn > 0 && inN > sparseMaxFanIn) {
          const picked = new Set<number>();
          while (picked.size < fanIn) {
            picked.add(Math.floor(rng() * inN));
          }
          for (const i of picked) {
            srcList.push(inStart + i);
            dstList.push(dst);
            wList.push(randn(rng) * scale);
          }
        } else {
          for (let i = 0; i < inN; i++) {
            srcList.push(inStart + i);
            dstList.push(dst);
            wList.push(randn(rng) * scale);
          }
        }
      }
      this.edgeLayerEnd[l] = srcList.length;
    }

    this.setEdges(srcList, dstList, wList);
    this.lastMetrics.activeParams = this.countActiveParams();
    this.lastMetrics.histogram = this.computeWeightHistogram();
  }

  private setEdges(
    srcList: number[],
    dstList: number[],
    wList: number[],
    activeList?: boolean[]
  ): void {
    const E = srcList.length;
    this.edgeCount = E;
    this.edgeSrc = Int32Array.from(srcList);
    this.edgeDst = Int32Array.from(dstList);
    this.edgeWeight = Float32Array.from(wList);
    this.edgeGrad = new Float32Array(E);
    this.edgeM = new Float32Array(E);
    this.edgeV = new Float32Array(E);
    this.edgeActive = new Uint8Array(E);
    if (activeList) {
      for (let e = 0; e < E; e++) {
        this.edgeActive[e] = activeList[e] ? 1 : 0;
      }
    } else {
      this.edgeActive.fill(1);
    }
  }

  pushSnapshot(): void {
    const snap = JSON.stringify(this.toJSON());
    this.undoStack.push(snap);
    if (this.undoStack.length > this.maxHistory) {
      this.undoStack.shift();
    }
    this.redoStack.length = 0;
  }

  canUndo(): boolean {
    return this.undoStack.length > 0;
  }

  canRedo(): boolean {
    return this.redoStack.length > 0;
  }

  undo(): boolean {
    const prev = this.undoStack.pop();
    if (!prev) return false;
    this.redoStack.push(JSON.stringify(this.toJSON()));
    this.loadJSON(JSON.parse(prev) as SerializedNetwork, false);
    return true;
  }

  redo(): boolean {
    const next = this.redoStack.pop();
    if (!next) return false;
    this.undoStack.push(JSON.stringify(this.toJSON()));
    this.loadJSON(JSON.parse(next) as SerializedNetwork, false);
    return true;
  }

  globalNodeIndex(layer: number, idx: number): number {
    return this.layerOffsets[layer] + idx;
  }

  nodeLocalCoord(globalIdx: number): { layer: number; idx: number } {
    const layer = this.nodeLayer[globalIdx];
    return { layer, idx: globalIdx - this.layerOffsets[layer] };
  }

  forwardOne(input: ArrayLike<number>): Float32Array {
    const inSize = this.layers[0];
    for (let i = 0; i < inSize; i++) {
      const val = i < input.length ? Number(input[i]) : 0;
      this.nodeZ[i] = val;
      this.nodeAct[i] = this.nodeDeleted[i] ? 0 : val;
    }

    const L = this.layers.length;
    for (let l = 1; l < L; l++) {
      const startNode = this.layerOffsets[l];
      const count = this.layers[l];
      for (let i = 0; i < count; i++) {
        const g = startNode + i;
        this.nodeZ[g] = this.nodeDeleted[g] ? 0 : this.bias[g];
      }

      const eStart = this.edgeLayerStart[l];
      const eEnd = this.edgeLayerEnd[l];
      for (let e = eStart; e < eEnd; e++) {
        if (!this.edgeActive[e]) continue;
        const src = this.edgeSrc[e];
        const dst = this.edgeDst[e];
        this.nodeZ[dst] += this.nodeAct[src] * this.edgeWeight[e];
      }

      const isOut = l === L - 1;
      const actKind: ActivationType = isOut ? this.params.outputActivation : this.params.activation;
      if (isOut && actKind === "softmax") {
        let maxZ = -Infinity;
        for (let i = 0; i < count; i++) {
          const g = startNode + i;
          if (!this.nodeDeleted[g] && this.nodeZ[g] > maxZ) {
            maxZ = this.nodeZ[g];
          }
        }
        let sumExp = 0;
        for (let i = 0; i < count; i++) {
          const g = startNode + i;
          if (this.nodeDeleted[g]) {
            this.nodeAct[g] = 0;
          } else {
            const ex = Math.exp(this.nodeZ[g] - maxZ);
            this.nodeAct[g] = ex;
            sumExp += ex;
          }
        }
        const inv = sumExp > 0 ? 1 / sumExp : 1;
        for (let i = 0; i < count; i++) {
          const g = startNode + i;
          if (!this.nodeDeleted[g]) {
            this.nodeAct[g] *= inv;
          }
        }
      } else {
        for (let i = 0; i < count; i++) {
          const g = startNode + i;
          this.nodeAct[g] = this.nodeDeleted[g] ? 0 : activateScalar(this.nodeZ[g], actKind);
        }
      }
    }

    const outStart = this.layerOffsets[L - 1];
    const outCount = this.layers[L - 1];
    return this.nodeAct.slice(outStart, outStart + outCount);
  }

  private accumulateSampleBackward(target: ArrayLike<number>): { loss: number; correct: number } {
    const L = this.layers.length;
    const outStart = this.layerOffsets[L - 1];
    const outCount = this.layers[L - 1];

    this.nodeDelta.fill(0);

    let sampleLoss = 0;
    let maxPredIdx = 0;
    let maxPredVal = -Infinity;
    let maxTgtIdx = 0;
    let maxTgtVal = -Infinity;

    for (let i = 0; i < outCount; i++) {
      const g = outStart + i;
      const a = this.nodeAct[g];
      const y = Number(target[i] ?? 0);
      if (a > maxPredVal) {
        maxPredVal = a;
        maxPredIdx = i;
      }
      if (y > maxTgtVal) {
        maxTgtVal = y;
        maxTgtIdx = i;
      }

      if (this.nodeDeleted[g]) {
        this.nodeDelta[g] = 0;
        continue;
      }

      if (this.params.loss === "cross_entropy" && this.params.outputActivation === "softmax") {
        sampleLoss += -y * Math.log(Math.max(1e-7, a));
        this.nodeDelta[g] = a - y;
      } else if (this.params.loss === "cross_entropy" && this.params.outputActivation === "sigmoid") {
        const clipped = Math.min(1 - 1e-7, Math.max(1e-7, a));
        sampleLoss += -(y * Math.log(clipped) + (1 - y) * Math.log(1 - clipped));
        this.nodeDelta[g] = a - y;
      } else {
        const diff = a - y;
        sampleLoss += 0.5 * diff * diff;
        const deriv = activateDerivFromZ(this.nodeZ[g], a, this.params.outputActivation);
        this.nodeDelta[g] = diff * deriv;
      }
    }

    let correct = 0;
    if (outCount === 1) {
      const pred = this.nodeAct[outStart];
      const y = Number(target[0] ?? 0);
      const mid = this.params.outputActivation === "sigmoid" ? 0.5 : 0.0;
      correct = (pred >= mid) === (y >= mid) ? 1 : 0;
    } else {
      correct = maxPredIdx === maxTgtIdx ? 1 : 0;
    }

    // Backprop deltas layer by layer from output down to layer 1
    for (let l = L - 1; l >= 1; l--) {
      const startNode = this.layerOffsets[l];
      const count = this.layers[l];
      for (let i = 0; i < count; i++) {
        const g = startNode + i;
        if (!this.nodeDeleted[g]) {
          this.biasGrad[g] += this.nodeDelta[g];
        }
      }

      const eStart = this.edgeLayerStart[l];
      const eEnd = this.edgeLayerEnd[l];
      for (let e = eStart; e < eEnd; e++) {
        if (!this.edgeActive[e]) continue;
        const src = this.edgeSrc[e];
        const dst = this.edgeDst[e];
        const dDst = this.nodeDelta[dst];
        this.edgeGrad[e] += this.nodeAct[src] * dDst;
        if (this.nodeLayer[src] > 0 && !this.nodeDeleted[src]) {
          // nodeDelta[src] temporarily holds dL/dAct[src] until layer src finishes below
          this.nodeDelta[src] += this.edgeWeight[e] * dDst;
        }
      }

      // Convert dL/dAct -> dL/dZ for layer l - 1 (hidden layers only)
      const prevLayer = l - 1;
      if (prevLayer > 0) {
        const pStart = this.layerOffsets[prevLayer];
        const pCount = this.layers[prevLayer];
        for (let i = 0; i < pCount; i++) {
          const g = pStart + i;
          if (!this.nodeDeleted[g]) {
            this.nodeDelta[g] *= activateDerivFromZ(
              this.nodeZ[g],
              this.nodeAct[g],
              this.params.activation
            );
          } else {
            this.nodeDelta[g] = 0;
          }
        }
      }
    }

    return { loss: sampleLoss, correct };
  }

  evaluateBatch(batch: SampleBatch): { loss: number; accuracy: number } {
    let totalLoss = 0;
    let totalCorrect = 0;
    const { inputs, targets, count, inputDim, outputDim } = batch;
    for (let s = 0; s < count; s++) {
      const inSlice = inputs.subarray(s * inputDim, (s + 1) * inputDim);
      const out = this.forwardOne(inSlice);
      const tOffset = s * outputDim;
      if (outputDim === 1) {
        const a = out[0];
        const y = targets[tOffset];
        if (this.params.loss === "cross_entropy" && this.params.outputActivation === "sigmoid") {
          const c = Math.min(1 - 1e-7, Math.max(1e-7, a));
          totalLoss += -(y * Math.log(c) + (1 - y) * Math.log(1 - c));
        } else {
          const d = a - y;
          totalLoss += 0.5 * d * d;
        }
        const mid = this.params.outputActivation === "sigmoid" ? 0.5 : 0.0;
        if ((a >= mid) === (y >= mid)) totalCorrect += 1;
      } else {
        let bestP = 0;
        let bestT = 0;
        for (let k = 0; k < outputDim; k++) {
          const a = out[k];
          const y = targets[tOffset + k];
          if (a > out[bestP]) bestP = k;
          if (y > targets[tOffset + bestT]) bestT = k;
          if (this.params.loss === "cross_entropy" && this.params.outputActivation === "softmax") {
            totalLoss += -y * Math.log(Math.max(1e-7, a));
          } else {
            const d = a - y;
            totalLoss += 0.5 * d * d;
          }
        }
        if (bestP === bestT) totalCorrect += 1;
      }
    }
    let l2Loss = 0;
    if (this.params.l2 > 0) {
      for (let e = 0; e < this.edgeCount; e++) {
        if (this.edgeActive[e]) {
          const w = this.edgeWeight[e];
          l2Loss += 0.5 * this.params.l2 * w * w;
        }
      }
    }
    return {
      loss: count > 0 ? totalLoss / count + l2Loss : 0,
      accuracy: count > 0 ? totalCorrect / count : 0,
    };
  }

  computeBatchGradients(batch: SampleBatch): { loss: number; accuracy: number; gradNorm: number } {
    this.biasGrad.fill(0);
    this.edgeGrad.fill(0);

    let totalLoss = 0;
    let totalCorrect = 0;
    const { inputs, targets, count, inputDim, outputDim } = batch;
    for (let s = 0; s < count; s++) {
      const inSlice = inputs.subarray(s * inputDim, (s + 1) * inputDim);
      const tgtSlice = targets.subarray(s * outputDim, (s + 1) * outputDim);
      this.forwardOne(inSlice);
      const res = this.accumulateSampleBackward(tgtSlice);
      totalLoss += res.loss;
      totalCorrect += res.correct;
    }

    const invCount = count > 0 ? 1 / count : 1;
    let sqNorm = 0;
    for (let i = this.layers[0]; i < this.totalNodes; i++) {
      if (this.nodeDeleted[i]) {
        this.biasGrad[i] = 0;
        continue;
      }
      this.biasGrad[i] *= invCount;
      sqNorm += this.biasGrad[i] * this.biasGrad[i];
    }

    let l2Loss = 0;
    const l2 = this.params.l2;
    for (let e = 0; e < this.edgeCount; e++) {
      if (!this.edgeActive[e]) {
        this.edgeGrad[e] = 0;
        continue;
      }
      const w = this.edgeWeight[e];
      l2Loss += 0.5 * l2 * w * w;
      const g = this.edgeGrad[e] * invCount + l2 * w;
      this.edgeGrad[e] = g;
      sqNorm += g * g;
    }

    return {
      loss: totalLoss * invCount + l2Loss,
      accuracy: count > 0 ? totalCorrect / count : 0,
      gradNorm: Math.sqrt(sqNorm),
    };
  }

  trainStep(batch: SampleBatch): TrainMetrics {
    const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
    const { loss, accuracy, gradNorm } = this.computeBatchGradients(batch);

    this.stepCount += 1;
    const lr = this.params.learningRate;

    if (this.params.optimizer === "sgd") {
      for (let i = this.layers[0]; i < this.totalNodes; i++) {
        if (!this.nodeDeleted[i]) {
          this.bias[i] -= lr * this.biasGrad[i];
        }
      }
      for (let e = 0; e < this.edgeCount; e++) {
        if (this.edgeActive[e]) {
          this.edgeWeight[e] -= lr * this.edgeGrad[e];
        }
      }
    } else {
      const b1 = 0.9;
      const b2 = 0.999;
      const eps = 1e-8;
      const bc1 = 1 - Math.pow(b1, this.stepCount);
      const bc2 = 1 - Math.pow(b2, this.stepCount);

      for (let i = this.layers[0]; i < this.totalNodes; i++) {
        if (this.nodeDeleted[i]) continue;
        const g = this.biasGrad[i];
        const m = b1 * this.biasM[i] + (1 - b1) * g;
        const v = b2 * this.biasV[i] + (1 - b2) * g * g;
        this.biasM[i] = m;
        this.biasV[i] = v;
        const mHat = m / bc1;
        const vHat = v / bc2;
        this.bias[i] -= (lr * mHat) / (Math.sqrt(vHat) + eps);
      }

      for (let e = 0; e < this.edgeCount; e++) {
        if (!this.edgeActive[e]) continue;
        const g = this.edgeGrad[e];
        const m = b1 * this.edgeM[e] + (1 - b1) * g;
        const v = b2 * this.edgeV[e] + (1 - b2) * g * g;
        this.edgeM[e] = m;
        this.edgeV[e] = v;
        const mHat = m / bc1;
        const vHat = v / bc2;
        this.edgeWeight[e] -= (lr * mHat) / (Math.sqrt(vHat) + eps);
      }
    }

    const t1 = typeof performance !== "undefined" ? performance.now() : Date.now();
    this.lastMetrics = {
      step: this.stepCount,
      loss,
      accuracy,
      gradNorm,
      stepMs: t1 - t0,
      activeParams: this.countActiveParams(),
      histogram: this.computeWeightHistogram(),
    };
    return this.lastMetrics;
  }

  checkGradients(batch: SampleBatch, maxChecks = 24, eps = 1e-2): GradCheckReport {
    // Save active parameters and optimizer state so check is purely non-mutating
    const savedWeights = this.edgeWeight.slice();
    const savedBiases = this.bias.slice();

    this.computeBatchGradients(batch);
    const analyticalEdge = this.edgeGrad.slice();
    const analyticalBias = this.biasGrad.slice();

    let maxAbsError = 0;
    let maxRelError = 0;
    let checkedWeights = 0;
    let checkedBiases = 0;

    for (let e = 0; e < this.edgeCount && checkedWeights < maxChecks; e++) {
      if (!this.edgeActive[e]) continue;
      const orig = savedWeights[e];
      this.edgeWeight[e] = orig + eps;
      const lPlus = this.evaluateBatch(batch).loss;
      this.edgeWeight[e] = orig - eps;
      const lMinus = this.evaluateBatch(batch).loss;
      this.edgeWeight[e] = orig;

      const numGrad = (lPlus - lMinus) / (2 * eps);
      const anaGrad = analyticalEdge[e];
      const absErr = Math.abs(numGrad - anaGrad);
      const denom = Math.max(1e-5, Math.abs(numGrad) + Math.abs(anaGrad));
      const relErr = absErr / denom;
      if (absErr > maxAbsError) maxAbsError = absErr;
      if (relErr > maxRelError) maxRelError = relErr;
      checkedWeights += 1;
    }

    for (let i = this.layers[0]; i < this.totalNodes && checkedBiases < maxChecks; i++) {
      if (this.nodeDeleted[i]) continue;
      const orig = savedBiases[i];
      this.bias[i] = orig + eps;
      const lPlus = this.evaluateBatch(batch).loss;
      this.bias[i] = orig - eps;
      const lMinus = this.evaluateBatch(batch).loss;
      this.bias[i] = orig;

      const numGrad = (lPlus - lMinus) / (2 * eps);
      const anaGrad = analyticalBias[i];
      const absErr = Math.abs(numGrad - anaGrad);
      const denom = Math.max(1e-5, Math.abs(numGrad) + Math.abs(anaGrad));
      const relErr = absErr / denom;
      if (absErr > maxAbsError) maxAbsError = absErr;
      if (relErr > maxRelError) maxRelError = relErr;
      checkedBiases += 1;
    }

    this.edgeWeight.set(savedWeights);
    this.bias.set(savedBiases);

    // Float32 finite-diff tolerance allows minor rounding around zero-derivative points
    const passed = maxAbsError < 1e-2 || maxRelError < 2e-2;
    return { maxAbsError, maxRelError, checkedWeights, checkedBiases, passed };
  }

  setEdgeWeight(edgeIndex: number, weight: number, recordUndo = false): void {
    if (edgeIndex < 0 || edgeIndex >= this.edgeCount) return;
    if (recordUndo) this.pushSnapshot();
    this.edgeWeight[edgeIndex] = weight;
    this.edgeActive[edgeIndex] = 1;
  }

  toggleEdge(srcGlobal: number, dstGlobal: number): boolean {
    const srcLayer = this.nodeLayer[srcGlobal];
    const dstLayer = this.nodeLayer[dstGlobal];
    if (srcLayer >= dstLayer) return false;
    if (this.nodeDeleted[srcGlobal] || this.nodeDeleted[dstGlobal]) return false;

    this.pushSnapshot();

    // Check existing edge
    const eStart = this.edgeLayerStart[dstLayer];
    const eEnd = this.edgeLayerEnd[dstLayer];
    for (let e = eStart; e < eEnd; e++) {
      if (this.edgeSrc[e] === srcGlobal && this.edgeDst[e] === dstGlobal) {
        this.edgeActive[e] = this.edgeActive[e] ? 0 : 1;
        this.lastMetrics.activeParams = this.countActiveParams();
        return this.edgeActive[e] === 1;
      }
    }

    // Insert new edge (supports skip connections across layers)
    const serialized = this.toJSON();
    const srcCoord = this.nodeLocalCoord(srcGlobal);
    const dstCoord = this.nodeLocalCoord(dstGlobal);
    serialized.edges.push({
      srcLayer: srcCoord.layer,
      srcIdx: srcCoord.idx,
      dstLayer: dstCoord.layer,
      dstIdx: dstCoord.idx,
      weight: 0.25,
      active: true,
    });
    this.loadJSON(serialized, false);
    return true;
  }

  deleteEdge(edgeIndex: number): void {
    if (edgeIndex < 0 || edgeIndex >= this.edgeCount) return;
    this.pushSnapshot();
    this.edgeActive[edgeIndex] = 0;
    this.lastMetrics.activeParams = this.countActiveParams();
  }

  deleteNeuron(globalIdx: number): boolean {
    const layer = this.nodeLayer[globalIdx];
    // Keep at least input/output alive structurally unless optional hidden pruning
    if (layer === 0 || layer === this.layers.length - 1) return false;
    this.pushSnapshot();
    this.nodeDeleted[globalIdx] = 1;
    for (let e = 0; e < this.edgeCount; e++) {
      if (this.edgeSrc[e] === globalIdx || this.edgeDst[e] === globalIdx) {
        this.edgeActive[e] = 0;
      }
    }
    this.lastMetrics.activeParams = this.countActiveParams();
    return true;
  }

  setNodePosition(globalIdx: number, x: number, y: number, z: number): void {
    if (globalIdx < 0 || globalIdx >= this.totalNodes) return;
    this.nodePositions[globalIdx * 3] = x;
    this.nodePositions[globalIdx * 3 + 1] = y;
    this.nodePositions[globalIdx * 3 + 2] = z;
  }

  rebuildArchitecture(newLayers: number[], seed = this.seed): void {
    this.pushSnapshot();
    const savedParams = { ...this.params };
    const next = new MlpEngine(newLayers, savedParams, seed);
    this.layers = next.layers;
    this.layerOffsets = next.layerOffsets;
    this.totalNodes = next.totalNodes;
    this.seed = seed;
    this.stepCount = 0;
    this.bias = next.bias;
    this.biasGrad = next.biasGrad;
    this.biasM = next.biasM;
    this.biasV = next.biasV;
    this.nodeLayer = next.nodeLayer;
    this.nodeDeleted = next.nodeDeleted;
    this.nodePositions = next.nodePositions;
    this.nodeZ = next.nodeZ;
    this.nodeAct = next.nodeAct;
    this.nodeDelta = next.nodeDelta;
    this.edgeCount = next.edgeCount;
    this.edgeSrc = next.edgeSrc;
    this.edgeDst = next.edgeDst;
    this.edgeWeight = next.edgeWeight;
    this.edgeGrad = next.edgeGrad;
    this.edgeM = next.edgeM;
    this.edgeV = next.edgeV;
    this.edgeActive = next.edgeActive;
    this.edgeLayerStart = next.edgeLayerStart;
    this.edgeLayerEnd = next.edgeLayerEnd;
    this.lastMetrics = next.lastMetrics;
  }

  addHiddenLayer(size = 8): void {
    if (this.layers.length >= 7) return;
    const next = this.layers.slice();
    next.splice(next.length - 1, 0, Math.max(1, Math.min(64, size)));
    this.rebuildArchitecture(next, this.seed + 1);
  }

  removeLastHiddenLayer(): void {
    if (this.layers.length <= 2) return;
    const next = this.layers.slice();
    next.splice(next.length - 2, 1);
    this.rebuildArchitecture(next, this.seed + 1);
  }

  countActiveParams(): number {
    let count = 0;
    for (let i = this.layers[0]; i < this.totalNodes; i++) {
      if (!this.nodeDeleted[i]) count += 1;
    }
    for (let e = 0; e < this.edgeCount; e++) {
      if (this.edgeActive[e]) count += 1;
    }
    return count;
  }

  computeWeightHistogram(binCount = 16): { bins: number[]; min: number; max: number } {
    const min = -2.0;
    const max = 2.0;
    const bins = new Array<number>(binCount).fill(0);
    const span = max - min;
    for (let e = 0; e < this.edgeCount; e++) {
      if (!this.edgeActive[e]) continue;
      const norm = Math.max(0, Math.min(0.9999, (this.edgeWeight[e] - min) / span));
      bins[Math.floor(norm * binCount)] += 1;
    }
    return { bins, min, max };
  }

  toJSON(): SerializedNetwork {
    const edges: SerializedEdge[] = [];
    for (let e = 0; e < this.edgeCount; e++) {
      const s = this.nodeLocalCoord(this.edgeSrc[e]);
      const d = this.nodeLocalCoord(this.edgeDst[e]);
      edges.push({
        srcLayer: s.layer,
        srcIdx: s.idx,
        dstLayer: d.layer,
        dstIdx: d.idx,
        weight: Number(this.edgeWeight[e].toFixed(6)),
        active: this.edgeActive[e] === 1,
      });
    }
    return {
      version: 1,
      seed: this.seed,
      layers: this.layers.slice(),
      params: { ...this.params },
      stepCount: this.stepCount,
      biases: Array.from(this.bias, (v) => Number(v.toFixed(6))),
      nodeDeleted: Array.from(this.nodeDeleted, (v) => v === 1),
      nodePositions: Array.from(this.nodePositions, (v) => Number(v.toFixed(4))),
      edges,
    };
  }

  loadJSON(data: SerializedNetwork, recordUndo = true): void {
    if (recordUndo) this.pushSnapshot();
    this.layers = data.layers.slice();
    this.seed = data.seed ?? 42;
    this.params = { ...this.params, ...data.params };
    this.stepCount = data.stepCount ?? 0;

    this.layerOffsets = [];
    let total = 0;
    for (const sz of this.layers) {
      this.layerOffsets.push(total);
      total += sz;
    }
    this.totalNodes = total;

    this.bias = new Float32Array(total);
    this.biasGrad = new Float32Array(total);
    this.biasM = new Float32Array(total);
    this.biasV = new Float32Array(total);
    this.nodeLayer = new Int32Array(total);
    this.nodeDeleted = new Uint8Array(total);
    this.nodePositions =
      data.nodePositions && data.nodePositions.length === total * 3
        ? Float32Array.from(data.nodePositions)
        : defaultNodeLayout(this.layers);
    this.nodeZ = new Float32Array(total);
    this.nodeAct = new Float32Array(total);
    this.nodeDelta = new Float32Array(total);

    for (let l = 0; l < this.layers.length; l++) {
      const off = this.layerOffsets[l];
      for (let i = 0; i < this.layers[l]; i++) {
        this.nodeLayer[off + i] = l;
      }
    }
    if (data.biases) {
      for (let i = 0; i < Math.min(total, data.biases.length); i++) {
        this.bias[i] = data.biases[i];
      }
    }
    if (data.nodeDeleted) {
      for (let i = 0; i < Math.min(total, data.nodeDeleted.length); i++) {
        this.nodeDeleted[i] = data.nodeDeleted[i] ? 1 : 0;
      }
    }

    // Group edges by dstLayer so forward/backprop iterate sequentially
    const L = this.layers.length;
    const buckets: SerializedEdge[][] = Array.from({ length: L }, () => []);
    for (const edge of data.edges) {
      if (
        edge.dstLayer >= 1 &&
        edge.dstLayer < L &&
        edge.srcLayer >= 0 &&
        edge.srcLayer < edge.dstLayer &&
        edge.srcIdx < this.layers[edge.srcLayer] &&
        edge.dstIdx < this.layers[edge.dstLayer]
      ) {
        buckets[edge.dstLayer].push(edge);
      }
    }

    const srcList: number[] = [];
    const dstList: number[] = [];
    const wList: number[] = [];
    const aList: boolean[] = [];
    this.edgeLayerStart = new Int32Array(L);
    this.edgeLayerEnd = new Int32Array(L);
    for (let l = 1; l < L; l++) {
      this.edgeLayerStart[l] = srcList.length;
      for (const edge of buckets[l]) {
        srcList.push(this.globalNodeIndex(edge.srcLayer, edge.srcIdx));
        dstList.push(this.globalNodeIndex(edge.dstLayer, edge.dstIdx));
        wList.push(edge.weight);
        aList.push(edge.active !== false);
      }
      this.edgeLayerEnd[l] = srcList.length;
    }

    this.setEdges(srcList, dstList, wList, aList);
    this.lastMetrics.activeParams = this.countActiveParams();
    this.lastMetrics.histogram = this.computeWeightHistogram();
  }
}
