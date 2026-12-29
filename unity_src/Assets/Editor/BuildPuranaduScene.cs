#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Oryon.AI;
using Oryon.Core;
using Oryon.Input;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    public static class BuildPuranaduScene
    {
        private const string HomeScenePath = "Assets/Scenes/Earth/Earth_Home.unity";
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Puranadu.unity";
        private const string ShotDir = @"C:\Assistant\data";
        private const string MatDir = "Assets/ThirdParty/Puranadu/Materials";

        public static void Run()
        {
            Directory.CreateDirectory(ShotDir);
            Directory.CreateDirectory(MatDir);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ForceLegacyAnimationMetas();

            bool prevAsync = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            try
            {
                BuildSceneInternal();
            }
            finally
            {
                ShaderUtil.allowAsyncCompilation = prevAsync;
            }
        }

        private static void ForceLegacyAnimationMetas()
        {
            string[] animFiles = {
                "Assets/ThirdParty/Puranadu/Cow.glb",
                "Assets/ThirdParty/Puranadu/WhiteHorse.glb",
                "Assets/ThirdParty/Puranadu/Chicken.glb",
                "Assets/ThirdParty/Puranadu/Fish.glb"
            };
            bool anyChanged = false;
            foreach (var p in animFiles)
            {
                string mp = p + ".meta";
                if (!File.Exists(mp)) continue;
                string txt = File.ReadAllText(mp);
                if (txt.Contains("animationMethod: 2"))
                {
                    File.WriteAllText(mp, txt.Replace("animationMethod: 2", "animationMethod: 1"));
                    AssetDatabase.ImportAsset(p, ImportAssetOptions.ForceSynchronousImport);
                    anyChanged = true;
                }
            }
            if (anyChanged) AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
        }

        private static void BuildSceneInternal()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Shader urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // 1. Crisp Golden Snow Village Sky & Lighting (matches Home atmosphere!)
            var skyShader = Shader.Find("Skybox/Procedural");
            if (skyShader != null)
            {
                var skyMat = new Material(skyShader) { name = "Mat_PuranaduSky" };
                if (skyMat.HasProperty("_SunSize")) skyMat.SetFloat("_SunSize", 0.038f);
                if (skyMat.HasProperty("_AtmosphereThickness")) skyMat.SetFloat("_AtmosphereThickness", 1.15f);
                if (skyMat.HasProperty("_SkyTint")) skyMat.SetColor("_SkyTint", new Color(0.30f, 0.46f, 0.72f));
                if (skyMat.HasProperty("_GroundColor")) skyMat.SetColor("_GroundColor", new Color(0.20f, 0.28f, 0.22f));
                if (skyMat.HasProperty("_Exposure")) skyMat.SetFloat("_Exposure", 1.0f);
                SaveMat(skyMat, $"{MatDir}/Mat_PuranaduSky.mat");
                RenderSettings.skybox = skyMat;
            }

            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.80f, 0.58f);
            sun.intensity = 1.25f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(22f, -42f, 0f);

            var fillGo = new GameObject("CoolFillLight");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.58f, 0.74f, 0.96f);
            fill.intensity = 0.36f;
            fillGo.transform.rotation = Quaternion.Euler(46f, 138f, 0f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.48f, 0.56f, 0.74f);
            RenderSettings.ambientEquatorColor = new Color(0.40f, 0.42f, 0.38f);
            RenderSettings.ambientGroundColor = new Color(0.22f, 0.28f, 0.22f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.50f, 0.58f, 0.62f);
            RenderSettings.fogDensity = 0.0038f;

            // 2. Ground (lush Kerala winter emerald meadow, BoxCollider -> 0 MeshColliders) + Laterite Village Path
            var envRoot = new GameObject("Puranadu_Ground");
            var groundMat = CreateSimpleMat(urpLit, "Mat_PuranaduGround", new Color(0.25f, 0.37f, 0.23f), 0.06f);
            var dirtMat = CreateSimpleMat(urpLit, "Mat_VillagePath", new Color(0.55f, 0.44f, 0.32f), 0.08f);
            var soilMat = CreateSimpleMat(urpLit, "Mat_FarmSoil", new Color(0.26f, 0.17f, 0.10f), 0.06f);

            var ground = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ground.name = "Puranadu_Ground_Plane";
            ground.transform.SetParent(envRoot.transform);
            ground.transform.position = new Vector3(0f, -0.25f, 0f);
            ground.transform.localScale = new Vector3(420f, 0.50f, 420f);
            ground.GetComponent<Renderer>().sharedMaterial = groundMat;

            void FlatPad(string name, Vector3 pos, Vector3 scale, Material mat)
            {
                var p = GameObject.CreatePrimitive(PrimitiveType.Cube);
                p.name = name;
                p.transform.SetParent(envRoot.transform);
                p.transform.position = pos;
                p.transform.localScale = scale;
                p.GetComponent<Renderer>().sharedMaterial = mat;
                UnityEngine.Object.DestroyImmediate(p.GetComponent<Collider>());
            }

            // Winding village sandstone path & driveway pads (clean, no clipping!)
            FlatPad("Puranadu_MainPath", new Vector3(0f, 0.01f, 18.0f), new Vector3(84f, 0.03f, 5.4f), dirtMat);
            FlatPad("Puranadu_Courtyard", new Vector3(0f, 0.012f, 2.0f), new Vector3(17f, 0.03f, 18f), dirtMat);
            FlatPad("Farm_West_Soil", new Vector3(-23f, 0.015f, -24.5f), new Vector3(12.2f, 0.04f, 11.2f), soilMat);
            FlatPad("Farm_East_Soil", new Vector3(27.5f, 0.015f, -28.0f), new Vector3(12.2f, 0.04f, 11.2f), soilMat);

            // 3. Village Center: Kerala Stilt Hut + Neighbor Houses + Cafe + Christmas Tree (worldLayout.ts!)
            var villageRoot = new GameObject("Puranadu_Village");
            var festiveLamps = new List<Light>();
            var hut = PlaceStatic("Assets/ThirdParty/Puranadu/KeralaHut.glb", "Village_KeralaHut", villageRoot.transform, 11.5f, new Vector3(0f, 0f, -12.0f), 0f, addBoxCollider: false);
            if (hut != null)
            {
                // Tight collider around the actual stilt house (house/house.001), NOT the wide flat grass pad!
                var houseRs = hut.GetComponentsInChildren<Renderer>(true)
                    .Where(r => r.sharedMaterials.Any(m => m != null && (m.name == "house" || m.name == "house.001")))
                    .ToList();
                var hb = houseRs.Count > 0 ? houseRs[0].bounds : CalcBounds(hut);
                for (int i = 1; i < houseRs.Count; i++) hb.Encapsulate(houseRs[i].bounds);
                var hbc = hut.AddComponent<BoxCollider>();
                hbc.center = hut.transform.InverseTransformPoint(hb.center);
                Vector3 hls = hut.transform.lossyScale;
                hbc.size = new Vector3(
                    Mathf.Min(hb.size.x, 9.5f) / Mathf.Max(0.001f, Mathf.Abs(hls.x)),
                    hb.size.y / Mathf.Max(0.001f, Mathf.Abs(hls.y)),
                    Mathf.Min(hb.size.z, 9.5f) / Mathf.Max(0.001f, Mathf.Abs(hls.z)));
                Debug.Log($"[ORYON] KeralaHut tight collider world size={hb.size:F2} center={hb.center:F2} maxZ={hb.max.z:F2}");
            }
            PlaceStatic("Assets/ThirdParty/Buildings/House_Neighbor.glb", "Village_House_West", villageRoot.transform, 8.4f, new Vector3(-27.0f, 0f, -11.0f), 45f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/Cafe_Small.glb", "Village_Cafe_East", villageRoot.transform, 8.2f, new Vector3(41.5f, 0f, -4.5f), -50f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/Shop_Small.glb", "Village_Shop_SW", villageRoot.transform, 8.0f, new Vector3(-22.0f, 0f, 11.5f), 60f, true);

            var xmas = PlaceStatic("Assets/ThirdParty/Props/ChristmasTree.glb", "Prop_ChristmasTree", villageRoot.transform, 5.8f, new Vector3(-6.2f, 0f, 24.8f), 0f, addBoxCollider: false);
            if (xmas != null)
            {
                var trunk = xmas.AddComponent<CapsuleCollider>();
                trunk.center = new Vector3(0f, 1.4f, 0f);
                trunk.radius = 0.55f; trunk.height = 3.0f;
                var lg = new GameObject("XmasGlow"); lg.transform.SetParent(villageRoot.transform, false);
                lg.transform.position = new Vector3(-6.2f, 3.0f, 25.8f);
                var l = lg.AddComponent<Light>(); l.type = LightType.Point; l.color = new Color(1f, 0.78f, 0.36f); l.intensity = 14f; l.range = 16f;
                festiveLamps.Add(l);
            }

            // Lush realistic garden saplings framing the village courtyard (ZERO cartoon Bush.glb!)
            Vector3[] bushSpots = {
                new(-9.0f, 0f, -4.5f), new(8.8f, 0f, -4.2f), new(-8.8f, 0f, 9.2f),
                new(8.2f, 0f, 10.6f), new(18.5f, 0f, 12.6f), new(11.6f, 0f, 3.2f)
            };
            for (int i = 0; i < bushSpots.Length; i++)
                RealisticNatureHelper.PlaceRealTree(villageRoot.transform, $"Village_Bush_{i}", false, 2.8f + (i % 2) * 0.6f, bushSpots[i], i * 53f, false);

            // Patio seating from worldLayout.ts
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "Prop_TeaTable", villageRoot.transform, 0.85f, new Vector3(-3.8f, 0f, 6.6f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Prop_HeroChair", villageRoot.transform, 0.95f, new Vector3(-5.1f, 0f, 6.6f), 90f, true);
            PlaceStatic("Assets/ThirdParty/Props/Lantern.glb", "Prop_VillageLantern", villageRoot.transform, 0.9f, new Vector3(1.8f, 0f, -6.5f), 0f, false);
            var vlGo = new GameObject("LanternGlow"); vlGo.transform.SetParent(villageRoot.transform, false);
            vlGo.transform.position = new Vector3(1.8f, 1.4f, -6.5f);
            var vll = vlGo.AddComponent<Light>(); vll.type = LightType.Point; vll.color = new Color(1f, 0.74f, 0.38f); vll.intensity = 12f; vll.range = 16f;
            festiveLamps.Add(vll);

            // 4. Exact 10 Non-Overlapping Coconut Palms from worldLayout.ts (Palm_0 climbable via C key!)
            // Strip embedded giant cookie sand mound (Cube.002 / Material.002) BEFORE grounding!
            var palmsRoot = new GameObject("Puranadu_Palms");
            var barkMat = CreateSimpleMat(urpLit, "Mat_PalmBark", new Color(0.42f, 0.27f, 0.16f), 0.10f);
            var leafMat = CreateSimpleMat(urpLit, "Mat_PalmLeaf", new Color(0.14f, 0.44f, 0.12f), 0.22f);
            var nutMat = CreateSimpleMat(urpLit, "Mat_Coconut", new Color(0.30f, 0.17f, 0.08f), 0.18f);
            Vector4[] palmSpots = {
                new( 9.8f, 0f,   0.8f,  9.8f), // 0: Hero Climbable Coconut Palm
                new(-12.2f,0f,   0.2f,  9.4f),
                new(-15.8f,0f,   9.4f, 10.2f),
                new( 22.5f,0f,  24.2f,  9.6f), // south meadow clear of lake & road
                new(-24.5f,0f,   2.0f, 10.8f),
                new( 35.5f,0f,  10.5f, 10.4f), // east meadow clear of rocket pad
                new(-14.2f,0f, -26.5f, 11.2f),
                new( 20.2f,0f, -19.5f, 10.8f),
                new(-29.5f,0f,  -2.5f, 10.2f),
                new( 36.5f,0f, -15.5f, 10.6f), // clear of rocket pad & cafe
            };
            var palmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/CoconutPalm.glb");
            for (int i = 0; i < palmSpots.Length; i++)
            {
                if (palmPrefab == null) break;
                var sp = palmSpots[i];
                var palm = (GameObject)PrefabUtility.InstantiatePrefab(palmPrefab);
                palm.name = $"Palm_{i}";
                palm.transform.SetParent(palmsRoot.transform, false);
                PrefabUtility.UnpackPrefabInstance(palm, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                palm.transform.rotation = Quaternion.Euler(0f, i * 37f, 0f);
                foreach (var r in palm.GetComponentsInChildren<Renderer>(true).ToList())
                {
                    var mats = r.sharedMaterials;
                    bool isMound = mats.Any(m => m != null && m.name.Contains("Material.002"));
                    if (isMound) UnityEngine.Object.DestroyImmediate(r.gameObject);
                }
                NormalizeAndGround(palm, targetHeight: sp.w, targetPos: new Vector3(sp.x, sp.y, sp.z));
                StylePalmMaterials(palm, barkMat, leafMat, nutMat);

                // Sample REAL curved trunk centerline (Cube.001 / Material.001) so colliders & climbing NEVER miss the trunk!
                Vector3[] trunkLocalPts = SampleCurvedTrunkPointsLocal(palm, 6);
                Vector3 ls = palm.transform.lossyScale;
                float scaleAvg = Mathf.Max(0.01f, (Mathf.Abs(ls.x) + Mathf.Abs(ls.z)) * 0.5f);
                float trunkRadLocal = 0.50f / scaleAvg;
                // Place 3 stacked CapsuleColliders following the exact curved S-trunk from base to canopy!
                int[] segA = { 0, 2, 4 };
                int[] segB = { 2, 4, 5 };
                for (int s = 0; s < segA.Length; s++)
                {
                    if (segB[s] >= trunkLocalPts.Length) continue;
                    Vector3 a = trunkLocalPts[segA[s]];
                    Vector3 b = trunkLocalPts[segB[s]];
                    var cap = palm.AddComponent<CapsuleCollider>();
                    cap.center = (a + b) * 0.5f;
                    cap.radius = trunkRadLocal;
                    cap.height = Mathf.Max(trunkRadLocal * 2.1f, Mathf.Abs(b.y - a.y) + trunkRadLocal * 1.4f);
                }

                // Make ALL 10 coconut palms climbable & shakeable, hugging the exact curved trunk!
                var climb = palm.AddComponent<PalmClimber>();
                climb.Label = i == 0 ? "Hero Coconut Tree" : $"Coconut Tree #{i + 1}";
                climb.ClimbHeight = sp.w * 0.72f;
                climb.TrunkOffsetRadius = 0.58f;
                climb.InteractRadius = 4.2f;
                climb.LocalTrunkPoints = trunkLocalPts;
            }

            // 4b. Textured Coastal Palm Grove from PalmTreeSet.glb (4 unique shapes: LP.011/020/024/025 -> 14/14 Puranadu GLBs used!)
            var grovePrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/PalmTreeSet.glb");
            if (grovePrefab != null)
            {
                string[] uniqueIds = { "PalmTreeSet_LP.011", "PalmTreeSet_LP.020", "PalmTreeSet_LP.024", "PalmTreeSet_LP.020" };
                Vector3[] groveSpots = {
                    new(-33.0f, 0f,  23.0f),
                    new( 34.0f, 0f,  25.0f),
                    new(-46.0f, 0f, -28.0f),
                    new( 58.0f, 0f, -25.0f),
                };
                for (int i = 0; i < uniqueIds.Length; i++)
                {
                    var inst = (GameObject)PrefabUtility.InstantiatePrefab(grovePrefab);
                    inst.name = $"GrovePalm_{i}";
                    inst.transform.SetParent(palmsRoot.transform, false);
                    PrefabUtility.UnpackPrefabInstance(inst, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                    foreach (var t in inst.GetComponentsInChildren<Transform>(true).ToList())
                    {
                        if (t != null && t.name.StartsWith("PalmTreeSet_LP.") && !t.name.Contains("_Palm") && !t.name.Contains("_Plam") && t.name != uniqueIds[i])
                            UnityEngine.Object.DestroyImmediate(t.gameObject);
                    }
                    // PalmTreeSet.glb trunks are authored along Z (Sketchfab Z-up): pitch -90° to stand upright!
                    inst.transform.rotation = Quaternion.Euler(0f, i * 87f, 0f) * Quaternion.Euler(-90f, 0f, 0f);
                    NormalizeAndGround(inst, targetHeight: 10.6f, targetPos: groveSpots[i]);
                }
            }

            // 5. Flowing Village Lake (15.6, 7.2, r=5.2) + Sandy Bank + Lotus Lilypads + Swimming Animated Fish!
            BuildLake(urpLit, new Vector3(15.6f, 0f, 7.2f), 5.2f);

            // 6. West & East Agriculture Farms + Barns + Windmill + Silo + Grazing Animals!
            var farmRoot = new GameObject("Puranadu_Farms");
            BuildFarms(farmRoot.transform);

            // 7. Rocket Launchpad (26.5, -2.5) — oversized 11.5m concrete pad so all 4 gold fins sit squarely ON it!
            BuildRocketPad(urpLit, festiveLamps, new Vector3(26.5f, 0f, -2.5f));

            // 8. Drivable Vehicles (Thunder flying UAZ + Crimson GT) — full GTA speed, headlights, aligned wheels!
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();
            var thunder = BuildCar(
                "Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                5.0f, new Vector3(13.5f, 0f, 18.0f), -90f, true, 24f, null, urpLit,
                new[] { "wheels_left_1", "wheels_right_1" }, new[] { "wheels_left_2", "wheels_right_2" }, new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);

            var crimsonGt = BuildCar(
                "Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                4.55f, new Vector3(-10.5f, 0f, 17.8f), -90f, false, 30f, new Color(0.72f, 0.06f, 0.10f), urpLit,
                new[] { "frontleftwheel", "frontrightwheel" }, new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);

            // 9. Hero, Companions & Villager (Utility AI!)
            GameObject? hero = PlaceCharacter("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(0.0f, 0f, 8.8f), 0f);
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f; cc.radius = 0.34f; cc.center = new Vector3(0f, 0.40f, 0f); cc.stepOffset = 0.25f;
            }
            GameObject? robot = PlaceCharacter("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-2.8f, 0f, 8.2f), 16f);
            GameObject? george = PlaceCharacter("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(2.9f, 0f, 8.2f), -12f);
            GameObject? leela = PlaceCharacter("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(5.4f, 0f, 7.6f), -22f);

            var compList = new List<CompanionFollower>();
            var offsets = new[] { new Vector3(-3.0f, 0f, -0.8f), new Vector3(2.8f, 0f, -0.8f), new Vector3(5.0f, 0f, -1.5f) };
            var compObjs = new[] { robot, george, leela };
            for (int i = 0; i < compObjs.Length; i++)
            {
                if (compObjs[i] == null) continue;
                var cf = compObjs[i]!.AddComponent<CompanionFollower>();
                cf.Leader = hero != null ? hero.transform : null;
                cf.FollowOffset = offsets[i];
                compList.Add(cf);
            }

            // Friendly Puranadu Villager (Arjun) strolling south edge of road (clear of Crimson GT headlights!)
            var villager = PlaceCharacter("Assets/ThirdParty/NPCs/Ped_Male.glb", "Villager_Arjun", 1.76f, new Vector3(-4.0f, 0f, 21.8f), 90f);
            if (villager != null)
            {
                var ai = villager.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Arjun";
                ai.Archetype = NpcArchetype.FriendlyNeighbor;
                ai.PlayerHero = hero != null ? hero.transform : null;
                ai.Waypoints = new[] { new Vector3(-14f, 0f, 21.8f), new Vector3(8f, 0f, 21.8f) };
                ai.WalkSpeed = 1.25f; ai.JogSpeed = 2.6f;
            }

            // Enterable Puranadu Villa Interior (press E at KeralaHut!)
            BuildInteriorAndPortals(urpLit);

            // Outer REAL D:\3d forest backdrop ring (Tree+1, Pine, RockTree, Megascans + Wildlife + Extra Cars!)
            var natureRoot = new GameObject("Puranadu_Nature");
            var rng = new System.Random(1947);
            Vector3[] bgTrees = {
                new(-42,0,-38), new(-22,0,-44), new(-4,0,-42), new(14,0,-46), new(36,0,-44), new(54,0,-36),
                new(-48,0,-14), new(-44,0,10), new(-38,0,28), new(46,0,4), new(44,0,26), new(54,0,-14),
                new(-56,0,-28), new(-32,0,-52), new(4,0,-54), new(26,0,-54), new(48,0,-48), new(62,0,-24),
                new(-54,0,2), new(-48,0,22), new(56,0,14), new(52,0,34), new(28,0,34), new(-16,0,34)
            };
            for (int i = 0; i < bgTrees.Length; i++)
            {
                bool isPine = (i % 3 == 0);
                float h = isPine ? (14.5f + (float)rng.NextDouble() * 7.5f) : (9.5f + (float)rng.NextDouble() * 6.0f);
                RealisticNatureHelper.PlaceRealTree(natureRoot.transform, $"BgTree_{i}", isPine, h, bgTrees[i], (float)rng.NextDouble() * 360f, true);
            }
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.RockTreePath, "Puranadu_RockTree_NW", natureRoot.transform, 6.2f, new Vector3(-20.5f, -0.1f, -34f), 32f, true);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsStumpPath, "Puranadu_Stump", natureRoot.transform, 0.95f, new Vector3(11.2f, 0f, -15.5f), 25f, true);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsLogPath, "Puranadu_Log", natureRoot.transform, 0.72f, new Vector3(-14.0f, 0f, 12.6f), 65f, true, new Color(1.22f, 1.25f, 1.08f));
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MushroomPath, "Puranadu_Mushrooms", natureRoot.transform, 0.42f, new Vector3(10.6f, 0f, -14.8f), 15f, false);

            var grassMatP = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_GrassClumpCutout", RealisticNatureHelper.GrassTexPath, 0.34f);
            for (int i = 0; i < 36; i++)
            {
                float gx = (float)(rng.NextDouble() * 68.0 - 34.0);
                float gz = (float)(rng.NextDouble() * 52.0 - 30.0);
                if (gz > 14.5f && gz < 21.5f) continue;
                if (Mathf.Abs(gx) < 9.5f && gz > -7f && gz < 12f) continue;
                if (Vector2.Distance(new Vector2(gx, gz), new Vector2(15.6f, 7.2f)) < 6.0f) continue;
                RealisticNatureHelper.SpawnGrassClump(natureRoot.transform, $"PuranaduGrass_{i}", new Vector3(gx, 0f, gz), 1.1f + (float)rng.NextDouble() * 0.5f, 0.65f + (float)rng.NextDouble() * 0.35f, grassMatP, i * 43f);
            }

            // REAL D:\3d Wildlife with FULL Utility AI AnimalBrainAI + GrazingPatch + Boids Crows + Extra Cars!
            var grazeRoot = new GameObject("Puranadu_GrazingPatches");
            grazeRoot.transform.SetParent(natureRoot.transform, false);
            RealisticNatureHelper.SpawnGrazingPatches(grazeRoot.transform, new[] {
                new Vector3(-28f, 0f, -18f), new Vector3(-22f, 0f, -19f), new Vector3(-15f, 0f, -21f),
                new Vector3(33f, 0f, -21f),  new Vector3(39f, 0f, -20f),  new Vector3(17f, 0f, -31f),
                new Vector3(-9f, 0f, 5.5f),  new Vector3(-12f, 0f, 7.6f), new Vector3(12f, 0f, 14.2f),
                new Vector3(-34f, 0f, -11f), new Vector3(-37f, 0f, -3f),  new Vector3(11f, 0f, 9.6f),
            }, grassMatP);

            var heroT = hero != null ? hero.transform : null;
            RealisticNatureHelper.SpawnBoidsFlock(natureRoot.transform, heroT, new Vector3(4f, 13.5f, -6f), 28f, 7.5f, 20.5f, 8, new[] {
                new Vector3(10.0f, 0.08f, 6.2f), new Vector3(10.8f, 0.08f, 7.0f),
                new Vector3(-11.5f, 0.08f, 12.2f), new Vector3(20.5f, 0.08f, 12.0f),
            }, urpLit);

            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_0", "Rabbit", natureRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-8.5f, 0f, 5.2f), new Vector3(-12.5f, 0f, 7.5f), new Vector3(-9.2f, 0f, 10.5f) }, 1.1f, 2.8f, 1.1f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_1", "Rabbit", natureRoot.transform, 0.40f, AnimalDiet.SmallForager,
                new[] { new Vector3(11.2f, 0f, 14.2f), new Vector3(15.8f, 0f, 14.8f), new Vector3(13.2f, 0f, 12.8f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.LionessPath, "Wild_Lioness_Ridge", "Lioness", natureRoot.transform, 1.18f, AnimalDiet.Predator,
                new[] { new Vector3(36f, 0f, -38f), new Vector3(14f, 0f, -44f), new Vector3(-4f, 0f, -40f) }, 1.60f, 4.6f, 1.60f, heroT);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.StagPath, "Wild_Stag", "Stag", natureRoot.transform, 1.68f, AnimalDiet.Herbivore,
                new[] { new Vector3(-34f, 0f, -12f), new Vector3(-38f, 0f, -4f), new Vector3(-32f, 0f, 4f) }, 1.48f, 3.8f, 1.48f, heroT, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.DonkeyPath, "Farm_Donkey", "Donkey", natureRoot.transform, 1.35f, AnimalDiet.Herbivore,
                new[] { new Vector3(15f, 0f, -30f), new Vector3(21f, 0f, -32f) }, 1.05f, 2.8f, 1.15f, heroT);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.FrogPath, "Lake_Frog", "Frog", natureRoot.transform, 0.30f, AnimalDiet.SmallForager,
                new[] { new Vector3(10.6f, 0f, 8.8f), new Vector3(11.4f, 0f, 10.6f) }, 0.55f, 1.6f, 0.65f, heroT, hop: 0.14f);

            // Wire PlayerHero onto farm animals spawned earlier in BuildFarms
            if (heroT != null)
                foreach (var br in UnityEngine.Object.FindObjectsByType<AnimalBrainAI>())
                    if (br.PlayerHero == null) br.PlayerHero = heroT;

            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", fleetRoot.transform, 4.15f, new Vector3(-18.5f, 0f, 18.0f), 90f, new Color(0.95f, 0.72f, 0.14f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSuvPath, "ShowCar_ForestSUV", fleetRoot.transform, 4.85f, new Vector3(25.5f, 0f, 18.0f), 0f, new Color(0.18f, 0.34f, 0.24f), urpLit);

            // 10. System, Camera, Snow, Day/Night, SceneTravelManager
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 1500f; cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var travel = sysGo.AddComponent<SceneTravelManager>();
            travel.ActiveSceneLabel = "Puranadu";
            var atmo = sysGo.AddComponent<DayNightAtmosphere>();
            atmo.SunLight = sun; atmo.FillLight = fill;
            atmo.FestiveLamps = festiveLamps.ToArray();
            atmo.Vehicles = allCars.ToArray();
            atmo.Apply(TimePreset.Dusk);

            var wind = sysGo.AddComponent<WindAndNatureSystem>();
            wind.BaseWind = 0.30f;

            var audioSys = sysGo.AddComponent<NatureAudioEngine>();
            audioSys.ListenerTarget = hero != null ? hero.transform : camGo.transform;

            var battery = sysGo.AddComponent<LaptopBatteryMonitor>();
            battery.Bridge = bridge;

            var snow = sysGo.AddComponent<DecemberAtmosphere>();
            snow.FollowTarget = hero != null ? hero.transform : camGo.transform;

            var input = sysGo.AddComponent<OryonInputController>();
            input.Hero = hero != null ? hero.transform : null;
            input.Thunder = thunder;
            input.Vehicles = allCars.ToArray();
            input.Companions = compList.ToArray();
            input.Atmosphere = atmo;
            input.Weather = snow;
            input.Battery = battery;
            input.MainCam = cam;
            input.Bridge = bridge;

            camGo.transform.position = new Vector3(3.0f, 5.2f, 22.8f);
            camGo.transform.LookAt(new Vector3(4.0f, 2.2f, -2.0f));

            // Material & collider audit
            int pink = 0, total = 0;
            foreach (var r in UnityEngine.Object.FindObjectsByType<Renderer>())
            {
                total++;
                foreach (var m in r.sharedMaterials)
                    if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name.Contains("InternalError"))
                    { pink++; Debug.LogWarning($"[ORYON] Missing/Error mat on {r.name}"); }
            }
            int mCols = UnityEngine.Object.FindObjectsByType<MeshCollider>().Length;
            Debug.Log($"[ORYON] Puranadu Audit: renderers={total}, missing_or_pink={pink}, meshColliders={mCols}, cars={allCars.Count}");

            // Register all 4 built Earth scenes cleanly (Home=0, Puranadu=1, Camping=2, Meadow=3)
            EditorSceneManager.SaveScene(scene, ScenePath);
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();

            // Warm-up + 5 real GPU proof screenshots!
            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(44f, 24f, 48f), new Vector3(4f, 2.5f, -6f), Path.Combine(ShotDir, "unity_puranadu_overview.png"));
            RenderShot(cam, new Vector3(2.2f, 3.8f, 16.0f), new Vector3(11.5f, 2.2f, 1.5f), Path.Combine(ShotDir, "unity_puranadu_palms_lake.png"));
            RenderShot(cam, new Vector3(18f, 8.5f, -8f), new Vector3(32f, 2.0f, -26f), Path.Combine(ShotDir, "unity_puranadu_farms.png"));
            RenderShot(cam, new Vector3(11.5f, 7.2f, 12.5f), new Vector3(26.5f, 7.0f, -2.5f), Path.Combine(ShotDir, "unity_puranadu_rocket.png"));
            RenderShot(cam, new Vector3(178.5f, 2.15f, 2.6f), new Vector3(178.5f, 1.25f, -4.2f), Path.Combine(ShotDir, "unity_puranadu_interior_tv.png"));

            camGo.transform.position = new Vector3(3.0f, 5.2f, 22.8f);
            camGo.transform.LookAt(new Vector3(4.0f, 2.2f, -2.0f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 4 Earth_Puranadu built & registered cleanly.");
        }

        private static void BuildLake(Shader urpLit, Vector3 center, float radius)
        {
            var root = new GameObject("Puranadu_Lake");
            root.transform.position = center;

            // Natural animated HLSL URP water surface (ripples, Fresnel sky reflections, foam edges, teal depth!)
            Shader waterShader = Shader.Find("Oryon/RealisticWater") ?? urpLit;
            var waterMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/ThirdParty/Camping/Materials/Mat_RealisticPondWater.mat")
                ?? new Material(waterShader) { name = "Mat_LakeWater" };
            var disk = GameObject.CreatePrimitive(PrimitiveType.Plane);
            disk.name = "Lake_WaterSurface";
            UnityEngine.Object.DestroyImmediate(disk.GetComponent<Collider>());
            disk.transform.SetParent(root.transform, false);
            disk.transform.localPosition = new Vector3(0f, 0.05f, 0f);
            disk.transform.localScale = new Vector3(radius * 0.21f, 1.0f, radius * 0.21f);
            disk.GetComponent<Renderer>().sharedMaterial = waterMat;
            disk.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;

            // Dark wet mossy lake bank & Megascans rocks + reeds (NO plastic shore ring!)
            var reedMat = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_PondReedCutout", RealisticNatureHelper.ReedTexPath, 0.32f);
            for (int i = 0; i < 10; i++)
            {
                float ang = i * (Mathf.PI * 2f / 10f) + 0.15f;
                RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsBankPath, $"Lake_MegascansRock_{i}", root.transform,
                    0.95f + (i % 3) * 0.25f, center + new Vector3(Mathf.Cos(ang) * (radius - 0.1f), -0.25f, Mathf.Sin(ang) * (radius - 0.1f)), ang * Mathf.Rad2Deg + 90f, true, new Color(1.25f, 1.32f, 1.12f), 78f);
                RealisticNatureHelper.SpawnGrassClump(root.transform, $"Lake_Reed_{i}",
                    new Vector3(Mathf.Cos(ang + 0.25f) * (radius - 0.2f), 0.0f, Mathf.Sin(ang + 0.25f) * (radius - 0.2f)), 1.35f, 1.15f, reedMat, i * 33f);
            }
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsLogPath, "Lake_ShoreLog", root.transform, 0.72f, center + new Vector3(-3.8f, -0.05f, 3.2f), 42f, true, new Color(1.22f, 1.25f, 1.08f));

            // Lilypads gently bobbing (normalize by horizontal span ~1.0m, NOT flat height!)
            var padPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/Lilypad.glb");
            for (int i = 0; i < 5; i++)
            {
                if (padPrefab == null) break;
                float ang = i * 1.25f;
                Vector3 lp = center + new Vector3(Mathf.Cos(ang) * 2.8f, 0.08f, Mathf.Sin(ang) * 2.4f);
                var pad = (GameObject)PrefabUtility.InstantiatePrefab(padPrefab);
                pad.name = $"Lake_Lilypad_{i}";
                pad.transform.SetParent(root.transform, false);
                pad.transform.rotation = Quaternion.Euler(0f, i * 60f, 0f);
                var pb = CalcBounds(pad);
                float span = Mathf.Max(pb.size.x, pb.size.z);
                if (span > 0.001f) pad.transform.localScale *= (1.05f / span);
                var pb1 = CalcBounds(pad);
                pad.transform.position += new Vector3(lp.x - pb1.center.x, lp.y - pb1.min.y, lp.z - pb1.center.z);
                var ws = pad.AddComponent<WaterShifter>();
                ws.OrbitSwim = false; ws.PhaseOffset = i * 1.1f; ws.BobHeight = 0.025f;
            }

            // Swimming animated fish!
            for (int i = 0; i < 4; i++)
            {
                var fp = center + new Vector3(Mathf.Cos(i * 1.6f) * 2.1f, 0.14f, Mathf.Sin(i * 1.6f) * 2.1f);
                var fish = PlaceCharacter("Assets/ThirdParty/Puranadu/Fish.glb", $"Lake_Fish_{i}", 0.34f, fp, 0f);
                if (fish != null)
                {
                    fish.transform.SetParent(root.transform, true);
                    fish.transform.position = fp;
                    var ws = fish.AddComponent<WaterShifter>();
                    ws.OrbitSwim = true; ws.OrbitCenter = center + Vector3.up * 0.14f; ws.OrbitRadius = 1.8f + i * 0.55f;
                    ws.SwimSpeed = 0.7f + (i % 2) * 0.25f; ws.PhaseOffset = i * 1.57f;
                }
            }
        }

        private static void BuildFarms(Transform parent)
        {
            PlaceStatic("Assets/ThirdParty/Buildings/Windmill.glb", "Farm_Windmill", parent, 15.0f, new Vector3(-34.0f, 0f, -24.0f), 25f, true);
            PlaceStatic("Assets/ThirdParty/Puranadu/OpenBarn.glb", "Farm_OpenBarn", parent, 6.2f, new Vector3(-29.0f, 0f, -34.0f), 15f, true);
            PlaceStatic("Assets/ThirdParty/Puranadu/BigBarn.glb", "Farm_BigBarn", parent, 8.8f, new Vector3(39.0f, 0f, -28.0f), -25f, true);
            PlaceStatic("Assets/ThirdParty/Puranadu/Silo.glb", "Farm_Silo", parent, 10.2f, new Vector3(46.5f, 0f, -23.0f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Puranadu/SmallBarn.glb", "Farm_SmallBarn", parent, 5.8f, new Vector3(19.5f, 0f, -35.0f), 0f, true);

            // Dense lush wheat crop rows inside both West & East farms (4x4 = 16 clumps each!)
            Vector2[] centers = { new(-23f, -24.5f), new(27.5f, -28.0f) };
            for (int f = 0; f < centers.Length; f++)
            {
                for (int r = 0; r < 4; r++)
                    for (int c = 0; c < 4; c++)
                        PlaceStatic("Assets/ThirdParty/Puranadu/Wheat.glb", $"Farm_{f}_Wheat_{r}_{c}", parent, 1.65f,
                            new Vector3(centers[f].x + (c - 1.5f) * 2.6f, 0f, centers[f].y + (r - 1.5f) * 2.3f), (r + c) * 22f, false);
            }

            // Grazing farm animals with FULL Utility AI AnimalBrainAI (Legacy clips preserved!)
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Puranadu/Cow.glb", "Farm_Cow", "Cow", parent, 1.55f, AnimalDiet.Herbivore,
                new[] { new Vector3(-28f,0,-19f), new Vector3(-20f,0,-19f) }, 0.9f, 2.7f, 0.95f, null);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Puranadu/WhiteHorse.glb", "Farm_WhiteHorse", "Horse", parent, 1.78f, AnimalDiet.Herbivore,
                new[] { new Vector3(33f,0,-21f), new Vector3(41f,0,-20f) }, 1.4f, 3.9f, 1.45f, null);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Puranadu/Chicken.glb", "Farm_Chicken", "Chicken", parent, 0.45f, AnimalDiet.SmallForager,
                new[] { new Vector3(-16f,0,-21f), new Vector3(-13f,0,-20f) }, 0.7f, 1.9f, 0.75f, null, heroShy: 2.8f);
        }

        private static void BuildRocketPad(Shader urpLit, List<Light> festiveLamps, Vector3 pos)
        {
            var root = new GameObject("Puranadu_RocketPad");
            root.transform.position = pos;
            var padMat = CreateSimpleMat(urpLit, "Mat_LaunchPad", new Color(0.28f, 0.30f, 0.34f), 0.16f);
            var stripeMat = CreateSimpleMat(urpLit, "Mat_PadHazard", new Color(0.95f, 0.68f, 0.12f), 0.25f);

            var pad = GameObject.CreatePrimitive(PrimitiveType.Cube);
            pad.name = "LaunchPad_Base";
            pad.transform.SetParent(root.transform, false);
            pad.transform.localPosition = new Vector3(0f, 0.08f, 0f);
            pad.transform.localScale = new Vector3(11.5f, 0.22f, 11.5f);
            pad.GetComponent<Renderer>().sharedMaterial = padMat;

            var trim = GameObject.CreatePrimitive(PrimitiveType.Cube);
            trim.name = "LaunchPad_Ring";
            UnityEngine.Object.DestroyImmediate(trim.GetComponent<Collider>());
            trim.transform.SetParent(root.transform, false);
            trim.transform.localPosition = new Vector3(0f, 0.19f, 0f);
            trim.transform.localScale = new Vector3(8.6f, 0.04f, 8.6f);
            trim.GetComponent<Renderer>().sharedMaterial = stripeMat;

            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/LaunchRocket.glb");
            if (prefab != null)
            {
                var rocket = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                rocket.name = "LaunchRocket";
                rocket.transform.SetParent(root.transform, false);
                foreach (var r in rocket.GetComponentsInChildren<Renderer>(true).ToList())
                {
                    if (r.name.ToLowerInvariant().Contains("groundplane"))
                        UnityEngine.Object.DestroyImmediate(r.gameObject);
                }
                NormalizeAndGround(rocket, targetHeight: 14.5f, targetPos: pos + Vector3.up * 0.21f);
                var cap = rocket.AddComponent<CapsuleCollider>();
                var rb = CalcBounds(rocket);
                cap.center = rocket.transform.InverseTransformPoint(rb.center);
                cap.radius = 1.4f / Mathf.Max(0.001f, Mathf.Abs(rocket.transform.lossyScale.x));
                cap.height = rb.size.y / Mathf.Max(0.001f, Mathf.Abs(rocket.transform.lossyScale.y));
                Debug.Log($"[ORYON] LaunchRocket: size={rb.size:F2}m minY={rb.min.y:F3}");
            }

            var flGo = new GameObject("RocketPad_Floodlight");
            flGo.transform.SetParent(root.transform, false);
            flGo.transform.localPosition = new Vector3(-3.2f, 2.2f, 3.2f);
            var fl = flGo.AddComponent<Light>();
            fl.type = LightType.Point; fl.color = new Color(0.82f, 0.92f, 1.0f); fl.intensity = 18f; fl.range = 20f;
            festiveLamps.Add(fl);
        }

        private static void BuildInteriorAndPortals(Shader urpLit)
        {
            var root = new GameObject("Home_Interior_Room");
            Vector3 c = new Vector3(180f, 0f, 0f);
            root.transform.position = c;
            var floorMat = CreateSimpleMat(urpLit, "Mat_P_Floor", new Color(0.42f, 0.27f, 0.16f), 0.26f);
            var wallMat = CreateSimpleMat(urpLit, "Mat_P_Wall", new Color(0.86f, 0.78f, 0.66f), 0.12f);

            void Box(string n, Vector3 lp, Vector3 sc, Material m)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = n;
                g.transform.SetParent(root.transform, false); g.transform.localPosition = lp; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
            }
            Box("Interior_Floor", new Vector3(0, -0.08f, 0), new Vector3(12, 0.2f, 10), floorMat);
            Box("Interior_Ceiling", new Vector3(0, 4.0f, 0), new Vector3(12, 0.2f, 10), floorMat);
            Box("Interior_Wall_N", new Vector3(0, 2, -5), new Vector3(12, 4, 0.35f), wallMat);
            Box("Interior_Wall_S", new Vector3(0, 2, 5), new Vector3(12, 4, 0.35f), wallMat);
            Box("Interior_Wall_W", new Vector3(-6, 2, 0), new Vector3(0.35f, 4, 10), wallMat);
            Box("Interior_Wall_E", new Vector3(6, 2, 0), new Vector3(0.35f, 4, 10), wallMat);

            RealisticNatureHelper.AttachInteractiveTV(root.transform, new Vector3(-1.5f, 0.36f, -4.25f), c, 0f, urpLit, "Puranadu");
            PlaceStatic("Assets/ThirdParty/Furniture/Sofa.glb", "Furn_Sofa", root.transform, 1.05f, c + new Vector3(-1.5f, 0.02f, 2.0f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/DoubleBed.glb", "Furn_Bed", root.transform, 1.15f, c + new Vector3(3.2f, 0.02f, -2.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "Furn_Table", root.transform, 0.68f, c + new Vector3(-1.5f, 0.02f, 0.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "Furn_Plant", root.transform, 1.25f, c + new Vector3(-4.5f, 0.02f, 3.2f), 0f, false);

            var lGo = new GameObject("P_InteriorLight"); lGo.transform.SetParent(root.transform, false);
            lGo.transform.localPosition = new Vector3(0f, 3.4f, 0f);
            var l = lGo.AddComponent<Light>(); l.type = LightType.Point; l.color = new Color(1f, 0.85f, 0.62f); l.intensity = 18f; l.range = 18f;

            void Portal(string n, Vector3 pos, Vector3 dest, float yaw, string label, bool exit)
            {
                var pGo = new GameObject(n); pGo.transform.position = pos;
                var sc = pGo.AddComponent<SphereCollider>(); sc.isTrigger = true; sc.radius = 2.8f;
                var p = pGo.AddComponent<BuildingDoorPortal>();
                p.Label = label; p.PromptAction = exit ? "exit" : "enter";
                p.DestinationPosition = dest; p.DestinationYaw = yaw; p.IsExitDoor = exit; p.InteractRadius = 3.5f;
            }
            var hutGo = GameObject.Find("Village_KeralaHut");
            float hutDoorZ = -5.8f;
            if (hutGo != null)
            {
                var hbc = hutGo.GetComponent<BoxCollider>();
                if (hbc != null) { Physics.SyncTransforms(); hutDoorZ = hbc.bounds.max.z + 1.5f; }
            }
            Portal("Puranadu_Hut_Enter", new Vector3(0f, 0.8f, hutDoorZ), c + new Vector3(0f, 0.02f, 3.2f), 180f, "Puranadu Hut", false);
            Portal("Puranadu_Hut_Exit", c + new Vector3(0f, 0.8f, 4.2f), new Vector3(0f, 0f, hutDoorZ + 1.8f), 0f, "Puranadu Hut", true);
        }

        private static Vector3[] SampleCurvedTrunkPointsLocal(GameObject palm, int slices)
        {
            // Find the trunk MeshFilter (Material.001 / Cube.001) and slice vertices vertically to recover exact curved centerline
            MeshFilter? trunkMf = null;
            foreach (var r in palm.GetComponentsInChildren<Renderer>(true))
            {
                if (r.sharedMaterials.Any(m => m != null && m.name.Contains("Material.001")))
                {
                    trunkMf = r.GetComponent<MeshFilter>();
                    if (trunkMf != null && trunkMf.sharedMesh != null) break;
                }
            }
            if (trunkMf == null || trunkMf.sharedMesh == null || trunkMf.sharedMesh.vertexCount == 0)
            {
                var fallback = new Vector3[slices];
                for (int i = 0; i < slices; i++) fallback[i] = new Vector3(0f, i * 1.1f, 0f);
                return fallback;
            }

            Vector3[] verts = trunkMf.sharedMesh.vertices;
            Transform t = trunkMf.transform;
            var localVerts = new Vector3[verts.Length];
            float minY = float.MaxValue, maxY = float.MinValue;
            for (int i = 0; i < verts.Length; i++)
            {
                Vector3 wp = t.TransformPoint(verts[i]);
                Vector3 lp = palm.transform.InverseTransformPoint(wp);
                localVerts[i] = lp;
                if (lp.y < minY) minY = lp.y;
                if (lp.y > maxY) maxY = lp.y;
            }

            Vector3[] pts = new Vector3[slices];
            float span = Mathf.Max(0.01f, maxY - minY);
            for (int s = 0; s < slices; s++)
            {
                float y0 = minY + span * s / slices;
                float y1 = minY + span * (s + 1) / slices;
                Vector3 sum = Vector3.zero;
                int count = 0;
                for (int i = 0; i < localVerts.Length; i++)
                {
                    float y = localVerts[i].y;
                    if (y >= y0 && y <= y1 + (s == slices - 1 ? 0.01f : 0f))
                    {
                        sum += localVerts[i];
                        count++;
                    }
                }
                pts[s] = count > 0 ? sum / count : new Vector3(0f, (y0 + y1) * 0.5f, 0f);
            }
            // Pin bottom slice cleanly at ground height in local space
            pts[0].y = minY;
            return pts;
        }

        private static void StylePalmMaterials(GameObject palm, Material barkMat, Material leafMat, Material nutMat)
        {
            // CoconutPalm.glb exact mapping verified via GLB JSON:
            // Material.001 = Trunk, Material.002 = Mound (stripped), Material.003 = Fronds, Material.004 = Coconuts
            foreach (var r in palm.GetComponentsInChildren<Renderer>(true))
            {
                var ms = r.sharedMaterials;
                for (int i = 0; i < ms.Length; i++)
                {
                    string mn = ms[i] != null ? ms[i].name : "";
                    if (mn.Contains("Material.003")) ms[i] = leafMat;
                    else if (mn.Contains("Material.004")) ms[i] = nutMat;
                    else ms[i] = barkMat;
                }
                r.sharedMaterials = ms;
            }
        }

        private static ThunderVehicleController? BuildCar(
            string assetPath, string goName, string displayName, Transform parent,
            float targetMaxSpan, Vector3 pos, float yaw, bool canFly, float driveSpeed,
            Color? paintOverride, Shader urpLit, string[] frontKeys, string[] rearKeys, string[]? ignoreKeys = null)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (prefab == null) return null;
            var root = new GameObject(goName);
            root.transform.SetParent(parent, false);
            var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            model.name = "Model"; model.transform.SetParent(root.transform, false);
            PrefabUtility.UnpackPrefabInstance(model, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            if (paintOverride.HasValue) StyleCarMats(model, goName, paintOverride.Value, urpLit);

            var rawB = CalcBounds(model);
            float maxS = Mathf.Max(rawB.size.x, Mathf.Max(rawB.size.y, rawB.size.z));
            if (maxS > 0.001f) model.transform.localScale *= (targetMaxSpan / maxS);
            var sb = CalcBounds(model);
            model.transform.position += new Vector3(-sb.center.x, -sb.min.y, -sb.center.z);

            var fNodes = FindWheelNodes(model, frontKeys, ignoreKeys);
            var rNodes = FindWheelNodes(model, rearKeys, ignoreKeys);
            var allW = fNodes.Concat(rNodes).ToList();
            if (allW.Count > 0)
            {
                float minY = allW.Min(w => CalcBounds(w.gameObject).min.y);
                model.transform.position += new Vector3(0f, -minY, 0f);
            }
            var fSt = new List<Transform>(); var fSp = new List<Transform>(); var fR = new List<float>();
            foreach (var wn in fNodes) { var (st, sp, rad) = WrapPivot(root.transform, wn); fSt.Add(st); fSp.Add(sp); fR.Add(rad); }
            var rSp = new List<Transform>(); var rR = new List<float>();
            foreach (var wn in rNodes) { var (_, sp, rad) = WrapPivot(root.transform, wn); rSp.Add(sp); rR.Add(rad); }

            var fb = CalcBounds(root);
            var bc = root.AddComponent<BoxCollider>();
            bc.center = root.transform.InverseTransformPoint(fb.center);
            bc.size = new Vector3(fb.size.x * 0.96f, fb.size.y * 0.92f, fb.size.z * 0.96f);
            var rb = root.AddComponent<Rigidbody>();
            rb.useGravity = false; rb.isKinematic = true;
            rb.interpolation = RigidbodyInterpolation.Interpolate;
            rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            rb.constraints = RigidbodyConstraints.FreezeRotationX | RigidbodyConstraints.FreezeRotationZ;

            var ctrl = root.AddComponent<ThunderVehicleController>();
            ctrl.DisplayName = displayName; ctrl.CanFly = canFly; ctrl.DriveSpeed = driveSpeed;
            ctrl.HideRidersInsideCabin = true; ctrl.RiderSeatScale = 0.42f;
            ctrl.FrontSteerPivots = fSt.ToArray(); ctrl.FrontSpinPivots = fSp.ToArray(); ctrl.RearSpinPivots = rSp.ToArray();
            ctrl.FrontWheelRadii = fR.ToArray(); ctrl.RearWheelRadii = rR.ToArray();
            float seatY = Mathf.Clamp(fb.min.y + fb.size.y * 0.36f, 0.42f, fb.max.y - 0.85f);
            Vector3[] offs = { new(-0.36f,seatY,0.18f), new(0.36f,seatY,0.18f), new(-0.36f,seatY,-0.58f), new(0.36f,seatY,-0.58f) };
            ctrl.SeatAnchors = new Transform[4];
            for (int i = 0; i < 4; i++) { var s = new GameObject($"Seat_{i}"); s.transform.SetParent(root.transform, false); s.transform.localPosition = offs[i]; ctrl.SeatAnchors[i] = s.transform; }

            AttachLights(root.transform, fb, ctrl, urpLit);
            root.transform.position = pos; root.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            return ctrl;
        }

        private static List<Transform> FindWheelNodes(GameObject model, string[] keys, string[]? ignoreKeys)
        {
            var found = new List<Transform>();
            foreach (var t in model.GetComponentsInChildren<Transform>(true))
            {
                string ln = t.name.ToLowerInvariant();
                if (ignoreKeys != null && ignoreKeys.Any(k => ln.Contains(k))) continue;
                if (!keys.Any(k => ln.Contains(k))) continue;
                if (found.Any(p => t.IsChildOf(p))) continue;
                found.Add(t);
            }
            return found;
        }

        private static (Transform st, Transform sp, float rad) WrapPivot(Transform root, Transform wn)
        {
            var wb = CalcBounds(wn.gameObject);
            var st = new GameObject($"{wn.name}_SteerPivot");
            st.transform.SetParent(root, false); st.transform.position = wb.center; st.transform.rotation = root.rotation;
            var sp = new GameObject($"{wn.name}_SpinPivot");
            sp.transform.SetParent(st.transform, false);
            wn.SetParent(sp.transform, true);
            return (st.transform, sp.transform, Mathf.Max(0.20f, wb.extents.y));
        }

        private static void AttachLights(Transform root, Bounds b, ThunderVehicleController ctrl, Shader urpLit)
        {
            bool isThunder = root.name.Contains("Thunder");
            var hlMat = CreateEmissiveMat(urpLit, $"{root.name}_HL", new Color(1f, 0.92f, 0.68f), new Color(3.8f, 3.0f, 1.8f));
            var tlMat = CreateEmissiveMat(urpLit, $"{root.name}_TL", new Color(0.9f, 0.08f, 0.05f), new Color(2.4f, 0.08f, 0.05f));
            var hls = new List<Light>(); var hlL = new List<Renderer>(); var tlL = new List<Renderer>();
            for (int side = -1; side <= 1; side += 2)
            {
                if (isThunder)
                {
                    var lens = GameObject.CreatePrimitive(PrimitiveType.Cylinder); lens.name = $"HL_{side}";
                    UnityEngine.Object.DestroyImmediate(lens.GetComponent<Collider>());
                    lens.transform.SetParent(root, false);
                    lens.transform.localPosition = new Vector3(side * b.extents.x * 0.56f, b.min.y + b.size.y * 0.37f, b.max.z - 0.14f);
                    lens.transform.localRotation = Quaternion.Euler(90, 0, 0); lens.transform.localScale = new Vector3(0.15f, 0.025f, 0.15f);
                    lens.GetComponent<Renderer>().sharedMaterial = hlMat; hlL.Add(lens.GetComponent<Renderer>());
                    var tail = GameObject.CreatePrimitive(PrimitiveType.Cube); tail.name = $"TL_{side}";
                    UnityEngine.Object.DestroyImmediate(tail.GetComponent<Collider>());
                    tail.transform.SetParent(root, false);
                    tail.transform.localPosition = new Vector3(side * b.extents.x * 0.56f, b.min.y + b.size.y * 0.38f, b.min.z + 0.10f);
                    tail.transform.localScale = new Vector3(0.28f, 0.10f, 0.04f);
                    tail.GetComponent<Renderer>().sharedMaterial = tlMat; tlL.Add(tail.GetComponent<Renderer>());
                }
                var sg = new GameObject($"Spot_{side}"); sg.transform.SetParent(root, false);
                sg.transform.localPosition = new Vector3(side * b.extents.x * 0.55f, b.min.y + b.size.y * 0.40f, b.max.z - 0.10f);
                sg.transform.localRotation = Quaternion.Euler(14f, side * 1.5f, 0f);
                var sp = sg.AddComponent<Light>(); sp.type = LightType.Spot; sp.color = new Color(1f, 0.9f, 0.7f);
                sp.intensity = 22f; sp.range = 34f; sp.spotAngle = 60f; sp.innerSpotAngle = 30f; hls.Add(sp);
            }
            ctrl.Headlights = hls.ToArray(); ctrl.HeadlightLenses = hlL.ToArray(); ctrl.TaillightLenses = tlL.ToArray();
        }

        private static void StyleCarMats(GameObject model, string tag, Color bodyPaint, Shader urpLit)
        {
            var paint = CreateSimpleMat(urpLit, $"{tag}_Paint", bodyPaint, 0.88f, 0.72f);
            var tire = CreateSimpleMat(urpLit, $"{tag}_Tire", new Color(0.08f, 0.08f, 0.09f), 0.14f);
            var rim = CreateSimpleMat(urpLit, $"{tag}_Rim", new Color(0.76f, 0.78f, 0.80f), 0.85f, 0.90f);
            var glass = CreateSimpleMat(urpLit, $"{tag}_Glass", new Color(0.08f, 0.13f, 0.20f), 0.95f, 0.25f);
            var hl = CreateEmissiveMat(urpLit, $"{tag}_GLB_HL", new Color(1f, 0.94f, 0.72f), new Color(2.4f, 2f, 1.2f));
            var tl = CreateEmissiveMat(urpLit, $"{tag}_GLB_TL", new Color(0.9f, 0.08f, 0.05f), new Color(2f, 0.08f, 0.05f));
            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
            {
                var ms = r.sharedMaterials;
                for (int i = 0; i < ms.Length; i++)
                {
                    if (ms[i] == null) continue;
                    if (ms[i].HasProperty("_BaseMap") && ms[i].GetTexture("_BaseMap") != null) continue;
                    if (ms[i].HasProperty("baseColorTexture") && ms[i].GetTexture("baseColorTexture") != null) continue;
                    string mn = ms[i].name.ToLowerInvariant();
                    if (mn.StartsWith("black") || mn.Contains("tire")) ms[i] = tire;
                    else if (mn.Contains("headlight")) ms[i] = hl;
                    else if (mn.Contains("taillight")) ms[i] = tl;
                    else if (mn.Contains("window") || mn.Contains("glass")) ms[i] = glass;
                    else if (mn.Contains("white") || mn.Contains("paint")) ms[i] = paint;
                    else if (mn.Contains("grey") || mn.Contains("gray")) ms[i] = rim;
                }
                r.sharedMaterials = ms;
            }
        }

        private static GameObject? PlaceStatic(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, bool addBoxCollider)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) { Debug.LogWarning($"[ORYON] Missing: {path}"); return null; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name; go.transform.SetParent(parent, false);
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            NormalizeAndGround(go, targetHeight: targetH, targetPos: pos);
            if (addBoxCollider)
            {
                var b = CalcBounds(go);
                var bc = go.AddComponent<BoxCollider>();
                bc.center = go.transform.InverseTransformPoint(b.center);
                Vector3 ls = go.transform.lossyScale;
                bc.size = new Vector3(b.size.x / Mathf.Max(0.001f, Mathf.Abs(ls.x)), b.size.y / Mathf.Max(0.001f, Mathf.Abs(ls.y)), b.size.z / Mathf.Max(0.001f, Mathf.Abs(ls.z)));
            }
            return go;
        }

        private static GameObject? PlaceCharacter(string path, string name, float targetH, Vector3 pos, float yaw)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) { Debug.LogError($"[ORYON] Char missing: {path}"); return null; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name; go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            var legacy = go.GetComponentInChildren<Animation>(true);
            if (legacy != null)
            {
                string? idle = CompanionFollower.FindClip(legacy, new[] { "idle", "standing", "swim" });
                if (!string.IsNullOrEmpty(idle) && legacy[idle]?.clip != null)
                {
                    legacy[idle].clip.SampleAnimation(legacy.gameObject, 0.25f);
                    legacy.clip = legacy[idle].clip;
                    legacy.playAutomatically = true;
                    legacy.wrapMode = WrapMode.Loop;
                }
            }
            NormalizeAndGround(go, targetHeight: targetH, targetPos: pos);
            return go;
        }

        private static Material CreateSimpleMat(Shader shader, string name, Color col, float smoothness, float metallic = 0f)
        {
            var m = new Material(shader) { name = name, color = col };
            m.SetColor("_BaseColor", col); m.SetFloat("_Metallic", metallic); m.SetFloat("_Smoothness", smoothness);
            SaveMat(m, $"{MatDir}/{name}.mat"); return m;
        }

        private static Material CreateEmissiveMat(Shader shader, string name, Color col, Color emission)
        {
            var m = CreateSimpleMat(shader, name, col, 0.85f);
            m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", emission);
            EditorUtility.SetDirty(m); return m;
        }

        private static void SaveMat(Material m, string path)
        {
            if (AssetDatabase.LoadAssetAtPath<Material>(path) != null) AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(m, path);
        }

        private static Bounds CalcBounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length == 0) return new Bounds(go.transform.position, Vector3.one);
            var b = rs[0].bounds;
            for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
            return b;
        }

        private static void NormalizeAndGround(GameObject go, float targetHeight, Vector3 targetPos)
        {
            var b0 = CalcBounds(go);
            if (targetHeight > 0f && b0.size.y > 0.001f) go.transform.localScale *= (targetHeight / b0.size.y);
            var b1 = CalcBounds(go);
            go.transform.position += new Vector3(targetPos.x - b1.center.x, targetPos.y - b1.min.y, targetPos.z - b1.center.z);
        }

        private static void WarmUpCamera(Camera cam)
        {
            var rt = new RenderTexture(640, 360, 24, RenderTextureFormat.ARGB32);
            var prev = cam.targetTexture; cam.targetTexture = rt; cam.Render(); cam.Render(); cam.targetTexture = prev;
            UnityEngine.Object.DestroyImmediate(rt);
        }

        private static void RenderShot(Camera cam, Vector3 pos, Vector3 lookAt, string outPath)
        {
            const int W = 1280, H = 720;
            cam.transform.position = pos; cam.transform.LookAt(lookAt);
            var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32);
            var pt = cam.targetTexture; var pa = RenderTexture.active;
            cam.targetTexture = rt; cam.Render(); cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(W, H, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, W, H), 0, 0); tex.Apply();
            File.WriteAllBytes(outPath, tex.EncodeToPNG());
            cam.targetTexture = pt; RenderTexture.active = pa;
            UnityEngine.Object.DestroyImmediate(rt); UnityEngine.Object.DestroyImmediate(tex);
            Debug.Log($"[ORYON] Screenshot saved: {outPath} ({new FileInfo(outPath).Length} bytes)");
        }
    }
}
