# World Sheet: Meadow (`Earth_Meadow.unity`)

## 1. Who lives here (and what each wants)
- **Ananya** (`meadow_host`, Meadow Cabin Host): wants to restore the crystal clarity of the meadow pond, keep the lilies blooming, and protect the grazing deer and clover patch.
- **Meadow Rabbit** (`rabbit`, Forest Forager): wants clean drinking water along the south bank without bitter mineral runoff forcing the rabbits away from the cottage.
- **Maya** (`maya`, Botany & Village Runner): brings seed notes from Camping/Puranadu and wants to prove natural reed-bed filtration can save the pond without starving the hillside garden.
- **George** (`george`, Chief Mechanic & Test Driver): wants the drainage pump cleared quickly so the `meadow_to_motelroad` relay stays dry and road access remains open before nightfall.

## 2. The problem (and what happens if nobody acts)
Dark rusty runoff from an upstream culvert is clouding the **Meadow Pond**, choking the lilypads, and seeping toward the **Meadow Pond Relay** junction box. If nobody stops the seepage and flushes the junction, the deer and rabbits flee the meadow, the cottage garden wilts, and the highway gate to `Earth_MotelRoad` remains dead.

## 3. Player choices with lasting consequences
In **"The Poisoned Pond"**, the player chooses **how to stop the runoff and restore the relay**:
- **Branch A — Plant Reed Filters First (`filter_reeds_first`):** You work with Ananya and Maya to pack charcoal and reed-bed baffles along the upper inlet. The pond recovers crystal-clear with thriving lilies and returning rabbits, and Ananya records your ecological choice across restarts (plus extra medicinal herb notes carried forward).
- **Branch B — Flush the Mechanical Sluice First (`flush_sluice_first`):** You help George clear and divert the steel culvert valve away from the relay box immediately. The `meadow_to_motelroad` relay restores fast with strong power backup across restarts, while the pond takes longer to finish settling (requiring a shorter reed cleanup afterward).

## 4. What changes visibly after each ending
- **Contamination phase:** Pond surface shifts murky olive-grey; warning amber beacon pulses near the culvert gate; Meadow Rabbit stays hidden behind the cottage porch.
- **`filter_reeds_first` ending:** Clear turquoise pond water returns with blooming white/pink lilies, wooden reed-baffle planter boxes line the inlet, and Meadow Rabbit hops near the bank.
- **`flush_sluice_first` ending:** Steel sluice gate shines with clean cyan flow markers, bright floodlights illuminate the culvert relay cabinet, and George signals beside the meadow road.

## 5. How it connects
- **Arriving from `Earth_Camping`:** Brings Camping's relay status and choice (`quiet_shield_first` calm trail vs `high_mast_first` strong signal clarity), acknowledged by Ananya and Maya.
- **Carry forward to `Earth_MotelRoad`:** Restoring `meadow_pond` unlocks the `Earth_MotelRoad` highway gate and passes whether the traveler helped via `filter_reeds_first` or `flush_sluice_first`.

## 6. Existing assets & mechanics used
- `Earth_Meadow.unity` meadow cottage, lilypad pond, grazing wildlife, `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `OryonQuestManager` (`meadow_poisoned_pond.json`), `agent_memory.py` + `jepa_world.py` (`meadow_host`, `rabbit`, `george`) + `world_relays.py`.
