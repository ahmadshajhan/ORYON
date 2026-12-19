"""PyTorch parity runner, downloadable script generator, and grounded Explain helper."""

from __future__ import annotations

import json
import math
from typing import Any


GROUNDED_EXPLAIN_SYSTEM_PROMPT = (
    "You are ORYON explaining a live neural network simulation to your owner.\n"
    "STRICT GROUNDING RULE: Cite ONLY the exact numbers, layer counts, activation name, optimizer, "
    "and dataset provided in the METRICS block. NEVER invent unseen weights, percentages, library names, "
    "hardware brands, or fabricated trends. Keep the explanation concise (2-4 clear sentences)."
)


def build_grounded_explain_prompt(metrics: dict[str, Any], language: str = "en") -> str:
    """Format exact serialized telemetry from Neural Lab into a strictly grounded prompt."""
    layers = metrics.get("layers", [])
    step = metrics.get("step", 0)
    loss = metrics.get("loss", 0.0)
    accuracy = metrics.get("accuracy", 0.0)
    grad_norm = metrics.get("gradNorm", 0.0)
    lr = metrics.get("learningRate", 0.0)
    activation = str(metrics.get("activation", "tanh"))
    out_act = str(metrics.get("outputActivation", "tanh"))
    optimizer = str(metrics.get("optimizer", "adam"))
    loss_fn = str(metrics.get("lossFn", "mse"))
    dataset_id = str(metrics.get("datasetId", "xor"))
    active_params = metrics.get("activeParams", 0)
    hist = metrics.get("histogram") or {}
    bins = hist.get("bins") or []

    lang_line = "Answer in clear Malayalam script." if language == "ml" else "Answer in concise English."
    return (
        f"{lang_line}\n"
        f"METRICS:\n"
        f"- dataset: {dataset_id}\n"
        f"- architecture_layers: {layers}\n"
        f"- active_parameters: {active_params}\n"
        f"- activation: {activation}, output_activation: {out_act}\n"
        f"- optimizer: {optimizer}, loss_fn: {loss_fn}, learning_rate: {lr}\n"
        f"- step: {step}\n"
        f"- loss: {float(loss):.6f}\n"
        f"- accuracy: {float(accuracy) * 100:.2f}%\n"
        f"- gradient_l2_norm: {float(grad_norm):.6f}\n"
        f"- weight_histogram_16bins_range_-2_to_2: {bins}\n"
        f"Explain what these exact metrics indicate about learning progress, vanishing/healthy gradients, "
        f"and one actionable next step."
    )


