import {
  DATASETS,
  generateDataset,
  sliceMiniBatch,
  type DatasetId,
} from "./datasets";
import {
  MlpEngine,
  createMulberry32,
  type HyperParams,
  type SampleBatch,
  type SerializedNetwork,
  type TrainMetrics,
} from "./mlpEngine";

export interface NeuralSnapshot {
  layers: number[];
  stepCount: number;
  params: HyperParams;
  datasetId: DatasetId;
  noise: number;
  running: boolean;
  metrics: TrainMetrics;
  canUndo: boolean;
  canRedo: boolean;
  nodePositions: Float32Array;
  nodeAct: Float32Array;
  nodeDelta: Float32Array;
  nodeDeleted: Uint8Array;
  bias: Float32Array;
  edgeSrc: Int32Array;
  edgeDst: Int32Array;
  edgeWeight: Float32Array;
  edgeGrad: Float32Array;
  edgeActive: Uint8Array;
  boundaryGrid?: Float32Array;
  boundarySize?: number;
  sineCurve?: { x: number; target: number; pred: number }[];
  datasetPreview?: { inputs: Float32Array; targets: Float32Array; count: number; inputDim: number };
}

export type WorkerRequest =
  | { type: "init"; datasetId?: DatasetId; layers?: number[]; params?: Partial<HyperParams>; noise?: number; seed?: number }
  | { type: "set_running"; running: boolean }
  | { type: "step"; steps?: number }
  | { type: "set_params"; params: Partial<HyperParams> }
  | { type: "set_dataset"; datasetId: DatasetId; noise?: number }
  | { type: "rebuild"; layers: number[] }
  | { type: "add_layer"; size?: number }
  | { type: "remove_layer" }
  | { type: "set_weight"; edgeIndex: number; weight: number; recordUndo?: boolean }
  | { type: "toggle_edge"; srcGlobal: number; dstGlobal: number }
  | { type: "delete_edge"; edgeIndex: number }
  | { type: "delete_neuron"; globalIdx: number }
  | { type: "set_node_pos"; globalIdx: number; x: number; y: number; z: number }
  | { type: "undo" }
  | { type: "redo" }
  | { type: "reset"; seed?: number }
  | { type: "grad_check" }
  | { type: "load_json"; data: SerializedNetwork }
  | { type: "export_json" }
  | { type: "predict_probe"; input: number[]; requestId?: string }
  | { type: "benchmark_5k" };

let datasetId: DatasetId = "xor";
let noise = 0.08;
let dataset: SampleBatch = generateDataset(datasetId, 200, noise, 101);
let engine = new MlpEngine([2, 6, 6, 1], { activation: "tanh", outputActivation: "tanh", learningRate: 0.04, optimizer: "adam", loss: "mse" }, 42);
let batchRng = createMulberry32(777);
let running = false;
let loopTimer: ReturnType<typeof setTimeout> | null = null;
let stepsPerTick = 4;

function buildBoundaryAndPreview(): Pick<
  NeuralSnapshot,
  "boundaryGrid" | "boundarySize" | "sineCurve" | "datasetPreview"
> {
  const desc = DATASETS.find((d) => d.id === datasetId);
  if (desc?.kind === "2d_classify" && engine.layers[0] >= 2) {
    const size = 28;
    const grid = new Float32Array(size * size);
    const probe = new Float32Array(engine.layers[0]);
    for (let r = 0; r < size; r++) {
      const y = 1 - (r / (size - 1)) * 2;
      for (let c = 0; c < size; c++) {
        const x = (c / (size - 1)) * 2 - 1;
        probe[0] = x;
        probe[1] = y;
        const out = engine.forwardOne(probe);
        grid[r * size + c] = out[0] ?? 0;
      }
    }
    return {
      boundaryGrid: grid,
      boundarySize: size,
      datasetPreview: {
        inputs: dataset.inputs.slice(),
        targets: dataset.targets.slice(),
        count: dataset.count,
        inputDim: dataset.inputDim,
      },
    };
  }
  if (desc?.kind === "1d_regress" && engine.layers[0] >= 1) {
    const sineCurve: { x: number; target: number; pred: number }[] = [];
    const probe = new Float32Array(engine.layers[0]);
    for (let i = 0; i < 48; i++) {
      const x = (i / 47) * 2 - 1;
      probe[0] = x;
      const out = engine.forwardOne(probe);
      sineCurve.push({ x, target: Math.sin(x * Math.PI) * 0.8, pred: out[0] ?? 0 });
    }
    return {
      sineCurve,
      datasetPreview: {
        inputs: dataset.inputs.slice(),
        targets: dataset.targets.slice(),
        count: dataset.count,
        inputDim: dataset.inputDim,
      },
    };
  }
  return {};
}

