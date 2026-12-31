# ORYON Agent Ablation Benchmark (4 Policies × 5 Held-Out Seeds)

Generated: `2026-12-30 22:40 UTC` by `python tools/agent/benchmark_ablation.py`
Seeds: `[100, 101, 102, 103, 104]` (held out from `brain_gate.py` seeds `0..4`) · World steps/seed: `1500` · Repetition check: `200` steps/seed

> **Scope note:** Evaluates the deterministic Python world model (`core/jepa_world.py`), persistent EN+ML memory store (`core/agent_memory.py` with `deterministic_memory_reply()`), and `GoalPlanner` replanning. Does NOT include live Ollama LLM variance or Unity rendering latency.

## Summary Table (mean across 5 seeds)

| Policy | Wellbeing (mean ± std) | Pred Error vs Baseline | Top Action % (200-step repeat) | Distinct Actions | EN+ML Recall | Blocked-Plan Success | Mean Replans |
|---|---:|---:|---:|---:|---:|---:|---:|
| `rules_only` | `0.6511 ± 0.0031` | `0.2198 vs 0.0141` | `19.4%` | `9.0` | `0.0%` | `0.0%` | `0.00` |
| `memory` | `0.6511 ± 0.0031` | `0.2198 vs 0.0141` | `19.4%` | `9.0` | `100.0%` | `0.0%` | `0.00` |
| `memory_plus_planning` | `0.6511 ± 0.0031` | `0.2198 vs 0.0141` | `19.4%` | `9.0` | `100.0%` | `100.0%` | `1.00` |
| `memory_plus_planning_plus_jepa` | `0.8392 ± 0.0090` | `0.0041 vs 0.0056` | `27.2%` | `8.8` | `100.0%` | `100.0%` | `1.00` |

## Failures Observed (honest audit)

- `rules_only` seed `100`: mem_failures=['no_memory:puranadu_farmer', 'no_memory:leela', 'no_memory:bridge_engineer'] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `rules_only` seed `101`: mem_failures=['no_memory:puranadu_farmer', 'no_memory:leela', 'no_memory:bridge_engineer'] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `rules_only` seed `102`: mem_failures=['no_memory:puranadu_farmer', 'no_memory:leela', 'no_memory:bridge_engineer'] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `rules_only` seed `103`: mem_failures=['no_memory:puranadu_farmer', 'no_memory:leela', 'no_memory:bridge_engineer'] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `rules_only` seed `104`: mem_failures=['no_memory:puranadu_farmer', 'no_memory:leela', 'no_memory:bridge_engineer'] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `memory` seed `100`: mem_failures=[] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `memory` seed `101`: mem_failures=[] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `memory` seed `102`: mem_failures=[] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `memory` seed `103`: mem_failures=[] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']
- `memory` seed `104`: mem_failures=[] plan_failures=['no_planner:puranadu_farmer:harvest ripe coconut', 'no_planner:bridge_engineer:repair the relay coi']

## Honest Caveats
- `rules_only` has `0.0%` memory recall and `0.0%` blocked-plan completion because those subsystems are ablated by design.
- `memory_plus_planning_plus_jepa` uses the structured linear/nonlinear world model; adding live Ollama LLM generation introduces stochastic paraphrasing not measured here.
- All `jepa_err` values reflect the ablated zero-vector predictor when `use_jepa=False`, so compare `Pred Error vs Baseline` meaningfully on the JEPA row.
