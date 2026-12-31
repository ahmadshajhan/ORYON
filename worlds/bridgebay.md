# World Sheet: BridgeBay (`Earth_BridgeBay.unity`)

## 1. Who lives here (and what each wants)
- **Meera** (`bridge_engineer`, Bridge Bay Transit Engineer): wants the central interstate suspension span and holo-routing hub repaired safely with limited spare steel braces and relay coils.
- **George** (`george`, Chief Mechanic & Test Driver): wants the road deck load-tested with Thunder before heavy traffic crosses toward the outer city districts.
- **ORYON Hero** (`raccoon` / `hero`, Lead Explorer & Co-Pilot): wants all three outer Earth districts (`FantasticCity`, `AbandonedCity`, `FantasyVillage`) linked back into the relay network cleanly.
- **Shadow** (`shadow`, Night Watch Warden): monitors the quiet outer arch approaches after dusk and warns that one of the spare coils carries strange interference from the outer cities.

## 2. The problem (and what happens if nobody acts)
**Bridge Bay** is the master junction connecting the coastal worlds to the outer districts — and storm wear has cracked two load trusses while leaving only **one full-spec spare relay coil** in storage. If nobody reinforces the deck and prioritizes the power junction, the span locks down in safety mode and `Earth_FantasticCity`, `Earth_AbandonedCity`, and `Earth_FantasyVillage` stay unreachable.

## 3. Player choices with lasting consequences
In **"One Coil for Three Roads"**, the player chooses **where to allocate the prime spare coil first**:
- **Branch A — Reinforce the Main Span & Deck Load First (`span_structure_first`):** You work with Meera and George to bolt the steel cross-braces and route primary voltage to the bridge safety sensors before opening traffic. Heavy vehicles cross smoothly at top speed with durable truss integrity across restarts, while outer city comms run on backup relays until checked.
- **Branch B — Power the Three-District Routing Hub First (`routing_hub_first`):** You team up with Shadow and Meera to seat the prime coil in the holo-table routing hub, immediately beaming clean telemetry out to `FantasticCity`, `AbandonedCity`, and `FantasyVillage`. Early distress signals unlock across restarts, while the road deck keeps a gentle speed limit during final welding.

## 4. What changes visibly after each ending
- **Lockdown phase:** Amber barricades sit across the bridge deck; central holo-table flickers offline; caution strobes pulse along the girder arch.
- **`span_structure_first` ending:** Bright emerald deck clearance lights illuminate both lanes; barricade arms lift cleanly; George flashes Thunder's headlights at the center span.
- **`routing_hub_first` ending:** Central holo-table projects three steady cyan route arcs toward the outer districts; Shadow stands watch beside the lit junction console.

## 5. How it connects
- **Arriving from `Earth_LastTide`:** Brings Last Tide's relay choice (`save_logbook_first` original blueprints vs `save_relay_core_first` boosted voltage).
- **Carry forward to Outer Districts:** Restoring `bridgebay_span` unlocks `Earth_FantasticCity`, `Earth_AbandonedCity`, and `Earth_FantasyVillage`.

## 6. Existing assets & mechanics used
- `Earth_BridgeBay.unity` modular `BridgeBay_GLB` deck/corridor/holo-table hub, `Vehicle_Thunder`, `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `OryonQuestManager` (`bridgebay_repair.json`), `agent_memory.py` + `jepa_world.py` (`bridge_engineer`, `george`) + `world_relays.py`.
