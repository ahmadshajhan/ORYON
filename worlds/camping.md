# World Sheet: Camping (`Earth_Camping.unity`)

## 1. Who lives here (and what each wants)
- **Ranger Kabir** (`camp_ranger`, Forest & Campfire Warden): wants to keep the campfire perimeter safe, calm the spooked forest wildlife, and discover why the ridge relay began emitting a high-pitched hum.
- **Lioness** (`lioness`, Apex Plains Guardian): wants the noisy electrical fault driven out of the south clearing so her territory stays quiet and safe for cubs and deer.
- **Kai** (`kai`, Scout Apprentice): wants to trace the fresh tracks around the tents and cedar bridge and prove he can map the safest bypass route without panicking.
- **Maya** (`maya`, Botany & Village Runner): wants to protect the medicinal clover and pine clearing near the camp while bringing back a seed sample and relay status note to Puranadu.

## 2. The problem (and what happens if nobody acts)
After restoring Puranadu's relay, the **Camping** forest relay begins emitting a harsh flickering hum that frightens the animals near the tents and draws the Lioness close to the campfire trail. If nobody isolates the humming relay transformer and calms the perimeter, the wildlife stampede blocks the cedar bridge road to `Earth_Meadow`, and the `camping_to_meadow` highway gate remains dark.

## 3. Player choices with lasting consequences
In **"Echoes by the Cedar Bridge"**, the player chooses **how to resolve the frightening relay signal**:
- **Branch A — Shield and Dampen the Relay First (`quiet_shield_first`):** You work with Ranger Kabir and Kai to wrap the transformer housing in acoustic bark/felt insulation before restarting it. The Lioness retreats peacefully, forest wildlife returns calmly around the clearing, and Kabir remembers your conservation choice across restarts (giving quiet-trail access toward `Earth_Meadow`).
- **Branch B — Reroute Power to the High Ridge Mast (`high_mast_first`):** You help Maya and Kabir shunt the surge away from the tents up to the hilltop mast. The `camping_to_meadow` relay fires up at maximum range immediately and boosts signal clarity for future worlds, while the lower clearing animals stay wary until nightfall.

## 4. What changes visibly after each ending
- **Disturbance phase:** Camp relay hums with erratic amber sparks; campfire embers flare in gusty wind; Lioness patrols near the outer treeline.
- **`quiet_shield_first` ending:** Relay casing displays a soft steady teal glow with insulated baffle panels; deer/fox tracks return near the tents; Ranger Kabir waves by the glowing campfire.
- **`high_mast_first` ending:** Hilltop mast lights up with a tall cyan beacon cutting above the pine canopy; camp road lamps burn bright amber-white; Maya signals beside the cedar bridge.

## 5. How it connects
- **Arriving from `Earth_Puranadu`:** Brings the restored Puranadu relay confirmation (plus whether the player saved `kuttan_first` harvest crates or `meera_first` storm tarp) as conversation context for Ranger Kabir and Maya.
- **Carry forward to `Earth_Meadow`:** Restoring Camping's relay unlocks the `camping_to_meadow` highway gate and records whether the wildlife trail stayed peaceful (`quiet_shield_first`) or boosted (`high_mast_first`), which Meadow's Ananya (`meadow_host`) acknowledges when the player arrives.

## 6. Existing assets & mechanics used
- `Earth_Camping.unity` pine forest, campfire perimeter, tents, `HighwayPortalGate`, `SceneTravelManager`, `RedFox` / `WhiteHorse` wildlife assets, `OryonAutopilotController` for highway arrivals, `agent_memory.py` + `jepa_world.py` (`camp_ranger`, `lioness`) + `world_relays.py` gate state persistence.
