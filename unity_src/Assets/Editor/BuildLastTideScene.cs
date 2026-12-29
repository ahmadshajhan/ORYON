#nullable enable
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
    /// <summary>
    /// Phase 11: Earth_LastTide — Moody coastal shipwreck cove powered by the REAL
    /// D:\3d\The+Last+Tide+glb.zip (Point Reyes weathered wooden boat, rusted ship anchor,
    /// photoscanned Granite & Basalt coastal boulders, SeaBoulder, and rocky shoreline 1024px PBR maps).
    /// Also includes shimmering scrolling tide ocean, weathered harbor shack w/ enterable Smart TV room,
    /// climbable coastal coconut palms, flickering driftwood bonfire, upgraded grounded fleet (Thunder flies!),
    /// Boids seabirds/crows, coastal wildlife & living weather.
    /// </summary>
    public static class BuildLastTideScene
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_LastTide.unity";
        private const string ShotDir = @"C:\Assistant\data";
        private const string MatDir = "Assets/ThirdParty/LastTide/Materials";
        private const string LtDir = "Assets/ThirdParty/LastTide";
        private const string TexDir = "Assets/ThirdParty/LastTide/Textures";

        public static void Run()
        {
            Directory.CreateDirectory(ShotDir);
            Directory.CreateDirectory(MatDir);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            bool prevAsync = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            try { BuildInternal(); }
            finally { ShaderUtil.allowAsyncCompilation = prevAsync; }
        }

        private static void BuildInternal()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // 1. Golden-Amber Coastal Sunset Skybox (moody Point Reyes atmosphere!)
            var skyShader = Shader.Find("Skybox/Procedural");
            if (skyShader != null)
            {
                var skyMat = new Material(skyShader) { name = "Mat_LastTideSky" };
                if (skyMat.HasProperty("_SunSize")) skyMat.SetFloat("_SunSize", 0.044f);
                if (skyMat.HasProperty("_AtmosphereThickness")) skyMat.SetFloat("_AtmosphereThickness", 1.05f);
                if (skyMat.HasProperty("_SkyTint")) skyMat.SetColor("_SkyTint", new Color(0.54f, 0.62f, 0.74f));
                if (skyMat.HasProperty("_GroundColor")) skyMat.SetColor("_GroundColor", new Color(0.14f, 0.24f, 0.34f));
                if (skyMat.HasProperty("_Exposure")) skyMat.SetFloat("_Exposure", 1.15f);
                SaveMat(skyMat, $"{MatDir}/Mat_LastTideSky.mat");
                RenderSettings.skybox = skyMat;
            }

            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.80f, 0.56f);
            sun.intensity = 1.68f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(17f, -44f, 0f);

            var fillGo = new GameObject("SeaFillLight");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.42f, 0.62f, 0.82f);
            fill.intensity = 0.58f;
            fillGo.transform.rotation = Quaternion.Euler(50f, 145f, 0f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.54f, 0.62f, 0.76f);
            RenderSettings.ambientEquatorColor = new Color(0.44f, 0.48f, 0.54f);
            RenderSettings.ambientGroundColor = new Color(0.20f, 0.24f, 0.28f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.58f, 0.64f, 0.72f);
            RenderSettings.fogDensity = 0.0024f;

            // 2. Shimmering Infinite Tide Ocean + Real Rocky Pebble Shore (lasttide_ground_diff/nrm!)
            var envRoot = new GameObject("LastTide_Environment");
            var beachDiff = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/lasttide_ground_diff.jpg");
            var beachNrm  = LoadNormal($"{TexDir}/lasttide_ground_nrm.jpg");
            var oceanShader = Shader.Find("Oryon/OceanWater") ?? urpLit;
            var oceanMat = new Material(oceanShader) { name = "Mat_LastTideOcean" };
            if (oceanMat.HasProperty("_DeepColor")) oceanMat.SetColor("_DeepColor", new Color(0.015f, 0.12f, 0.22f, 1f));
            if (oceanMat.HasProperty("_ShallowColor")) oceanMat.SetColor("_ShallowColor", new Color(0.06f, 0.34f, 0.44f, 1f));
            if (oceanMat.HasProperty("_SkyColor")) oceanMat.SetColor("_SkyColor", new Color(0.56f, 0.66f, 0.78f, 1f));
            if (oceanMat.HasProperty("_ShoreZ")) oceanMat.SetFloat("_ShoreZ", -18.0f);
            if (oceanMat.HasProperty("_ShoreWidth")) oceanMat.SetFloat("_ShoreWidth", 26.0f);
            if (oceanMat.HasProperty("_WaveHeight")) oceanMat.SetFloat("_WaveHeight", 0.30f);
            if (oceanMat.HasProperty("_NormalStrength")) oceanMat.SetFloat("_NormalStrength", 0.74f);
            SaveMat(oceanMat, $"{MatDir}/Mat_LastTideOcean.mat");

            var ocean = new GameObject("LastTide_Ocean");
            ocean.transform.SetParent(envRoot.transform, false);
            ocean.transform.position = new Vector3(0f, -0.38f, -160f);
            var omf = ocean.AddComponent<MeshFilter>();
            omf.sharedMesh = BuildOceanGridMesh("LastTideOceanGrid", 1800f, 1800f, 72);
            var omr = ocean.AddComponent<MeshRenderer>();
            omr.sharedMaterial = oceanMat;

            // Rocky Tidal Shore Plateau (x=-120..120, z=-18..48, top surface exactly y=0.0!)
            var shoreMat = CreateSimpleMat(urpLit, "Mat_LastTideShore", new Color(0.92f, 0.90f, 0.86f), 0.22f);
            if (beachDiff != null) { shoreMat.SetTexture("_BaseMap", beachDiff); shoreMat.SetTextureScale("_BaseMap", new Vector2(28f, 10f)); }
            if (beachNrm != null)  { shoreMat.SetTexture("_BumpMap", beachNrm); shoreMat.SetTextureScale("_BumpMap", new Vector2(28f, 10f)); shoreMat.SetFloat("_BumpScale", 0.65f); shoreMat.EnableKeyword("_NORMALMAP"); }
            EditorUtility.SetDirty(shoreMat);

            var shore = GameObject.CreatePrimitive(PrimitiveType.Cube);
            shore.name = "LastTide_ShoreGround";
            shore.transform.SetParent(envRoot.transform, false);
            shore.transform.position = new Vector3(0f, -0.55f, 15f);
            shore.transform.localScale = new Vector3(240f, 1.10f, 66f);
            shore.GetComponent<Renderer>().sharedMaterial = shoreMat;

            // Coastal Boardwalk / Gravel Road (z=16.5, topY = 0.025)
            var roadMat = CreateSimpleMat(urpLit, "Mat_LastTideRoad", new Color(0.26f, 0.24f, 0.22f), 0.24f);
            if (beachDiff != null) { roadMat.SetTexture("_BaseMap", beachDiff); roadMat.SetTextureScale("_BaseMap", new Vector2(36f, 2f)); }
            var road = GameObject.CreatePrimitive(PrimitiveType.Cube);
            road.name = "LastTide_CoastalRoad";
            road.transform.SetParent(envRoot.transform, false);
            road.transform.position = new Vector3(0f, 0.01f, 16.5f);
            road.transform.localScale = new Vector3(220f, 0.03f, 9.6f);
            road.GetComponent<Renderer>().sharedMaterial = roadMat;
            Object.DestroyImmediate(road.GetComponent<Collider>());

            // Wooden driftwood pier stretching into the tide (z=-18..-34)
            var pierMat = CreateSimpleMat(urpLit, "Mat_LastTidePier", new Color(0.38f, 0.27f, 0.18f), 0.18f);
            var pier = GameObject.CreatePrimitive(PrimitiveType.Cube);
            pier.name = "LastTide_Pier"; pier.transform.SetParent(envRoot.transform, false);
            pier.transform.position = new Vector3(8f, 0.18f, -24f);
            pier.transform.localScale = new Vector3(4.2f, 0.26f, 16f);
            pier.GetComponent<Renderer>().sharedMaterial = pierMat;
            for (int pz = -18; pz >= -31; pz -= 4)
                foreach (float px in new[] { 6.2f, 9.8f })
                {
                    var pile = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                    pile.transform.SetParent(envRoot.transform, false);
                    pile.transform.position = new Vector3(px, -0.35f, pz);
                    pile.transform.localScale = new Vector3(0.32f, 1.05f, 0.32f);
                    pile.GetComponent<Renderer>().sharedMaterial = pierMat;
                    Object.DestroyImmediate(pile.GetComponent<Collider>());
                }

            // 3. REAL Point Reyes Shipwreck Boat, Rusted Anchor & Photoscanned Coastal Rocks!
            var tideRoot = new GameObject("LastTide_Landmarks");
            var boat = PlaceStatic($"{LtDir}/LastTide_Boat.glb", "LastTide_Shipwreck", tideRoot.transform, 5.4f, new Vector3(-12f, -0.18f, -12.5f), 42f, true);
            if (boat != null) boat.transform.Rotate(0f, 0f, -7f, Space.Self);
            PlaceStatic($"{LtDir}/LastTide_Anchor.glb", "LastTide_Anchor", tideRoot.transform, 2.6f, new Vector3(-3.2f, -0.04f, -8.5f), -35f, true);

            // Real photoscanned Granite & Basalt coastal rocks framing cove
            Vector4[] graniteSpots = {
                new(-24f, -0.10f, -14f, 2.2f), new(-19f, -0.10f, -16f, 1.6f), new(22f, -0.10f, -14f, 2.0f),
                new(28f, -0.10f, -11f, 2.6f),  new(-30f, -0.08f, -6f, 1.9f),  new(34f, -0.08f, -4f, 1.8f),
            };
            for (int i = 0; i < graniteSpots.Length; i++)
                PlaceStatic($"{LtDir}/LastTide_Granite.glb", $"GraniteRock_{i}", tideRoot.transform, graniteSpots[i].w, graniteSpots[i], i * 47f, true);

            Vector4[] basaltSpots = {
                new(-26f, -0.10f, -18f, 2.5f), new(-2f, -0.10f, -17f, 1.5f), new(14f, -0.10f, -18f, 2.1f),
                new(26f, -0.10f, -16f, 2.8f),  new(-34f, -0.10f, 8f, 2.2f),  new(36f, -0.10f, 9f, 2.0f),
            };
            for (int i = 0; i < basaltSpots.Length; i++)
                PlaceStatic($"{LtDir}/LastTide_Basalt.glb", $"BasaltRock_{i}", tideRoot.transform, basaltSpots[i].w, basaltSpots[i], i * 63f, true);

            PlaceStatic($"{LtDir}/LastTide_SeaBoulder.glb", "LastTide_SeaArch_W", tideRoot.transform, 11.5f, new Vector3(-38f, -0.8f, -28f), 25f, true);
            PlaceStatic($"{LtDir}/LastTide_SeaBoulder.glb", "LastTide_SeaArch_E", tideRoot.transform, 9.8f, new Vector3(40f, -0.8f, -26f), -42f, true);

            // 4. Weathered Coastal Fisherman Cabin w/ Enterable Smart TV + Driftwood Campfire!
            var festiveLamps = new List<Light>();
            var cabinPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Meadow/cozy_cabin.fbx");
            if (cabinPrefab != null)
            {
                var cabin = (GameObject)PrefabUtility.InstantiatePrefab(cabinPrefab);
                cabin.name = "LastTide_HarborCabin";
                cabin.transform.SetParent(tideRoot.transform, false);
                PrefabUtility.UnpackPrefabInstance(cabin, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                foreach (var mc in cabin.GetComponentsInChildren<MeshCollider>(true)) Object.DestroyImmediate(mc);
                foreach (var r in cabin.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.name.ToLowerInvariant().Contains("floor_geo")) Object.DestroyImmediate(r.gameObject);
                ApplyHarborCabinMats(cabin, urpLit);
                NormalizeAndGround(cabin, 7.6f, new Vector3(16f, 0f, -8.5f));
                var cb = CalcBounds(cabin);
                var cbc = cabin.AddComponent<BoxCollider>();
                cbc.center = cabin.transform.InverseTransformPoint(cb.center);
                Vector3 cls = cabin.transform.lossyScale;
                cbc.size = new Vector3(cb.size.x * 0.88f / Mathf.Abs(cls.x), cb.size.y * 0.92f / Mathf.Abs(cls.y), cb.size.z * 0.86f / Mathf.Abs(cls.z));
                BuildCabinInterior(urpLit, new Vector3(cb.center.x, 0f, cb.max.z + 1.4f), festiveLamps);
            }

            // Driftwood bonfire w/ nk_rock stones
            BuildBonfire(tideRoot.transform, urpLit, new Vector3(3.2f, 0f, -3.5f), festiveLamps);

            // Coastal pier lanterns
            var poleMat = CreateSimpleMat(urpLit, "Mat_LTPole", new Color(0.20f, 0.22f, 0.24f), 0.42f, 0.65f);
            var bulbMat = CreateEmissiveMat(urpLit, "Mat_LTBulb", new Color(1f, 0.86f, 0.56f), new Color(3.6f, 2.5f, 1.0f));
            var streetLamps = new List<Light>();
            Vector3[] lampSpots = { new(6.4f, 0f, -15.5f), new(9.6f, 0f, -15.5f), new(-10f, 0f, 10.6f), new(12f, 0f, 10.6f) };
            for (int i = 0; i < lampSpots.Length; i++)
            {
                var lp = new GameObject($"LastTide_Lamp_{i}"); lp.transform.SetParent(tideRoot.transform, false); lp.transform.position = lampSpots[i];
                var post = GameObject.CreatePrimitive(PrimitiveType.Cylinder); post.transform.SetParent(lp.transform, false);
                post.transform.localPosition = new Vector3(0f, 2.1f, 0f); post.transform.localScale = new Vector3(0.14f, 2.1f, 0.14f);
                post.GetComponent<Renderer>().sharedMaterial = poleMat;
                var bulb = GameObject.CreatePrimitive(PrimitiveType.Sphere); Object.DestroyImmediate(bulb.GetComponent<Collider>());
                bulb.transform.SetParent(lp.transform, false); bulb.transform.localPosition = new Vector3(0f, 4.3f, 0f);
                bulb.transform.localScale = new Vector3(0.36f, 0.30f, 0.36f); bulb.GetComponent<Renderer>().sharedMaterial = bulbMat;
                var lg = new GameObject("LampLight"); lg.transform.SetParent(lp.transform, false); lg.transform.localPosition = new Vector3(0f, 4.0f, 0f);
                var lt = lg.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1f, 0.82f, 0.50f); lt.intensity = 15f; lt.range = 16f;
                streetLamps.Add(lt);
            }

            // 5. Climbable Coastal Palms, Pines, Boids Seabirds & Wildlife
            var natureRoot = new GameObject("LastTide_Nature");
            BuildCoastalPalms(urpLit, natureRoot.transform);
            for (int i = 0; i < 16; i++)
            {
                float tx = -42f + i * 5.6f;
                if (Mathf.Abs(tx) < 12f) continue;
                bool isPine = (i % 3 == 0);
                RealisticNatureHelper.PlaceRealTree(natureRoot.transform, $"CoastTree_{i}", isPine, isPine ? 12f : 9f, new Vector3(tx, 0f, 34f), i * 37f, true);
            }
            var grassCutMat = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_GrassClumpCutout", RealisticNatureHelper.GrassTexPath, 0.34f);
            var grazeRoot = new GameObject("LastTide_GrazingPatches"); grazeRoot.transform.SetParent(natureRoot.transform, false);
            RealisticNatureHelper.SpawnGrazingPatches(grazeRoot.transform, new[] {
                new Vector3(-32f, 0f, 26f), new(-24f, 0f, 28f), new(-14f, 0f, 26f), new(-6f, 0f, 29f),
                new(6f, 0f, 29f), new(16f, 0f, 27f), new(26f, 0f, 28f), new(34f, 0f, 26f),
                new(-28f, 0f, 32f), new(28f, 0f, 32f),
            }, grassCutMat);

            // 6. Grounded Fleet (road topY = 0.025 -> +0.027!)
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();
            var thunder = BuildCar("Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                5.0f, new Vector3(11.5f, 0.027f, 16.5f), -90f, true, 24f, null, urpLit,
                new[] { "wheels_left_1", "wheels_right_1" }, new[] { "wheels_left_2", "wheels_right_2" }, new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);
            var crimsonGt = BuildCar("Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                4.55f, new Vector3(-9.5f, 0.027f, 16.5f), 90f, false, 30f, new Color(0.76f, 0.08f, 0.12f), urpLit,
                new[] { "frontleftwheel", "frontrightwheel" }, new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", fleetRoot.transform, 4.15f, new Vector3(-6.5f, 0.002f, 4.2f), 180f, new Color(0.84f, 0.22f, 0.16f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "ShowCar_Sedan", fleetRoot.transform, 4.65f, new Vector3(2.8f, 0.002f, 4.2f), 0f, new Color(0.18f, 0.56f, 0.62f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetCoupePath, "ShowCar_Coupe", fleetRoot.transform, 4.55f, new Vector3(12.2f, 0.002f, 4.2f), 180f, new Color(0.18f, 0.24f, 0.48f), urpLit);

            // 7. Hero, Companions (zero car overlap!) & Fisherman Stan
            var hero = PlaceCharacter("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(-1.5f, 0f, 8.6f), 180f);
            Transform? heroT = hero != null ? hero.transform : null;
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f; cc.radius = 0.34f; cc.center = new Vector3(0f, 0.40f, 0f); cc.stepOffset = 0.25f;
            }
            var robot = PlaceCharacter("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-4.6f, 0f, 8.2f), 165f);
            var george = PlaceCharacter("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(1.6f, 0f, 8.4f), -160f);
            var leela = PlaceCharacter("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(4.8f, 0f, 8.6f), -150f);
            var compList = new List<CompanionFollower>();
            var offs = new[] { new Vector3(-2.8f, 0f, -1.2f), new Vector3(2.8f, 0f, -1.2f), new Vector3(0.0f, 0f, -2.6f) };
            var cos = new[] { robot, george, leela };
            for (int i = 0; i < cos.Length; i++)
            {
                if (cos[i] == null) continue;
                var cf = cos[i]!.AddComponent<CompanionFollower>(); cf.Leader = heroT; cf.FollowOffset = offs[i]; compList.Add(cf);
            }
            var fisher = PlaceCharacter("Assets/ThirdParty/NPCs/Ped_Stan.glb", "LastTide_Captain_Stan", 1.76f, new Vector3(7.8f, 0.32f, -19.5f), 180f);
            if (fisher != null)
            {
                var ai = fisher.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Captain Stan"; ai.Archetype = NpcArchetype.FriendlyNeighbor; ai.PlayerHero = heroT;
                ai.Waypoints = new[] { new Vector3(7.8f, 0.32f, -19.5f), new Vector3(7.8f, 0.32f, -27.5f) };
                ai.WalkSpeed = 1.2f; ai.JogSpeed = 2.2f;
            }

            // 8. Living Cove Ecosystem (12 Boids crows/gulls + 7 AnimalBrainAI)
            var wildRoot = new GameObject("LastTide_Wildlife");
            RealisticNatureHelper.SpawnBoidsFlock(natureRoot.transform, heroT, new Vector3(0f, 16f, -14f), 38f, 8.0f, 26.0f, 8, new[] {
                new Vector3(-11.2f, 2.2f, -12.2f), new Vector3(6.2f, 0.32f, -24f),
                new Vector3(9.8f, 0.32f, -26f),    new Vector3(-3.0f, 1.8f, -8.5f),
            }, urpLit);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.CatPath, "Coast_Cat", "Cat", wildRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(11f, 0f, -3f), new Vector3(15f, 0f, -2f) }, 0.95f, 2.5f, 1.0f, heroT, heroShy: 2.0f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Coast_Rabbit_0", "Rabbit", wildRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-28f, 0f, 27f), new Vector3(-22f, 0f, 28f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Coast_Rabbit_1", "Rabbit", wildRoot.transform, 0.40f, AnimalDiet.SmallForager,
                new[] { new Vector3(16f, 0f, 27f), new Vector3(22f, 0f, 28f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Fox.glb", "Coast_Fox", "Fox", wildRoot.transform, 0.56f, AnimalDiet.SmallForager,
                new[] { new Vector3(28f, 0f, 29f), new Vector3(22f, 0f, 30f) }, 1.65f, 3.8f, 1.65f, heroT, heroShy: 3.2f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.KiwiPath, "Coast_Kiwi", "Kiwi", wildRoot.transform, 0.48f, AnimalDiet.SmallForager,
                new[] { new Vector3(-14f, 0f, 26f), new Vector3(-8f, 0f, 28f) }, 0.72f, 2.0f, 0.75f, heroT, heroShy: 3.0f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Deer.glb", "Coast_Deer", "Deer", wildRoot.transform, 1.45f, AnimalDiet.Herbivore,
                new[] { new Vector3(-24f, 0f, 28f), new Vector3(-16f, 0f, 30f) }, 1.45f, 3.8f, 1.45f, heroT, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.StagPath, "Coast_Stag", "Stag", wildRoot.transform, 1.66f, AnimalDiet.Herbivore,
                new[] { new Vector3(26f, 0f, 28f), new Vector3(18f, 0f, 29f) }, 1.48f, 3.8f, 1.48f, heroT, heroShy: 4.5f);

            // 9. System, Ocean Wave Animator, Camera
            var camGo = new GameObject("Main Camera"); camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>(); cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 2400f; cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var travel = sysGo.AddComponent<SceneTravelManager>(); travel.ActiveSceneLabel = "Last Tide";
            var atmo = sysGo.AddComponent<DayNightAtmosphere>();
            atmo.SunLight = sun; atmo.FillLight = fill;
            atmo.StreetLamps = streetLamps.ToArray(); atmo.FestiveLamps = festiveLamps.ToArray();
            atmo.Vehicles = allCars.ToArray(); atmo.Apply(TimePreset.Day);

            var tideAnim = sysGo.AddComponent<CobaltCitadelAnimator>();
            tideAnim.OceanRenderer = ocean.GetComponent<Renderer>();
            tideAnim.WaveScrollSpeed = new Vector2(0.025f, 0.014f);

            var wind = sysGo.AddComponent<WindAndNatureSystem>(); wind.BaseWind = 0.36f;
            var audioSys = sysGo.AddComponent<NatureAudioEngine>(); audioSys.ListenerTarget = heroT != null ? heroT : camGo.transform;
            var battery = sysGo.AddComponent<LaptopBatteryMonitor>(); battery.Bridge = bridge;
            var weather = sysGo.AddComponent<DecemberAtmosphere>(); weather.FollowTarget = heroT != null ? heroT : camGo.transform;

            var input = sysGo.AddComponent<OryonInputController>();
            input.Hero = heroT; input.Thunder = thunder; input.Vehicles = allCars.ToArray();
            input.Companions = compList.ToArray(); input.Atmosphere = atmo; input.Weather = weather;
            input.Battery = battery; input.MainCam = cam; input.Bridge = bridge;

            int pink = 0, total = 0;
            foreach (var r in Object.FindObjectsByType<Renderer>())
            {
                total++;
                foreach (var m in r.sharedMaterials)
                    if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name.Contains("InternalError")) pink++;
            }
            int mCols = Object.FindObjectsByType<MeshCollider>().Length;
            Debug.Log($"[ORYON] LastTide Audit: renderers={total}, missing_or_pink={pink}, meshColliders={mCols}, cars={allCars.Count}");

            EditorSceneManager.SaveScene(scene, ScenePath);
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();

            var cfComp = GameObject.Find("LastTide_Bonfire")?.GetComponent<CampfireFlicker>();
            cfComp?.SimulatePreview(1.6f);
            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(26f, 16f, 34f), new Vector3(-2f, 3.5f, -12f), Path.Combine(ShotDir, "unity_lasttide_overview.png"));
            RenderShot(cam, new Vector3(-2f, 3.2f, 10f), new Vector3(-10f, 2.2f, -12f), Path.Combine(ShotDir, "unity_lasttide_shipwreck.png"));
            RenderShot(cam, new Vector3(-20f, 4.2f, 22f), new Vector3(6f, 2.5f, -4f), Path.Combine(ShotDir, "unity_lasttide_cove_cars.png"));
            RenderShot(cam, new Vector3(380f, 2.0f, -376.4f), new Vector3(380f, 1.35f, -383.5f), Path.Combine(ShotDir, "unity_lasttide_interior_tv.png"));
            cfComp?.CleanupPreviewLayers();

            camGo.transform.position = new Vector3(-2.5f, 3.8f, 14.5f);
            camGo.transform.LookAt(new Vector3(-6f, 2.5f, -12f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 11 Earth_LastTide built & registered cleanly.");
        }

        private static void ApplyHarborCabinMats(GameObject cabin, Shader urpLit)
        {
            const string md = "Assets/ThirdParty/Meadow/Textures";
            Material MakeTex(string name, string diffFile, string? nrmFile, Color col, float smooth = 0.16f)
            {
                var m = CreateSimpleMat(urpLit, name, col, smooth);
                var td = AssetDatabase.LoadAssetAtPath<Texture2D>($"{md}/{diffFile}");
                if (td != null) m.SetTexture("_BaseMap", td);
                if (nrmFile != null)
                {
                    var tn = LoadNormal($"{md}/{nrmFile}");
                    if (tn != null) { m.SetTexture("_BumpMap", tn); m.SetFloat("_BumpScale", 0.55f); m.EnableKeyword("_NORMALMAP"); }
                }
                return m;
            }
            var walls = MakeTex("Mat_LTCabinWalls", "cabin_walls_diff.jpg", "cabin_walls_nrm.jpg", new Color(1.65f, 1.50f, 1.32f), 0.16f);
            var wood  = MakeTex("Mat_LTCabinWood",  "cabin_wood_diff.jpg",  "cabin_wood_nrm.jpg",  new Color(1.52f, 1.36f, 1.14f), 0.18f);
            var trim  = MakeTex("Mat_LTCabinTrim",  "cabin_trim_diff.jpg",  "cabin_trim_nrm.jpg",  new Color(1.48f, 1.44f, 1.38f), 0.20f);
            var curt  = MakeTex("Mat_LTCabinCurt",  "cabin_curtain_diff.jpg", null, new Color(1.30f, 1.25f, 1.16f), 0.10f);
            var glass = CreateEmissiveMat(urpLit, "Mat_LTCabinGlass", new Color(1.0f, 0.84f, 0.48f), new Color(2.4f, 1.45f, 0.48f));
            var lamp  = CreateEmissiveMat(urpLit, "Mat_LTCabinLamp",  new Color(1f, 0.88f, 0.62f), new Color(3.8f, 2.5f, 1.0f));
            foreach (var r in cabin.GetComponentsInChildren<Renderer>(true))
            {
                var ms = r.sharedMaterials;
                for (int i = 0; i < ms.Length; i++)
                {
                    string mn = (ms[i] != null ? ms[i].name : "").ToLowerInvariant();
                    if (mn.Contains("glass")) ms[i] = glass;
                    else if (mn.Contains("curtain")) ms[i] = curt;
                    else if (mn.Contains("lamp")) ms[i] = lamp;
                    else if (mn.Contains("window") || mn.Contains("door")) ms[i] = trim;
                    else if (mn.Contains("vertical") || mn.Contains("wood")) ms[i] = wood;
                    else ms[i] = walls;
                }
                r.sharedMaterials = ms;
            }
        }

        private static void BuildCabinInterior(Shader urpLit, Vector3 doorOutside, List<Light> festiveLamps)
        {
            var room = new GameObject("LastTide_Cabin_Interior");
            Vector3 rc = new Vector3(380f, 0f, -380f); room.transform.position = rc;
            var flMat = CreateSimpleMat(urpLit, "Mat_LT_Floor", new Color(0.42f, 0.30f, 0.20f), 0.22f);
            var wlMat = CreateSimpleMat(urpLit, "Mat_LT_Wall",  new Color(0.84f, 0.78f, 0.68f), 0.14f);
            var rgMat = CreateSimpleMat(urpLit, "Mat_LT_Rug",   new Color(0.18f, 0.44f, 0.56f), 0.10f);
            void Box(string n, Vector3 lp, Vector3 sc, Material m)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = n;
                g.transform.SetParent(room.transform, false); g.transform.localPosition = lp; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
            }
            Box("LT_Floor", new Vector3(0f, -0.1f, 0f), new Vector3(10.5f, 0.2f, 8.5f), flMat);
            Box("LT_Rug",   new Vector3(0f, 0.02f, 0f), new Vector3(5.0f, 0.02f, 3.6f), rgMat);
            Box("LT_Ceil",  new Vector3(0f, 4.1f, 0f),  new Vector3(10.5f, 0.2f, 8.5f), wlMat);
            Box("LT_N", new Vector3(0f, 2f, -4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("LT_S", new Vector3(0f, 2f,  4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("LT_W", new Vector3(-5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);
            Box("LT_E", new Vector3( 5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);

            RealisticNatureHelper.AttachInteractiveTV(room.transform, new Vector3(0f, 0.36f, -3.35f), rc, 0f, urpLit, "LastTide");
            PlaceStatic("Assets/ThirdParty/Furniture/Sofa.glb", "LT_Sofa", room.transform, 1.05f, rc + new Vector3(0f, 0f, 0.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "LT_Table", room.transform, 0.56f, rc + new Vector3(0f, 0f, -1.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Desk.glb", "LT_Desk", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -2.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "LT_Chair", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "LT_Plant", room.transform, 1.3f, rc + new Vector3(4.0f, 0f, 2.8f), 0f, false);

            var lg = new GameObject("LT_Lamp"); lg.transform.SetParent(room.transform, false); lg.transform.localPosition = new Vector3(0f, 3.4f, 0.4f);
            var lt = lg.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1f, 0.84f, 0.58f); lt.intensity = 44f; lt.range = 20f;
            festiveLamps.Add(lt);
            var lfg = new GameObject("LT_FillLamp"); lfg.transform.SetParent(room.transform, false); lfg.transform.localPosition = new Vector3(0f, 2.5f, -2.2f);
            var lft = lfg.AddComponent<Light>(); lft.type = LightType.Point; lft.color = new Color(1f, 0.86f, 0.66f); lft.intensity = 18f; lft.range = 14f;
            festiveLamps.Add(lft);

            var enterGo = new GameObject("LastTide_Cabin_Enter"); enterGo.transform.position = doorOutside + Vector3.up * 0.8f;
            var ep = enterGo.AddComponent<BuildingDoorPortal>();
            ep.Label = "Harbor Shack"; ep.PromptAction = "enter"; ep.IsExitDoor = false;
            ep.DestinationPosition = rc + new Vector3(0f, 0.06f, 2.8f); ep.DestinationYaw = 180f; ep.InteractRadius = 5.4f;

            var exitGo = new GameObject("LastTide_Cabin_Exit"); exitGo.transform.position = rc + new Vector3(0f, 0.05f, 3.4f);
            var xp = exitGo.AddComponent<BuildingDoorPortal>();
            xp.Label = "Last Tide Cove"; xp.PromptAction = "exit"; xp.IsExitDoor = true;
            xp.DestinationPosition = doorOutside + new Vector3(0f, 0.06f, 1.6f); xp.DestinationYaw = 0f; xp.InteractRadius = 4.6f;
        }

        private static void BuildBonfire(Transform parent, Shader urpLit, Vector3 pos, List<Light> festiveLamps)
        {
            var root = new GameObject("LastTide_Bonfire"); root.transform.SetParent(parent, false); root.transform.position = pos;
            var logMat = CreateSimpleMat(urpLit, "Mat_LT_Log", new Color(0.30f, 0.18f, 0.10f), 0.14f);
            for (int i = 0; i < 8; i++)
            {
                float a = (i / 8f) * Mathf.PI * 2f;
                PlaceStatic($"{LtDir}/LastTide_Basalt.glb", $"FireRock_{i}", root.transform, 0.34f + (i % 2) * 0.07f,
                    pos + new Vector3(Mathf.Cos(a) * 0.90f, -0.04f, Mathf.Sin(a) * 0.90f), i * 47f, false);
            }
            for (int i = 0; i < 3; i++)
            {
                var lg = GameObject.CreatePrimitive(PrimitiveType.Cylinder); lg.transform.SetParent(root.transform, false);
                lg.transform.localPosition = new Vector3(0f, 0.22f, 0f);
                lg.transform.localRotation = Quaternion.Euler(78f, i * 60f, 0f);
                lg.transform.localScale = new Vector3(0.18f, 0.65f, 0.18f); lg.GetComponent<Renderer>().sharedMaterial = logMat;
            }
            var anchor = new GameObject("FlameAnchor"); anchor.transform.SetParent(root.transform, false); anchor.transform.localPosition = new Vector3(0f, 0.28f, 0f);
            var ltGo = new GameObject("BonfireLight"); ltGo.transform.SetParent(root.transform, false); ltGo.transform.localPosition = new Vector3(0f, 1.35f, 0f);
            var lt = ltGo.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1.0f, 0.58f, 0.20f); lt.intensity = 24f; lt.range = 18f;
            festiveLamps.Add(lt);
            var cf = root.AddComponent<CampfireFlicker>();
            cf.FireLight = lt; cf.FlameCore = anchor.transform; cf.BaseIntensity = 24f; cf.FlickerRange = 6.0f;
        }

        private static void BuildCoastalPalms(Shader urpLit, Transform parent)
        {
            var palmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/CoconutPalm.glb");
            if (palmPrefab == null) return;
            var bark = CreateSimpleMat(urpLit, "Mat_LTPalmBark", new Color(0.38f, 0.24f, 0.14f), 0.12f);
            var leaf = CreateSimpleMat(urpLit, "Mat_LTPalmLeaf", new Color(0.18f, 0.46f, 0.20f), 0.16f);
            var nut  = CreateSimpleMat(urpLit, "Mat_LTCoconut",  new Color(0.28f, 0.16f, 0.08f), 0.14f);
            Vector4[] spots = { new(-20f, 0f, -4f, 10.6f), new(24f, 0f, -2f, 10.2f) };
            for (int i = 0; i < spots.Length; i++)
            {
                var p = (GameObject)PrefabUtility.InstantiatePrefab(palmPrefab);
                p.name = $"Palm_{i}"; p.transform.SetParent(parent, false);
                PrefabUtility.UnpackPrefabInstance(p, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                p.transform.rotation = Quaternion.Euler(0f, i * 115f, 0f);
                foreach (var r in p.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.sharedMaterials.Any(m => m != null && m.name.Contains("Material.002")))
                        Object.DestroyImmediate(r.gameObject);
                NormalizeAndGround(p, spots[i].w, new Vector3(spots[i].x, spots[i].y, spots[i].z));
                foreach (var r in p.GetComponentsInChildren<Renderer>(true))
                {
                    var ms = r.sharedMaterials;
                    for (int k = 0; k < ms.Length; k++)
                    {
                        string mn = ms[k] != null ? ms[k].name : "";
                        ms[k] = mn.Contains("Material.003") ? leaf : (mn.Contains("Material.004") ? nut : bark);
                    }
                    r.sharedMaterials = ms;
                }
                var cap = p.AddComponent<CapsuleCollider>(); cap.center = new Vector3(0f, 3.2f, 0f); cap.radius = 0.55f; cap.height = 6.5f;
                var cl = p.AddComponent<PalmClimber>();
                cl.Label = $"Cove Palm #{i + 1}"; cl.ClimbHeight = spots[i].w * 0.72f;
                cl.TrunkOffsetRadius = 0.58f; cl.InteractRadius = 4.2f;
                cl.LocalTrunkPoints = new[] { new Vector3(0,0,0), new Vector3(0,1.5f,0), new Vector3(0,3f,0), new Vector3(0,4.5f,0), new Vector3(0,6f,0) };
            }
        }

        private static ThunderVehicleController? BuildCar(
            string assetPath, string goName, string displayName, Transform parent,
            float targetMaxSpan, Vector3 pos, float yaw, bool canFly, float driveSpeed,
            Color? paintOverride, Shader urpLit, string[] frontKeys, string[] rearKeys, string[]? ignoreKeys = null)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath); if (prefab == null) return null;
            var root = new GameObject(goName); root.transform.SetParent(parent, false);
            var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            model.name = "Model"; model.transform.SetParent(root.transform, false);
            PrefabUtility.UnpackPrefabInstance(model, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            if (paintOverride.HasValue)
            {
                var paint = CreateSimpleMat(urpLit, $"{goName}_Paint", paintOverride.Value, 0.86f, 0.45f);
                var tire = CreateSimpleMat(urpLit, $"{goName}_Tire", new Color(0.09f, 0.09f, 0.10f), 0.18f);
                var glass = CreateSimpleMat(urpLit, $"{goName}_Glass", new Color(0.08f, 0.13f, 0.18f), 0.94f, 0.25f);
                var rim = CreateSimpleMat(urpLit, $"{goName}_Rim", new Color(0.80f, 0.82f, 0.85f), 0.88f, 0.90f);
                var hl = CreateEmissiveMat(urpLit, $"{goName}_GLB_HL", new Color(1f, 0.94f, 0.75f), new Color(3f, 2.5f, 1.5f));
                var tl = CreateEmissiveMat(urpLit, $"{goName}_GLB_TL", new Color(0.9f, 0.08f, 0.05f), new Color(2.4f, 0.08f, 0.05f));
                foreach (var r in model.GetComponentsInChildren<Renderer>(true))
                {
                    var ms = r.sharedMaterials;
                    for (int i = 0; i < ms.Length; i++)
                    {
                        if (ms[i] == null) continue;
                        string mn = ms[i].name.ToLowerInvariant();
                        if (mn.StartsWith("black") || mn.Contains("tire")) ms[i] = tire;
                        else if (mn.Contains("headlight")) ms[i] = hl;
                        else if (mn.Contains("taillight")) ms[i] = tl;
                        else if (mn.Contains("window") || mn.Contains("glass")) ms[i] = glass;
                        else if (mn.Contains("grey") || mn.Contains("rim")) ms[i] = rim;
                        else ms[i] = paint;
                    }
                    r.sharedMaterials = ms;
                }
            }
            var b0 = CalcBounds(model);
            model.transform.localScale *= (targetMaxSpan / Mathf.Max(0.001f, Mathf.Max(b0.size.x, b0.size.z)));
            var b1 = CalcBounds(model); model.transform.position += new Vector3(-b1.center.x, -b1.min.y, -b1.center.z);
            var fb = CalcBounds(model);
            var bc = root.AddComponent<BoxCollider>(); bc.center = fb.center; bc.size = new Vector3(fb.size.x * 0.92f, fb.size.y * 0.90f, fb.size.z * 0.92f);
            var rb = root.AddComponent<Rigidbody>(); rb.isKinematic = true; rb.useGravity = false;
            var ctrl = root.AddComponent<ThunderVehicleController>();
            ctrl.DisplayName = displayName; ctrl.CanFly = canFly; ctrl.DriveSpeed = driveSpeed; ctrl.HideRidersInsideCabin = true;
            var steerList = new List<Transform>(); var fSpin = new List<Transform>(); var rSpin = new List<Transform>();
            foreach (var r in model.GetComponentsInChildren<Renderer>(true).ToList())
            {
                string rn = r.name.ToLowerInvariant();
                if (ignoreKeys != null && ignoreKeys.Any(k => rn.Contains(k))) continue;
                bool isF = frontKeys.Any(k => rn.Contains(k)), isR = rearKeys.Any(k => rn.Contains(k));
                if (!isF && !isR) continue;
                Vector3 wp = r.bounds.center;
                if (isF)
                {
                    var st = new GameObject($"Steer_{r.name}"); st.transform.SetParent(root.transform, false); st.transform.position = wp;
                    var sp = new GameObject($"Spin_{r.name}"); sp.transform.SetParent(st.transform, false); sp.transform.localPosition = Vector3.zero;
                    r.transform.SetParent(sp.transform, true); steerList.Add(st.transform); fSpin.Add(sp.transform);
                }
                else
                {
                    var sp = new GameObject($"Spin_{r.name}"); sp.transform.SetParent(root.transform, false); sp.transform.position = wp;
                    r.transform.SetParent(sp.transform, true); rSpin.Add(sp.transform);
                }
            }
            ctrl.FrontSteerPivots = steerList.ToArray(); ctrl.FrontSpinPivots = fSpin.ToArray(); ctrl.RearSpinPivots = rSpin.ToArray();
            var seats = new List<Transform>();
            for (int i = 0; i < 4; i++)
            {
                var st = new GameObject($"Seat_{i}"); st.transform.SetParent(root.transform, false);
                st.transform.localPosition = new Vector3((i % 2 == 0 ? -0.4f : 0.4f), Mathf.Min(0.45f, fb.max.y - 0.85f), i < 2 ? 0.2f : -0.45f);
                seats.Add(st.transform);
            }
            ctrl.SeatAnchors = seats.ToArray();
            var hls = new List<Light>();
            foreach (float sx in new[] { -0.62f, 0.62f })
            {
                var lg = new GameObject("HL"); lg.transform.SetParent(root.transform, false);
                lg.transform.localPosition = new Vector3(sx, 0.72f, fb.max.z + 0.08f);
                var sp = lg.AddComponent<Light>(); sp.type = LightType.Spot; sp.color = new Color(1f, 0.94f, 0.80f); sp.intensity = 18f; sp.range = 28f; sp.spotAngle = 62f;
                hls.Add(sp);
            }
            ctrl.Headlights = hls.ToArray();
            root.transform.SetPositionAndRotation(pos, Quaternion.Euler(0f, yaw, 0f));
            ctrl.SetLights(true);
            return ctrl;
        }

        private static GameObject? PlaceCharacter(string assetPath, string goName, float targetH, Vector3 pos, float yawDeg)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath); if (pf == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf); go.name = goName; go.transform.rotation = Quaternion.Euler(0f, yawDeg, 0f);
            var leg = go.GetComponentInChildren<Animation>(true);
            if (leg == null)
            {
                var clips = AssetDatabase.LoadAllAssetsAtPath(assetPath).OfType<AnimationClip>().ToList();
                if (clips.Count > 0) { leg = go.AddComponent<Animation>(); foreach (var c in clips) { c.legacy = true; leg.AddClip(c, c.name); } }
            }
            if (leg != null)
            {
                string? idle = CompanionFollower.FindClip(leg, new[] { "idle", "standing" });
                if (!string.IsNullOrEmpty(idle) && leg[idle]?.clip != null)
                { leg[idle].clip.SampleAnimation(leg.gameObject, 0.25f); leg.clip = leg[idle].clip; leg.playAutomatically = true; leg.wrapMode = WrapMode.Loop; }
            }
            NormalizeAndGround(go, targetH, pos); return go;
        }

        private static GameObject? PlaceStatic(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, bool addCol)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (pf == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf); go.name = name; go.transform.SetParent(parent, false); go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            foreach (var mc in go.GetComponentsInChildren<MeshCollider>(true)) Object.DestroyImmediate(mc);
            NormalizeAndGround(go, targetH, pos);
            if (addCol)
            {
                var b = CalcBounds(go); var bc = go.AddComponent<BoxCollider>(); bc.center = go.transform.InverseTransformPoint(b.center);
                Vector3 ls = go.transform.lossyScale;
                bc.size = new Vector3(b.size.x * 0.90f / Mathf.Max(0.001f, Mathf.Abs(ls.x)), b.size.y * 0.92f / Mathf.Max(0.001f, Mathf.Abs(ls.y)), b.size.z * 0.90f / Mathf.Max(0.001f, Mathf.Abs(ls.z)));
            }
            return go;
        }

        private static Mesh BuildOceanGridMesh(string name, float width, float depth, int segs)
        {
            var mesh = new Mesh { name = name, indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            int vCount = (segs + 1) * (segs + 1);
            var verts = new Vector3[vCount];
            var uvs = new Vector2[vCount];
            var tris = new int[segs * segs * 6];
            for (int z = 0; z <= segs; z++)
                for (int x = 0; x <= segs; x++)
                {
                    int idx = z * (segs + 1) + x;
                    float u = x / (float)segs, v = z / (float)segs;
                    verts[idx] = new Vector3((u - 0.5f) * width, 0f, (v - 0.5f) * depth);
                    uvs[idx] = new Vector2(u, v);
                }
            int ti = 0;
            for (int z = 0; z < segs; z++)
                for (int x = 0; x < segs; x++)
                {
                    int i0 = z * (segs + 1) + x;
                    tris[ti++] = i0; tris[ti++] = i0 + segs + 1; tris[ti++] = i0 + 1;
                    tris[ti++] = i0 + 1; tris[ti++] = i0 + segs + 1; tris[ti++] = i0 + segs + 2;
                }
            mesh.vertices = verts; mesh.uv = uvs; mesh.triangles = tris;
            mesh.RecalculateNormals(); mesh.RecalculateBounds();
            string mp = $"{MatDir}/{name}.asset";
            if (AssetDatabase.LoadAssetAtPath<Mesh>(mp) != null) AssetDatabase.DeleteAsset(mp);
            AssetDatabase.CreateAsset(mesh, mp);
            return mesh;
        }

        private static Texture2D? LoadNormal(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti != null && ti.textureType != TextureImporterType.NormalMap) { ti.textureType = TextureImporterType.NormalMap; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
        private static Material CreateSimpleMat(Shader s, string name, Color c, float smooth, float metal = 0f)
        {
            var m = new Material(s) { name = name };
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", smooth);
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", metal);
            SaveMat(m, $"{MatDir}/{name}.mat"); return m;
        }
        private static Material CreateEmissiveMat(Shader s, string name, Color baseCol, Color emissive)
        {
            var m = CreateSimpleMat(s, name, baseCol, 0.45f);
            m.EnableKeyword("_EMISSION"); if (m.HasProperty("_EmissionColor")) m.SetColor("_EmissionColor", emissive);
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
            var b = rs[0].bounds; for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds); return b;
        }
        private static void NormalizeAndGround(GameObject go, float targetH, Vector3 pos)
        {
            var b0 = CalcBounds(go); if (targetH > 0f && b0.size.y > 0.001f) go.transform.localScale *= (targetH / b0.size.y);
            var b1 = CalcBounds(go); go.transform.position += new Vector3(pos.x - b1.center.x, pos.y - b1.min.y, pos.z - b1.center.z);
        }
        private static void WarmUpCamera(Camera cam)
        {
            var rt = new RenderTexture(640, 360, 24); cam.targetTexture = rt;
            cam.Render(); cam.Render(); cam.targetTexture = null; RenderTexture.active = null; rt.Release();
            Object.DestroyImmediate(rt);
        }
        private static void RenderShot(Camera cam, Vector3 pos, Vector3 lookAt, string outPath)
        {
            var rt = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGB32);
            cam.transform.position = pos; cam.transform.LookAt(lookAt); cam.targetTexture = rt;
            cam.Render(); RenderTexture.active = rt;
            var tex = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); tex.Apply();
            File.WriteAllBytes(outPath, tex.EncodeToPNG());
            cam.targetTexture = null; RenderTexture.active = null; rt.Release();
            Object.DestroyImmediate(rt); Object.DestroyImmediate(tex);
        }
    }
}
