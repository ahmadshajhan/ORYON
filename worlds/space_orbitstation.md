# World Sheet: OrbitStation (`Space_OrbitStation.unity`)

## 1. Who lives here (and what each wants)
- **Officer Stan** (`officer_stan`, Cobalt Harbor & Citadel Commander): coordinates docking clearances between Cobalt City and the station ring.
- **ORYON Robot** (`robot`, AI Systems Architect): wants clean microgravity telemetry from the station's master antenna array without thermal spikes.
- **Leela** (`leela`, Bilingual Community Guide): translates the incoming beacon log into clear human-readable summaries for every Earth world waiting below.
- **Meera** (`bridge_engineer`, Bridge Bay Transit Engineer): wants the radiator louvers balanced so power can stay maxed for the `Space_Moon` / `Space_Taris` relay hop.

## 2. The problem (and what happens if nobody acts)
Aboard **Orbit Station** (Babbage Station), the Earth-facing relay array overheated while relaying the anomalous pulse from `Space_Moon` and `Space_Taris`. If nobody cools the array and locks the clean downlink buffer, Earth's coastal and harbor relays lose synchronization with orbit.

## 3. Player choices with lasting consequences
In **"Clear Skies Over Babbage"**, the player chooses **how to stabilize the orbital station first**:
- **Branch A — Shield & Vent the Radiators First (`cool_radiators_first`):** You work with Meera and Officer Stan to cycle safe cooling louvres and protect the station's long-term electronics. Zero thermal warnings occur across restarts, while downlink replay starts slightly later.
- **Branch B — Decode & Beam the Buffered Pulse First (`beam_buffer_first`):** You help Robot and Leela flush the raw signal buffer cleanly down to Earth first so every world receives the decoded warning immediately, before running the cooling cycle.

## 4. What changes visibly after each ending
- **Overheat phase:** Docking bay lights shift amber; station hull warning strobes pulse rapidly around the antenna truss.
- **`cool_radiators_first` ending:** Clean frosty-white radiator louvers glow calm teal; docking ring spins smoothly under green clearance lights.
- **`beam_buffer_first` ending:** Crisp blue-cyan transmission beam spears Earthward from the central dish toward Cobalt City.

## 5. How it connects
- **Arriving from `Earth_CobaltCity` or `Space_SolarSystem`:** Carries Cobalt's choice (`dock_safety_first` vs `citadel_uplink_first`) and SolarSystem's orbital sweep status.
- **Carry forward to `Space_Moon` & `Space_Taris`:** Confirms the downlink relay is alive and provides the decoded Lunar timestamp needed on `Space_Moon`.

## 6. Existing assets & mechanics used
- `Space_OrbitStation.unity` (`BabbageStation` / `Space` modular deck & portals, `SpaceOrbitAnimator.cs`), `HighwayPortalGate`, `SceneTravelManager`, `fly_to_space` / `return_to_earth`.
