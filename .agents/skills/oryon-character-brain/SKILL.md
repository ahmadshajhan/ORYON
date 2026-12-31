---
name: oryon-character-brain
description: "Use when changing character memory, planning, reflection, dialogue, the JEPA or world model, capability tiers, or per-character evaluation."
---

# Character brain

## Loop
observe (game events) -> remember -> retrieve -> plan -> act -> check the world -> reflect

- **Memory:** per character, on disk, with time, importance and source. Retrieve by recency, importance
  and relevance. Keep facts seen apart from guesses. The prompt must include what is retrieved.
- **Plan:** a goal with steps and a success test. Replan when a step fails.
- **Act:** only through typed game actions. Read the world back to confirm the effect.
- **Reflect:** summarise periodically, keeping links to the memories used.
- **Model:** predicts what rules cannot know (failures, other characters, player habits). Start with a
  small forward model. Move to a trained JEPA encoder only with an anti-collapse term and a baseline.
- **LLM:** writes speech and proposes plans. It does not own quest state.

## Tiers (game tiers, not AGI)
T0 rules; T1 + memory; T2 + planning; T3 + learned model that changes choices.
Each tier must beat the one below on the same held-out scenarios, or it does not ship.

## Harness per character
`characters/<id>/scenarios.yaml`:
```yaml
- id: remembers_name
  setup: [player_says: "My sister is Anu"]
  restart: true
  then: player_says: "What is my sister's name?"
  expect: {contains_any: ["Anu", "അനു"]}
- id: replans
  setup: [block: coconut_path]
  expect: {reaches_goal: true, max_steps: 40}
```
Build one runner for all characters. Use fixed seeds and a fake LLM in CI; run the real model separately
and report pass rates, not one lucky run.

Gate: `python tools/agent/brain_gate.py`. Adapt the script to a new API; never lower its thresholds.
