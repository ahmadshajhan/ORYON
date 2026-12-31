# World Sheet: SolarSystem (`Space_SolarSystem.unity`)

## 1. Who lives here (and what each wants)
- **ORYON Hero** (`raccoon` / `hero`, Lead Explorer & Co-Pilot): wants to triangulate the faint pulsing signal coming across the outer planetary orbits.
- **ORYON Robot** (`robot`, AI Systems Architect): wants crisp orbital ephemeris telemetry and low-drift beacon locks across Earth, Moon, and Mars lanes.
- **Meera** (`bridge_engineer`, Bridge Bay Transit Engineer): advises on orbital fuel windows so the launch craft (`fly_to_space` / `return_to_earth`) always holds safe return delta-v.
- **Nyx** (`nyx`, Comms & Audio Hacker): filters solar-wind static to pinpoint which planet or station originated the relay dropout pattern.

## 2. The problem (and what happens if nobody acts)
Every darkened Earth relay gate shares a rhythmic interference pulse coming from **deep space**. Inside the **Solar System** corridor, orbital drift and solar noise mask the exact vector between `Space_OrbitStation`, `Space_Moon`, and `Space_Taris`. If nobody locks the triangulation beacons, the source stays hidden and Earth relays remain vulnerable to future blackouts.

## 3. Player choices with lasting consequences
In **"Triangulate the Pulse"**, the player chooses **which orbital sweep to lock first**:
- **Branch A — Lock the Inner Orbit Beacons First (`inner_orbit_first`):** You align Earth-Moon-Mars relay buoys with Meera and Robot first, guaranteeing rock-solid return trajectories (`return_to_earth`) and low fuel risk across restarts.
- **Branch B — Chase the Deep-Space Harmonic First (`deep_harmonic_first`):** You ride the outer lane with Nyx and Hero to filter solar static right near Jupiter/Saturn rings first, uncovering an early clean bearing toward `Space_Taris` across restarts.

## 4. What changes visibly after each ending
- **Drift phase:** Pulsing amber triangulation rings flicker inconsistently between planets; faint red caution line marks uncalibrated orbital route.
- **`inner_orbit_first` ending:** Steady emerald return arc connects Earth, Moon, and Orbit Station with crisp navigation ticks.
- **`deep_harmonic_first` ending:** Tall luminous cyan bearing ray extends cleanly across the outer gas giants straight toward `Space_Taris`.

## 5. How it connects
- **Arriving from Earth (`fly_to_space` / `Earth_Puranadu` / `Earth_CobaltCity`):** Brings the Earth relay coalition summary and `AbandonedCity` radio signature.
- **Carry forward to `Space_OrbitStation`, `Space_Moon` & `Space_Taris`:** Unlocks clear navigation bearings and records whether safety (`inner_orbit_first`) or speed (`deep_harmonic_first`) led the sweep.

## 6. Existing assets & mechanics used
- `Space_SolarSystem.unity` (`SpaceOrbitAnimator.cs`, orbital planet spheres & URP skybox, `fly_to_space` / `return_to_earth`, `RocketShip.glb` / `AeroPlane.glb`), `HighwayPortalGate`, `SceneTravelManager`, `agent_memory.py` + `jepa_world.py`.
