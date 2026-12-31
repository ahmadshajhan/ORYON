# ORYON — Asset Manifest (`D:\3d` originals NEVER modified)

- **Last updated:** 2026-12-31 (`oryon-v2` — `AUDIT #15` compliance summary added)
- **Source folder:** `D:\3d` (`223` files, `15.772 GB` — read-only originals)
- **Target Unity project:** `C:\OryonUnity` (Git + Git LFS, URP)
- **Rule:** Every extracted archive goes into its own folder under `C:\OryonUnity\Assets\ThirdParty\[Name]\`. Zero scripts/executables inside archives are executed. Every `.unitypackage` is inspected in a throwaway test project first.

## 0. `AUDIT #15` Licence Compliance Summary (Honest Release Gate)
- **Verified `CC0 1.0` / Project-Owned (safe for commercial & public builds):**
  - **ORYON 10-Character Cast (v3):** 9 human anime characters built from strictly verified `CC0` VRoid Studio beta base models (`madjin/vrm-samples`: `licenseName="CC0"`, `commercialUssageName="Allow"`, `allowedUserName="Everyone"`) + project-owned `Oryon_Bot`, accessories, and texture edits (`Assets/ThirdParty/OryonCast/`, `479` files incl. PNGs).
  - **Quaternius `CC0` pack models:** `Raccoon`, `Robot`, `George`, `Leela`, `Ped_Male/Female/Mike/Stan`, `SportsCar`, `SUV`, `ChristmasTree`, `Cow`, `Chicken`, `WhiteHorse`, `RedFox`, `Stag`, `Rabbit`, `Cat`, `Donkey`, `Frog` (verify exact source page URLs if redistributing standalone asset packs).
- **`Unknown` / Needs Owner EULA Verification Before Public Release:**
  - All CGTrader / Sketchfab / archive downloads listed below marked `Unknown` (`HomeCottage`, `Camping`, `CobaltCity`, `LastTide`, `BridgeBay`, `MotelRoad`, `SnowPeak`, `Meadow`, `CoconutPalm`, `KeralaHut`, `LaunchRocket`, `Thunder_UAZ`, `Falcon_GT500`, `Space` planet/station packs, etc.). Keep the repository/release build private or replace any restricted model before commercial distribution.
- **Excluded for Security:** `D:\3d\client_secret_779633938526-*.json` (never import or commit; owner removes duplicate from `D:\3d` when ready).

Status legend: `pending` | `pending-7z` | `needs-blender-rig` | `needs-blender-export` | `blocked-engine` | `broken-empty` | `missing-deps` | `excluded-security` | `imported-verified` | `replaced`

---

## 1. Main Starting Place: Home (§3.1)

| File | Size | Contents / Audit | Target Use | Status | Licence |
|---|---|---|---|---|---|
| `Realistic+Wooden+Cottage+Garden+House,+PBR+Textured+3D+Model.zip` | `2288.54 MB` | 162 items: `.fbx`, `.obj`/`.mtl`, `Countryside Wooden Cottage.blend`, 45 `.png`, 45 `.tx`, 17 `.jpg`, 2 `.hdr`, 2 nested `.zip` — **44 2K PBR JPEGs extracted** into `Assets/ThirdParty/HomeCottage/Textures/` (scalar matte URP roughness; no JPEG `_MetallicGlossMap` mirror) | **Home** textures & source geometry | `imported-verified` *(Phase 3: `unity_home_overview.png`, `unity_home_hero_thunder.png`)* | Unknown (CGTrader download — personal/check EULA) |
| `cgtrader_optimized_Realistic+Wooden+Cottage+Garden+House_+3D+Model.fbx` | `24.49 MB` | Copied as `Assets/ThirdParty/HomeCottage/WoodenCottage.fbx` (`23.36 MB`), **`tris=859,125`**, `size=(24.85, 9.20, 19.72)m`, `minY=0.000`, `391` renderers mapped (`Base=25, Door=1, Fench=1, Floor_Rock=1, Lamp=1, Metal=4, Rock=5, Roof=147, Window=6, Wood=194, Wood_Railling=6`). *(Note: PhysX warns on large raw FBX triangles for `MeshCollider` — simplify to box colliders during polish.)* | **Home** primary mesh | `imported-verified` *(Phase 3: `7/7` EditMode PASS)* | Unknown (CGTrader) |

