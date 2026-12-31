# World Sheet: LastTide (`Earth_LastTide.unity`)

## 1. Who lives here (and what each wants)
- **Captain Dev** (`harbor_captain`, Last Tide Shipwreck Historian): wants the old wreck's brass logbook and tidal beacon preserved before spring waves swallow the cove.
- **Kai** (`kai`, Scout Apprentice): wants to chart the exposed low-tide sandbar and find the sunken copper relay cable tucked beneath the wooden hull.
- **Kuttan** (`puranadu_farmer`, Kerala Farm & Storm Elder): knows old monsoon tides and cautions against rushing inside the creaking hull before the swell settles.
- **Leela** (`leela`, Bilingual Community Guide): records the cove's oral history in Malayalam and English so the old wreck isn't forgotten once the highway relay returns.

## 2. The problem (and what happens if nobody acts)
Salt corrosion inside a weathered **shipwreck** at **Last Tide** is grounding the cove's coastal relay cable just as a rising evening tide floods the hull. If nobody retrieves the relay core and preserves the ship's brass logbook before high water, the wreck's story is lost AND the coastal gate to `Earth_BridgeBay` remains dark.

## 3. Player choices with lasting consequences
In **"Logs Beneath the Wreck"**, the player chooses **what to recover before the tide crests**:
- **Branch A — Rescue the Shipwreck Logbook First (`save_logbook_first`):** You enter the timber ribcage with Captain Dev and Leela to pull the waterproof brass logbook and old sea charts clear of the rising surf. Historical records remain 100% intact and Dev shares the original Bridge Bay blueprint clues across restarts, while the copper relay cable needs quick re-splicing at the cliff junction.
- **Branch B — Pull the Copper Relay Core First (`save_relay_core_first`):** You scramble across the wet sandbar with Kai to disconnect and elevate the corroded relay core above the tide line immediately. The `Earth_BridgeBay` highway gate restores cleanly at high signal strength across restarts, while a few water-spotted chart pages are salvaged later.

## 4. What changes visibly after each ending
- **High-tide threat phase:** Heavy foam washes against the wreck ribs; cove fog thickens; cliff beacon blinks amber.
- **`save_logbook_first` ending:** Warm dry museum-lantern frame illuminates the brass logbook stand on the high pier; Captain Dev and Leela review charts beside the cove.
- **`save_relay_core_first` ending:** Elevated cyan relay tripod glows high above the surf line; sandbar cables sit neatly strapped up the cliff; Kai waves from the lighthouse path.

## 5. How it connects
- **Arriving from `Earth_CobaltCity`:** Carries Cobalt's harbor relay status and choice (`dock_safety_first` vs `citadel_uplink_first`).
- **Carry forward to `Earth_BridgeBay`:** Restoring `lasttide_cove` unlocks `Earth_BridgeBay` and delivers either intact wreck blueprints (`save_logbook_first`) or boosted coastal line voltage (`save_relay_core_first`) to Meera.

## 6. Existing assets & mechanics used
- `Earth_LastTide.unity` shipwreck cove (`The Last Tide.glb`), coastal road & beach props, `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `OryonQuestManager` (`lasttide_shipwreck.json`), `agent_memory.py` + `jepa_world.py` (`harbor_captain`, `puranadu_farmer`, `leela`) + `world_relays.py`.
