# World Sheet: MotelRoad (`Earth_MotelRoad.unity`)

## 1. Who lives here (and what each wants)
- **Arjun** (`motel_clerk`, Highway Motel Manager): wants to keep the neon sign, shelter rooms, and radio desk running for stranded evening drivers before mountain fog rolls down from Snow Peak.
- **Ranger Kabir** (`camp_ranger`, Forest & Campfire Warden): checks in down the ridge road to make sure the coastal-to-alpine evacuation corridor stays open.
- **Titan** (`titan`, Heavy Guard & Mechanic): wants to tow the stalled supply rig off the east curve and weld the broken highway relay conduit cleanly.
- **Nyx** (`nyx`, Comms & Audio Hacker): wants to decode the erratic static coming down the line from `Earth_SnowPeak` before the blizzard alert cuts off completely.

## 2. The problem (and what happens if nobody acts)
Two travelers and a supply rig are stranded at **Mile Forty** along `Earth_MotelRoad` just as cold mountain fog begins descending from Snow Peak, and the motel's backup relay tripped off the grid. If nobody restores power and clears the stranded rig, the travelers remain stuck overnight in freezing fog and the highway gate to `Earth_SnowPeak` stays dark.

## 3. Player choices with lasting consequences
In **"Stranded at Mile Forty"**, the player chooses **what to stabilize first before the fog settles**:
- **Branch A — Power the Motel Shelter Generator First (`generator_shelter_first`):** You help Arjun and Nyx bring the warm shelter lights, heaters, and radio desk back online first. Stranded travelers get immediate warm rooms and Nyx captures a clearer early blizzard signal from Snow Peak, remembered across restarts.
- **Branch B — Clear the Stalled Rig & Relay Conduit First (`tow_relay_first`):** You team up with Titan to winch the supply rig clear and bolt the highway relay housing tight before fog blinds the bend. Road traction markers and the `Earth_SnowPeak` gate lock at maximum brightness across restarts, while Arjun's shelter runs on dim lanterns until the final check.

## 4. What changes visibly after each ending
- **Outage phase:** Motel neon sign flickers amber/off; hazard flares pulse beside the stalled road curve; dusk fog thickens along the asphalt.
- **`generator_shelter_first` ending:** Motel rooms and diner signage glow warm amber-teal, radio dish rotates steadily with cyan readout, and Nyx signals beside the lobby porch.
- **`tow_relay_first` ending:** Road curve is completely clear with crisp reflective edge beacons, supply rig sits parked safely under the canopy, and Titan waves beside the bright cyan highway gate.

## 5. How it connects
- **Arriving from `Earth_Meadow`:** Brings Meadow's relay status and ecological/sluice choice (`filter_reeds_first` vs `flush_sluice_first`), referenced by Arjun and Nyx.
- **Carry forward to `Earth_SnowPeak`:** Restoring `motel_highway` unlocks `Earth_SnowPeak` and sends the chosen priority (`generator_shelter_first` early blizzard warning vs `tow_relay_first` cleared mountain road) to Maya (`snow_scout`).

## 6. Existing assets & mechanics used
- `Earth_MotelRoad.unity` highway strip, roadside motel signage, `Vehicle_Thunder` / `Vehicle_Crimson_GT` / Beetle, `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `OryonQuestManager` (`motel_stranded_travelers.json`), `agent_memory.py` + `jepa_world.py` (`motel_clerk`, `camp_ranger`) + `world_relays.py`.