def generate_pytorch_script(net_json: dict[str, Any], dataset_id: str = "xor") -> str:
    """Export the interactive DAG MLP architecture & weights as a standalone runnable PyTorch script."""
    clean_meta = {
        "layers": net_json.get("layers", [2, 6, 6, 1]),
        "params": net_json.get("params", {}),
        "biases": net_json.get("biases", []),
        "nodeDeleted": net_json.get("nodeDeleted", []),
        "edges": net_json.get("edges", []),
    }
    payload_str = json.dumps(clean_meta, indent=2)
    return f'''"""Exported ORYON Neural Lab Model — Standalone Runnable PyTorch Script."""

from __future__ import annotations

import json
import math
import torch
import torch.nn as nn


EXPORTED_NET = json.loads(r"""{payload_str}""")


def _act(x: torch.Tensor, name: str) -> torch.Tensor:
    if name == "relu":
        return torch.relu(x)
    if name == "leaky_relu":
        return torch.nn.functional.leaky_relu(x, negative_slope=0.05)
    if name == "tanh":
        return torch.tanh(x)
    if name == "sigmoid":
        return torch.sigmoid(x)
    return x


class ExportedDagMLP(nn.Module):
    """Exact feed-forward DAG topology preserving custom connections and pruned neurons."""

    def __init__(self, spec: dict) -> None:
        super().__init__()
        self.layers: list[int] = list(spec["layers"])
        self.params: dict = dict(spec.get("params", {{}}))
        self.total_nodes = sum(self.layers)
        self.offsets: list[int] = []
        acc = 0
        for sz in self.layers:
            self.offsets.append(acc)
            acc += sz

        biases = torch.tensor(spec.get("biases", [0.0] * self.total_nodes), dtype=torch.float32)
        if len(biases) < self.total_nodes:
            biases = torch.nn.functional.pad(biases, (0, self.total_nodes - len(biases)))
        self.bias = nn.Parameter(biases)

        node_del = spec.get("nodeDeleted", [False] * self.total_nodes)
        self.register_buffer(
            "node_alive",
            torch.tensor([0.0 if bool(d) else 1.0 for d in node_del], dtype=torch.float32),
        )

        # Group edges by destination layer matching forward order
        self.layer_edges: list[tuple[torch.Tensor, torch.Tensor]] = []
        weight_vals: list[float] = []
        self.edge_slices: list[tuple[int, int]] = []
        edges = [e for e in spec.get("edges", []) if e.get("active", True)]
        for l in range(1, len(self.layers)):
            srcs = []
            dsts = []
            start = len(weight_vals)
            for e in edges:
                if e["dstLayer"] == l:
                    srcs.append(self.offsets[e["srcLayer"]] + e["srcIdx"])
                    dsts.append(self.offsets[e["dstLayer"]] + e["dstIdx"])
                    weight_vals.append(float(e["weight"]))
            self.edge_slices.append((start, len(weight_vals)))
            self.register_buffer(f"src_{{l}}", torch.tensor(srcs, dtype=torch.long))
            self.register_buffer(f"dst_{{l}}", torch.tensor(dsts, dtype=torch.long))

        self.edge_weights = nn.Parameter(torch.tensor(weight_vals, dtype=torch.float32))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch = x.shape[0]
        acts: dict[int, torch.Tensor] = {{}}
        for i in range(self.layers[0]):
            acts[i] = x[:, i] * self.node_alive[i]

        hidden_act = self.params.get("activation", "tanh")
        out_act = self.params.get("outputActivation", "tanh")
        num_layers = len(self.layers)

        for l in range(1, num_layers):
            off = self.offsets[l]
            cnt = self.layers[l]
            z = torch.stack([self.bias[off + i].expand(batch) for i in range(cnt)], dim=1).clone()
            s_idx, e_idx = self.edge_slices[l - 1]
            if e_idx > s_idx:
                srcs = getattr(self, f"src_{{l}}")
                dsts = getattr(self, f"dst_{{l}}")
                ws = self.edge_weights[s_idx:e_idx]
                for k in range(len(srcs)):
                    local_d = int(dsts[k]) - off
                    z[:, local_d] = z[:, local_d] + acts[int(srcs[k])] * ws[k]

            is_out = l == num_layers - 1
            if is_out and out_act == "softmax":
                out_t = torch.softmax(z, dim=-1)
            else:
                out_t = _act(z, out_act if is_out else hidden_act)
            for i in range(cnt):
                acts[off + i] = out_t[:, i] * self.node_alive[off + i]

        out_off = self.offsets[-1]
        return torch.stack([acts[out_off + i] for i in range(self.layers[-1])], dim=1)


def make_sample_data(name: str = "{dataset_id}", n: int = 128) -> tuple[torch.Tensor, torch.Tensor]:
    g = torch.Generator().manual_seed(42)
    if name == "sine":
        x = torch.linspace(-1.0, 1.0, n).unsqueeze(1)
        return x, torch.sin(x * math.pi) * 0.8
    if name == "digits":
        in_dim = EXPORTED_NET["layers"][0]
        out_dim = EXPORTED_NET["layers"][-1]
        x = torch.rand((n, in_dim), generator=g)
        y = torch.zeros((n, out_dim))
        y[torch.arange(n), torch.arange(n) % out_dim] = 1.0
        return x, y
    x = torch.rand((n, EXPORTED_NET["layers"][0]), generator=g) * 2.0 - 1.0
    if name == "circles":
        y = torch.where((x[:, 0] ** 2 + x[:, 1] ** 2) < 0.36, 1.0, -1.0).unsqueeze(1)
    else:
        y = torch.where((x[:, 0] * x[:, 1]) >= 0.0, 1.0, -1.0).unsqueeze(1)
    return x, y


if __name__ == "__main__":
    model = ExportedDagMLP(EXPORTED_NET)
    x, y = make_sample_data()
    lr = float(EXPORTED_NET.get("params", {{}}).get("learningRate", 0.03))
    opt_name = EXPORTED_NET.get("params", {{}}).get("optimizer", "adam")
    opt = (
        torch.optim.SGD(model.parameters(), lr=lr)
        if opt_name == "sgd"
        else torch.optim.Adam(model.parameters(), lr=lr)
    )
    loss_name = EXPORTED_NET.get("params", {{}}).get("loss", "mse")
    for step in range(1, 101):
        opt.zero_grad()
        pred = model(x)
        if loss_name == "cross_entropy" and pred.shape[1] > 1:
            loss = -(y * torch.log(pred.clamp_min(1e-7))).sum(dim=1).mean()
        else:
            loss = 0.5 * ((pred - y) ** 2).mean()
        loss.backward()
        opt.step()
        if step % 20 == 0:
            print(f"step={{step:03d}} loss={{loss.item():.5f}}")
'''


