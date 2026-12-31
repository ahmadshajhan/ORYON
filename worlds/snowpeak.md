# World Sheet: SnowPeak (`Earth_SnowPeak.unity`)

## 1. Who lives here (and what each wants)
- **Maya** (`snow_scout`, Alpine Weather Scout): wants the valley siren and storm radio tower armed before the whiteout hits the lower passes.
- **Arjun** (`motel_clerk`, Highway Motel Manager): sends late weather updates up from Motel Road and wants early confirmation when the pass closes so drivers turn back safely.
- **Titan** (`titan`, Heavy Guard & Mechanic): wants Thunder's cabin heater, snow chains, and the ridge generator fuel line kept unfrozen during sub-zero gusts.
- **ORYON Robot** (`robot`, AI Systems Architect): monitors barometric drops and tries to lock the `snowpeak_to_cobalt` relay signal through ice static.

## 2. The problem (and what happens if nobody acts)
A sudden alpine blizzard is rolling over **Snow Peak** while the valley siren relay is frozen offline under heavy rime ice. If nobody clears the ice and warns the valley before visibility drops to zero, supply drivers on the switchback lose the road AND the highway gate to `Earth_CobaltCity` freezes dark.

## 3. Player choices with lasting consequences
In **"Warning Before the Whiteout"**, the player chooses **which emergency task to tackle first**:
- **Branch A — Fire the Valley Warning Siren First (`valley_siren_first`):** You climb the windbreak ridge with Maya to thaw and sound the valley horn immediately. Lower-pass travelers shelter safely in time and Maya remembers your caution across restarts, while the upper relay dish takes extra frost buildup needing a second thaw.
- **Branch B — Thaw the Ridge Relay Dish First (`relay_dish_first`):** You work with Titan and Robot to heat the relay cabinet and blast the ice off the `Earth_CobaltCity` transmitter first. High-altitude communications and Cobalt harbor clearance come online early across restarts, while the siren sounds slightly later.

## 4. What changes visibly after each ending
- **Blizzard phase:** Swirling snow particles thicken; ridge warning beacons blink amber through drifting mist; pine tips frost over white.
- **`valley_siren_first` ending:** Valley horn lights sweep steady emerald-amber down the slope, safe-shelter flares ignite beside the cabin, and Maya waves from the lookout deck.
- **`relay_dish_first` ending:** Heated transmitter dish radiates a crisp cyan beam clearing the mist above the ridge, Titan stands by the warm generator bay, and the `Earth_CobaltCity` gate glows steady cyan.

## 5. How it connects
- **Arriving from `Earth_MotelRoad`:** Carries Motel Road's relay choice (`generator_shelter_first` early blizzard warning vs `tow_relay_first` cleared corridor).
- **Carry forward to `Earth_CobaltCity`:** Restoring `snowpeak_beacon` unlocks `Earth_CobaltCity` and transmits the alpine storm readout to Officer Stan (`officer_stan`).

## 6. Existing assets & mechanics used
- `Earth_SnowPeak.unity` alpine ridge terrain, cabin & pines, snow particles, `Vehicle_Thunder` high-altitude traction/heating, `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `OryonQuestManager` (`snowpeak_blizzard_warning.json`), `agent_memory.py` + `jepa_world.py` (`snow_scout`, `motel_clerk`, `robot`) + `world_relays.py`.
