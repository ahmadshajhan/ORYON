# World Sheet: FantasyVillage (`Earth_FantasyVillage.unity`)

## 1. Who lives here (and what each wants)
- **Kuttan** (`puranadu_farmer`, Kerala Farm & Storm Elder): advises the village elders that splitting one waterwheel harms both sides of the valley equally.
- **Ananya** (`meadow_host`, Meadow Cabin Host): advocates for the lower garden growers whose orchard terraces dry out when the upper mill holds the gate shut.
- **Maya** (`maya`, Botany & Village Runner): brings seed reserves and irrigation diagrams from Meadow and wants a compromise that saves both crops.
- **George** (`george`, Chief Mechanic & Test Driver): wants to inspect the jammed timber mill gate so the village relay wheel can spin smoothly again without breaking.

## 2. The problem (and what happens if nobody acts)
Two neighboring families inside **Fantasy Village** are locked in a bitter **feud over the single waterwheel relay** — the upper mill needs steady flow to grind grain before winter, while the lower terrace orchards need afternoon irrigation to survive. Neither side is purely wrong, and their locked sluice has stalled the village relay generator.

## 3. Player choices with lasting consequences
In **"Two Sides of the Wheel"**, the player chooses **which mediation plan breaks the deadlock first**:
- **Branch A — Split-Shift Schedule Agreement (`shared_schedule_first`):** You mediate with Kuttan and Ananya to sign a timed morning-mill / afternoon-orchard gate schedule. Both sides keep trust across restarts and harvest yields stay balanced, though the relay charges slightly slower on the split cycle.
- **Branch B — Dual-Channel Mechanical Bypass (`bypass_flume_first`):** You work with George and Maya to bolt an auxiliary wooden flume splitting water simultaneously to both beds and the relay turbine. The relay spins at full steady output immediately across restarts, while both families share weekly maintenance duty.

## 4. What changes visibly after each ending
- **Stalled phase:** Waterwheel locked motionless; amber caution lanterns burn beside the dry ditch; elders stand apart on opposite sides of the bridge.
- **`shared_schedule_first` ending:** Painted sun/moon schedule board glows softly beside the bridge; both families gather by the spinning mill lantern.
- **`bypass_flume_first` ending:** Timber bypass flume shines with steady flowing water and bright cyan generator glow at the wheelhouse.

## 5. How it connects
- **Arriving from `Earth_BridgeBay`:** Carries Bridge Bay's outer-district choice (`span_structure_first` vs `routing_hub_first`).
- **Carry forward to Space Signal Arc:** Completes the Earth relay coalition so the launchpad team has unified community support before ascending to `Space_SolarSystem`.

## 6. Existing assets & mechanics used
- `Earth_FantasyVillage.unity` village huts, lanterns, `HighwayPortalGate`, `SceneTravelManager`, `OryonAutopilotController`, `agent_memory.py` + `jepa_world.py` (`puranadu_farmer`, `meadow_host`, `george`) + `world_relays.py`.
