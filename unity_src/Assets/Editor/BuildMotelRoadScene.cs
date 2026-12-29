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
    /// <summary>
    /// Phase 8: Earth_MotelRoad — Route-66 desert-canyon highway motel built from the real
    /// D:\3d\Cinematic-Motel-Environment.rar 3D neon MOTEL sign (motel_sign.glb; note original
    /// Corona RAR shipped with external textures omitted, so walls/diner/cars/trees use crisp
    /// real PBR D:\3d assets + custom glowing neon shader materials).
    /// </summary>
    public static class BuildMotelRoadScene
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_MotelRoad.unity";
        private const string ShotDir = @"C:\Assistant\data";
        private const string MatDir = "Assets/ThirdParty/MotelRoad/Materials";

        public static void Run()
        {
            Directory.CreateDirectory(ShotDir);
            Directory.CreateDirectory(MatDir);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            bool prevAsync = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            try
            {
                BuildInternal();
            }
            finally
            {
                ShaderUtil.allowAsyncCompilation = prevAsync;
            }
        }

        private static void BuildInternal()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // 1. Warm Sunset Directional Key + Cool Twilight Fill
            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.72f, 0.44f);
            sun.intensity = 1.65f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(22f, -38f, 0f);

            var fillGo = new GameObject("CoolFillLight");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.45f, 0.56f, 0.85f);
            fill.intensity = 0.55f;
            fillGo.transform.rotation = Quaternion.Euler(50f, 145f, 0f);

            // 2. Desert Sandstone Ground + Two-Lane Asphalt Highway + Motel Parking Lot + Sidewalk
            var groundRoot = new GameObject("Motel_Ground");
            var desertTex = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/ThirdParty/Camping/Textures/ground_diffuse.jpg");
            var groundMat = CreateMat(urpLit, "Mat_MotelDesert", new Color(1.12f, 0.90f, 0.68f), 0.08f);
            if (desertTex != null) { groundMat.SetTexture("_BaseMap", desertTex); groundMat.SetTextureScale("_BaseMap", new Vector2(28f, 28f)); }
            var asphaltMat = CreateMat(urpLit, "Mat_MotelAsphalt", new Color(0.24f, 0.24f, 0.26f), 0.22f);
            if (desertTex != null) { asphaltMat.SetTexture("_BaseMap", desertTex); asphaltMat.SetTextureScale("_BaseMap", new Vector2(48f, 3f)); }
            var lotMat = CreateMat(urpLit, "Mat_MotelLot", new Color(0.32f, 0.31f, 0.32f), 0.16f);
            if (desertTex != null) { lotMat.SetTexture("_BaseMap", desertTex); lotMat.SetTextureScale("_BaseMap", new Vector2(16f, 4f)); }
            var walkMat = CreateMat(urpLit, "Mat_MotelWalk", new Color(0.66f, 0.62f, 0.56f), 0.12f);
            var stripeMat = CreateEmissiveMat(urpLit, "Mat_MotelYellow", new Color(0.95f, 0.74f, 0.18f), new Color(0.32f, 0.22f, 0.04f));
            var whiteLineMat = CreateMat(urpLit, "Mat_MotelLine", new Color(0.84f, 0.82f, 0.78f), 0.14f);

            void GroundSlab(string n, Vector3 p, Vector3 sc, Material m, bool col = true)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube);
                g.name = n; g.transform.SetParent(groundRoot.transform, false);
                g.transform.position = p; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
                if (!col) UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>());
            }

            // 4 slabs around flat center to stay well-tiled & solid
            GroundSlab("Desert_West",  new Vector3(-75f, -0.25f, 0f), new Vector3(110f, 0.5f, 220f), groundMat);
            GroundSlab("Desert_East",  new Vector3( 75f, -0.25f, 0f), new Vector3(110f, 0.5f, 220f), groundMat);
            GroundSlab("Desert_North", new Vector3(  0f, -0.25f, -65f), new Vector3(40f, 0.5f, 90f), groundMat);
            GroundSlab("Desert_South", new Vector3(  0f, -0.25f,  65f), new Vector3(40f, 0.5f, 90f), groundMat);
            GroundSlab("Desert_Core",  new Vector3(  0f, -0.25f,   0f), new Vector3(40f, 0.5f, 40f), groundMat);

            // Wide Route-66 2-Lane Asphalt Highway (Z = 16.5, width 10.6m — crisp & fast!)
            GroundSlab("Highway_Road", new Vector3(0f, 0.01f, 16.5f), new Vector3(220f, 0.04f, 10.6f), asphaltMat, false);
            for (int x = -92; x <= 92; x += 8)
                GroundSlab($"Hwy_Dash_{x}", new Vector3(x, 0.036f, 16.5f), new Vector3(3.8f, 0.015f, 0.24f), stripeMat, false);
            GroundSlab("Hwy_EdgeN", new Vector3(0f, 0.036f, 11.6f), new Vector3(220f, 0.015f, 0.18f), whiteLineMat, false);
            GroundSlab("Hwy_EdgeS", new Vector3(0f, 0.036f, 21.4f), new Vector3(220f, 0.015f, 0.18f), whiteLineMat, false);

            // Motel Parking Apron & Concrete Sidewalk
            GroundSlab("Motel_ParkingLot", new Vector3(0f, 0.012f, 3.0f), new Vector3(54f, 0.03f, 16.5f), lotMat, false);
            GroundSlab("Motel_Walkway",    new Vector3(0f, 0.05f, -5.2f), new Vector3(36f, 0.10f, 2.8f), walkMat, false);
            for (float px = -14f; px <= 14f; px += 4.6f)
                GroundSlab($"ParkLine_{px:0}", new Vector3(px, 0.032f, 1.5f), new Vector3(0.14f, 0.01f, 5.2f), whiteLineMat, false);

            // 3. Roadside Motel Building + REAL D:\3d 3D Neon "MOTEL" Sign + Canopy + Warm glowing Rooms!
            var streetLamps = new List<Light>();
            var festiveLamps = new List<Light>();
            var townRoot = new GameObject("Motel_Buildings");
            BuildMotelBuildingAndSign(townRoot.transform, urpLit, festiveLamps);

            // Adjacent real D:\3d buildings flanking the motel strip (clear spacing from palms & motel block!)
            PlaceStatic("Assets/ThirdParty/Buildings/Cafe_Small.glb", "Motel_Diner", townRoot.transform, 7.6f, new Vector3(-30.5f, 0f, -10.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/Shop_Small.glb", "Motel_RoadMart", townRoot.transform, 8.2f, new Vector3(31.0f, 0f, -10.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/House_Neighbor.glb", "Motel_CaretakerHouse", townRoot.transform, 8.4f, new Vector3(-26f, 0f, 31f), 180f, true);

            // Warm vintage highway & parking lot streetlamps (clear of road lanes!)
            var poleMat = CreateMat(urpLit, "Mat_MotelPole", new Color(0.18f, 0.20f, 0.22f), 0.45f, 0.65f);
            var bulbMat = CreateEmissiveMat(urpLit, "Mat_MotelBulb", new Color(1f, 0.90f, 0.68f), new Color(3.5f, 2.5f, 1.1f));
            Vector3[] lampSpots = {
                new(-20f, 0f, 10.6f), new(-9.5f, 0f, 10.6f), new(10.5f, 0f, 10.6f), new(22f, 0f, 10.6f),
                new(-18f, 0f, 22.8f), new(18f, 0f, 22.8f),
            };
            for (int i = 0; i < lampSpots.Length; i++)
            {
                var lp = new GameObject($"Motel_Lamp_{i}");
                lp.transform.SetParent(townRoot.transform, false);
                lp.transform.position = lampSpots[i];
                var post = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                post.transform.SetParent(lp.transform, false);
                post.transform.localPosition = new Vector3(0f, 2.8f, 0f);
                post.transform.localScale = new Vector3(0.16f, 2.8f, 0.16f);
                post.GetComponent<Renderer>().sharedMaterial = poleMat;
                var globe = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                UnityEngine.Object.DestroyImmediate(globe.GetComponent<Collider>());
                globe.transform.SetParent(lp.transform, false);
                globe.transform.localPosition = new Vector3(0f, 5.75f, 0f);
                globe.transform.localScale = new Vector3(0.46f, 0.36f, 0.46f);
                globe.GetComponent<Renderer>().sharedMaterial = bulbMat;
                var lgo = new GameObject("LampGlow"); lgo.transform.SetParent(lp.transform, false);
                lgo.transform.localPosition = new Vector3(0f, 5.4f, 0f);
                var lt = lgo.AddComponent<Light>();
                lt.type = LightType.Point; lt.color = new Color(1f, 0.80f, 0.48f); lt.intensity = 15f; lt.range = 18f;
                streetLamps.Add(lt);
            }

            // 4. Sculpted Red-Rock Desert Sandstone Ridges (textured rounded hills w/ solid BoxColliders!) + Real D:\3d Trees, Boulders & Palms
            var natureRoot = new GameObject("Motel_Nature");
            var mesaMat = CreateMat(urpLit, "Mat_DesertMesa", new Color(0.84f, 0.54f, 0.36f), 0.05f);
            if (desertTex != null) { mesaMat.SetTexture("_BaseMap", desertTex); mesaMat.SetTextureScale("_BaseMap", new Vector2(8f, 4f)); }
            (Vector3 p, Vector3 sc)[] mesas = {
                (new Vector3(-76f, -12f, -74f), new Vector3(118f, 48f, 70f)),
                (new Vector3(  4f, -14f, -92f), new Vector3(156f, 56f, 78f)),
                (new Vector3( 86f, -12f, -70f), new Vector3(116f, 46f, 68f)),
                (new Vector3(-114f, -14f, 16f), new Vector3(84f, 42f, 138f)),
                (new Vector3( 118f, -14f, 16f), new Vector3(84f, 42f, 138f)),
            };
            for (int i = 0; i < mesas.Length; i++)
            {
                var m = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                m.name = $"Motel_Mesa_{i}";
                m.transform.SetParent(natureRoot.transform, false);
                m.transform.position = mesas[i].p;
                m.transform.localScale = mesas[i].sc;
                m.GetComponent<Renderer>().sharedMaterial = mesaMat;
                UnityEngine.Object.DestroyImmediate(m.GetComponent<Collider>());
                var bc = m.AddComponent<BoxCollider>();
                bc.size = new Vector3(0.84f, 0.90f, 0.80f);
            }

            var rng = new System.Random(6601);
            for (int i = 0; i < 28; i++)
            {
                float ang = (i / 28f) * Mathf.PI * 2f;
                float rad = 36f + (float)(rng.NextDouble() * 18.0);
                float tx = Mathf.Cos(ang) * rad;
                float tz = Mathf.Sin(ang) * rad;
                if (tz > 9f && tz < 25f) continue;
                if (Mathf.Abs(tx) < 40f && tz > -19f && tz < 9f) continue;
                bool isPine = (i % 3 == 0);
                RealisticNatureHelper.PlaceRealTree(natureRoot.transform, $"MotelTree_{i}", isPine, isPine ? 14f : 9.5f, new Vector3(tx, 0f, tz), i * 37f, true);
            }
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.RockTreePath, "Motel_RockTree_W", natureRoot.transform, 5.4f, new Vector3(-34f, -0.1f, 3f), 30f, true);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.RockTreePath, "Motel_RockTree_E", natureRoot.transform, 5.2f, new Vector3(36f, -0.1f, 4f), -50f, true);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsBankPath, "Motel_Boulder_NW", natureRoot.transform, 1.9f, new Vector3(-16f, -0.1f, 26f), 15f, true, new Color(1.18f, 0.96f, 0.78f), 76f);

            // 2 climbable desert-oasis Coconut Palms flanking Motel Lobby
            BuildMotelPalms(urpLit, natureRoot.transform);

            var grassCutMat = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_GrassClumpCutout", RealisticNatureHelper.GrassTexPath, 0.34f);
            var grazeRoot = new GameObject("Motel_GrazingPatches");
            grazeRoot.transform.SetParent(natureRoot.transform, false);
            RealisticNatureHelper.SpawnGrazingPatches(grazeRoot.transform, new[] {
                new Vector3(-32f, 0f, -14f), new Vector3(-38f, 0f, -4f), new Vector3(-30f, 0f, 26f),
                new Vector3(34f, 0f, -12f),  new Vector3(38f, 0f, 25f),  new Vector3(14f, 0f, 27f),
                new Vector3(-8f, 0f, 28f),   new Vector3(2f, 0f, -24f),  new Vector3(-14f, 0f, -26f),
                new Vector3(18f, 0f, -24f),
            }, grassCutMat);

            // 5. Enterable Motel Room #101 Interior w/ Smart TV (E to enter/exit & switch channels!)
            BuildMotelRoomInterior(urpLit, festiveLamps);

            // 6. Drivable Vehicles (Thunder + Crimson GT) + Parked Classic Cars!
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();
            var thunder = BuildCar("Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                5.0f, new Vector3(11.5f, 0f, 16.5f), -90f, true, 24f, null, urpLit,
                new[] { "wheels_left_1", "wheels_right_1" }, new[] { "wheels_left_2", "wheels_right_2" }, new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);

            var crimsonGt = BuildCar("Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                4.55f, new Vector3(-9.5f, 0f, 16.5f), 90f, false, 30f, new Color(0.76f, 0.08f, 0.12f), urpLit,
                new[] { "frontleftwheel", "frontrightwheel" }, new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);

            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", fleetRoot.transform, 4.15f, new Vector3(-13.8f, 0f, 1.8f), 180f, new Color(0.84f, 0.22f, 0.16f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "ShowCar_Sedan", fleetRoot.transform, 4.65f, new Vector3(0.0f, 0f, 1.8f), 0f, new Color(0.18f, 0.56f, 0.58f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetCoupePath, "ShowCar_Coupe", fleetRoot.transform, 4.55f, new Vector3(13.8f, 0f, 1.8f), 180f, new Color(0.18f, 0.24f, 0.48f), urpLit);

            // 7. Hero, Companions & Motel Clerk Stan (Utility AI!)
            var hero = PlaceCharacter("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(-2.3f, 0f, 6.2f), 180f);
            Transform? heroT = hero != null ? hero.transform : null;
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f; cc.radius = 0.34f; cc.center = new Vector3(0f, 0.40f, 0f); cc.stepOffset = 0.25f;
            }
            var robot = PlaceCharacter("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-5.1f, 0f, 5.2f), 165f);
            var george = PlaceCharacter("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(0.7f, 0f, 5.2f), -160f);
            var leela = PlaceCharacter("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(3.4f, 0f, 4.8f), -150f);
            var compList = new List<CompanionFollower>();
            var offs = new[] { new Vector3(-2.8f, 0f, -1.2f), new Vector3(2.8f, 0f, -1.2f), new Vector3(0.0f, 0f, -2.6f) };
            var cos = new[] { robot, george, leela };
            for (int i = 0; i < cos.Length; i++)
            {
                if (cos[i] == null) continue;
                var cf = cos[i]!.AddComponent<CompanionFollower>();
                cf.Leader = heroT; cf.FollowOffset = offs[i];
                compList.Add(cf);
            }

            var clerk = PlaceCharacter("Assets/ThirdParty/NPCs/Ped_Stan.glb", "Motel_Clerk_Stan", 1.76f, new Vector3(-12.0f, 0.10f, -5.0f), 90f);
            if (clerk != null)
            {
                var ai = clerk.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Stan"; ai.Archetype = NpcArchetype.FriendlyNeighbor;
                ai.PlayerHero = heroT;
                ai.Waypoints = new[] { new Vector3(-12.0f, 0.10f, -5.0f), new Vector3(12.0f, 0.10f, -5.0f) };
                ai.WalkSpeed = 1.25f; ai.JogSpeed = 2.5f;
            }

            // 8. Living AI Ecosystem (Boids crows w/ 26s global cooldown + AnimalBrainAI desert wildlife!)
            var wildRoot = new GameObject("Motel_Wildlife");
            RealisticNatureHelper.SpawnBoidsFlock(natureRoot.transform, heroT, new Vector3(0f, 15.0f, -4f), 28f, 8.0f, 22.0f, 8, new[] {
                new Vector3(-15.5f, 0.08f, 8.8f), new Vector3(-14.6f, 0.08f, 9.2f),
                new Vector3(16.2f, 0.08f, 8.6f),  new Vector3(17.1f, 0.08f, 9.1f),
            }, urpLit);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.LionessPath, "Wild_Lioness_Canyon", "Lioness", wildRoot.transform, 1.18f, AnimalDiet.Predator,
                new[] { new Vector3(-38f, 0f, -40f), new Vector3(0f, 0f, -44f), new Vector3(36f, 0f, -40f) }, 1.6f, 4.6f, 1.6f, heroT);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_0", "Rabbit", wildRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-30f, 0f, 26f), new Vector3(-24f, 0f, 25f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_1", "Rabbit", wildRoot.transform, 0.40f, AnimalDiet.SmallForager,
                new[] { new Vector3(14f, 0f, 27f), new Vector3(19f, 0f, 28f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.StagPath, "Wild_Stag", "Stag", wildRoot.transform, 1.66f, AnimalDiet.Herbivore,
                new[] { new Vector3(34f, 0f, -12f), new Vector3(40f, 0f, -18f) }, 1.48f, 3.8f, 1.48f, heroT, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Deer.glb", "Wild_Deer", "Deer", wildRoot.transform, 1.45f, AnimalDiet.Herbivore,
                new[] { new Vector3(-34f, 0f, -12f), new Vector3(-38f, 0f, -4f) }, 1.45f, 3.8f, 1.45f, heroT, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Fox.glb", "Wild_Fox", "Fox", wildRoot.transform, 0.56f, AnimalDiet.SmallForager,
                new[] { new Vector3(38f, 0f, 25f), new Vector3(32f, 0f, 27f) }, 1.65f, 3.8f, 1.65f, heroT, heroShy: 3.2f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.KiwiPath, "Wild_Kiwi", "Kiwi", wildRoot.transform, 0.48f, AnimalDiet.SmallForager,
                new[] { new Vector3(-8f, 0f, 28f), new Vector3(-2f, 0f, 27f) }, 0.72f, 2.0f, 0.75f, heroT, heroShy: 3.0f);

            // 9. System, Camera, Dusk Atmosphere, Wind, Audio, Battery
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 1500f; cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var travel = sysGo.AddComponent<SceneTravelManager>();
            travel.ActiveSceneLabel = "Motel Road";
            var atmo = sysGo.AddComponent<DayNightAtmosphere>();
            atmo.SunLight = sun; atmo.FillLight = fill;
            atmo.StreetLamps = streetLamps.ToArray();
            atmo.FestiveLamps = festiveLamps.ToArray();
            atmo.Vehicles = allCars.ToArray();
            atmo.Apply(TimePreset.Dusk);

            var wind = sysGo.AddComponent<WindAndNatureSystem>(); wind.BaseWind = 0.28f;
            var audioSys = sysGo.AddComponent<NatureAudioEngine>();
            audioSys.ListenerTarget = heroT != null ? heroT : camGo.transform;
            var battery = sysGo.AddComponent<LaptopBatteryMonitor>(); battery.Bridge = bridge;
            var weather = sysGo.AddComponent<DecemberAtmosphere>();
            weather.FollowTarget = heroT != null ? heroT : camGo.transform;

            var input = sysGo.AddComponent<OryonInputController>();
            input.Hero = heroT;
            input.Thunder = thunder; input.Vehicles = allCars.ToArray();
            input.Companions = compList.ToArray();
            input.Atmosphere = atmo; input.Weather = weather; input.Battery = battery;
            input.MainCam = cam; input.Bridge = bridge;

            int pink = 0, total = 0;
            foreach (var r in UnityEngine.Object.FindObjectsByType<Renderer>())
            {
                total++;
                foreach (var m in r.sharedMaterials)
                    if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name.Contains("InternalError"))
                        pink++;
            }
            int mCols = UnityEngine.Object.FindObjectsByType<MeshCollider>().Length;
            Debug.Log($"[ORYON] MotelRoad Audit: renderers={total}, missing_or_pink={pink}, meshColliders={mCols}, cars={allCars.Count}");

            EditorSceneManager.SaveScene(scene, ScenePath);
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();

            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(32f, 18f, 38f), new Vector3(0f, 3.0f, -4f), Path.Combine(ShotDir, "unity_motel_overview.png"));
            RenderShot(cam, new Vector3(-2.0f, 3.8f, 14.5f), new Vector3(0f, 4.4f, -9.5f), Path.Combine(ShotDir, "unity_motel_neon_sign.png"));
            RenderShot(cam, new Vector3(-22f, 4.2f, 22f), new Vector3(14f, 2.2f, 12f), Path.Combine(ShotDir, "unity_motel_highway.png"));
            RenderShot(cam, new Vector3(145f, 2.2f, -141.6f), new Vector3(145f, 1.3f, -148.5f), Path.Combine(ShotDir, "unity_motel_room_tv.png"));
            RenderShot(cam, new Vector3(-18.2f, 2.3f, 7.6f), new Vector3(-12.2f, 0.9f, 2.0f), Path.Combine(ShotDir, "unity_motel_beetle_crew.png"));

            camGo.transform.position = new Vector3(-2.0f, 3.6f, 12.8f);
            camGo.transform.LookAt(new Vector3(0f, 3.6f, -9.0f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 8 Earth_MotelRoad built & registered cleanly.");
        }

        private static void BuildMotelBuildingAndSign(Transform parent, Shader urpLit, List<Light> festiveLamps)
        {
            var root = new GameObject("Motel_MainBuilding");
            root.transform.SetParent(parent, false);
            root.transform.position = new Vector3(0f, 0f, -10.5f);

            var wallMat = CreateMat(urpLit, "Mat_MotelStucco", new Color(0.84f, 0.74f, 0.62f), 0.10f);
            var trimMat = CreateMat(urpLit, "Mat_MotelTrim", new Color(0.56f, 0.20f, 0.16f), 0.22f);
            var roofMat = CreateMat(urpLit, "Mat_MotelRoof", new Color(0.24f, 0.22f, 0.24f), 0.16f);
            var steelMat = CreateMat(urpLit, "Mat_MotelSteel", new Color(0.28f, 0.30f, 0.34f), 0.50f, 0.70f);
            var doorMat = CreateMat(urpLit, "Mat_MotelDoor", new Color(0.16f, 0.44f, 0.48f), 0.28f);
            var winMat = CreateEmissiveMat(urpLit, "Mat_MotelWinWarm", new Color(1.0f, 0.80f, 0.45f), new Color(1.4f, 0.90f, 0.34f));
            var neonMat = CreateEmissiveMat(urpLit, "Mat_MotelNeonRed", new Color(1.0f, 0.22f, 0.20f), new Color(5.2f, 0.48f, 0.42f));
            var plateMat = CreateMat(urpLit, "Mat_MotelSignBack", new Color(0.14f, 0.14f, 0.18f), 0.35f, 0.50f);

            GameObject Box(string n, Vector3 lp, Vector3 sc, Material m, bool col = true)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = n;
                g.transform.SetParent(root.transform, false); g.transform.localPosition = lp; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
                if (!col) UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>());
                return g;
            }

            // Main single-story roadside motel block (32m wide x 7.5m deep x 4.8m tall)
            Box("Motel_Body", new Vector3(0f, 2.4f, 0f), new Vector3(32f, 4.8f, 7.6f), wallMat, true);
            Box("Motel_BaseTrim", new Vector3(0f, 0.35f, 0.05f), new Vector3(32.2f, 0.7f, 7.8f), trimMat, false);
            Box("Motel_Parapet", new Vector3(0f, 5.05f, 0f), new Vector3(32.6f, 0.55f, 8.2f), roofMat, false);
            Box("Motel_FasciaStripe", new Vector3(0f, 4.78f, 4.12f), new Vector3(32.6f, 0.22f, 0.16f), neonMat, false);

            // Cantilevered walkway canopy + steel posts
            Box("Motel_Canopy", new Vector3(0f, 3.35f, 4.95f), new Vector3(32.4f, 0.24f, 2.5f), roofMat, false);
            for (float px = -14.5f; px <= 14.5f; px += 7.25f)
                Box($"Motel_Pillar_{px:0}", new Vector3(px, 1.65f, 5.95f), new Vector3(0.22f, 3.3f, 0.22f), steelMat, true);

            // 5 vintage teal room doors + warm glowing curtained windows
            float[] roomXs = { -11.6f, -5.8f, 0f, 5.8f, 11.6f };
            for (int i = 0; i < roomXs.Length; i++)
            {
                float rx = roomXs[i];
                Box($"Motel_Door_{i + 101}", new Vector3(rx - 0.9f, 1.25f, 3.84f), new Vector3(1.15f, 2.5f, 0.12f), doorMat, false);
                Box($"Motel_Window_{i + 101}", new Vector3(rx + 1.0f, 1.75f, 3.84f), new Vector3(1.75f, 1.45f, 0.10f), winMat, false);
                var rl = new GameObject($"Motel_PorchLight_{i}");
                rl.transform.SetParent(root.transform, false);
                rl.transform.localPosition = new Vector3(rx, 3.12f, 4.6f);
                var lt = rl.AddComponent<Light>();
                lt.type = LightType.Point; lt.color = new Color(1.0f, 0.78f, 0.44f); lt.intensity = 9f; lt.range = 10f;
                festiveLamps.Add(lt);
            }

            // REAL D:\3d\Cinematic-Motel-Environment.rar 3D "MOTEL" neon rooftop sign (motel_sign.glb)!
            var signPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/MotelRoad/motel_sign.glb");
            if (signPrefab != null)
            {
                var sign = (GameObject)PrefabUtility.InstantiatePrefab(signPrefab);
                sign.name = "Motel_NeonSign";
                sign.transform.SetParent(root.transform, false);
                sign.transform.rotation = Quaternion.Euler(0f, 0f, 0f);
                NormalizeAndGround(sign, 3.1f, root.transform.position + new Vector3(0f, 5.35f, 2.8f));
                foreach (var r in sign.GetComponentsInChildren<Renderer>(true))
                    r.sharedMaterial = r.name.Contains("096") ? neonMat : plateMat;
                var sg = new GameObject("NeonSign_RedGlow");
                sg.transform.SetParent(sign.transform, false);
                sg.transform.localPosition = new Vector3(0f, 1.2f, 1.8f);
                var sl = sg.AddComponent<Light>();
                sl.type = LightType.Point; sl.color = new Color(1.0f, 0.24f, 0.22f); sl.intensity = 28f; sl.range = 24f;
                festiveLamps.Add(sl);
                Debug.Log($"[ORYON] Mounted REAL motel_sign.glb at rooftop y=5.35m");
            }
        }

        private static void BuildMotelRoomInterior(Shader urpLit, List<Light> festiveLamps)
        {
            var room = new GameObject("Motel_Room_Interior");
            Vector3 rc = new Vector3(145f, 0f, -145f);
            room.transform.position = rc;
            var flMat = CreateMat(urpLit, "Mat_MR_Floor", new Color(0.32f, 0.22f, 0.16f), 0.20f);
            var wlMat = CreateMat(urpLit, "Mat_MR_Wall", new Color(0.86f, 0.78f, 0.68f), 0.10f);
            var rgMat = CreateMat(urpLit, "Mat_MR_Rug", new Color(0.18f, 0.42f, 0.46f), 0.08f);

            void Box(string n, Vector3 lp, Vector3 sc, Material m)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = n;
                g.transform.SetParent(room.transform, false); g.transform.localPosition = lp; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
            }
            Box("MR_Floor", new Vector3(0f, -0.1f, 0f), new Vector3(10.5f, 0.2f, 8.5f), flMat);
            Box("MR_Rug",   new Vector3(0f, 0.02f, 0f), new Vector3(5.0f, 0.02f, 3.6f), rgMat);
            Box("MR_Ceil",  new Vector3(0f, 4.1f, 0f), new Vector3(10.5f, 0.2f, 8.5f), wlMat);
            Box("MR_N", new Vector3(0f, 2f, -4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("MR_S", new Vector3(0f, 2f,  4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("MR_W", new Vector3(-5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);
            Box("MR_E", new Vector3( 5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);

            RealisticNatureHelper.AttachInteractiveTV(room.transform, new Vector3(0f, 0.36f, -3.35f), rc, 0f, urpLit, "Motel");
            PlaceStatic("Assets/ThirdParty/Furniture/Sofa.glb", "MR_Sofa", room.transform, 1.05f, rc + new Vector3(0f, 0f, 0.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "MR_Table", room.transform, 0.56f, rc + new Vector3(0f, 0f, -1.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/DoubleBed.glb", "MR_Bed", room.transform, 1.15f, rc + new Vector3(3.2f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Desk.glb", "MR_Desk", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -2.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "MR_Chair", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "MR_Plant", room.transform, 1.3f, rc + new Vector3(4.0f, 0f, 2.8f), 0f, false);

            var lg = new GameObject("MR_Lamp"); lg.transform.SetParent(room.transform, false); lg.transform.localPosition = new Vector3(0f, 3.5f, 0f);
            var lt = lg.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1f, 0.84f, 0.58f); lt.intensity = 22f; lt.range = 18f;
            festiveLamps.Add(lt);

            var enterGo = new GameObject("Motel_Room_Enter");
            enterGo.transform.position = new Vector3(-0.9f, 0.8f, -5.1f);
            var ep = enterGo.AddComponent<BuildingDoorPortal>();
            ep.Label = "Motel Room 103"; ep.PromptAction = "enter"; ep.IsExitDoor = false;
            ep.DestinationPosition = rc + new Vector3(0f, 0.06f, 2.8f); ep.DestinationYaw = 180f; ep.InteractRadius = 5.4f;

            var exitGo = new GameObject("Motel_Room_Exit");
            exitGo.transform.position = rc + new Vector3(0f, 0.05f, 3.4f);
            var xp = exitGo.AddComponent<BuildingDoorPortal>();
            xp.Label = "Motel Parking Lot"; xp.PromptAction = "exit"; xp.IsExitDoor = true;
            xp.DestinationPosition = new Vector3(-0.9f, 0.06f, -3.2f); xp.DestinationYaw = 0f; xp.InteractRadius = 4.6f;
        }

        private static void BuildMotelPalms(Shader urpLit, Transform parent)
        {
            var palmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/CoconutPalm.glb");
            if (palmPrefab == null) return;
            var bark = CreateMat(urpLit, "Mat_MotelPalmBark", new Color(0.38f, 0.24f, 0.14f), 0.12f);
            var leaf = CreateMat(urpLit, "Mat_MotelPalmLeaf", new Color(0.18f, 0.44f, 0.18f), 0.16f);
            var nut  = CreateMat(urpLit, "Mat_MotelCoconut", new Color(0.28f, 0.16f, 0.08f), 0.14f);
            Vector4[] spots = { new(-19.5f, 0f, -4.0f, 10.2f), new(19.5f, 0f, -4.0f, 10.6f) };
            var planterMat = CreateMat(urpLit, "Mat_MotelPlanter", new Color(0.70f, 0.56f, 0.42f), 0.12f);
            for (int i = 0; i < spots.Length; i++)
            {
                var planter = GameObject.CreatePrimitive(PrimitiveType.Cube);
                planter.name = $"Palm_Planter_{i}"; planter.transform.SetParent(parent, false);
                planter.transform.position = new Vector3(spots[i].x, 0.04f, spots[i].z);
                planter.transform.localScale = new Vector3(2.4f, 0.10f, 2.4f);
                planter.GetComponent<Renderer>().sharedMaterial = planterMat;
                UnityEngine.Object.DestroyImmediate(planter.GetComponent<Collider>());
                var p = (GameObject)PrefabUtility.InstantiatePrefab(palmPrefab);
                p.name = $"Palm_{i}"; p.transform.SetParent(parent, false);
                PrefabUtility.UnpackPrefabInstance(p, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                p.transform.rotation = Quaternion.Euler(0f, i * 115f, 0f);
                foreach (var r in p.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.sharedMaterials.Any(m => m != null && m.name.Contains("Material.002")))
                        UnityEngine.Object.DestroyImmediate(r.gameObject);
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
                var cap = p.AddComponent<CapsuleCollider>();
                cap.center = new Vector3(0f, 3.2f, 0f); cap.radius = 0.55f; cap.height = 6.5f;
                var cl = p.AddComponent<PalmClimber>();
                cl.Label = $"Motel Palm #{i + 1}"; cl.ClimbHeight = spots[i].w * 0.72f;
                cl.TrunkOffsetRadius = 0.58f; cl.InteractRadius = 4.2f;
                cl.LocalTrunkPoints = new[] { new Vector3(0,0,0), new Vector3(0,1.5f,0), new Vector3(0,3f,0), new Vector3(0,4.5f,0), new Vector3(0,6f,0) };
            }
        }

        private static ThunderVehicleController? BuildCar(
            string assetPath, string goName, string displayName, Transform parent,
            float targetMaxSpan, Vector3 pos, float yaw, bool canFly, float driveSpeed,
            Color? paintOverride, Shader urpLit, string[] frontKeys, string[] rearKeys, string[]? ignoreKeys = null)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (prefab == null) return null;
            var root = new GameObject(goName); root.transform.SetParent(parent, false);
            var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            model.name = "Model"; model.transform.SetParent(root.transform, false);
            PrefabUtility.UnpackPrefabInstance(model, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            if (paintOverride.HasValue)
            {
                var paint = CreateMat(urpLit, $"{goName}_Paint", paintOverride.Value, 0.86f, 0.65f);
                var tire = CreateMat(urpLit, $"{goName}_Tire", new Color(0.11f, 0.11f, 0.12f), 0.18f);
                var glass = CreateMat(urpLit, $"{goName}_Glass", new Color(0.12f, 0.18f, 0.25f), 0.94f, 0.55f);
                var rim = CreateMat(urpLit, $"{goName}_Rim", new Color(0.75f, 0.77f, 0.80f), 0.88f, 0.85f);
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
            float sc = targetMaxSpan / Mathf.Max(0.001f, Mathf.Max(b0.size.x, b0.size.z));
            model.transform.localScale *= sc;
            var b1 = CalcBounds(model);
            model.transform.position += new Vector3(-b1.center.x, -b1.min.y, -b1.center.z);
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
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = goName; go.transform.rotation = Quaternion.Euler(0f, yawDeg, 0f);
            var legacy = go.GetComponentInChildren<Animation>(true);
            if (legacy == null)
            {
                var clips = AssetDatabase.LoadAllAssetsAtPath(assetPath).OfType<AnimationClip>().ToList();
                if (clips.Count > 0)
                {
                    legacy = go.AddComponent<Animation>();
                    foreach (var c in clips) { c.legacy = true; legacy.AddClip(c, c.name); }
                }
            }
            if (legacy != null)
            {
                string? idle = CompanionFollower.FindClip(legacy, new[] { "idle", "standing" });
                if (!string.IsNullOrEmpty(idle) && legacy[idle]?.clip != null)
                { legacy[idle].clip.SampleAnimation(legacy.gameObject, 0.25f); legacy.clip = legacy[idle].clip; legacy.playAutomatically = true; legacy.wrapMode = WrapMode.Loop; }
            }
            NormalizeAndGround(go, targetH, pos);
            return go;
        }

        private static GameObject? PlaceStatic(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, bool addCol)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
            go.name = name; go.transform.SetParent(parent, false); go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            NormalizeAndGround(go, targetH, pos);
            if (addCol)
            {
                var b = CalcBounds(go); var bc = go.AddComponent<BoxCollider>();
                bc.center = go.transform.InverseTransformPoint(b.center);
                Vector3 ls = go.transform.lossyScale;
                bc.size = new Vector3(b.size.x / Mathf.Max(0.001f, Mathf.Abs(ls.x)), b.size.y / Mathf.Max(0.001f, Mathf.Abs(ls.y)), b.size.z / Mathf.Max(0.001f, Mathf.Abs(ls.z)));
            }
            return go;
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
        private static Material CreateMat(Shader s, string name, Color c, float smooth, float metal = 0f)
        {
            string p = $"{MatDir}/{name}.mat";
            var m = new Material(s) { name = name };
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", smooth);
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", metal);
            if (AssetDatabase.LoadAssetAtPath<Material>(p) != null) AssetDatabase.DeleteAsset(p);
            AssetDatabase.CreateAsset(m, p); return m;
        }
        private static Material CreateEmissiveMat(Shader s, string name, Color baseCol, Color emissive)
        {
            var m = CreateMat(s, name, baseCol, 0.45f);
            m.EnableKeyword("_EMISSION");
            if (m.HasProperty("_EmissionColor")) m.SetColor("_EmissionColor", emissive);
            EditorUtility.SetDirty(m); return m;
        }
        private static void WarmUpCamera(Camera cam)
        {
            var rt = new RenderTexture(640, 360, 24); cam.targetTexture = rt;
            cam.Render(); cam.Render(); cam.targetTexture = null; RenderTexture.active = null; rt.Release();
            UnityEngine.Object.DestroyImmediate(rt);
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
            UnityEngine.Object.DestroyImmediate(rt); UnityEngine.Object.DestroyImmediate(tex);
        }
    }
}