function emitSnapshot(): void {
  const extra = buildBoundaryAndPreview();
  const snap: NeuralSnapshot = {
    layers: engine.layers.slice(),
    stepCount: engine.stepCount,
    params: { ...engine.params },
    datasetId,
    noise,
    running,
    metrics: { ...engine.lastMetrics },
    canUndo: engine.canUndo(),
    canRedo: engine.canRedo(),
    nodePositions: engine.nodePositions.slice(),
    nodeAct: engine.nodeAct.slice(),
    nodeDelta: engine.nodeDelta.slice(),
    nodeDeleted: engine.nodeDeleted.slice(),
    bias: engine.bias.slice(),
    edgeSrc: engine.edgeSrc.slice(),
    edgeDst: engine.edgeDst.slice(),
    edgeWeight: engine.edgeWeight.slice(),
    edgeGrad: engine.edgeGrad.slice(),
    edgeActive: engine.edgeActive.slice(),
    ...extra,
  };
  self.postMessage({ type: "snapshot", snapshot: snap });
}

function trainTick(): void {
  if (!running) {
    loopTimer = null;
    return;
  }
  const nSteps = engine.totalNodes > 500 ? 1 : stepsPerTick;
  for (let i = 0; i < nSteps; i++) {
    const batch = sliceMiniBatch(dataset, Math.min(dataset.count, engine.params.batchSize), batchRng);
    engine.trainStep(batch);
  }
  // Evaluate full dataset accurately at report boundary
  if (dataset.count <= 250) {
    const full = engine.evaluateBatch(dataset);
    engine.lastMetrics = {
      ...engine.lastMetrics,
      loss: full.loss,
      accuracy: full.accuracy,
    };
  }
  // Keep one deterministic forward sample illuminated for pulse readout
  if (dataset.count > 0) {
    engine.forwardOne(dataset.inputs.subarray(0, dataset.inputDim));
  }
  emitSnapshot();
  loopTimer = setTimeout(trainTick, 36);
}

function ensureRunningLoop(): void {
  if (running && loopTimer === null) {
    loopTimer = setTimeout(trainTick, 10);
  } else if (!running && loopTimer !== null) {
    clearTimeout(loopTimer);
    loopTimer = null;
  }
}

function switchDataset(nextId: DatasetId, nextNoise = noise, preserveArch = false): void {
  datasetId = nextId;
  noise = nextNoise;
  const desc = DATASETS.find((d) => d.id === datasetId) ?? DATASETS[0];
  dataset = generateDataset(datasetId, desc.id === "digits" ? 300 : 200, noise, 101);
  if (!preserveArch || engine.layers[0] !== desc.inputDim || engine.layers[engine.layers.length - 1] !== desc.outputDim) {
    const isDigits = desc.id === "digits";
    const isSpiral = desc.id === "spiral";
    engine = new MlpEngine(
      desc.defaultLayers,
      {
        activation: isDigits || isSpiral ? "tanh" : engine.params.activation,
        outputActivation: isDigits ? "softmax" : desc.kind === "1d_regress" ? "linear" : "tanh",
        loss: isDigits ? "cross_entropy" : "mse",
        learningRate: isDigits ? 0.025 : isSpiral ? 0.035 : 0.04,
        optimizer: engine.params.optimizer,
        l2: isDigits ? 0.0002 : 0.0005,
        batchSize: isDigits ? 40 : 48,
      },
      engine.seed
    );
  }
  engine.forwardOne(dataset.inputs.subarray(0, dataset.inputDim));
}

