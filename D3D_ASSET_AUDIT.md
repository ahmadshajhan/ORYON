# D:\3d Complete GLB Asset Audit

- **Total GLBs in `D:\3d`:** `140`
- **Copied to `hud/public/models/d3d`:** `69`
- **Referenced in scene:** `56`
- **Missing HUD references:** `0` ([])
- **Broken GLBs:** `0`
- **Draco/meshopt compressed:** `0`
- **No materials:** `0`
- **Huge raw dims (`>50`):** `11`
- **Tiny/zero raw dims (`<0.2`):** `3` (['gustavorezende-butterfly-3766.glb', 'gustavorezende-tv-3865.glb', 'julientromeur-popcorn-125.glb'])
- **Sunk local pivots (`min_y < -0.5`):** `23`
- **Duplicate `(1)` files:** `3` (['quaternius_cc0-frog-1060 (1).glb', 'quaternius_cc0-mike-1167 (1).glb', 'quaternius_cc0-spider-1368 (1).glb'])

*(All scene models are auto-normalized via `Box3` grounding in `GroundedGLB` / `PropGLB` so raw local scale/pivot offsets are corrected at load time without hiding broken files.)*

| File | MB | Dims (W×H×D) | min_y | Orient | Skins | Anims | Used | Issues |
|---|---:|---|---:|---|---:|---:|---|---|
| `32809140-palma-2501.glb` | 14.44 | 5.022×5.838×5.214 | 0.158 | balanced | 0 | 0 | no | ok |
| `6ab7e4a5613c4056a328caa08a8058a9.glb` | 114.88 | 1.076×0.474×1.065 | -0.237 | balanced | 0 | 0 | no | ok |
| `abandoned_city_street_for_games.glb` | 37.95 | 22.757×5.514×27.999 | -0.958 | flat_wide | 0 | 0 | no | sunk_pivot(min_y=-0.96) |
| `abandoned_horror_city___night_street_for_game.glb` | 184.26 | 600.001×600.0×600.001 | -300.0 | balanced | 0 | 0 | no | sunk_pivot(min_y=-300.00), huge_dims(600.0) |
| `araxhs-low-poly-6022.glb` | 0.49 | 11.811×13.852×11.708 | -0.02 | balanced | 0 | 0 | no | ok |
| `arunangshubanerjee-rocket-ship-2090.glb` | 10.98 | 0.156×0.261×0.156 | 0.011 | tall_upright | 0 | 0 | no | ok |
| `bahay_kubo_balikat_ulo.glb` | 4.70 | 17.623×8.94×17.817 | -0.413 | balanced | 0 | 1 | no | ok |
| `blendertimer-biplane-131.glb` | 0.05 | 5.659×2.095×4.293 | -1.168 | balanced | 0 | 0 | no | sunk_pivot(min_y=-1.17) |
| `blendertimer-flower-12.glb` | 0.04 | 0.378×0.53×0.383 | 0.0 | balanced | 0 | 0 | yes | ok |
| `blendertimer-log-14.glb` | 0.03 | 2.427×0.712×0.864 | -0.0 | balanced | 0 | 0 | yes | ok |
| `blendertimer-pine-tree-6099.glb` | 11.54 | 57.19×117.208×59.849 | 0.0 | tall_upright | 0 | 0 | no | huge_dims(117.2) |
| `blendertimer-tree-11.glb` | 0.07 | 2.369×6.278×2.378 | 0.0 | tall_upright | 0 | 0 | yes | ok |
| `blue_front_door_diorama.glb` | 18.25 | 23.038×26.801×26.015 | -5.409 | balanced | 0 | 0 | no | sunk_pivot(min_y=-5.41) |
| `botchling_creature.glb` | 41.67 | 0.558×0.9×0.993 | -0.796 | balanced | 0 | 0 | no | sunk_pivot(min_y=-0.80) |
| `christmas_gingerbread_house.glb` | 48.48 | 0.248×0.182×0.224 | -0.007 | balanced | 0 | 0 | no | ok |
| `closet_of_young_warrior.glb` | 35.26 | 5.265×6.719×2.613 | -0.048 | balanced | 0 | 0 | no | ok |
| `cocoon_in_forest.glb` | 16.55 | 11.772×21.55×10.305 | -15.144 | tall_upright | 0 | 0 | no | sunk_pivot(min_y=-15.14) |
| `crimson_study_calligraphyschoolchallenge.glb` | 5.64 | 5.536×5.36×5.334 | -0.401 | balanced | 0 | 1 | no | ok |
| `crypt_of_kings.glb` | 14.04 | 2.343×2.131×3.491 | -0.152 | balanced | 0 | 1 | no | ok |
| `egyptian_portal.glb` | 55.09 | 562.85×365.504×704.589 | -33.118 | balanced | 0 | 0 | no | sunk_pivot(min_y=-33.12), huge_dims(704.6) |
| `ergoninane-snail-113.glb` | 3.05 | 16.581×17.531×16.562 | -10.802 | balanced | 0 | 0 | no | sunk_pivot(min_y=-10.80) |
| `fantastic_city_25_xyzdaily.glb` | 18.51 | 1386.693×435.266×1533.67 | -366.336 | balanced | 0 | 0 | no | sunk_pivot(min_y=-366.34), huge_dims(1533.7) |
| `gal-b-archery-target-5202.glb` | 6.72 | 0.78×0.886×1.327 | 0.001 | balanced | 0 | 0 | no | ok |
| `gal-b-lantern-4120.glb` | 0.22 | 0.287×0.57×0.287 | -0.001 | tall_upright | 0 | 0 | yes | ok |
| `gal-b-scale-5510.glb` | 0.33 | 5.217×5.344×2.124 | 0.02 | balanced | 0 | 0 | yes | ok |
| `gustavorezende-butterfly-3766.glb` | 4.40 | 0.031×0.04×0.053 | 0.0 | balanced | 0 | 0 | no | tiny_dims(0.053) |
| `gustavorezende-house-4166.glb` | 22.30 | 0.127×0.26×0.127 | 0.0 | tall_upright | 0 | 0 | no | ok |
| `gustavorezende-old-3867.glb` | 3.59 | 0.572×0.381×0.351 | -0.0 | balanced | 0 | 0 | no | ok |
| `gustavorezende-tv-3865.glb` | 3.55 | 0.113×0.077×0.069 | 0.002 | balanced | 0 | 0 | no | tiny_dims(0.113) |
| `julientromeur-popcorn-125.glb` | 1.29 | 0.037×0.05×0.037 | -0.0 | balanced | 0 | 0 | no | tiny_dims(0.050) |
| `legendsvr-rocks-303.glb` | 9.73 | 3.774×3.33×4.382 | -0.044 | balanced | 0 | 0 | yes | ok |
| `lighthouse_of_x-six.glb` | 112.19 | 0.715×0.869×0.982 | -0.435 | balanced | 0 | 0 | no | ok |
| `low_poly_city_v2.glb` | 4.08 | 16.926×0.48×16.779 | -0.02 | flat_wide | 0 | 0 | no | ok |
| `low_poly_scene.glb` | 116.57 | 81.78×13.409×81.617 | -0.759 | flat_wide | 0 | 0 | no | sunk_pivot(min_y=-0.76), huge_dims(81.8) |
| `luxia_dev-pierre-5599.glb` | 0.03 | 2.225×1.43×1.612 | -0.657 | balanced | 0 | 0 | no | sunk_pivot(min_y=-0.66) |
| `m_mini_hoo-plane-4948.glb` | 3.70 | 0.594×0.294×0.618 | -0.124 | balanced | 0 | 0 | no | ok |
| `maple_lantern_house.glb` | 49.77 | 150.0×23.797×138.0 | -0.7 | flat_wide | 0 | 0 | no | sunk_pivot(min_y=-0.70), huge_dims(150.0) |
| `markczsk-star-5431.glb` | 0.29 | 0.8×0.8×0.189 | 0.4 | balanced | 0 | 0 | yes | ok |
| `old_lost_lamp.glb` | 5.80 | 3.482×2.244×3.482 | -1.451 | balanced | 0 | 0 | no | sunk_pivot(min_y=-1.45) |
| `pixellabs-fantasy-tree-4501.glb` | 45.45 | 0.79×0.884×0.731 | 0.0 | balanced | 0 | 0 | no | ok |
| `pixellabs-glb-3347.glb` | 48.41 | 0.51×1.019×0.511 | -0.0 | tall_upright | 0 | 0 | no | ok |
| `pixellabs-glb-3393.glb` | 42.41 | 0.734×1.017×0.457 | -0.0 | balanced | 0 | 0 | no | ok |
| `pixellabs-grim-reaper-3d-3011.glb` | 26.01 | 0.871×1.022×0.576 | -0.0 | balanced | 0 | 0 | no | ok |
| `pixellabs-pickaxe-3560.glb` | 40.69 | 0.841×1.1×0.151 | -0.0 | balanced | 0 | 0 | no | ok |
| `pixellabs-potion-3620.glb` | 2.49 | 23236.327×37144.349×10153.572 | -18571.608 | tall_upright | 0 | 0 | yes | sunk_pivot(min_y=-18571.61), huge_dims(37144.3) |
| `pixellabs-robot-3332.glb` | 44.62 | 0.524×0.996×0.809 | -0.0 | balanced | 0 | 0 | no | ok |
| `pixellabs-robot-character-3317.glb` | 44.23 | 0.673×1.053×0.543 | -0.0 | tall_upright | 0 | 0 | no | ok |
| `pixellabs-skull-3331.glb` | 38.80 | 0.833×0.961×0.387 | -0.0 | balanced | 0 | 0 | no | ok |
| `plaggy_cc0-mushroom-559.glb` | 2.56 | 2.606×3.055×2.627 | -1.528 | balanced | 0 | 0 | yes | sunk_pivot(min_y=-1.53) |
| `quaternius_cc0-barn-666.glb` | 0.12 | 7.727×6.009×8.222 | 0.002 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-bat-670.glb` | 0.35 | 3.206×1.754×1.417 | -0.023 | balanced | 1 | 4 | no | ok |
| `quaternius_cc0-big-barn-698.glb` | 0.18 | 7.727×7.887×8.222 | -0.004 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-big-building-745.glb` | 0.34 | 4.705×5.677×4.391 | -0.013 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-bookcase-733.glb` | 0.53 | 1.842×3.371×0.664 | -0.018 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-bottle-736.glb` | 0.01 | 0.452×1.564×0.452 | -0.001 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-building-747.glb` | 0.36 | 4.644×5.487×3.856 | -0.015 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-bush-765.glb` | 0.05 | 1.719×1.276×1.392 | -0.032 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-cargo-train-front-787.glb` | 0.42 | 10.355×2.683×2.15 | -0.001 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-cat-802.glb` | 0.24 | 1.311×1.867×2.159 | 0.005 | balanced | 1 | 8 | no | ok |
| `quaternius_cc0-chair-807.glb` | 0.01 | 0.762×1.768×0.825 | -0.003 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-chick-816.glb` | 0.14 | 0.613×1.042×0.823 | 0.002 | balanced | 1 | 5 | yes | ok |
| `quaternius_cc0-chicken-817.glb` | 0.15 | 0.613×1.239×0.823 | 0.002 | tall_upright | 1 | 5 | yes | ok |
| `quaternius_cc0-chicken-818.glb` | 0.36 | 2.269×1.613×1.555 | -0.028 | balanced | 1 | 10 | no | ok |
| `quaternius_cc0-common-tree-835.glb` | 0.16 | 1.889×2.481×2.773 | -0.042 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-common-tree-838.glb` | 0.07 | 1.579×2.784×1.801 | -0.11 | tall_upright | 0 | 0 | no | ok |
| `quaternius_cc0-common-tree-839.glb` | 0.10 | 1.291×2.526×2.246 | -0.045 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-cow-882.glb` | 1.98 | 2.312×4.587×8.067 | -0.056 | balanced | 1 | 13 | yes | ok |
| `quaternius_cc0-cruise-ship-887.glb` | 0.06 | 4.0×6.597×18.046 | -0.001 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-deer-908.glb` | 2.08 | 1.459×4.274×4.397 | -0.013 | balanced | 1 | 13 | yes | ok |
| `quaternius_cc0-demon-909.glb` | 0.39 | 1.978×1.624×1.417 | -0.052 | balanced | 1 | 10 | no | ok |
| `quaternius_cc0-desk-910.glb` | 0.11 | 1.822×0.922×0.847 | -0.001 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-donkey-915.glb` | 2.25 | 1.16×3.954×4.708 | 0.005 | balanced | 1 | 13 | no | ok |
| `quaternius_cc0-door-921.glb` | 0.02 | 1.74×4.198×0.421 | 0.0 | tall_upright | 0 | 0 | no | ok |
| `quaternius_cc0-double-bed-685.glb` | 0.24 | 2.826×1.558×4.259 | -0.012 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-dragon-936.glb` | 0.35 | 3.41×3.852×3.711 | 0.13 | balanced | 1 | 5 | no | ok |
| `quaternius_cc0-female-character-1348.glb` | 1.16 | 4.99×4.653×0.927 | -0.018 | balanced | 1 | 11 | no | ok |
| `quaternius_cc0-female-character-1349.glb` | 1.17 | 4.99×4.655×0.958 | -0.018 | balanced | 1 | 11 | no | ok |
| `quaternius_cc0-fish-1001.glb` | 0.07 | 0.96×4.063×7.877 | -1.72 | balanced | 1 | 1 | no | sunk_pivot(min_y=-1.72) |
| `quaternius_cc0-fish-bone-1002.glb` | 0.03 | 1.955×0.332×0.83 | -0.03 | flat_wide | 0 | 0 | no | ok |
| `quaternius_cc0-fox-1058.glb` | 1.97 | 1.062×2.677×5.883 | -0.002 | balanced | 1 | 12 | yes | ok |
| `quaternius_cc0-frog-1060 (1).glb` | 1.29 | 3.502×1.501×3.212 | -0.015 | balanced | 1 | 24 | no | duplicate_filename |
| `quaternius_cc0-frog-1060.glb` | 1.29 | 3.502×1.501×3.212 | -0.015 | balanced | 1 | 24 | yes | ok |
| `quaternius_cc0-george-1063.glb` | 3.46 | 7.257×6.528×2.458 | -0.019 | balanced | 1 | 20 | yes | ok |
| `quaternius_cc0-ghost-1064.glb` | 0.30 | 1.452×1.398×1.462 | -0.005 | balanced | 1 | 10 | no | ok |
| `quaternius_cc0-grass-1070.glb` | 0.01 | 0.374×1.013×0.327 | -0.016 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-house-1085.glb` | 0.84 | 3.644×2.926×3.084 | -0.014 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-houseplant-1086.glb` | 0.01 | 0.769×0.717×0.694 | 0.002 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-husky-1095.glb` | 1.91 | 0.99×3.191×3.889 | 0.003 | balanced | 1 | 12 | yes | ok |
| `quaternius_cc0-large-building-741.glb` | 1.68 | 7.991×4.671×2.744 | -0.011 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-leela-1117.glb` | 2.40 | 2.959×5.276×2.675 | -0.019 | tall_upright | 1 | 18 | yes | ok |
| `quaternius_cc0-lilypad-1147.glb` | 0.02 | 1.197×0.221×1.189 | -0.027 | flat_wide | 0 | 0 | yes | ok |
| `quaternius_cc0-locomotive-1151.glb` | 0.15 | 8.063×2.947×2.102 | 0.051 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-locomotive-front-1150.glb` | 0.72 | 8.089×3.583×2.867 | 0.015 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-male-character-1355.glb` | 1.45 | 5.161×4.839×1.03 | 0.003 | balanced | 1 | 11 | no | ok |
| `quaternius_cc0-mike-1167 (1).glb` | 2.98 | 8.535×5.335×1.664 | 0.014 | balanced | 1 | 18 | no | duplicate_filename |
| `quaternius_cc0-mike-1167.glb` | 2.98 | 8.535×5.335×1.664 | 0.014 | balanced | 1 | 18 | no | ok |
| `quaternius_cc0-mushroom-1184.glb` | 0.28 | 1.923×2.071×1.925 | -0.022 | balanced | 1 | 10 | no | ok |
| `quaternius_cc0-octopus-1046.glb` | 0.07 | 1.062×1.539×1.695 | -0.942 | balanced | 0 | 0 | no | sunk_pivot(min_y=-0.94) |
| `quaternius_cc0-open-barn-1193.glb` | 0.07 | 5.744×4.743×6.182 | 0.001 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-plant-1249.glb` | 0.03 | 1.915×0.811×2.118 | -0.006 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-puffer-fish-1265.glb` | 0.47 | 3.466×2.624×4.021 | -1.216 | balanced | 1 | 30 | yes | sunk_pivot(min_y=-1.22) |
| `quaternius_cc0-raccoon-1287.glb` | 0.23 | 1.425×1.402×3.241 | 0.005 | balanced | 1 | 8 | yes | ok |
| `quaternius_cc0-robot-1296.glb` | 0.94 | 6.619×4.533×2.617 | -0.02 | balanced | 1 | 14 | yes | ok |
| `quaternius_cc0-short-grass-1071.glb` | 0.01 | 0.316×0.405×0.442 | -0.005 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-silo-house-1341.glb` | 0.13 | 5.338×9.067×3.51 | -0.048 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-single-bed-684.glb` | 0.02 | 1.979×1.355×3.94 | 0.0 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-skeleton-1343.glb` | 0.22 | 4.605×5.09×1.329 | 1.374 | balanced | 1 | 5 | no | ok |
| `quaternius_cc0-slime-1345.glb` | 0.20 | 2.537×1.948×3.062 | -0.014 | balanced | 1 | 4 | no | ok |
| `quaternius_cc0-small-barn-1346.glb` | 0.10 | 6.079×4.961×6.274 | 0.0 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-small-building-742.glb` | 0.67 | 3.747×4.663×2.744 | -0.001 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-small-building-746.glb` | 0.27 | 3.052×5.677×4.396 | -0.013 | balanced | 0 | 0 | no | ok |
| `quaternius_cc0-sofa-1359.glb` | 0.12 | 1.638×1.36×1.438 | -0.009 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-spider-1368 (1).glb` | 0.72 | 5.937×1.949×5.27 | -0.001 | balanced | 1 | 8 | no | duplicate_filename |
| `quaternius_cc0-spider-1368.glb` | 0.72 | 5.937×1.949×5.27 | -0.001 | balanced | 1 | 8 | no | ok |
| `quaternius_cc0-sports-car-1371.glb` | 0.20 | 1.872×1.203×3.927 | -0.016 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-stag-1373.glb` | 2.10 | 2.536×5.378×4.837 | 0.01 | balanced | 1 | 13 | yes | ok |
| `quaternius_cc0-stan-1375.glb` | 2.50 | 8.55×6.462×1.568 | 0.016 | balanced | 1 | 18 | no | ok |
| `quaternius_cc0-stegosaurus-1378.glb` | 1.07 | 9.413×21.233×46.107 | -0.212 | balanced | 1 | 18 | no | ok |
| `quaternius_cc0-streetlight-1393.glb` | 0.12 | 0.132×1.1×0.316 | -0.0 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-suv-1402.glb` | 0.21 | 2.111×1.528×4.209 | -0.018 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-t-rex-1447.glb` | 1.22 | 23.861×45.675×93.089 | -0.011 | balanced | 1 | 24 | no | huge_dims(93.1) |
| `quaternius_cc0-table-1411.glb` | 0.07 | 1.418×0.824×2.78 | 0.001 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-tower-windmill-1426.glb` | 0.32 | 7.924×11.413×4.991 | -0.034 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-traffic-cone-1427.glb` | 0.01 | 1.0×1.262×1.0 | -0.036 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-tree-1439.glb` | 0.41 | 2.811×2.846×1.727 | -0.041 | balanced | 1 | 9 | no | ok |
| `quaternius_cc0-wasp-1463.glb` | 0.47 | 3.62×3.78×2.387 | 0.211 | balanced | 1 | 3 | no | ok |
| `quaternius_cc0-wheat-1478.glb` | 0.02 | 0.358×1.102×0.356 | -0.0 | tall_upright | 0 | 0 | yes | ok |
| `quaternius_cc0-white-horse-1081.glb` | 2.28 | 1.407×4.824×5.676 | -0.011 | balanced | 1 | 13 | yes | ok |
| `quaternius_cc0-willow-tree-1483.glb` | 0.09 | 1.01×2.415×2.49 | -0.008 | balanced | 0 | 0 | yes | ok |
| `quaternius_cc0-wood-log-1522.glb` | 0.03 | 0.633×0.748×2.67 | -0.001 | balanced | 0 | 0 | no | ok |
| `steampunk_bar.glb` | 284.14 | 28.35×11.161×28.294 | -1.665 | balanced | 0 | 0 | yes | sunk_pivot(min_y=-1.66) |
| `stylized.glb` | 87.35 | 16.73×3.581×11.931 | -0.014 | flat_wide | 0 | 0 | no | ok |
| `stylized_house_with_tent.glb` | 28.18 | 435.206×696.172×502.905 | -2.461 | balanced | 0 | 0 | no | sunk_pivot(min_y=-2.46), huge_dims(696.2) |
| `stylized_houses__made_with_1_material_only.glb` | 17.93 | 81.082×14.651×15.546 | -0.116 | flat_wide | 0 | 0 | no | huge_dims(81.1) |
| `stylized_medieval_house.glb` | 188.07 | 7.207×4.9×9.975 | -3.291 | balanced | 0 | 0 | no | sunk_pivot(min_y=-3.29) |
| `stylized_medieval_props.glb` | 13.57 | 10.367×1.582×5.045 | -0.041 | flat_wide | 0 | 0 | no | ok |
| `stylized_palm_tree_set.glb` | 3.07 | 4737.908×819.114×993.98 | -93.667 | flat_wide | 0 | 0 | no | sunk_pivot(min_y=-93.67), huge_dims(4737.9) |
| `stylized_totem_01.glb` | 202.46 | 5.802×5.28×5.808 | -0.329 | balanced | 0 | 0 | no | ok |
| `the_iop-christmas-tree-2994.glb` | 6.09 | 1.48×1.13×1.48 | -0.026 | balanced | 0 | 0 | yes | ok |
| `tiny_cabin_fantasy_textured_for_challenge.glb` | 8.11 | 6.732×10.543×8.907 | -5.637 | balanced | 0 | 0 | yes | sunk_pivot(min_y=-5.64) |