def train_python_steps(
    net_json: dict[str, Any],
    inputs: list[list[float]],
    targets: list[list[float]],
    steps: int = 10,
) -> dict[str, Any]:
    """Run CPU-safe PyTorch steps matching exported JSON topology and return updated network weights."""
    import torch

    ns: dict[str, Any] = {}
    script = generate_pytorch_script(net_json)
    # Execute only the ExportedDagMLP class definition cleanly without relying on GPU memory
    class_part = script.split("def make_sample_data", 1)[0]
    exec(compile(class_part, "<neural_export>", "exec"), ns)
    model = ns["ExportedDagMLP"](net_json)
    x = torch.tensor(inputs, dtype=torch.float32)
    y = torch.tensor(targets, dtype=torch.float32)
    params = net_json.get("params") or {}
    lr = float(params.get("learningRate", 0.03))
    l2 = float(params.get("l2", 0.0))
    opt_name = str(params.get("optimizer", "adam"))
    opt = (
        torch.optim.SGD(model.parameters(), lr=lr, weight_decay=l2)
        if opt_name == "sgd"
        else torch.optim.Adam(model.parameters(), lr=lr, weight_decay=l2)
    )
    loss_name = str(params.get("loss", "mse"))
    last_loss = 0.0
    for _ in range(max(1, min(steps, 200))):
        opt.zero_grad()
        pred = model(x)
        if loss_name == "cross_entropy" and pred.shape[1] > 1:
            loss = -(y * torch.log(pred.clamp_min(1e-7))).sum(dim=1).mean()
        else:
            loss = 0.5 * ((pred - y) ** 2).mean()
        loss.backward()
        opt.step()
        last_loss = float(loss.item())

    updated = json.loads(json.dumps(net_json))
    updated["biases"] = [round(float(v), 6) for v in model.bias.detach().tolist()]
    new_ws = model.edge_weights.detach().tolist()
    active_edges = [e for e in updated.get("edges", []) if e.get("active", True)]
    # Preserve order matching layer grouping
    w_cursor = 0
    for l in range(1, len(updated["layers"])):
        for e in active_edges:
            if e["dstLayer"] == l and w_cursor < len(new_ws):
                e["weight"] = round(float(new_ws[w_cursor]), 6)
                w_cursor += 1
    updated["stepCount"] = int(updated.get("stepCount", 0)) + max(1, min(steps, 200))
    return {"ok": True, "loss": last_loss, "steps": steps, "network": updated}