## 2. Existing ORYON Place: Puranadu / Open House (§3.2)

| Asset | Source | Target Use | Status | Licence |
|---|---|---|---|---|
| Existing snow village layout & controls | `C:\Assistant\hud\src\scenes\SnowWorldScene.tsx`, `worldLayout.ts` | **Puranadu** Unity scene (`Assets/Scenes/Earth/Earth_Puranadu.unity`, `renderers=617, missing_or_pink=0, meshColliders=0`, registered alongside `Earth_Home` in Build Settings) | `imported-verified` *(Phase 4: `23/23` EditMode PASS, 4 GPU screenshots)* | Project-owned + CC0 props |
| `32809140-palma-2501.glb` → `CoconutPalm.glb` | `D:\3d` | `10` curved coconut palms (`Palm_0` climbable via `C`); giant embedded cookie mound (`Cube.002`/`Material.002`) stripped pre-grounding; authored bark/fronds/coconuts mapped cleanly | `imported-verified` | Unknown |
| `stylized_palm_tree_set.glb` → `PalmTreeSet.glb` | `D:\3d` | **4 upright textured grove palms** (`GrovePalm_0..3`, pitched `-90°` from Sketchfab Z-up; `LP.011/020/024/020`, sideways `LP.025` & clones excluded) | `imported-verified` *(14/14 Puranadu GLBs placed!)* | Unknown |
| `arunangshubanerjee-rocket-ship-2090.glb` → `LaunchRocket.glb` | `D:\3d` | `14.5m` retro riveted launch rocket on `11.5m` concrete+hazard pad (`sceneGroundPlane` stripped) | `imported-verified` | Unknown |
| `bahay_kubo_balikat_ulo.glb` → `KeralaHut.glb` | `D:\3d` | Stilt hut centerpiece (`11.5m` total height w/ embedded pines/pole); tight `7.80×5.26×7.41m` building `BoxCollider` + exterior `E` door portal to furnished interior | `imported-verified` | Unknown |
| `BigBarn.glb`, `OpenBarn.glb`, `SmallBarn.glb`, `Silo.glb`, `Wheat.glb`, `Lilypad.glb`, `Fish.glb`, `Cow.glb`, `Chicken.glb`, `WhiteHorse.glb` | `D:\3d` | West & East `4×4` wheat farms, red barns/silo, grazing Legacy-animated animals (`Cow`, `WhiteHorse`, `Chicken`), `5` blooming pink-lotus lilypads (horizontal-span scaled `1.05m`), `4` swimming clownfish (`Fish.glb` `Swim`) | `imported-verified` | CC0 / Mixed |
| `Puranadu_Kuttan.fbx`, `Puranadu_Leela.fbx`, `Puranadu_Meera.fbx` *(Blender 5.3 exports from `Ped_Male.glb`, `Ped_Female.glb`, `quaternius_cc0-female-character-1349.glb`)* | `C:\Assistant\blender\work\puranadu\exports\` | Prior generic Quaternius humans — **superseded by original 10-character ORYON concept cast below** | `replaced` | **CC0 (Quaternius)** |
| **ORYON 10-Character Cast (v3 — CC0 VRoid Anime Edition)** (`Oryon_Hero`, `Oryon_TechLead`/Leela, `Oryon_Bot`/Robot, `Oryon_Kai`, `Oryon_Maya`, `Oryon_Nyx`, `Oryon_Titan`, `Oryon_Shadow`, `Oryon_Sage`/Kuttan, `Oryon_Nova`/Meera) | Built via `C:\Assistant\tools\blender\build_oryon_vroid_cast.py` from **strictly `CC0` VRoid Studio beta base models** (`HairSample_Male.vrm`, `Sendagaya_Shino.vrm`, `Sendagaya_Shibu.vrm`, `Vivi.vrm`, `Vita.vrm`, `Sakurada_Fumiriya.vrm` via `madjin/vrm-samples`; embedded VRM metadata verified `licenseName="CC0"`, `commercialUssageName="Allow"`, `allowedUserName="Everyone"`); `Oryon_Bot` original project-authored in Blender 5.3.1. Staged in `Assets/ThirdParty/OryonCast/` & URP prefabs in `Assets/Prefabs/OryonCast/` | **All 10 smooth anime characters** (`0.80m–1.94m`, `25k–42k` tris, **`40` articulated finger bones**, `64–66` facial shape keys backed by real VRoid `A/I/U/E/O/Blink/Joy/Fun/Angry/Sorrow/Surprised` morphs, luminance-preserving `numpy` recolored `2048×2048` garments + `1024×512` irises, alpha-clipped lashes/brows/hair strands, 6 smooth relaxed looping clips `Idle`/`Walk`/`Run`/`Talk`/`Wave`/`Work`). Active in `Earth_Puranadu` (`Kuttan=Sage`, `Leela=TechLead`, `Meera=Nova`, `Hero`, `Bot`). *(Replaces prior procedural `bmesh` wood-like prototypes.)* | `imported-verified` *(10/10 `check_export` PASS, 6/6 `loop_check` PASS, EditMode `58/58`, PlayMode `20/21`)* | **CC0 1.0 (VRoid Studio beta bases)** + **Project-owned original** (`Oryon_Bot`, custom accessories & texture edits) |
| `CoconutPalm_LOD0/1/2.fbx` *(Blender 5.3 planar-dissolve LODs from `CoconutPalm.glb`)* | `C:\Assistant\blender\work\puranadu\palms\` | Intact curved-frond `LODGroup` palm (no mound, zero leaflet confetti) | `imported-verified` *(Phase 1/3 vertical slice on `oryon-v2`)* | Unknown (from `CoconutPalm.glb`) |

## 3. Earth Cities & Places (§3.3)

| Place | File(s) | Size | Contents / Issues | Status | Licence |
|---|---|---|---|---|---|
| **Camping** | `camping(1).rar` | `606.00 MB` | Extracted safely to scratch (`0` scripts/EXEs). Converted `camping.obj` via **Blender 5.3** → slim Y-up **`camping_clean.glb` (`8.30 MB`, 51 meshes, 32 named mats)** + 11 downscaled 1K JPEGs (`3.81 MB`, **50× smaller**!). Skipped raw `527 MB` `.blend`, giant `.exr`s, and vertical-axis `camping.fbx`. Placed in **`Earth_Camping.unity`** (`renderers=141, missing_or_pink=0, meshColliders=0`) w/ flickering campfire, lanterns, crew, `Thunder` & `Crimson GT`, solid ridges & **`38/38` tests PASS**. | `imported-verified` *(Phase 5)* | Unknown |
| **Meadow** | `SampleScene.unity` | `16.41 MB` | Standalone medieval/dungeon scene (`Arch and Chains`, `Weapons`, `Shields`, `PolybrushMesh-1426`); **63 unique GUID refs missing assets** | `missing-deps` *(build Meadow from `naturekit2` unless missing package provided)* | Unknown |
| **Nature Kit** | `naturekit2.unitypackage` | `123.64 MB` | 164 assets: 30 `.prefab`, 30 `.mat`, 23 `.png`, 19 `.tga`, 10 `.fbx`, 9 `.controller`, 4 `.hdr`, **0 `.cs` scripts** (`NatureKit`, `House/cozy_cabin`, **`birdsS/Birds`**) | `pending` *(import in throwaway project first)* | Unknown |
| **Highlands** | `landscape.rar`, `landscape.blend` | `125.48` / `461.00 MB` | `landscape.blend` + 30 `.png` (duplicate `.blend`) | `needs-blender-export` | Unknown |
| **Motel Road** | `Cinematic-Motel-Environment.rar` | `87.24 MB` | `.max`, `.dwg`, `.fbx`, `.obj`/`.mtl` (check embedded textures) | `pending` | Unknown |
| **Greenridge** | `Hieght+Map.tif`, `Details+Normal+Map.tif`, `Quite+Greenish+one.tif`, `The+One+u+saw+in+Thumbnail.tif`, `High.obj`, `textures.zip`, `Tree+1.glb`, `Tree+1.obj` | `268.44` / `805.31×3` / `501.04` / `2.14` / `30.04` / `5.22 MB` | **`High.obj` has no `mtllib`**. **`Tree+1.obj` missing `.mtl`**. `Tree+1.glb` has `skins=1, anims=0`. **Exact `"Hieght Map"` typo matches Snow Peak** (likely higher-res sibling of Snow Peak; 3 raw TIFFs = `2.4 GB`!) | `pending` *(confirm whether merged with Snow Peak)* | Unknown |
| **Snow Peak** | `Snow+MountaIN.rar` | `361.49 MB` | `High Poly.obj` (`241 MB`), `Low Poly.obj` (`19.6 MB`), `Normal Map.tif`, `a bit Lighter.tif`, `Hieght Map.tif` (`268.44 MB`), `Base Color.jpg`, `Render.jpg` | `pending` | Unknown |
| **Last Tide** | `The+Last+Tide+glb.zip`, `textures (1).zip` | `494.25` / `484.81 MB` | `The Last Tide.glb` (`meshes=10, mats=9, imgs=17, skins=0`); 25 external textures | `pending` | Unknown |
| **Port Rustiko** | `puerto+rustiko.obj`, `puerto_rustiko.mtl`, `tex.rar` | `11.21` / `0.003` / `30.55 MB` | `mtllib ./puerto_rustiko.mtl` **matches** disk file; 9 textures in `tex.rar` | `pending` | Unknown |
| **Cobalt City** | `cobalt_city.zip` | `2.36 MB` | `cobalt city.obj`, `cobalt_city.mtl`, 6 `.jpg`, 2 `.txt` (verify `mtllib` after extract) | `pending` | Unknown |
| **Neon City** | `SciFy+Environment.blend`, `Textures.rar` | `1.08` / `46.14 MB` | `.blend` + 5 `.png` | `needs-blender-export` | Unknown |
| **Lion Plains** | *(built from `naturekit2` + Lioness/Rabbit)* | — | Savannah/plains zone with roaming animals | `pending` | — |

## 4. Animals & Birds (§3.4)

| Who | File(s) | Size | Audit | Status | Licence |
|---|---|---|---|---|---|
| **Birds** | `Realistic+Kwi_GLB.zip` | `17.62 MB` | Static (`skins=0, anims=[]`), named **`Kwi` (likely flightless kiwi!)** → use `naturekit2`'s `Assets/birdsS/Birds` for flying flocks; place `Kwi` as ground bird | `needs-blender-rig` | Unknown |
| **Lioness** | `Realistic+Lioness_GLB.zip`, `Textures (2).zip` | `5.47` / `5.23 MB` | Static (`skins=0, anims=[]`) — must rig in Blender before walk/run/hunt | `needs-blender-rig` | Unknown |
| **Rabbit** | `Realistic+Rabbit_GLB.zip`, `Textures (3).zip` | `1.52` / `1.41 MB` | Static (`skins=0, anims=[]`) — must rig in Blender before hopping | `needs-blender-rig` | Unknown |

## 5. Characters (§3.5)

| Who | File(s) | Size | Audit | Status | Licence |
|---|---|---|---|---|---|
| **Main villain** | `FantasyFox.obj` | `188.37 MB` | `mtllib FantasyFox.mtl` **missing**; static OBJ | `needs-blender-rig` | Unknown |
| **Enemy** | `Iron-Stalker-Blender-v005.zip` | `207.34 MB` | `Iron-Stalker.blend` + `.txt` (inspect rig in Blender 5.3) | `needs-blender-export` | Unknown |
| **Monster** | `Uv+Ready.obj`, `Texture.rar` | `24.54` / `626.03 MB` | `mtllib Uv Ready.mtl` **missing**; 204 `.png` textures; static OBJ | `needs-blender-rig` | Unknown |
| **Robot characters** | `Enceladus.obj`, `Texture (1).rar` | `79.91` / `690.49 MB` | `mtllib Enceladus.mtl` **missing**; 100 `.png` textures; static OBJ | `needs-blender-rig` | Unknown |
| **Space robots** | `Main.blend`, `Textures (4).zip` | `12.50` / `41.61 MB` | `.blend` + 6 `.png` | `needs-blender-export` | Unknown |
| **Space trooper** | `TOON+TROOPER.7z` | `7.67 MB` | `.blend/.fbx/.obj/.mtl` + 2 `.jpg` | `pending` | Unknown |

## 6. Vehicles (§3.6)

| Name | File(s) | Size | Audit | Status | Licence |
|---|---|---|---|---|---|
| **Thunder** (main + flying car) | `Post_Apocalyptic_UAZ.glb`, `Post_Apocalyptic_UAZ_textures.7z` | `152.66` / `147.58 MB` | Copied as `Assets/ThirdParty/Thunder/Thunder_UAZ.glb` (`145.58 MB`), **`tris=118,411`**, `size=(2.82, 3.54, 5.00)m`, `minY=0.000`; exact `2+2` wheel split (`wheels_left_1, wheels_right_1` front / `wheels_left_2, wheels_right_2` rear; `_whels` spare roof tire excluded) + 4 seat anchors + flight mode wired | `imported-verified` *(Phase 3: `7/7` EditMode PASS, screenshots verified)* | Unknown |
| **Scout** | `gltf.glb` | `0.016 MB` | **EMPTY ARMATURE (`meshes=0, mats=0, imgs=0, skins=1`) — no mesh!** | `broken-empty` *(needs replacement)* | Unknown |
| **Bumble** | `Beetle+-+OBJ.obj/.mtl`, `Textures+and+Materials.zip` | `15.27` / `0.001` / `1.59 MB` | **`mtllib` mismatch:** expects `Beetle - OBJ.mtl` (disk: `Beetle+-+OBJ.mtl`) | `pending` *(fix `mtllib` on copy)* | Unknown |
| **Comet** | `CAR+VAZ+2101+obj++.obj/.mtl`, `TEXTURA+CAR+VAZ+2101.rar` | `92.84` / `0.006` / `2.07 MB` | **`mtllib` mismatch:** expects `CAR VAZ 2101 obj  .mtl` (disk: `CAR+VAZ+2101+obj++.mtl`) | `pending` *(fix `mtllib` on copy)* | Unknown |
| **Falcon** | `2.glb` | `19.86 MB` | Ford Mustang **GT500** (`meshes=116, mats=18, imgs=0, skins=1`). Contains a giant `1,140m` studio `Plane` backdrop AND **displaced Sketchfab bone-offset wheel positions (`Ft.L` floating by door, `Bk.L` near fence) even without reparenting**. Left driveway uses spotless crimson `SportsCar.glb` (`Vehicle_Crimson_GT`) until `2.glb` is re-rigged/normalized in Blender. | `needs-blender-rig` *(Phase 3.5 audit)* | Unknown |
| **Titan** (truck) | `LIAZ+300+truck+for+SALE.rar` | `478.87 MB` | `LIAZ_300_truck for sale.blend` + 14 `.jpg` + `.exr` *(listed twice in prompt; "another city" file missing)* | `needs-blender-export` | Unknown |
| **Blaze** | `Toyota_MR2_SW20_Rev_2_1993_OBJ_by_Nominous.zip` | `46.51 MB` | `.obj` + `.mtl` + `.txt` | `pending` | Unknown |
| **Street cars** | `CARS.zip` | `195.94 MB` | `Low Poly Cars Set.fbx/.max/.obj/.mtl` + 13 textures (name each car on extract) | `pending` | Unknown |
| **E-45** (plane) | `E-45-Aircraft.zip` | `81.28 MB` | 3 `.blend`, 3 `.fbx`, `.dae`, `.3ds`, `.abc`, 7 `.jpg` | `pending` | Unknown |
| **Voyager** (spaceship) | `3D+Models+and+Textures(1).rar` | `262.71 MB` | **Verified via `7-Zip 26.06` (Rar5):** modular sci-fi Warship with FBX+OBJ+MTL+4K PBR textures (`Control Tower`, `Engine Part 1/2`, `Hangar`, `Hangar Door`, `Warship`, `Weapons/Canon`). Use JPG/PNG maps (skip `100–200 MB` `.exr` bumps for runtime). | `pending` | Unknown |
| **Nova** (spaceship) | `DEtaile+SpaceShip.blend` | `124.85 MB` | `.blend` | `needs-blender-export` | Unknown |

## 7. Space (§3.7)

| Name | File(s) | Size | Audit | Status | Licence |
|---|---|---|---|---|---|
| **Enlanda** | `Enlanda_Project_Base.zip` | `1602.22 MB` | **UNREAL ENGINE project** (`.uproject`, 2 `.umap`, 60 `.uasset`) — **cannot import directly into Unity** | `blocked-engine` *(needs UE export or approved replacement hub)* | Unknown |
| **Galaxy sky** | `Free+Galaxies+8k.hdr` | `114.26 MB` | 8K HDR (keep original; make 2K/4K Unity copy) | `pending` | Unknown |
| **Sky HDRI** | `Free+HDRI+8k.hdr` | `60.73 MB` | 8K HDR (keep original; make 2K/4K Unity copy) | `pending` | Unknown |
| **Earth** | `earth-00-glb.rar`, `texture (2).rar` | `15.90` / `120.98 MB` | `earth-00.glb` + 3 `.tif`, 2 `.png` | `pending` | Unknown |
| **Moon** | `MOON05.glb`, `Moon+texture.rar` | `47.89` / `97.38 MB` | `meshes=1, mats=1, imgs=1`; 2 `.tif` | `pending` | Unknown |
| **Blue Moon** | `BlueMoon_AndyModel_v01.fbx`, `Textures (5).zip` | `4.36` / `376.57 MB` | FBX + 51 `.png` | `pending` | Unknown |
| **Solar System** | `Solar+System.obj`, `Textures (1).rar`, `Planets_Blendfile_Textures.rar` | `55.82` / `8.20` / `17.85 MB` | `Solar System.mtl` **missing**; `Planets.blend` + 14 `.jpg`, 2 `.tif` available | `needs-blender-export` | Unknown |
| **Black Hole** | `BlackHole.c4d`, `Tex.zip` | `0.45` / `0.19 MB` | Cinema 4D native (no C4D installed); `Tex.zip` only has `galaxy.jpg` | `replaced` *(custom Unity accretion-disk shader planned)* | Unknown |
| **Babbage Station** | `BabbageStation.zip` | `12.22 MB` | 11 modular `.obj` parts + 13 `.jpg` | `pending` | Unknown |
| **Up Base** | `up_base.zip` | `5.75 MB` | `up_base.fbx/.obj/.mtl` + 40 `.bmp` | `pending` | Unknown |
| **Bridge Bay** | `BridgeBay_GLB.zip` | `9.77 MB` | 13 modular `.glb` deck/corridor/holo-table modules | `pending` | Unknown |
| **Orbit Station** | `blend.zip` | `9.26 MB` | `Space Station Scene.blend` + 17 `.jpg` | `needs-blender-export` | Unknown |
| **Dark Chamber** | `Dead+Space+chamber.obj` | `75.46 MB` | `mtllib Dead Space chamber.mtl` **missing** | `pending` | Unknown |

## 8. Unlabelled Files (§3.8)

| File | Size | Contents | Proposed Use | Status |
|---|---|---|---|---|
| `Project+Files.rar` | `88.17 MB` | `SM_SkyDome01.FBX`, `kloppenheim_06_8k.jpg`, `SkyDome01.tmi`, `Twinmotion Landscape.tm` | Earth sky dome FBX + 8K sky jpg (`.tm`/`.tmi` Twinmotion proprietary) | `pending` |
| `Blender.zip` | `1.16 MB` | `Purple Voxel Wave.blend` + duplicate nested zip | Optional abstract prop / skip | `pending` |
| `Taris+(4k).zip` | `70.84 MB` | 6× 4K maps (`Diffuse`, `Bump`, `Clouds`, `Clouds Bump`, `Lights Metropolis`, `Specular`) | **Sci-fi inhabited city planet "Taris"** in Space | `pending` |

## 9. Unlisted Files in `D:\3d` (`146` Files)

| Category | Key Files | Count | Planned Use | Status |
|---|---|---|---|---|
| **Rocket** | `arunangshubanerjee-rocket-ship-2090.glb` (`10.98 MB`) | 1 | Primary launch **Rocket** (solves §3.9 "no rocket"!) | `pending` |
| **Rigged hero/companions** | `quaternius_cc0-raccoon-1287.glb` (`8 anims`, `2,876` tris, `0.72m` tall), `quaternius_cc0-robot-1296.glb` (`14 anims`, `3,238` tris, `1.55m`), `quaternius_cc0-george-1063.glb` (`20 anims`, `7,864` tris, `1.75m`), `quaternius_cc0-leela-1117.glb` (`18 anims`, `2,368` tris, `1.68m`), `male/female/mike/stan` | 8 | **Phase 3 `imported-verified` (Raccoon, Robot, George, Leela):** legacy `Animation` clips wired (`Idle`, `Walk`, `Run`, `Jump`, `Sitting`, `Wave`/`Hello`), grounded `minY=0.000`, `missing_or_pink=0`. *(Others `male/female/mike/stan` still `pending`.)* | `imported-verified` (4 of 8) | CC0 |
| **Extra cities/buildings** | `steampunk_bar.glb`, `fantastic_city_25_xyzdaily.glb`, `abandoned_city_street_for_games.glb`, `abandoned_horror_city___night_street_for_game.glb`, `christmas_gingerbread_house.glb`, `stylized_house_with_tent.glb`, `stylized_palm_tree_set.glb`, `low_poly_city_v2.glb`, `lighthouse_of_x-six.glb`, `crypt_of_kings.glb`, `egyptian_portal.glb`, `bahay_kubo_balikat_ulo.glb`, `maple_lantern_house.glb` | 13+ | Extra districts / replacement for missing `"another city"` & Enlanda props | `pending` |
| **Extra vehicles/props/animals** | `m_mini_hoo-plane-4948.glb`, `blendertimer-biplane-131.glb`, `the_iop-christmas-tree-2994.glb`, `quaternius_cc0-*` props & animals, `pixellabs-*` (9 files incl. unrigged `3347`) | ~115 | Props, ambient wildlife, optional Scout replacement | `pending` |
| **Duplicates (`(1)`)** | `quaternius_cc0-frog-1060 (1).glb`, `quaternius_cc0-mike-1167 (1).glb`, `quaternius_cc0-spider-1368 (1).glb` | 3 | Ignore duplicates | `pending` |
| **Extra Phase 3.5 Neighborhood (CC0/D:\3d)** | `SportsCar.glb` (`0.20 MB`), `SUV.glb` (`0.21 MB`), `ChristmasTree.glb` (`5.81 MB`), `Streetlight.glb` (`0.12 MB`), `TrafficCone/Table/Chair/Lantern`, `Tree_1..3/Willow/Bush/Rocks/WoodLog`, `House_Neighbor/Shop/Cafe/TownBuilding/BigBuilding/Barn/Windmill`, `Ped_Male/Female/Mike/Stan`, `Husky/Deer/Fox` | 30 used | **`imported-verified` in `Earth_Home.unity`** (`renderers=746, missing_or_pink=0, meshColliders=0`, `7/7` physics tests PASS). *(Excluded `quaternius_cc0-tree-1439.glb` / `Tree_4.glb` — visually a floating wooden antler-head!)* | `imported-verified` | CC0 / Mixed |
| **Non-3D / SECURITY** | **`client_secret_779633938526-*.json`** (Google OAuth secret!), `ORYON_MASTER_PROMPT.md`, `ORION_FIX_PROMPT.md`, `oryon_voiceover.wav`, `The_Keynote_Shift.mp3`, `Gemini_Generated_Image_*.png` | 6 | **DO NOT IMPORT into Unity.** Remove duplicate OAuth JSON from `D:\3d` manually (already safely in `C:\Assistant\data\mail\`). | `excluded-security` |
