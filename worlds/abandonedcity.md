# World Sheet: AbandonedCity (`Earth_AbandonedCity.unity`)

## 1. Who lives here (and what each wants)
- **Shadow** (`shadow`, Night Watch Warden): wants the quiet evacuated avenue investigated calmly to find why every streetlight tripped off on the same night.
- **Kai** (`kai`, Scout Apprentice): wants to trace the last departure markers painted on the shutters and confirm nobody was left behind.
- **Titan** (`titan`, Heavy Guard & Mechanic): wants the corroded subway substation drained safely before power flows back through the empty blocks.
- **Officer Stan** (`officer_stan`, Cobalt Harbor & Citadel Commander): checks in over radio to confirm whether the mysterious evacuation beacon was a false alarm or a real warning.

## 2. The problem (and what happens if nobody acts)
Everyone evacuated **Abandoned City** abruptly after a cryptic siren broadcast looped from the underground junction box — yet no storm or structural collapse occurred. If nobody uncovers the cause and safely isolates the junction relay, the empty blocks remain dark and false emergency echoes keep pulling power away from the neighboring highway gates.

## 3. Player choices with lasting consequences
In **"The Quiet Street"**, the player chooses **what to uncover first**:
- **Branch A — Trace the Departure Notes First (`trace_notes_first`):** You search the shutter markers and shelter logbook with Kai and Shadow to reconstruct who triggered the false alert. You recover the exact radio origin signature carried to Space (`Space_Moon` / `Space_Taris`), while the substation remains dim until final reset.
- **Branch B — Clear & Re-Energize the Substation First (`clear_substation_first`):** You help Titan drain the underground relay bay and bring the avenue streetlights back online first. Safe visibility returns across the entire block immediately and Stan logs clear transit routes across restarts, while the original looped broadcast tape is analyzed afterward.

## 4. What changes visibly after each ending
- **Silent phase:** Flickering amber streetlamps; quiet drifting fog; empty shuttered storefronts.
- **`trace_notes_first` ending:** Illuminated corkboard waypoint glows at the transit square with cyan signal arcs pointing skyward toward the Moon/Taris vector.
- **`clear_substation_first` ending:** Entire main avenue lights up steady warm-white with bright emerald substation bay markers and clear vehicle lanes.

## 5. How it connects
- **Arriving from `Earth_BridgeBay`:** Carries Bridge Bay's outer-district choice (`span_structure_first` vs `routing_hub_first`).
- **Carry forward to Space Signal Arc:** Identifies the phantom broadcast origin feeding the mystery signal tracked across `Space_OrbitStation`, `Space_Moon`, and `Space_Taris`.

## 6. Existing assets & mechanics used
- `Earth_AbandonedCity.unity` (`abandoned_city_street_for_games.glb`), `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `agent_memory.py` + `jepa_world.py` (`officer_stan`) + `world_relays.py`.
