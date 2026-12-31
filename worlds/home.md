# World Sheet: Home (`Earth_Home.unity`)

## 1. Who lives here (and what each wants)
- **Raccoon / ORYON Hero** (`raccoon` / `hero`, Lead Explorer & Co-Pilot): wants to stabilize the neighborhood relay hub so Ahmad's team can travel across all connected Earth and Space worlds before nightfall.
- **ORYON Robot** (`robot`, AI Systems Architect): wants clean telemetry from the home relay beacon, low JEPA prediction error, and a reliable safe route out to Puranadu.
- **George** (`george`, Chief Mechanic & Test Driver): wants to tune Thunder and the Herbie Beetle so the highway gate departure runs smoothly without stalling at the ridge.
- **Leela** (`leela`, Bilingual Community Guide): wants the village welcome journal updated in Malayalam and English and a safe check-in before anyone crosses the highway gate.

## 2. The problem (and what happens if nobody acts)
The **Home Relay Gate** is the first link in the highway network to flicker out at dusk. If nobody calibrates the relay coil and checks the garage beacon before departing, the portal to `Earth_Puranadu` loses lock, vehicle telemetry drops offline, and the neighboring worlds are cut off from Home's journal and supply alerts.

## 3. Player choices with lasting consequences
Before crossing the gate in **"First Flicker at Home"**, the player chooses **how to stabilize the departure hub**:
- **Branch A — Calibrate the Garage Vehicle Link first (`vehicle_link_first`):** You work with George to tune the starter battery and radio transceiver in Thunder / Beetle. Vehicles gain boosted highway readiness and George logs a mechanic bonus across restarts, while Robot's relay antenna starts Puranadu with a brief diagnostic delay.
- **Branch B — Restore the Rooftop Relay Beacon first (`beacon_first`):** You help ORYON Robot and Leela lock the main courtyard relay beacon before leaving. The `Earth_Puranadu` gate glows steady cyan from frame one and Leela logs extra bilingual journal entries across restarts, while the cars keep standard cruise tuning.

## 4. What changes visibly after each ending
- **Flicker phase:** Courtyard relay lantern blinks amber; subtle warning arc flickers over `HighwayPortalGate`.
- **`vehicle_link_first` ending:** Garage work lights turn bright emerald, vehicle headlights flare ready, George waves beside the car, and `HighwayPortalGate` locks stable green-cyan.
- **`beacon_first` ending:** Courtyard beacon emits a steady cyan vertical beam, Leela holds her welcome lantern near the hub, and `HighwayPortalGate` shifts to crisp bright cyan.

## 5. How it connects
- **Starting hub:** Home stores the player's persistent journal, unlocked relay statuses, and companion greetings across all restarts.
- **Carry forward to `Earth_Puranadu`:** Restoring Home's relay unlocks the `home_to_puranadu` gate relay and carries the player's warning ("the highway gates are going dark") plus their departure choice (`vehicle_link_first` or `beacon_first`) to Kuttan and Meera.

## 6. Existing assets & mechanics used
- `Earth_Home.unity` neighborhood hub, `HighwayPortalGate`, `SceneTravelManager`, `Vehicle_Thunder` / Beetle (`drive_vehicle`, `autopilot_drive`), `ORYON_System` (`OryonBackendBridge`, `OryonLocalJepaBrain`), bilingual EN/ML voice routing.
- Cast assets staged on `oryon-v2`: `Oryon_Hero`, `Oryon_Bot`, `Oryon_TechLead` (Leela), `Oryon_Titan`/mechanic stand-in, all with Unity Humanoid/rigged animation & lip-sync hooks (actual scene swap scheduled only after Puranadu visual review).
