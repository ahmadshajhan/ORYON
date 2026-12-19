import assert from "node:assert/strict";
import test from "node:test";
import { generateDataset, rasterizeCanvasTo35 } from "./datasets";
import { MlpEngine } from "./mlpEngine";

test("finite-difference gradient check matches analytical backprop for MSE + tanh", () => {
  const net = new MlpEngine([2, 4, 3, 1], {
    activation: "tanh",
    outputActivation: "tanh",
    loss: "mse",
    l2: 0.001,
    learningRate: 0.05,
  }, 17);
  const batch = generateDataset("xor", 16, 0.05, 55);
  const report = net.checkGradients(batch, 32, 1e-2);
  assert.equal(report.passed, true, `grad check failed: maxAbs=${report.maxAbsError}, maxRel=${report.maxRelError}`);
  assert.ok(report.checkedWeights > 10);
  assert.ok(report.checkedBiases > 3);
});

test("finite-difference gradient check matches analytical backprop for softmax + cross_entropy", () => {
  const net = new MlpEngine([5, 6, 3], {
    activation: "tanh",
    outputActivation: "softmax",
    loss: "cross_entropy",
    l2: 0.002,
    learningRate: 0.03,
  }, 99);
  const inputs = new Float32Array([
    0.9, 0.1, 0.2, 0.5, 0.3,
    0.1, 0.8, 0.7, 0.1, 0.2,
    0.3, 0.2, 0.1, 0.9, 0.8,
  ]);
  const targets = new Float32Array([
    1, 0, 0,
    0, 1, 0,
    0, 0, 1,
  ]);
  const report = net.checkGradients({ inputs, targets, count: 3, inputDim: 5, outputDim: 3 }, 40, 1e-2);
  assert.equal(report.passed, true, `softmax grad check failed: maxAbs=${report.maxAbsError}, maxRel=${report.maxRelError}`);
});

test("trains XOR to >95% accuracy within 300 Adam steps", () => {
  const ds = generateDataset("xor", 120, 0.04, 12);
  const net = new MlpEngine([2, 6, 6, 1], {
    activation: "tanh",
    outputActivation: "tanh",
    loss: "mse",
    learningRate: 0.05,
    optimizer: "adam",
    l2: 0.0001,
  }, 7);

  for (let i = 0; i < 250; i++) {
    net.trainStep(ds);
  }
  const evalRes = net.evaluateBatch(ds);
  assert.ok(evalRes.accuracy >= 0.95, `expected XOR acc >= 0.95, got ${evalRes.accuracy}`);
  assert.ok(evalRes.loss < 0.15, `expected XOR loss < 0.15, got ${evalRes.loss}`);
});

test("trains two spirals clearly beyond chance", () => {
  const ds = generateDataset("spiral", 160, 0.03, 33);
  const net = new MlpEngine([2, 16, 16, 8, 1], {
    activation: "tanh",
    outputActivation: "tanh",
    loss: "mse",
    learningRate: 0.04,
    optimizer: "adam",
    l2: 0.0001,
  }, 21);

  const initialLoss = net.evaluateBatch(ds).loss;
  for (let i = 0; i < 500; i++) {
    net.trainStep(ds);
  }
  const finalRes = net.evaluateBatch(ds);
  assert.ok(finalRes.loss < initialLoss * 0.45, `spiral loss did not drop enough: ${initialLoss} -> ${finalRes.loss}`);
  assert.ok(finalRes.accuracy >= 0.85, `expected spiral acc >= 0.85, got ${finalRes.accuracy}`);
});

test("editing a single weight immediately alters forward output and supports undo/redo", () => {
  const net = new MlpEngine([2, 4, 1], { activation: "tanh", outputActivation: "tanh" }, 5);
  const before = net.forwardOne([0.7, -0.4])[0];
  net.setEdgeWeight(net.edgeCount - 1, 2.5, true);
  const after = net.forwardOne([0.7, -0.4])[0];
  assert.notEqual(before, after);

  assert.equal(net.canUndo(), true);
  assert.equal(net.undo(), true);
  const restored = net.forwardOne([0.7, -0.4])[0];
  assert.ok(Math.abs(restored - before) < 1e-5);

  assert.equal(net.redo(), true);
  const redone = net.forwardOne([0.7, -0.4])[0];
  assert.ok(Math.abs(redone - after) < 1e-5);
});

test("custom skip connection, edge deletion, neuron deletion, and JSON round-trip", () => {
  const net = new MlpEngine([2, 3, 2, 1], {}, 11);
  const initActive = net.countActiveParams();

  // Add skip connection from input 0 to output 0
  const added = net.toggleEdge(net.globalNodeIndex(0, 0), net.globalNodeIndex(3, 0));
  assert.equal(added, true);
  assert.equal(net.countActiveParams(), initActive + 1);

  // Delete middle hidden neuron
  assert.equal(net.deleteNeuron(net.globalNodeIndex(1, 0)), true);
  assert.ok(net.countActiveParams() < initActive);

  // Round-trip JSON preserves exact inference
  const expectedOut = net.forwardOne([0.3, 0.8])[0];
  const saved = net.toJSON();
  const net2 = new MlpEngine();
  net2.loadJSON(saved, false);
  const actualOut = net2.forwardOne([0.3, 0.8])[0];
  assert.ok(Math.abs(expectedOut - actualOut) < 1e-5);
});

test("rasterizeCanvasTo35 normalizes canvas pixels into 35 inputs and 5k/50k sparse benchmark stays fast", () => {
  const pixels = new Uint8ClampedArray(50 * 70 * 4);
  for (let i = 0; i < pixels.length; i += 4) {
    pixels[i] = 255;
    pixels[i + 1] = 255;
    pixels[i + 2] = 255;
    pixels[i + 3] = 255;
  }
  const vec = rasterizeCanvasTo35(pixels, 50, 70);
  assert.equal(vec.length, 35);
  assert.ok(vec[0] > 0.99);

  // 5000 neurons and 50000 edges benchmark
  const large = new MlpEngine([10, 1248, 1248, 1248, 1245, 1], { learningRate: 0.01 }, 7, 10);
  assert.equal(large.totalNodes, 5000);
  assert.ok(large.edgeCount >= 49900, `expected ~50000 edges, got ${large.edgeCount}`);

  const sample = {
    inputs: new Float32Array(10 * 4).fill(0.5),
    targets: new Float32Array(4).fill(1.0),
    count: 4,
    inputDim: 10,
    outputDim: 1,
  };
  const m = large.trainStep(sample);
  assert.ok(m.stepMs < 500, `expected fast sparse step on 5k nodes / 50k edges, got ${m.stepMs}ms`);
});
