# World Sheet: Moon (`Space_Moon.unity`)

## 1. Who lives here (and what each wants)
- **ORYON Hero** (`raccoon` / `hero`, Lead Explorer & Co-Pilot): wants to inspect the silent lunar crater reflector bouncing the anomalous pulse back toward Earth.
- **Maya** (`snow_scout`, Alpine Weather Scout): monitors low-angle solar shadows and lunar dust interference on the lander horizon.
- **Kai** (`kai`, Scout Apprentice): wants to plant a clean secondary reflector marker along the crater rim to verify the beam hits `Space_Taris` squarely.
- **ORYON Robot** (`robot`, AI Systems Architect): checks whether the crater pulse is an old Earth echo or an active beacon originating beyond the Moon.

## 2. The problem (and what happens if nobody acts)
On **Moon** (`Space_Moon.unity`), fine regolith dust has misaligned the automated lunar mirror array — scattering the weak relay beam across Earth instead of focusing a clean diagnostic lock toward **Taris**. If nobody cleans and aligns the reflector before lunar shadow falls, the final jump vector to `Space_Taris` drifts unreliable.

## 3. Player choices with lasting consequences
In **"Dust on the Sea of Tranquility"**, the player chooses **how to handle the crater mirror first**:
- **Branch A — Calibrate the Return Mirror to Earth First (`earth_mirror_first`):** You brush off and lock the Earth-facing prism with Maya and Robot so every home relay receives continuous lunar timing pulses across restarts.
- **Branch B — Focus the Deep-Range Beam on Taris First (`taris_beam_first`):** You angle the crater array directly along the outer vector with Kai and Hero, unlocking a blazing clean telemetry corridor straight to `Space_Taris` across restarts.

## 4. What changes visibly after each ending
- **Dust-scatter phase:** Crater rim beacons flicker dimly amber under drifting shadow; diffuse hazy beam spreads wide off-axis.
- **`earth_mirror_first` ending:** Bright emerald-cyan Earth-pointing laser locks solidly on the hanging blue Earth disc in the lunar sky.
- **`taris_beam_first` ending:** Sharp focused violet-cyan beacon cuts diagonally across the starfield toward `Space_Taris`.

## 5. How it connects
- **Arriving from `Space_OrbitStation` / `Space_SolarSystem`:** Brings the decoded lunar timestamp from Babbage Station.
- **Carry forward to `Space_Taris`:** Completes the Earth-Orbit-Moon relay chain and passes a clean approach vector to `Space_Taris`.

## 6. Existing assets & mechanics used
- `Space_Moon.unity` (`MOON05.glb` / lunar surface textures, Earthrise dome, `SpaceOrbitAnimator.cs`), `HighwayPortalGate`, `SceneTravelManager`, `fly_to_space` / `return_to_earth`.
