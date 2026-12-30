# World Sheet: Puranadu (`Earth_Puranadu.unity`)

## 1. Who lives here (and what each wants)
- **Kuttan** (`puranadu_farmer`, Kerala farm & coconut caretaker): wants to harvest the ripe coconuts before the monsoon storm hits and store them safely inside the Big Barn.
- **Leela** (`leela`, bilingual community guide & village host): wants the village household lantern, porch firewood, and Kerala hut secured and welcomes travelers in Malayalam and English.
- **Meera** (`bridge_engineer`, relay & barn engineer visiting for the storm): wants the east wheat barn protected with tarps and the Puranadu highway relay coil kept dry and online.

## 2. The problem (and what happens if nobody acts)
The highway relay gates across the connected worlds are losing power as an evening storm rolls into Puranadu. If nobody acts before the rain arrives, Kuttan loses the coconut harvest on the south grove path AND Meera's east barn relay shorts out from storm water, leaving Puranadu's highway gate dark.

## 3. Player choices with lasting consequences
At the start of **"The harvest before the storm"**, Kuttan calls from the coconut grove and Meera calls from the east wheat barn. The player chooses **whom to help first**:
- **Branch A — Help Kuttan first (`kuttan_first`):** You gather 3 ripe coconuts from the curved palm grove and bring them to the Big Barn before the squall hits. The harvest is saved at 100%, Kuttan rewards extra village credits and remembers your choice across restarts, while Meera's barn takes minor storm damage (needing a quick follow-up repair).
- **Branch B — Help Meera first (`meera_first`):** You secure the tarp & inspect the relay coil at the east barn first, keeping the Puranadu highway relay brightly lit throughout the storm. Meera rewards relay access and remembers your choice across restarts, while a few coconuts fall in the wind (you can still recover the remainder).

## 4. What changes visibly after each ending
- **Storm phase:** Sky shifts overcast with gentle rain mist and swaying palms; village porch lanterns switch on.
- **`kuttan_first` ending:** Harvest crate stack beside `Farm_BigBarn` becomes visible; Kuttan waves warmly near the barn; clear dusk returns with relay restored.
- **`meera_first` ending:** Protected tarp canopy and bright cyan relay beacon glow over the east wheat barn / highway gate; Meera waves proudly beside the barn; clear dusk returns with relay restored.

## 5. How it connects
- **Arriving from `Earth_Home`:** Brings the player hero (Raccoon) and companions (Robot, George) through the highway gate with the journal warning that relays are fading.
- **Leaving Puranadu:** Restoring Puranadu's relay unlocks the next world's travel beacon toward `Earth_Camping` / `Earth_Meadow`.

## 6. Existing assets & mechanics used
- `CoconutPalm` (now optimized with Blender 5.3 LOD0/LOD1/LOD2!), `PalmClimber` (`Palm_0`), `KeralaHut` (enterable interior + smart TV), `Farm_BigBarn`, `Farm_OpenBarn`, `Farm_SmallBarn`, `Farm_Silo`, `Farm_Windmill`, `Puranadu_Lake` (fish + lilypads), `LaunchRocket`, `Vehicle_Thunder`, `Vehicle_Crimson_GT`, `HighwayPortalGate`, `SceneTravelManager`.
- **Three distinct humans:** Kuttan (`Ped_Male`), Leela (`Leela`), Meera (`Female_1349`) — all upgraded in Blender 5.3 with clean meshes, stripped `Icosphere` artifacts, real facial shape keys (ARKit-compatible blinks/brows/smile + 15 speech visemes), verified looping animations, and smooth Unity locomotion/lip-sync transitions.
