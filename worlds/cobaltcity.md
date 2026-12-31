# World Sheet: CobaltCity (`Earth_CobaltCity.unity`)

## 1. Who lives here (and what each wants)
- **Officer Stan** (`officer_stan`, Cobalt Harbor & Citadel Commander): wants harbor shuttles moving safely out to the Cobalt Ocean Citadel without losing dock security during the dispute.
- **Nyx** (`nyx`, Comms & Audio Hacker): intercepts jammed harbor frequencies and wants both dockworkers and citadel engineers to hear the unfiltered power log before someone blames the wrong side.
- **Captain Dev** (`harbor_captain`, Last Tide Shipwreck Historian): warns that an unmonitored coastal relay surge will disrupt the old bay markers leading to Last Tide.
- **Meera** (`bridge_engineer`, Bridge Bay Transit Engineer): wants the coastal substation stabilized so both `Earth_LastTide` and the orbital shuttle link to `Space_OrbitStation` stay online.

## 2. The problem (and what happens if nobody acts)
A **port strike** has split **Cobalt City** between harbor crews (who demand safer storm power routing) and Citadel operators (who fear shutting down the orbital uplink). The harbor relay sits locked in dispute as coastal fog rolls in. If nobody breaks the deadlock and stabilizes the substation, shuttles remain grounded and BOTH `Earth_LastTide` and `Space_OrbitStation` go dark.

## 3. Player choices with lasting consequences
In **"Split Tide at Cobalt Harbor"**, the player chooses **whose safety demand to back first**:
- **Branch A — Upgrade Dockside Crew Breakers First (`dock_safety_first`):** You work with Captain Dev and Nyx to reroute redundant storm breakers to the working pier before restarting the uplink. Harbor crews return peacefully with full coastal visibility to `Earth_LastTide`, remembered across restarts, while the orbital beacon warms up a step later.
- **Branch B — Stabilize the Citadel Uplink First (`citadel_uplink_first`):** You help Officer Stan and Meera lock the giant ocean citadel's power bus and orbital telemetry link first. `Space_OrbitStation` receives an immediate crystal-clear signal lock across restarts, while dock crews require a quick reassurance check afterward.

## 4. What changes visibly after each ending
- **Strike phase:** Harbor cranes sit idle; dock warning beacons flash red-amber; shuttle boarding ramp stays raised behind safety cones.
- **`dock_safety_first` ending:** Pier floodlights switch bright warm-cyan, shuttle ramp lowers smoothly, Captain Dev salutes beside the coastal buoy, and `Earth_LastTide` beacon lights up.
- **`citadel_uplink_first` ending:** Ocean Citadel tower erupts with a crisp blue-white orbital telemetry spire, Officer Stan clears the launch lane, and `Space_OrbitStation` gate locks bright cyan.

## 5. How it connects
- **Arriving from `Earth_SnowPeak`:** Brings the blizzard status and Snow Peak choice (`valley_siren_first` vs `relay_dish_first`), acknowledged by Officer Stan and Nyx.
- **Carry forward to `Earth_LastTide` & `Space_OrbitStation`:** Restoring `cobalt_port` unlocks both the coastal road to `Earth_LastTide` and the orbital boarding link to `Space_OrbitStation`.

## 6. Existing assets & mechanics used
- `Earth_CobaltCity.unity` coastal harbor & Cobalt Ocean Citadel boarding sequence (`board_cobalt`), `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `OryonQuestManager` (`cobalt_port_strike.json`), `agent_memory.py` + `jepa_world.py` (`officer_stan`, `harbor_captain`, `bridge_engineer`) + `world_relays.py`.