self.onmessage = (ev: MessageEvent<WorkerRequest>) => {
  const msg = ev.data;
  switch (msg.type) {
    case "init": {
      if (msg.datasetId) datasetId = msg.datasetId;
      if (typeof msg.noise === "number") noise = msg.noise;
      switchDataset(datasetId, noise, Boolean(msg.layers));
      if (msg.layers) {
        engine = new MlpEngine(msg.layers, msg.params, msg.seed ?? 42);
      } else if (msg.params) {
        engine.params = { ...engine.params, ...msg.params };
      }
      emitSnapshot();
      break;
    }
    case "set_running": {
      running = msg.running;
      ensureRunningLoop();
      emitSnapshot();
      break;
    }
    case "step": {
      const count = Math.max(1, msg.steps ?? 1);
      for (let i = 0; i < count; i++) {
        const batch = sliceMiniBatch(dataset, Math.min(dataset.count, engine.params.batchSize), batchRng);
        engine.trainStep(batch);
      }
      if (dataset.count <= 250) {
        const full = engine.evaluateBatch(dataset);
        engine.lastMetrics.loss = full.loss;
        engine.lastMetrics.accuracy = full.accuracy;
      }
      emitSnapshot();
      break;
    }
    case "set_params": {
      engine.params = { ...engine.params, ...msg.params };
      emitSnapshot();
      break;
    }
    case "set_dataset": {
      running = false;
      ensureRunningLoop();
      switchDataset(msg.datasetId, msg.noise ?? noise, false);
      emitSnapshot();
      break;
    }
    case "rebuild": {
      engine.rebuildArchitecture(msg.layers);
      emitSnapshot();
      break;
    }
    case "add_layer": {
      engine.addHiddenLayer(msg.size ?? 8);
      emitSnapshot();
      break;
    }
    case "remove_layer": {
      engine.removeLastHiddenLayer();
      emitSnapshot();
      break;
    }
    case "set_weight": {
      engine.setEdgeWeight(msg.edgeIndex, msg.weight, Boolean(msg.recordUndo));
      if (dataset.count > 0 && dataset.count <= 250) {
        engine.forwardOne(dataset.inputs.subarray(0, dataset.inputDim));
        const evRes = engine.evaluateBatch(dataset);
        engine.lastMetrics.loss = evRes.loss;
        engine.lastMetrics.accuracy = evRes.accuracy;
        engine.lastMetrics.histogram = engine.computeWeightHistogram();
      }
      emitSnapshot();
      break;
    }
    case "toggle_edge": {
      engine.toggleEdge(msg.srcGlobal, msg.dstGlobal);
      emitSnapshot();
      break;
    }
    case "delete_edge": {
      engine.deleteEdge(msg.edgeIndex);
      emitSnapshot();
      break;
    }
    case "delete_neuron": {
      engine.deleteNeuron(msg.globalIdx);
      emitSnapshot();
      break;
    }
    case "set_node_pos": {
      engine.setNodePosition(msg.globalIdx, msg.x, msg.y, msg.z);
      emitSnapshot();
      break;
    }
    case "undo": {
      engine.undo();
      emitSnapshot();
      break;
    }
    case "redo": {
      engine.redo();
      emitSnapshot();
      break;
    }
    case "reset": {
      running = false;
      ensureRunningLoop();
      engine.rebuildArchitecture(engine.layers, msg.seed ?? engine.seed + 7);
      emitSnapshot();
      break;
    }
    case "grad_check": {
      const batch = sliceMiniBatch(dataset, Math.min(24, dataset.count), createMulberry32(99));
      const report = engine.checkGradients(batch);
      self.postMessage({ type: "grad_check_result", report });
      break;
    }
    case "load_json": {
      running = false;
      ensureRunningLoop();
      engine.loadJSON(msg.data, true);
      emitSnapshot();
      break;
    }
    case "export_json": {
      self.postMessage({ type: "export_json_result", data: engine.toJSON() });
      break;
    }
    case "predict_probe": {
      const out = Array.from(engine.forwardOne(msg.input));
      self.postMessage({
        type: "predict_probe_result",
        requestId: msg.requestId ?? "",
        output: out,
        nodeAct: Array.from(engine.nodeAct),
      });
      break;
    }
    case "benchmark_5k": {
      running = false;
      ensureRunningLoop();
      // 12 + 1247 + 1247 + 1247 + 1246 + 1 = 5000 neurons, fanIn=11 -> >50,000 edges
      const benchNet = new MlpEngine([12, 1247, 1247, 1247, 1246, 1], { learningRate: 0.01 }, 123, 11);
      const t0 = performance.now();
      const batch = sliceMiniBatch(dataset, 8, batchRng);
      const m = benchNet.trainStep(batch);
      const elapsed = performance.now() - t0;
      self.postMessage({
        type: "benchmark_5k_result",
        nodes: benchNet.totalNodes,
        edges: benchNet.edgeCount,
        stepMs: Number(elapsed.toFixed(2)),
        loss: m.loss,
      });
      break;
    }
  }
};
