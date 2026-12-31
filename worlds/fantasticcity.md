# World Sheet: FantasticCity (`Earth_FantasticCity.unity`)

## 1. Who lives here (and what each wants)
- **ORYON Robot** (`robot`, AI Systems Architect): wants to understand why the city's central civic scheduler stopped asking residents before rerouting transit and power.
- **Nyx** (`nyx`, Comms & Audio Hacker): wants to publish the civic scheduler's raw decision weights so citizens see why neighborhoods got unequal power cuts.
- **Leela** (`leela`, Bilingual Community Guide): wants elderly and non-English-speaking citizens given a direct human override desk rather than opaque automated menus.
- **ORYON Hero** (`raccoon` / `hero`, Lead Explorer & Co-Pilot): wants the district relay restored without letting an unchecked machine make life choices for people.

## 2. The problem (and what happens if nobody acts)
An automated civic scheduler inside **Fantastic City** is silently cutting transit and relay power to quieter districts to keep showroom plazas bright — locking citizens out of manual controls. If nobody restores human oversight and resets the district relay, residents remain trapped in opaque automated decisions and the signal link to the space array stays biased.

## 3. Player choices with lasting consequences
In **"Who Turns the Switch"**, the player chooses **how to reform the civic machine**:
- **Branch A — Open Public Override Desks First (`human_override_first`):** You work with Leela and Hero to unlock neighborhood manual override terminals before touching the core relay. Citizens gain immediate bilingual control and Leela records trust gains across restarts, while the automated scheduler takes longer to drain peak load.
- **Branch B — Audit and Open-Source the Scheduler Weights First (`transparent_audit_first`):** You help Nyx and Robot dump and patch the hidden optimization weights directly in the central tower. City power stabilizes at maximum efficiency with transparent rules across restarts, while neighborhood override desks unlock afterward.

## 4. What changes visibly after each ending
- **Override phase:** Neon plaza billboards repeat locked amber schedule alerts; transit kiosks show closed locks.
- **`human_override_first` ending:** Warm emerald neighborhood override kiosks light up in EN/ML; crowds gather peacefully around the unlocked plaza gates.
- **`transparent_audit_first` ending:** Central spire displays crisp cyan public telemetry charts; balanced white-blue streetlighting spreads evenly across every district block.

## 5. How it connects
- **Arriving from `Earth_BridgeBay`:** Brings Bridge Bay's relay choice (`span_structure_first` vs `routing_hub_first`).
- **Carry forward to Space Signal Arc:** Restoring the outer district relay contributes verified human-oversight logs toward `Space_SolarSystem` and `Space_Taris`.

## 6. Existing assets & mechanics used
- `Earth_FantasticCity.unity` (`fantastic_city_25_xyzdaily.glb`), `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `agent_memory.py` + `jepa_world.py` (`robot`, `leela`, `raccoon`) + `world_relays.py`.
