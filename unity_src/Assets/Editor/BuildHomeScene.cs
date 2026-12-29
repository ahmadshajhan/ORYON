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
    public static class BuildHomeScene
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Home.unity";
        private const string ShotDir = @"C:\Assistant\data";
        private const string MatDir = "Assets/ThirdParty/HomeCottage/Materials";

        public static void Run()
        {
            Directory.CreateDirectory(ShotDir);
            Directory.CreateDirectory(MatDir);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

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

        private static void BuildSceneInternal()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Shader urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // 1. Procedural Skybox + Golden Winter Dusk Lighting
            var skyShader = Shader.Find("Skybox/Procedural");
            if (skyShader != null)
            {
                var skyMat = new Material(skyShader) { name = "Mat_HomeProceduralSky" };
                if (skyMat.HasProperty("_SunSize")) skyMat.SetFloat("_SunSize", 0.035f);
                if (skyMat.HasProperty("_AtmosphereThickness")) skyMat.SetFloat("_AtmosphereThickness", 1.15f);
                if (skyMat.HasProperty("_SkyTint")) skyMat.SetColor("_SkyTint", new Color(0.30f, 0.38f, 0.58f));
                if (skyMat.HasProperty("_GroundColor")) skyMat.SetColor("_GroundColor", new Color(0.68f, 0.48f, 0.38f));
                if (skyMat.HasProperty("_Exposure")) skyMat.SetFloat("_Exposure", 0.95f);
                string skyPath = $"{MatDir}/Mat_HomeProceduralSky.mat";
                if (AssetDatabase.LoadAssetAtPath<Material>(skyPath) != null) AssetDatabase.DeleteAsset(skyPath);
                AssetDatabase.CreateAsset(skyMat, skyPath);
                RenderSettings.skybox = skyMat;
            }

            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.72f, 0.48f);
            sun.intensity = 1.15f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(17f, -48f, 0f);

            var fillGo = new GameObject("CoolFillLight");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.55f, 0.70f, 0.95f);
            fill.intensity = 0.34f;
            fillGo.transform.rotation = Quaternion.Euler(48f, 138f, 0f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.44f, 0.50f, 0.70f);
            RenderSettings.ambientEquatorColor = new Color(0.42f, 0.36f, 0.38f);
            RenderSettings.ambientGroundColor = new Color(0.24f, 0.25f, 0.30f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.42f, 0.46f, 0.58f);
            RenderSettings.fogDensity = 0.0046f;

            // 2. Ground, Asphalt Avenue, Cross Street, Sidewalks, Driveways & Markings
            var envRoot = new GameObject("Neighborhood_Roads");
            BuildRoadsAndGround(envRoot.transform, urpLit);

            // 3. Home Wooden Cottage + Solid BoxColliders (NO 391 heavy MeshColliders -> fixes B-28 & car pass-through!)
            var cottagePrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/HomeCottage/WoodenCottage.fbx");
            if (cottagePrefab != null)
            {
                var cottage = (GameObject)PrefabUtility.InstantiatePrefab(cottagePrefab);
                cottage.name = "Home_WoodenCottage";
                ApplyCottagePbrMaterials(cottage, urpLit);
                NormalizeAndGround(cottage, targetHeight: 9.2f, targetPos: new Vector3(-2.5f, 0f, -4.5f));
                BuildCottageSolidColliders(cottage);
                LogBounds("Home_WoodenCottage", cottage);
            }
            else
            {
                Debug.LogError("[ORYON] WoodenCottage.fbx failed to load!");
            }

            // 4. Drivable & AI Vehicle Fleet (ALL aligned WheelSteerPivot -> WheelSpinPivot + Headlights + Enclosed Seats!)
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();

            var thunder = BuildCar(
                "Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                targetMaxSpan: 5.0f, pos: new Vector3(13.8f, 0f, 11.8f), yaw: 0f,
                canFly: true, driveSpeed: 24f, paintOverride: null, urpLit: urpLit,
                frontKeys: new[] { "wheels_left_1", "wheels_right_1" },
                rearKeys: new[] { "wheels_left_2", "wheels_right_2" },
                ignoreWheelKeys: new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);

            // Note: Falcon_GT500 (2.glb) raw Sketchfab GLB has displaced bone-offset wheel positions (flagged needs-blender-fix in ASSET_MANIFEST.md).
            // Use spotless SportsCar.glb painted metallic crimson here so every vehicle in Earth_Home has aligned wheels & grounded tires!
            var crimsonGt = BuildCar(
                "Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                targetMaxSpan: 4.55f, pos: new Vector3(-17.5f, 0f, 12.6f), yaw: 0f,
                canFly: false, driveSpeed: 30f, paintOverride: new Color(0.72f, 0.06f, 0.10f), urpLit: urpLit,
                frontKeys: new[] { "frontleftwheel", "frontrightwheel" },
                rearKeys: new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);

            var parkedSport = BuildCar(
                "Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_SportsCar_Blue", "Apex Coupe", fleetRoot.transform,
                targetMaxSpan: 4.45f, pos: new Vector3(23.8f, 0f, 12.8f), yaw: -22f,
                canFly: false, driveSpeed: 28f, paintOverride: new Color(0.10f, 0.34f, 0.78f), urpLit: urpLit,
                frontKeys: new[] { "frontleftwheel", "frontrightwheel" },
                rearKeys: new[] { "backwheels" });
            if (parkedSport != null) allCars.Add(parkedSport);

            var aiSuv = BuildCar(
                "Assets/ThirdParty/Vehicles/SUV.glb", "Vehicle_SUV_Traffic", "Cruiser SUV", fleetRoot.transform,
                targetMaxSpan: 4.80f, pos: new Vector3(28f, 0f, 24.5f), yaw: -90f,
                canFly: false, driveSpeed: 22f, paintOverride: new Color(0.16f, 0.28f, 0.24f), urpLit: urpLit,
                frontKeys: new[] { "frontleftwheel", "frontrightwheel" },
                rearKeys: new[] { "backwheels" });
            if (aiSuv != null) allCars.Add(aiSuv);

            var aiSport = BuildCar(
                "Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_SportsCar_Traffic", "Metro GT", fleetRoot.transform,
                targetMaxSpan: 4.40f, pos: new Vector3(-28f, 0f, 29.5f), yaw: 90f,
                canFly: false, driveSpeed: 26f, paintOverride: new Color(0.86f, 0.44f, 0.08f), urpLit: urpLit,
                frontKeys: new[] { "frontleftwheel", "frontrightwheel" },
                rearKeys: new[] { "backwheels" });
            if (aiSport != null) allCars.Add(aiSport);

            // 5. Playable Raccoon Hero (with CharacterController!) + Robot / George / Leela Companions (neatly spaced!)
            GameObject? hero = PlaceCharacter("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(1.5f, 0f, 12.6f), 0f);
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f;
                cc.radius = 0.34f;
                cc.center = new Vector3(0f, 0.40f, 0f);
                cc.stepOffset = 0.25f;
            }
            GameObject? robot = PlaceCharacter("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-2.6f, 0f, 12.2f), 14f);
            GameObject? george = PlaceCharacter("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(4.5f, 0f, 12.2f), -12f);
            GameObject? leela = PlaceCharacter("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(7.2f, 0f, 11.8f), -22f);

            var compList = new List<CompanionFollower>();
            var offsets = new[] { new Vector3(-3.2f, 0f, -1.0f), new Vector3(2.9f, 0f, -1.0f), new Vector3(5.2f, 0f, -1.8f) };
            var compObjs = new[] { robot, george, leela };
            for (int i = 0; i < compObjs.Length; i++)
            {
                if (compObjs[i] == null) continue;
                var cf = compObjs[i]!.AddComponent<CompanionFollower>();
                cf.Leader = hero != null ? hero.transform : null;
                cf.FollowOffset = offsets[i];
                compList.Add(cf);
            }

            // Wire AI traffic yield target to Hero
            if (aiSuv != null)
            {
                var ai = aiSuv.gameObject.AddComponent<TrafficCarAI>();
                ai.CruiseSpeed = 9.0f;
                ai.YieldTarget = hero != null ? hero.transform : null;
                ai.Waypoints = new[] {
                    new Vector3(-76f, 0f, 24.5f),
                    new Vector3(-76f, 0f, 29.5f),
                    new Vector3(76f, 0f, 29.5f),
                    new Vector3(76f, 0f, 24.5f)
                };
            }
            if (aiSport != null)
            {
                var ai = aiSport.gameObject.AddComponent<TrafficCarAI>();
                ai.CruiseSpeed = 11.0f;
                ai.YieldTarget = hero != null ? hero.transform : null;
                ai.Waypoints = new[] {
                    new Vector3(76f, 0f, 29.5f),
                    new Vector3(76f, 0f, 24.5f),
                    new Vector3(-76f, 0f, 24.5f),
                    new Vector3(-76f, 0f, 29.5f)
                };
            }

            // 6. Streetlamps, Festive Christmas Tree, Porch Lantern, Patio & Cones
            var propsRoot = new GameObject("Neighborhood_Props");
            var streetLamps = new List<Light>();
            var festiveLamps = new List<Light>();
            BuildStreetlamps(propsRoot.transform, streetLamps, urpLit);
            BuildYardProps(propsRoot.transform, festiveLamps);

            // 7. Neighbor Buildings Across the Avenue & Flanks
            var cityRoot = new GameObject("Neighborhood_Buildings");
            BuildNeighborBuildings(cityRoot.transform);

            // 8. Trees, Bushes, Rocks & Wood Logs (dense framing around yard & town)
            var natureRoot = new GameObject("Neighborhood_Nature");
            BuildForestAndFoliage(natureRoot.transform);

            // 9. Living Pedestrians (sidewalks with Utility AI!) & Wildlife (Bruno the Dog, Deer, Fox)
            var lifeRoot = new GameObject("Neighborhood_Life");
            BuildLife(lifeRoot.transform, hero != null ? hero.transform : null);

            // 9b. Enterable Cozy Furnished Cottage Interior + Door Portals (Home Cottage, Neighbor House, Shop, Cafe)
            BuildFurnishedInteriorAndPortals(urpLit, festiveLamps);

            // 10. Camera + Backend Bridge + Input Controller + Day/Night + December Snow
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f;
            cam.farClipPlane = 1500f;
            cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var atmoDayNight = sysGo.AddComponent<DayNightAtmosphere>();
            atmoDayNight.SunLight = sun;
            atmoDayNight.FillLight = fill;
            atmoDayNight.StreetLamps = streetLamps.ToArray();
            atmoDayNight.FestiveLamps = festiveLamps.ToArray();
            atmoDayNight.Vehicles = allCars.ToArray();
            atmoDayNight.Apply(TimePreset.Day);

            var inputCtrl = sysGo.AddComponent<OryonInputController>();
            inputCtrl.Hero = hero != null ? hero.transform : null;
            inputCtrl.Thunder = thunder;
            inputCtrl.Vehicles = allCars.ToArray();
            inputCtrl.Companions = compList.ToArray();
            inputCtrl.Atmosphere = atmoDayNight;
            inputCtrl.MainCam = cam;
            inputCtrl.Bridge = bridge;

            var wind = sysGo.AddComponent<WindAndNatureSystem>();
            wind.BaseWind = 0.24f;
            var audioSys = sysGo.AddComponent<NatureAudioEngine>();
            audioSys.ListenerTarget = hero != null ? hero.transform : camGo.transform;
            var battery = sysGo.AddComponent<LaptopBatteryMonitor>();
            battery.Bridge = bridge;

            var snow = sysGo.AddComponent<DecemberAtmosphere>();
            snow.FollowTarget = hero != null ? hero.transform : camGo.transform;
            inputCtrl.Weather = snow;
            inputCtrl.Battery = battery;

            // Default gameplay view: frames Hero, crew, Cottage, Christmas tree, Husky & full Thunder!
            camGo.transform.position = new Vector3(4.5f, 4.2f, 26.4f);
            camGo.transform.LookAt(new Vector3(3.6f, 1.8f, 7.8f));

            // 11. Pink / missing material audit + Collider summary
            int pinkCount = 0;
            int totalRenderers = 0;
            foreach (var r in UnityEngine.Object.FindObjectsByType<Renderer>())
            {
                totalRenderers++;
                foreach (var m in r.sharedMaterials)
                {
                    if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name.Contains("Hidden/InternalError"))
                    {
                        pinkCount++;
                        Debug.LogWarning($"[ORYON] Missing/Error material on {r.name}");
                    }
                }
            }
            int meshColCount = UnityEngine.Object.FindObjectsByType<MeshCollider>().Length;
            Debug.Log($"[ORYON] Audit: renderers={totalRenderers}, missing_or_pink={pinkCount}, meshColliders={meshColCount}, cars={allCars.Count}, lamps={streetLamps.Count}");

            // 12. Save Scene & register all 4 built Earth scenes cleanly (Home=0, Puranadu=1, Camping=2, Meadow=3)
            EditorSceneManager.SaveScene(scene, ScenePath);
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();

            // 13. Warm-up render + 4 crisp GPU proof screenshots!
            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(36f, 22f, 46f), new Vector3(1f, 2.5f, 8f), Path.Combine(ShotDir, "unity_home_overview.png"));
            RenderShot(cam, new Vector3(4.5f, 4.2f, 26.4f), new Vector3(3.6f, 1.8f, 7.8f), Path.Combine(ShotDir, "unity_home_hero_thunder.png"));
            RenderShot(cam, new Vector3(-22.2f, 2.2f, 20.0f), new Vector3(-17.0f, 0.9f, 12.4f), Path.Combine(ShotDir, "unity_home_falcon_street.png"));
            RenderShot(cam, new Vector3(18.6f, 0.95f, 16.5f), new Vector3(13.8f, 0.85f, 11.8f), Path.Combine(ShotDir, "unity_home_thunder_wheels.png"));

            // Sidewalk pedestrian clearance proof shot (verifies pedestrians walk cleanly along concrete edge, clear of streetlights!)
            RenderShot(cam, new Vector3(-28.0f, 2.2f, 20.1f), new Vector3(-8.0f, 1.1f, 20.1f), Path.Combine(ShotDir, "unity_home_sidewalk_proof.png"));

            // Mid-stride Walk-cycle proof shot (samples Robot, Raccoon, George, Leela & Ped_Male mid-step!)
            SampleWalkPoseForShot(robot, 0.30f);
            SampleWalkPoseForShot(hero, 0.25f);
            SampleWalkPoseForShot(george, 0.35f);
            SampleWalkPoseForShot(leela, 0.20f);
            var pm = GameObject.Find("Ped_Male");
            SampleWalkPoseForShot(pm, 0.30f);
            RenderShot(cam, new Vector3(2.8f, 2.2f, 19.6f), new Vector3(2.4f, 0.9f, 12.2f), Path.Combine(ShotDir, "unity_home_walk_stride.png"));
            // Restore Idle poses before saving scene
            SampleIdlePose(robot);
            SampleIdlePose(hero);
            SampleIdlePose(george);
            SampleIdlePose(leela);
            SampleIdlePose(pm);

            // Furnished walk-in Home Cottage interior + Interactive Smart TV proof shot!
            RenderShot(cam, new Vector3(175.6f, 2.4f, 4.4f), new Vector3(180.0f, 1.25f, -3.6f), Path.Combine(ShotDir, "unity_home_interior.png"));

            // Restore gameplay cam
            camGo.transform.position = new Vector3(4.5f, 4.2f, 26.4f);
            camGo.transform.LookAt(new Vector3(3.6f, 1.8f, 7.8f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 3.5 living Earth_Home scene built & saved cleanly.");
        }

        private static void BuildRoadsAndGround(Transform parent, Shader urpLit)
        {
            // Lush sunlit emerald grass meadow (matches Wooden Cottage Garden House reference!)
            string grassPath = "Assets/ThirdParty/HomeCottage/Mat_GrassMeadow.png";
            var grassTex = BuildAndSaveMeadowTexture(grassPath);
            var meadowMat = new Material(urpLit) { name = "Mat_HomeGround", color = Color.white };
            if (grassTex != null)
            {
                meadowMat.SetTexture("_BaseMap", grassTex);
                meadowMat.SetTextureScale("_BaseMap", new Vector2(52f, 52f));
            }
            meadowMat.SetColor("_BaseColor", new Color(0.96f, 1.0f, 0.92f));
            meadowMat.SetFloat("_Metallic", 0f);
            meadowMat.SetFloat("_Smoothness", 0.08f);
            string gmPath = "Assets/ThirdParty/HomeCottage/Materials/Mat_HomeGround.mat";
            Directory.CreateDirectory("Assets/ThirdParty/HomeCottage/Materials");
            if (AssetDatabase.LoadAssetAtPath<Material>(gmPath) != null) AssetDatabase.DeleteAsset(gmPath);
            AssetDatabase.CreateAsset(meadowMat, gmPath);

            var asphaltMat = CreateSimpleMat(urpLit, "Mat_Asphalt", new Color(0.15f, 0.16f, 0.18f), 0.16f);
            var driveMat = CreateSimpleMat(urpLit, "Mat_Driveway", new Color(0.28f, 0.29f, 0.31f), 0.14f);
            var sidewalkMat = CreateSimpleMat(urpLit, "Mat_Sidewalk", new Color(0.66f, 0.65f, 0.61f), 0.10f);
            var yellowLineMat = CreateSimpleMat(urpLit, "Mat_YellowLine", new Color(0.92f, 0.72f, 0.12f), 0.20f);
            var whiteLineMat = CreateSimpleMat(urpLit, "Mat_WhiteLine", new Color(0.92f, 0.93f, 0.94f), 0.18f);
            var cobbleDark = CreateSimpleMat(urpLit, "Mat_CobbleDark", new Color(0.38f, 0.37f, 0.35f), 0.12f);
            var cobbleLight = CreateSimpleMat(urpLit, "Mat_CobbleLight", new Color(0.54f, 0.51f, 0.46f), 0.14f);

            var ground = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ground.name = "Home_Ground";
            ground.transform.SetParent(parent);
            ground.transform.position = new Vector3(0f, -0.25f, 0f);
            ground.transform.localScale = new Vector3(420f, 0.50f, 420f);
            ground.GetComponent<Renderer>().sharedMaterial = meadowMat;

            // Rolling emerald hills framing north, west, and east horizons (no flat orange void!)
            var hillMat = CreateSimpleMat(urpLit, "Mat_RollingHill", new Color(0.24f, 0.44f, 0.18f), 0.06f);
            var farHillMat = CreateSimpleMat(urpLit, "Mat_FarHill", new Color(0.28f, 0.46f, 0.28f), 0.05f);
            (Vector3 pos, Vector3 scale, Material mat)[] hills = {
                (new Vector3(-78f, -14f, -88f), new Vector3(130f, 52f, 82f), hillMat),
                (new Vector3( 12f, -16f, -104f), new Vector3(155f, 58f, 92f), farHillMat),
                (new Vector3( 96f, -15f, -84f), new Vector3(135f, 50f, 84f), hillMat),
                (new Vector3(-118f, -18f, -12f), new Vector3(92f, 46f, 150f), farHillMat),
                (new Vector3( 128f, -18f, -10f), new Vector3(94f, 44f, 150f), hillMat),
            };
            for (int h = 0; h < hills.Length; h++)
            {
                var hl = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                hl.name = $"Home_Hill_{h}";
                hl.transform.SetParent(parent);
                hl.transform.position = hills[h].pos;
                hl.transform.localScale = hills[h].scale;
                hl.GetComponent<Renderer>().sharedMaterial = hills[h].mat;
                // Replace oversized non-uniform SphereCollider with snug solid BoxCollider so cars NEVER enter hills or hit empty air!
                UnityEngine.Object.DestroyImmediate(hl.GetComponent<Collider>());
                var hbc = hl.AddComponent<BoxCollider>();
                hbc.size = new Vector3(0.84f, 0.90f, 0.80f);
            }

            void Strip(string name, Vector3 pos, Vector3 scale, Material mat, bool keepCollider = false)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube);
                g.name = name;
                g.transform.SetParent(parent);
                g.transform.position = pos;
                g.transform.localScale = scale;
                g.GetComponent<Renderer>().sharedMaterial = mat;
                if (!keepCollider) UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>());
            }

            // Main east-west avenue (Z=22..32) + side cross-street (X=33..43)
            Strip("Home_Road_Main", new Vector3(0f, -0.04f, 27f), new Vector3(200f, 0.10f, 10.2f), asphaltMat, false);
            Strip("Home_Road_Cross", new Vector3(38f, -0.038f, 2f), new Vector3(10.0f, 0.10f, 165f), asphaltMat, false);

            // Raised concrete sidewalks
            Strip("Home_Sidewalk_North", new Vector3(-2f, 0.01f, 20.6f), new Vector3(196f, 0.10f, 2.8f), sidewalkMat, false);
            Strip("Home_Sidewalk_South", new Vector3(-2f, 0.01f, 33.4f), new Vector3(196f, 0.10f, 2.8f), sidewalkMat, false);

            // Driveways for Thunder (right), Falcon GT500 (left), and SportsCar pad
            Strip("Home_Driveway_Thunder", new Vector3(13.8f, -0.03f, 12.6f), new Vector3(7.6f, 0.09f, 18.0f), driveMat, false);
            Strip("Home_Driveway_Falcon", new Vector3(-17.5f, -0.03f, 13.0f), new Vector3(7.4f, 0.09f, 17.5f), driveMat, false);
            Strip("Home_Driveway_Bay", new Vector3(23.8f, -0.03f, 13.5f), new Vector3(6.8f, 0.09f, 16.5f), driveMat, false);

            // Double yellow center lines
            Strip("Lane_Yellow_1", new Vector3(0f, 0.016f, 26.85f), new Vector3(186f, 0.01f, 0.14f), yellowLineMat, false);
            Strip("Lane_Yellow_2", new Vector3(0f, 0.016f, 27.15f), new Vector3(186f, 0.01f, 0.14f), yellowLineMat, false);

            // White crosswalk stripes in front of Home & intersection
            for (int i = -3; i <= 3; i++)
            {
                Strip($"Crosswalk_Home_{i}", new Vector3(i * 1.15f, 0.018f, 27f), new Vector3(0.55f, 0.01f, 8.8f), whiteLineMat, false);
                Strip($"Crosswalk_X_{i}", new Vector3(29.8f, 0.018f, 23.2f + (i + 3) * 1.25f), new Vector3(3.2f, 0.01f, 0.55f), whiteLineMat, false);
            }

            // Cobblestone garden walkway leading from north sidewalk (Z=19.2) straight through front gate to cottage porch!
            for (int row = 0; row < 15; row++)
            {
                float z = 18.6f - row * 1.15f;
                for (int col = -1; col <= 1; col++)
                {
                    float x = 2.6f + col * 0.92f + ((row % 2) * 0.10f);
                    var paverMat = ((row + col) % 2 == 0) ? cobbleDark : cobbleLight;
                    Strip($"Garden_Paver_{row}_{col}", new Vector3(x, 0.014f, z), new Vector3(0.80f, 0.025f, 0.92f), paverMat, false);
                }
            }

            // Blooming cottage flower garden beds hugging outer picket fence (clear of road, driveways, gate & Husky loop!)
            BuildCottageFlowerGarden(parent, urpLit);
        }

        private static void BuildCottageSolidColliders(GameObject cottage)
        {
            var colGroup = new GameObject("Colliders");
            colGroup.transform.SetParent(cottage.transform, true);

            // Measure overall bounds (includes picket fence) vs inner house core bounds
            var allRs = cottage.GetComponentsInChildren<Renderer>(true);
            Bounds total = allRs[0].bounds;
            for (int i = 1; i < allRs.Length; i++) total.Encapsulate(allRs[i].bounds);

            Bounds houseCore = new Bounds(total.center, Vector3.zero);
            bool initCore = false;
            foreach (var r in allRs)
            {
                string rn = r.name.ToLowerInvariant();
                if (rn.Contains("fench") || rn.Contains("fence") || rn.Contains("cube.098")) continue;
                if (!initCore) { houseCore = r.bounds; initCore = true; }
                else houseCore.Encapsulate(r.bounds);
            }

            void AddWorldBox(string name, Vector3 center, Vector3 size)
            {
                var boxGo = new GameObject(name);
                boxGo.transform.SetParent(colGroup.transform, true);
                boxGo.transform.position = center;
                var bc = boxGo.AddComponent<BoxCollider>();
                bc.size = size;
            }

            // Solid house body collider (zero passing through house!)
            if (initCore)
            {
                Vector3 cSize = new Vector3(houseCore.size.x * 0.86f, houseCore.size.y, houseCore.size.z * 0.86f);
                AddWorldBox("Col_House_Body", new Vector3(houseCore.center.x, cSize.y * 0.5f, houseCore.center.z), cSize);
            }

            // Perimeter solid picket fence walls (leaving open front gate around X=1..6!)
            float fH = 2.0f;
            float fT = 0.55f;
            AddWorldBox("Col_Fence_Back", new Vector3(total.center.x, fH * 0.5f, total.min.z + 0.3f), new Vector3(total.size.x, fH, fT));
            AddWorldBox("Col_Fence_Left", new Vector3(total.min.x + 0.3f, fH * 0.5f, total.center.z), new Vector3(fT, fH, total.size.z));
            AddWorldBox("Col_Fence_Right", new Vector3(total.max.x - 0.3f, fH * 0.5f, total.center.z), new Vector3(fT, fH, total.size.z));

            // Wide open front gate in front of cottage porch (effortless entry!)
            float gateMinX = total.center.x + 1.8f;
            float gateMaxX = total.center.x + 8.2f;
            float leftLen = Mathf.Max(1f, gateMinX - total.min.x);
            float rightLen = Mathf.Max(1f, total.max.x - gateMaxX);
            AddWorldBox("Col_Fence_FrontLeft", new Vector3(total.min.x + leftLen * 0.5f, fH * 0.5f, total.max.z - 0.3f), new Vector3(leftLen, fH, fT));
            AddWorldBox("Col_Fence_FrontRight", new Vector3(gateMaxX + rightLen * 0.5f, fH * 0.5f, total.max.z - 0.3f), new Vector3(rightLen, fH, fT));

            Debug.Log($"[ORYON] Cottage solid BoxColliders built: houseCore={houseCore.size:F2}m, fenceOuter={total.size:F2}m (0 MeshColliders)");
        }

        private static ThunderVehicleController? BuildCar(
            string assetPath, string goName, string displayName, Transform parent,
            float targetMaxSpan, Vector3 pos, float yaw, bool canFly, float driveSpeed,
            Color? paintOverride, Shader urpLit,
            string[] frontKeys, string[] rearKeys,
            string[]? ignoreWheelKeys = null, bool exactParentNodesOnly = false, bool reparentWheels = true)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (prefab == null)
            {
                Debug.LogError($"[ORYON] Vehicle failed to load: {assetPath}");
                return null;
            }

            var root = new GameObject(goName);
            root.transform.SetParent(parent, false);
            root.transform.position = Vector3.zero;
            root.transform.rotation = Quaternion.identity;

            var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            model.name = "Model";
            model.transform.SetParent(root.transform, false);

            // Paint override for untextured GLBs (Falcon GT500 / SportsCar / SUV)
            if (paintOverride.HasValue)
                StyleVehicleMaterials(model, goName, paintOverride.Value, urpLit);

            // Remove giant studio ground backdrop Plane embedded inside 2.glb (1140m x 1140m!)
            foreach (var r in model.GetComponentsInChildren<MeshRenderer>(true).ToList())
            {
                if (r.name.Equals("Plane", StringComparison.OrdinalIgnoreCase) && r.bounds.size.magnitude > 50f)
                {
                    Debug.Log($"[ORYON] Stripped huge backdrop mesh '{r.name}' ({r.bounds.size:F1}m) from {goName}");
                    UnityEngine.Object.DestroyImmediate(r.gameObject);
                }
            }

            // Scale model uniformly so max horizontal/vertical span matches targetMaxSpan
            var rawB = CalcBounds(model);
            float maxS = Mathf.Max(rawB.size.x, Mathf.Max(rawB.size.y, rawB.size.z));
            if (maxS > 0.001f) model.transform.localScale *= (targetMaxSpan / maxS);

            // Re-center horizontally around root origin & ground bottom to y=0
            var scaledB = CalcBounds(model);
            model.transform.position += new Vector3(-scaledB.center.x, -scaledB.min.y, -scaledB.center.z);

            // Locate wheel nodes BEFORE yaw rotation so vehicle-aligned pivots use exact root X=right, Y=up, Z=forward!
            var frontNodes = FindWheelNodes(model, frontKeys, ignoreWheelKeys, exactParentNodesOnly);
            var rearNodes = FindWheelNodes(model, rearKeys, ignoreWheelKeys, exactParentNodesOnly);

            // Ground strictly from lowest tire renderer if wheels found!
            var wheelNodesAll = frontNodes.Concat(rearNodes).ToList();
            if (wheelNodesAll.Count > 0)
            {
                float lowestTireY = float.MaxValue;
                foreach (var wn in wheelNodesAll)
                {
                    var wb = CalcBounds(wn.gameObject);
                    lowestTireY = Mathf.Min(lowestTireY, wb.min.y);
                }
                if (lowestTireY < 100f)
                    model.transform.position += new Vector3(0f, -lowestTireY, 0f);
            }

            // Build vehicle-aligned WheelSteerPivot -> WheelSpinPivot wrappers (skip reparenting for nested Sketchfab bone rigs like Falcon_GT500)
            var frontSteers = new List<Transform>();
            var frontSpins = new List<Transform>();
            var frontRadii = new List<float>();
            var rearSpins = new List<Transform>();
            var rearRadii = new List<float>();
            if (reparentWheels)
            {
                foreach (var wn in frontNodes)
                {
                    var (st, sp, rad) = WrapWheelPivot(root.transform, wn, isFront: true);
                    frontSteers.Add(st);
                    frontSpins.Add(sp);
                    frontRadii.Add(rad);
                }
                foreach (var wn in rearNodes)
                {
                    var (_, sp, rad) = WrapWheelPivot(root.transform, wn, isFront: false);
                    rearSpins.Add(sp);
                    rearRadii.Add(rad);
                }
            }

            var finalB = CalcBounds(root);
            // Solid BoxCollider + Kinematic Rigidbody (continuous collision queries against cars & walls)
            var bc = root.AddComponent<BoxCollider>();
            bc.center = root.transform.InverseTransformPoint(finalB.center);
            bc.size = new Vector3(finalB.size.x * 0.96f, finalB.size.y * 0.92f, finalB.size.z * 0.96f);
            var rb = root.AddComponent<Rigidbody>();
            rb.useGravity = false;
            rb.isKinematic = true;
            rb.interpolation = RigidbodyInterpolation.Interpolate;
            rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            rb.constraints = RigidbodyConstraints.FreezeRotationX | RigidbodyConstraints.FreezeRotationZ;

            var ctrl = root.AddComponent<ThunderVehicleController>();
            ctrl.DisplayName = displayName;
            ctrl.CanFly = canFly;
            ctrl.DriveSpeed = driveSpeed;
            ctrl.HideRidersInsideCabin = true;
            ctrl.RiderSeatScale = 0.42f;
            ctrl.FrontSteerPivots = frontSteers.ToArray();
            ctrl.FrontSpinPivots = frontSpins.ToArray();
            ctrl.RearSpinPivots = rearSpins.ToArray();
            ctrl.FrontWheelRadii = frontRadii.ToArray();
            ctrl.RearWheelRadii = rearRadii.ToArray();
            ctrl.FrontWheels = frontSpins.ToArray();
            ctrl.RearWheels = rearSpins.ToArray();

            // Enclosed interior cabin Seat_0..3 strictly below roof height!
            float seatY = Mathf.Clamp(finalB.min.y + finalB.size.y * 0.36f, 0.42f, finalB.max.y - 0.85f);
            Vector3[] seatLocal = {
                new Vector3(-0.36f, seatY,  0.18f),
                new Vector3( 0.36f, seatY,  0.18f),
                new Vector3(-0.36f, seatY, -0.58f),
                new Vector3( 0.36f, seatY, -0.58f),
            };
            ctrl.SeatAnchors = new Transform[seatLocal.Length];
            for (int i = 0; i < seatLocal.Length; i++)
            {
                var s = new GameObject($"Seat_{i}");
                s.transform.SetParent(root.transform, false);
                s.transform.localPosition = seatLocal[i];
                ctrl.SeatAnchors[i] = s.transform;
            }

            // Visible twin SpotLight Headlights + emissive front lenses + red rear brake/taillights
            AttachCarLights(root.transform, finalB, ctrl, urpLit);

            // Final world placement & yaw
            root.transform.position = pos;
            root.transform.rotation = Quaternion.Euler(0f, yaw, 0f);

            // Verify lowest tire contact after placement
            float checkMinY = finalB.min.y;
            var allR = root.GetComponentsInChildren<Renderer>(true).Where(r => r.name.ToLowerInvariant().Contains("wheel") || r.name.ToLowerInvariant().Contains("tire") || r.name.ToLowerInvariant().Contains("whel")).ToList();
            if (allR.Count > 0) checkMinY = allR.Min(r => r.bounds.min.y);
            Debug.Log($"[ORYON] {goName}: size={finalB.size:F2}m tireMinY={checkMinY:F3} front={frontSpins.Count} rear={rearSpins.Count} seatY={seatY:F2} roofY={finalB.max.y:F2} headlights={ctrl.Headlights.Length}");
            return ctrl;
        }

        private static List<Transform> FindWheelNodes(GameObject model, string[] keys, string[]? ignoreKeys, bool exactParentOnly)
        {
            var found = new List<Transform>();
            foreach (var t in model.GetComponentsInChildren<Transform>(true))
            {
                string ln = t.name.ToLowerInvariant();
                if (ignoreKeys != null && ignoreKeys.Any(k => ln.Contains(k))) continue;
                bool match = exactParentOnly
                    ? keys.Any(k => ln == k)
                    : keys.Any(k => ln.Contains(k));
                if (!match) continue;
                // Avoid double-picking child mesh pieces if parent already matched
                if (found.Any(p => t.IsChildOf(p))) continue;
                found.Add(t);
            }
            return found;
        }

        private static (Transform steerPivot, Transform spinPivot, float radius) WrapWheelPivot(Transform carRoot, Transform wheelNode, bool isFront)
        {
            var wb = CalcBounds(wheelNode.gameObject);
            Vector3 center = wb.center;
            float radius = Mathf.Max(0.20f, wb.extents.y);

            var steerGo = new GameObject($"{wheelNode.name}_SteerPivot");
            steerGo.transform.SetParent(carRoot, false);
            steerGo.transform.position = center;
            steerGo.transform.rotation = carRoot.rotation; // Guaranteed vehicle-aligned X=axle, Y=steer, Z=forward!

            var spinGo = new GameObject($"{wheelNode.name}_SpinPivot");
            spinGo.transform.SetParent(steerGo.transform, false);
            spinGo.transform.localPosition = Vector3.zero;
            spinGo.transform.localRotation = Quaternion.identity;

            wheelNode.SetParent(spinGo.transform, true);
            return (steerGo.transform, spinGo.transform, radius);
        }

        private static void AttachCarLights(Transform root, Bounds b, ThunderVehicleController ctrl, Shader urpLit)
        {
            bool isThunder = root.name.Contains("Thunder");
            float frontZ = b.max.z - (isThunder ? 0.14f : 0.08f);
            float rearZ = b.min.z + (isThunder ? 0.10f : 0.06f);
            float hlY = b.min.y + b.size.y * (isThunder ? 0.37f : 0.42f);
            float tlY = b.min.y + b.size.y * (isThunder ? 0.38f : 0.46f);
            float sideX = b.extents.x * (isThunder ? 0.56f : 0.68f);

            var hlMat = CreateEmissiveMat(urpLit, $"{root.name}_HeadlightLens", new Color(1.0f, 0.92f, 0.68f), new Color(3.8f, 3.0f, 1.8f));
            var tlMat = CreateEmissiveMat(urpLit, $"{root.name}_TaillightLens", new Color(0.90f, 0.08f, 0.05f), new Color(2.4f, 0.08f, 0.05f));

            var hlLights = new List<Light>();
            var hlLenses = new List<Renderer>();
            var tlLights = new List<Light>();
            var tlLenses = new List<Renderer>();

            for (int side = -1; side <= 1; side += 2)
            {
                if (isThunder)
                {
                    // Thunder lacks separate GLB emissive headlight/taillight materials -> place recessed flush lenses
                    var lens = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                    lens.name = side < 0 ? "Headlight_Lens_L" : "Headlight_Lens_R";
                    UnityEngine.Object.DestroyImmediate(lens.GetComponent<Collider>());
                    lens.transform.SetParent(root, false);
                    lens.transform.localPosition = new Vector3(side * sideX, hlY, frontZ);
                    lens.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
                    lens.transform.localScale = new Vector3(0.15f, 0.025f, 0.15f);
                    var lr = lens.GetComponent<Renderer>();
                    lr.sharedMaterial = hlMat;
                    hlLenses.Add(lr);

                    var tail = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    tail.name = side < 0 ? "Taillight_Lens_L" : "Taillight_Lens_R";
                    UnityEngine.Object.DestroyImmediate(tail.GetComponent<Collider>());
                    tail.transform.SetParent(root, false);
                    tail.transform.localPosition = new Vector3(side * sideX, tlY, rearZ);
                    tail.transform.localScale = new Vector3(0.28f, 0.10f, 0.04f);
                    var tr = tail.GetComponent<Renderer>();
                    tr.sharedMaterial = tlMat;
                    tlLenses.Add(tr);
                }

                // Front real SpotLight beam illuminating snowy driveway & road ahead (ALL cars)
                var sGo = new GameObject(side < 0 ? "Headlight_Spot_L" : "Headlight_Spot_R");
                sGo.transform.SetParent(root, false);
                sGo.transform.localPosition = new Vector3(side * (isThunder ? sideX : b.extents.x * 0.54f), hlY, b.max.z - (isThunder ? -0.12f : 0.16f));
                sGo.transform.localRotation = Quaternion.Euler(14f, side * 1.5f, 0f);
                var sp = sGo.AddComponent<Light>();
                sp.type = LightType.Spot;
                sp.color = new Color(1.0f, 0.90f, 0.70f);
                sp.intensity = 22f;
                sp.range = 34f;
                sp.spotAngle = 60f;
                sp.innerSpotAngle = 30f;
                sp.shadows = LightShadows.None;
                hlLights.Add(sp);
            }

            // Subtle rear red glow light
            var tgGo = new GameObject("Taillight_Glow");
            tgGo.transform.SetParent(root, false);
            tgGo.transform.localPosition = new Vector3(0f, tlY, rearZ - 0.35f);
            var tgl = tgGo.AddComponent<Light>();
            tgl.type = LightType.Point;
            tgl.color = new Color(1.0f, 0.12f, 0.08f);
            tgl.intensity = 1.2f;
            tgl.range = 6f;
            tlLights.Add(tgl);

            ctrl.Headlights = hlLights.ToArray();
            ctrl.HeadlightLenses = hlLenses.ToArray();
            ctrl.TaillightLenses = tlLenses.ToArray();
            ctrl.TaillightGlows = tlLights.ToArray();
        }

        private static void StyleVehicleMaterials(GameObject model, string tag, Color bodyPaint, Shader urpLit)
        {
            var paintMat = CreateSimpleMat(urpLit, $"{tag}_Paint", bodyPaint, 0.88f, 0.72f);
            var tireMat = CreateSimpleMat(urpLit, $"{tag}_Tire", new Color(0.08f, 0.08f, 0.09f), 0.14f, 0.0f);
            var rimMat = CreateSimpleMat(urpLit, $"{tag}_Rim", new Color(0.75f, 0.77f, 0.80f), 0.85f, 0.90f);
            var glassMat = CreateSimpleMat(urpLit, $"{tag}_Glass", new Color(0.08f, 0.13f, 0.20f), 0.95f, 0.25f);
            var blackMat = CreateSimpleMat(urpLit, $"{tag}_Trim", new Color(0.07f, 0.07f, 0.08f), 0.35f, 0.20f);
            var leatherMat = CreateSimpleMat(urpLit, $"{tag}_Interior", new Color(0.18f, 0.12f, 0.10f), 0.28f, 0.0f);
            var hlMat = CreateEmissiveMat(urpLit, $"{tag}_GLB_HL", new Color(1.0f, 0.94f, 0.72f), new Color(2.4f, 2.0f, 1.2f));
            var tlMat = CreateEmissiveMat(urpLit, $"{tag}_GLB_TL", new Color(0.90f, 0.08f, 0.05f), new Color(2.0f, 0.08f, 0.05f));

            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    var cur = mats[i];
                    if (cur == null) continue;
                    // Check _BaseMap only if shader actually defines it (avoids glTFast ShaderGraph spam!)
                    if (cur.HasProperty("_BaseMap") && cur.GetTexture("_BaseMap") != null) continue;
                    if (cur.HasProperty("baseColorTexture") && cur.GetTexture("baseColorTexture") != null) continue;

                    string mn = cur.name.ToLowerInvariant();
                    string rn = r.name.ToLowerInvariant();
                    if (mn.Contains("tire") || mn.StartsWith("black") || rn.Contains("tire")) { mats[i] = tireMat; changed = true; }
                    else if (mn.Contains("headlight")) { mats[i] = hlMat; changed = true; }
                    else if (mn.Contains("taillight") || mn.Contains("rearlight")) { mats[i] = tlMat; changed = true; }
                    else if (mn.Contains("window") || mn.Contains("glass") || rn.Contains("glass") || rn.Contains("windshield") || rn.Contains("backlight")) { mats[i] = glassMat; changed = true; }
                    else if (mn.Contains("leather") || mn.Contains("interior") || mn.Contains("seat")) { mats[i] = leatherMat; changed = true; }
                    else if (mn.Contains("glossblack") || mn.Contains("trim") || mn.Contains("grille") || mn.Contains("plate")) { mats[i] = blackMat; changed = true; }
                    else if (mn.Contains("white") || mn.Contains("carpaint") || mn.Contains("body") || mn.Contains("paint") || mn.Contains("main")) { mats[i] = paintMat; changed = true; }
                    else if (mn.Contains("grey") || mn.Contains("gray") || mn.Contains("brake") || mn.Contains("metal") || mn.Contains("chrome") || mn.Contains("lambert")) { mats[i] = rimMat; changed = true; }
                }
                if (changed) r.sharedMaterials = mats;
            }
        }

        private static void BuildStreetlamps(Transform parent, List<Light> lampLights, Shader urpLit)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Props/Streetlight.glb");
            var lampGlassMat = CreateEmissiveMat(urpLit, "Mat_StreetLampGlass", new Color(1.0f, 0.88f, 0.58f), new Color(3.4f, 2.5f, 1.1f));
            // Streetlights placed cleanly on the road curb edge (Z=21.75 north, Z=32.25 south), NEVER blocking sidewalk walking lane!
            float[] xs = { -66f, -44f, -22f, 0f, 22f, 48f, 70f };
            for (int i = 0; i < xs.Length; i++)
            {
                Vector3 p = new Vector3(xs[i], 0.06f, 21.75f);
                GameObject go;
                if (prefab != null)
                {
                    go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                    go.name = $"Streetlight_{i}";
                    go.transform.SetParent(parent, false);
                    NormalizeAndGround(go, targetHeight: 7.4f, targetPos: p);
                    // Glow the built-in lantern glass material (zero oversized floating spheres!)
                    foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                    {
                        var ms = r.sharedMaterials;
                        for (int mi = 0; mi < ms.Length; mi++)
                        {
                            string mn = ms[mi] != null ? ms[mi].name.ToLowerInvariant() : "";
                            if (mn.Contains("light") || mn.Contains("yellow") || mn.Contains("glass") || mn.Contains("white"))
                                ms[mi] = lampGlassMat;
                        }
                        r.sharedMaterials = ms;
                    }
                    var bc = go.AddComponent<BoxCollider>();
                    bc.center = new Vector3(0f, 3.6f, 0f);
                    bc.size = new Vector3(0.45f, 7.2f, 0.45f);
                }
                else
                {
                    go = new GameObject($"Streetlight_{i}");
                    go.transform.SetParent(parent, false);
                    go.transform.position = p;
                }

                // Warm sodium-amber PointLight pool right beneath the double lanterns (parented to parent, clean scale)
                var lGo = new GameObject($"StreetLightPool_{i}");
                lGo.transform.SetParent(parent, false);
                lGo.transform.position = p + new Vector3(0f, 6.2f, 1.4f);
                var l = lGo.AddComponent<Light>();
                l.type = LightType.Point;
                l.color = new Color(1.0f, 0.80f, 0.48f);
                l.intensity = 18f;
                l.range = 24f;
                l.shadows = LightShadows.None;
                lampLights.Add(l);
            }
        }

        private static void BuildYardProps(Transform parent, List<Light> festiveLamps)
        {
            // Christmas tree uses slim trunk CapsuleCollider (0.55m radius) so cars never hit invisible square branch corners!
            var xmas = PlaceStatic("Assets/ThirdParty/Props/ChristmasTree.glb", "Prop_ChristmasTree", parent, 5.8f, new Vector3(-7.6f, 0f, 10.6f), 15f, addBoxCollider: false);
            if (xmas != null)
            {
                var trunk = xmas.AddComponent<CapsuleCollider>();
                trunk.center = new Vector3(0f, 1.4f, 0f);
                trunk.radius = 0.55f;
                trunk.height = 3.0f;

                var lGo = new GameObject("ChristmasTree_WarmGlow");
                lGo.transform.SetParent(xmas.transform, true);
                lGo.transform.position = new Vector3(-7.6f, 2.9f, 11.4f);
                var l = lGo.AddComponent<Light>();
                l.type = LightType.Point;
                l.color = new Color(1.0f, 0.78f, 0.38f);
                l.intensity = 10f;
                l.range = 14f;
                festiveLamps.Add(l);
            }

            var lantern = PlaceStatic("Assets/ThirdParty/Props/Lantern.glb", "Prop_PorchLantern", parent, 0.85f, new Vector3(3.4f, 0f, 6.2f), 0f, addBoxCollider: false);
            if (lantern != null)
            {
                var pGo = new GameObject("Porch_WarmGlow");
                pGo.transform.SetParent(parent, false);
                pGo.transform.position = new Vector3(3.4f, 1.1f, 6.4f);
                var l = pGo.AddComponent<Light>();
                l.type = LightType.Point;
                l.color = new Color(1.0f, 0.72f, 0.36f);
                l.intensity = 7f;
                l.range = 12f;
                festiveLamps.Add(l);
            }

            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "Prop_PatioTable", parent, 0.85f, new Vector3(-11.4f, 0f, 7.8f), 0f, addBoxCollider: true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Prop_PatioChair_1", parent, 0.95f, new Vector3(-12.7f, 0f, 7.8f), 90f, addBoxCollider: true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Prop_PatioChair_2", parent, 0.95f, new Vector3(-10.1f, 0f, 7.8f), -90f, addBoxCollider: true);
            PlaceStatic("Assets/ThirdParty/Props/TrafficCone.glb", "Prop_Cone_1", parent, 0.72f, new Vector3(9.8f, 0f, 18.6f), 0f, addBoxCollider: false);
            PlaceStatic("Assets/ThirdParty/Props/TrafficCone.glb", "Prop_Cone_2", parent, 0.72f, new Vector3(17.8f, 0f, 18.6f), 0f, addBoxCollider: false);
        }

        private static void BuildNeighborBuildings(Transform parent)
        {
            PlaceStatic("Assets/ThirdParty/Buildings/House_Neighbor.glb", "Bldg_NeighborHouse", parent, 8.8f, new Vector3(-24f, 0f, 44f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/Shop_Small.glb", "Bldg_CornerShop", parent, 9.2f, new Vector3(-4f, 0f, 46f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/Cafe_Small.glb", "Bldg_Cafe", parent, 8.6f, new Vector3(16f, 0f, 44f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/TownBuilding.glb", "Bldg_TownEast", parent, 11.5f, new Vector3(54f, 0f, 46f), -90f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/BigBuilding.glb", "Bldg_ApartmentWest", parent, 14.5f, new Vector3(-52f, 0f, 48f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/Barn.glb", "Bldg_RedBarn", parent, 10.5f, new Vector3(-46f, 0f, -14f), 25f, true);
            PlaceStatic("Assets/ThirdParty/Buildings/Windmill.glb", "Bldg_Windmill", parent, 16.5f, new Vector3(52f, 0f, -18f), -35f, true);
        }

        private static void BuildForestAndFoliage(Transform parent)
        {
            // Replaced ALL cartoon Quaternius blob trees/bushes/rocks with REAL D:\3d Tree+1, Pine, RockTree & Megascans!
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
            var rng = new System.Random(20261227);
            Vector3[] ring = {
                new(-34,0,-24), new(-24,0,-26), new(-14,0,-24), new(-2,0,-26), new(10,0,-25), new(22,0,-24),
                new(-42,0,-2), new(-34,0,6), new(-32,0,-10), new(-28,0,12),
                new(28,0,-6), new(28,0,4), new(48,0,-4), new(50,0,12), new(58,0,4),
                new(-66,0,12), new(-62,0,38), new(-36,0,44), new(-14,0,62), new(8,0,62), new(28,0,58),
                new(66,0,38), new(70,0,16), new(64,0,-12), new(48,0,-34), new(20,0,-38), new(-12,0,-40),
                new(-38,0,-36), new(-62,0,-28), new(-68,0,-6), new(6,0,-36), new(-18,0,-32),
            };
            for (int i = 0; i < ring.Length; i++)
            {
                bool isPine = (i % 3 == 0);
                float h = isPine ? (12.5f + (float)rng.NextDouble() * 7.5f) : (9.0f + (float)rng.NextDouble() * 6.0f);
                RealisticNatureHelper.PlaceRealTree(parent, $"Tree_{i}", isPine, h, ring[i], (float)rng.NextDouble() * 360f, addTrunkCollider: true);
            }

            Vector3[] saplings = {
                new(-14.5f,0,10.5f), new(-12.5f,0,15.5f), new(-5.0f,0,15.5f),
                new(8.2f,0,14.8f), new(18.6f,0,10.0f), new(27.5f,0,15.0f),
                new(-21.5f,0,36.5f), new(4.0f,0,36.5f), new(22.0f,0,36.5f)
            };
            for (int i = 0; i < saplings.Length; i++)
                RealisticNatureHelper.PlaceRealTree(parent, $"Bush_{i}", false, 2.8f + (i % 3) * 0.6f, saplings[i], i * 47f, addTrunkCollider: false);

            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsBankPath, "Nature_Rocks_West", parent, 1.8f, new Vector3(-27.0f, -0.15f, 2.0f), 20f, true, new Color(1.25f, 1.32f, 1.12f), 76f);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.RockTreePath, "Nature_Rocks_East", parent, 5.4f, new Vector3(26.5f, -0.10f, -10.5f), 110f, true);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsLogPath, "Nature_WoodLog", parent, 0.72f, new Vector3(-22.0f, 0f, -2.0f), 35f, true, new Color(1.22f, 1.25f, 1.08f));
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsStumpPath, "Nature_Stump", parent, 0.92f, new Vector3(21.5f, 0f, -6.5f), 15f, true);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MushroomPath, "Home_Mushrooms", parent, 0.42f, new Vector3(-21.2f, 0f, -1.2f), 40f, false);

            // Real curved alpha-cutout grass clumps along garden-sidewalk edge
            var grassCutMat = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_GrassClumpCutout", RealisticNatureHelper.GrassTexPath, 0.34f);
            float[] grassXs = { -14.2f, -10.4f, -3.6f, 0.2f, 5.2f, 8.6f, 18.8f, -18.5f, 25.0f };
            for (int i = 0; i < grassXs.Length; i++)
                RealisticNatureHelper.SpawnGrassClump(parent, $"Grass_Border_{i}", new Vector3(grassXs[i], 0f, 18.7f), 1.15f, 0.65f, grassCutMat, i * 53f);

            // Extra real D:\3d fleet vehicles parked cleanly on neighbor aprons (100% clear of main avenue lanes!)
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", parent, 4.15f, new Vector3(26.5f, 0f, 40.5f), -90f, new Color(0.28f, 0.64f, 0.88f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "ShowCar_Sedan", parent, 4.65f, new Vector3(-34.5f, 0f, 40.5f), 90f, new Color(0.14f, 0.46f, 0.30f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetCoupePath, "ShowCar_Coupe", parent, 4.55f, new Vector3(6.5f, 0f, 40.5f), -90f, new Color(0.16f, 0.22f, 0.48f), urpLit);
        }

        private static void BuildLife(Transform parent, Transform? hero)
        {
            void AddSmartNpc(string path, string goName, string displayName, NpcArchetype arch, float h, Vector3[] wps, float walkSpd, float jogSpd, float minPause, float maxPause)
            {
                var go = PlaceCharacter(path, goName, h, wps[0], 0f);
                if (go == null) return;
                go.transform.SetParent(parent, true);
                if (wps.Length > 1)
                {
                    Vector3 d = wps[1] - wps[0]; d.y = 0f;
                    if (d.sqrMagnitude > 0.01f) go.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up);
                }
                var ai = go.AddComponent<NpcBehaviorAI>();
                ai.NpcName = displayName;
                ai.Archetype = arch;
                ai.PlayerHero = hero;
                ai.Waypoints = wps;
                ai.WalkSpeed = walkSpd;
                ai.JogSpeed = jogSpd;
                ai.MinPauseSeconds = minPause;
                ai.MaxPauseSeconds = maxPause;
            }

            void AddWildlife(string path, string name, float h, Vector3[] wps, float speed, float strideSpeed)
            {
                var go = PlaceCharacter(path, name, h, wps[0], 0f);
                if (go == null) return;
                go.transform.SetParent(parent, true);
                if (wps.Length > 1)
                {
                    Vector3 d = wps[1] - wps[0]; d.y = 0f;
                    if (d.sqrMagnitude > 0.01f) go.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up);
                }
                var w = go.AddComponent<AmbientWalker>();
                w.Waypoints = wps;
                w.MoveSpeed = speed;
                w.NaturalStrideSpeed = strideSpeed;
                w.YieldForObstacles = false;
                w.WalkKeywords = new[] { "walk" };
                w.IdleKeywords = new[] { "idle", "eating" };
            }

            // 4 Distinct Utility-AI Personalities walking strictly on the CLEAR concrete sidewalk (y=0.06, >1.5m clear of streetlights!)
            AddSmartNpc("Assets/ThirdParty/NPCs/Ped_Male.glb", "Ped_Male", "Arjun", NpcArchetype.Commuter, 1.76f,
                new[] { new Vector3(-25f, 0.06f, 20.0f), new Vector3(26f, 0.06f, 20.0f) }, 1.38f, 2.75f, 1.2f, 2.5f);
            AddSmartNpc("Assets/ThirdParty/NPCs/Ped_Female.glb", "Ped_Female", "Maya", NpcArchetype.Stroller, 1.66f,
                new[] { new Vector3(24f, 0.06f, 33.9f), new Vector3(-30f, 0.06f, 33.9f) }, 1.12f, 2.40f, 2.2f, 4.5f);
            AddSmartNpc("Assets/ThirdParty/NPCs/Ped_Mike.glb", "Ped_Mike", "Mike", NpcArchetype.FriendlyNeighbor, 1.78f,
                new[] { new Vector3(-40f, 0.06f, 33.9f), new Vector3(-4f, 0.06f, 33.9f) }, 1.22f, 2.55f, 2.0f, 4.0f);
            AddSmartNpc("Assets/ThirdParty/NPCs/Ped_Stan.glb", "Ped_Stan", "Stan", NpcArchetype.Jogger, 1.74f,
                new[] { new Vector3(44f, 0.06f, 20.0f), new Vector3(8f, 0.06f, 20.0f) }, 1.45f, 2.95f, 1.0f, 2.2f);

            // Bruno the Husky: playful yard dog loop COMPLETELY CLEAR of Christmas tree skirt & presents (-7.6, 10.6, r=3.2m)!
            AddSmartNpc("Assets/ThirdParty/Animals/Husky.glb", "Animal_Husky", "Bruno", NpcArchetype.PlayfulDog, 0.72f,
                new[] { new Vector3(-1.8f, 0f, 15.6f), new Vector3(5.6f, 0f, 15.8f), new Vector3(6.2f, 0f, 10.2f), new Vector3(-1.2f, 0f, 10.6f) },
                1.32f, 2.65f, 1.8f, 3.8f);

            // Forest edge & garden REAL D:\3d wildlife with FULL Utility AI AnimalBrainAI + GrazingPatch + Boids Crows!
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
            var grassCutMat = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_GrassClumpCutout", RealisticNatureHelper.GrassTexPath, 0.34f);

            var grazeRoot = new GameObject("Home_GrazingPatches");
            grazeRoot.transform.SetParent(parent, false);
            RealisticNatureHelper.SpawnGrazingPatches(grazeRoot.transform, new[] {
                new Vector3(-30f, 0f, -16f), new Vector3(-24f, 0f, -19f), new Vector3(-35f, 0f, -9f),
                new Vector3(-8.2f, 0f, 14.5f), new Vector3(-6.2f, 0f, 16.4f),
                new Vector3(18.5f, 0f, 14.8f), new Vector3(21.0f, 0f, 16.4f),
                new Vector3(31f, 0f, -21f), new Vector3(38f, 0f, -26f), new Vector3(26f, 0f, -29f),
            }, grassCutMat);

            RealisticNatureHelper.SpawnBoidsFlock(parent, hero, new Vector3(0f, 13.5f, 6f), 26f, 7.5f, 20.0f, 8, new[] {
                new Vector3(-12.5f, 0.08f, 17.5f), new Vector3(-11.6f, 0.08f, 18.0f),
                new Vector3(19.5f, 0.08f, 17.6f),  new Vector3(20.4f, 0.08f, 18.1f),
            }, urpLit);

            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Deer.glb", "Animal_Deer", "Deer", parent, 1.45f, AnimalDiet.Herbivore,
                new[] { new Vector3(-31f, 0f, -16f), new Vector3(-22f, 0f, -20f), new Vector3(-36f, 0f, -8f) }, 1.6f, 3.9f, 1.6f, hero, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Fox.glb", "Animal_Fox", "Fox", parent, 0.56f, AnimalDiet.Predator,
                new[] { new Vector3(23f, 0f, -12f), new Vector3(17f, 0f, -18f), new Vector3(27f, 0f, -4f) }, 1.8f, 4.0f, 1.8f, hero);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_0", "Rabbit", parent, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-8.2f, 0f, 14.2f), new Vector3(-5.8f, 0f, 16.5f), new Vector3(-9.6f, 0f, 16.8f) }, 1.05f, 2.8f, 1.05f, hero, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_1", "Rabbit", parent, 0.38f, AnimalDiet.SmallForager,
                new[] { new Vector3(18.5f, 0f, 14.5f), new Vector3(21.2f, 0f, 16.5f), new Vector3(17.2f, 0f, 17.2f) }, 1.12f, 2.8f, 1.12f, hero, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.LionessPath, "Wild_Lioness_Forest", "Lioness", parent, 1.18f, AnimalDiet.Predator,
                new[] { new Vector3(-42f, 0f, -28f), new Vector3(-16f, 0f, -34f), new Vector3(6f, 0f, -32f) }, 1.65f, 4.6f, 1.65f, hero);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.StagPath, "Wild_Stag", "Stag", parent, 1.68f, AnimalDiet.Herbivore,
                new[] { new Vector3(32f, 0f, -20f), new Vector3(40f, 0f, -28f), new Vector3(24f, 0f, -30f) }, 1.50f, 3.8f, 1.50f, hero, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.CatPath, "Home_GardenCat", "Cat", parent, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-3.8f, 0f, 8.6f), new Vector3(-0.8f, 0f, 8.8f) }, 0.85f, 2.2f, 0.90f, hero);
        }

        private static void SampleWalkPoseForShot(GameObject? go, float t)
        {
            if (go == null) return;
            var anim = go.GetComponentInChildren<Animation>(true);
            if (anim == null) return;
            string? clipName = CompanionFollower.FindClip(anim, new[] { "walking", "walk" });
            if (string.IsNullOrEmpty(clipName) || anim[clipName] == null || anim[clipName].clip == null) return;
            anim[clipName].clip.SampleAnimation(anim.gameObject, t);
        }

        private static void SampleIdlePose(GameObject? go)
        {
            if (go == null) return;
            var anim = go.GetComponentInChildren<Animation>(true);
            if (anim == null) return;
            string? clipName = CompanionFollower.FindClip(anim, new[] { "idle", "standing" });
            if (string.IsNullOrEmpty(clipName) || anim[clipName] == null || anim[clipName].clip == null) return;
            anim[clipName].clip.SampleAnimation(anim.gameObject, 0.25f);
        }

        private static void BuildFurnishedInteriorAndPortals(Shader urpLit, List<Light> festiveLamps)
        {
            var root = new GameObject("Home_Interior_Room");
            Vector3 c = new Vector3(180f, 0f, 0f);
            root.transform.position = c;

            var floorMat = CreateSimpleMat(urpLit, "Mat_InteriorFloor", new Color(0.42f, 0.27f, 0.16f), 0.26f);
            var wallMat = CreateSimpleMat(urpLit, "Mat_InteriorWall", new Color(0.84f, 0.76f, 0.64f), 0.12f);
            var ceilingMat = CreateSimpleMat(urpLit, "Mat_InteriorCeiling", new Color(0.32f, 0.22f, 0.14f), 0.14f);
            var rugMat = CreateSimpleMat(urpLit, "Mat_InteriorRug", new Color(0.58f, 0.16f, 0.14f), 0.08f);
            var doorMat = CreateSimpleMat(urpLit, "Mat_InteriorDoor", new Color(0.30f, 0.18f, 0.10f), 0.24f);

            GameObject Box(string name, Vector3 localPos, Vector3 scale, Material mat, bool collider = true)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube);
                g.name = name;
                g.transform.SetParent(root.transform, false);
                g.transform.localPosition = localPos;
                g.transform.localScale = scale;
                g.GetComponent<Renderer>().sharedMaterial = mat;
                if (!collider) UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>());
                return g;
            }

            // Cozy 14m x 12m x 4.2m Cabin Room
            Box("Interior_Floor", new Vector3(0f, -0.08f, 0f), new Vector3(14f, 0.20f, 12f), floorMat);
            Box("Interior_Ceiling", new Vector3(0f, 4.25f, 0f), new Vector3(14f, 0.25f, 12f), ceilingMat);
            Box("Interior_Wall_North", new Vector3(0f, 2.1f, -6.0f), new Vector3(14f, 4.2f, 0.35f), wallMat);
            Box("Interior_Wall_South", new Vector3(0f, 2.1f, 6.0f), new Vector3(14f, 4.2f, 0.35f), wallMat);
            Box("Interior_Wall_West", new Vector3(-7.0f, 2.1f, 0f), new Vector3(0.35f, 4.2f, 12f), wallMat);
            Box("Interior_Wall_East", new Vector3(7.0f, 2.1f, 0f), new Vector3(0.35f, 4.2f, 12f), wallMat);
            Box("Interior_Rug", new Vector3(-1.5f, 0.03f, 0.5f), new Vector3(4.6f, 0.03f, 3.2f), rugMat, collider: false);
            Box("Interior_ExitDoor", new Vector3(0f, 1.35f, 5.78f), new Vector3(1.5f, 2.7f, 0.14f), doorMat, collider: false);

            // Real CC0 Furniture from D:\3d + Interactive Smart TV (press E to switch channels)!
            RealisticNatureHelper.AttachInteractiveTV(root.transform, new Vector3(-1.5f, 0.36f, -5.0f), c, 0f, urpLit, "Home");
            PlaceStatic("Assets/ThirdParty/Furniture/Sofa.glb", "Furn_Sofa", root.transform, 1.05f, c + new Vector3(-1.5f, 0.02f, 2.2f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "Furn_CoffeeTable", root.transform, 0.62f, c + new Vector3(-1.5f, 0.02f, 0.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/DoubleBed.glb", "Furn_DoubleBed", root.transform, 1.15f, c + new Vector3(3.8f, 0.02f, -3.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Bookcase.glb", "Furn_Bookcase", root.transform, 2.35f, c + new Vector3(-5.6f, 0.02f, -3.6f), 90f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Desk.glb", "Furn_Desk", root.transform, 0.90f, c + new Vector3(4.6f, 0.02f, 2.8f), -90f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Furn_DeskChair", root.transform, 0.96f, c + new Vector3(3.4f, 0.02f, 2.8f), 90f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "Furn_Plant_1", root.transform, 1.35f, c + new Vector3(-5.5f, 0.02f, 4.1f), 0f, false);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "Furn_Plant_2", root.transform, 1.15f, c + new Vector3(5.6f, 0.02f, -4.6f), 45f, false);

            // Cozy warm interior ceiling lights (always ON inside!)
            var l1Go = new GameObject("Interior_Light_Living");
            l1Go.transform.SetParent(root.transform, false);
            l1Go.transform.localPosition = new Vector3(-1.8f, 3.6f, 0f);
            var l1 = l1Go.AddComponent<Light>();
            l1.type = LightType.Point; l1.color = new Color(1.0f, 0.85f, 0.62f); l1.intensity = 18f; l1.range = 18f;

            var l2Go = new GameObject("Interior_Light_Bed");
            l2Go.transform.SetParent(root.transform, false);
            l2Go.transform.localPosition = new Vector3(3.5f, 3.4f, -1.5f);
            var l2 = l2Go.AddComponent<Light>();
            l2.type = LightType.Point; l2.color = new Color(1.0f, 0.80f, 0.56f); l2.intensity = 14f; l2.range = 16f;

            // Interactive Door Portals (press E to step inside/outside!)
            void AddPortal(string name, Vector3 pos, Vector3 dest, float destYaw, string label, bool isExit)
            {
                var pGo = new GameObject(name);
                pGo.transform.position = pos;
                var trig = pGo.AddComponent<SphereCollider>();
                trig.isTrigger = true;
                trig.radius = 2.8f;
                var portal = pGo.AddComponent<BuildingDoorPortal>();
                portal.Label = label;
                portal.PromptAction = isExit ? "exit" : "enter";
                portal.DestinationPosition = dest;
                portal.DestinationYaw = destYaw;
                portal.IsExitDoor = isExit;
                portal.InteractRadius = 3.4f;
            }

            Vector3 insideEntry = c + new Vector3(0f, 0.02f, 4.0f);
            // Visible warm golden porch welcome mat + generous InteractRadius=5.8m so pressing E always works!
            var matGo = GameObject.CreatePrimitive(PrimitiveType.Cube);
            matGo.name = "Home_Porch_WelcomeMat";
            UnityEngine.Object.DestroyImmediate(matGo.GetComponent<Collider>());
            matGo.transform.position = new Vector3(2.4f, 0.028f, 4.6f);
            matGo.transform.localScale = new Vector3(2.2f, 0.03f, 1.3f);
            matGo.GetComponent<Renderer>().sharedMaterial = CreateSimpleMat(urpLit, "Mat_WelcomeMat", new Color(0.84f, 0.58f, 0.24f), 0.14f);

            // Home Cottage (right behind wide open front gate at X=2.4, Z=4.6)
            AddPortal("Home_Door_Trigger_Enter", new Vector3(2.4f, 0.8f, 4.6f), insideEntry, 180f, "Home Cottage", false);
            var hPortal = GameObject.Find("Home_Door_Trigger_Enter")?.GetComponent<BuildingDoorPortal>();
            if (hPortal != null) hPortal.InteractRadius = 5.8f;
            AddPortal("Home_Door_Trigger_Exit", c + new Vector3(0f, 0.8f, 5.2f), new Vector3(2.4f, 0f, 7.6f), 0f, "Home Cottage", true);
            // Neighbor buildings also enterable!
            AddPortal("Neighbor_Door_Trigger", new Vector3(-24f, 0.8f, 38.6f), insideEntry, 180f, "Neighbor House", false);
            AddPortal("Shop_Door_Trigger", new Vector3(-4f, 0.8f, 40.6f), insideEntry, 180f, "Corner Shop", false);
            AddPortal("Cafe_Door_Trigger", new Vector3(16f, 0.8f, 38.8f), insideEntry, 180f, "Town Cafe", false);
        }

        private static GameObject? PlaceStatic(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, bool addBoxCollider)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) { Debug.LogWarning($"[ORYON] Optional prop missing: {path}"); return null; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            NormalizeAndGround(go, targetHeight: targetH, targetPos: pos);
            if (addBoxCollider)
            {
                var b = CalcBounds(go);
                var bc = go.AddComponent<BoxCollider>();
                bc.center = go.transform.InverseTransformPoint(b.center);
                Vector3 ls = go.transform.lossyScale;
                bc.size = new Vector3(
                    b.size.x / Mathf.Max(0.001f, Mathf.Abs(ls.x)),
                    b.size.y / Mathf.Max(0.001f, Mathf.Abs(ls.y)),
                    b.size.z / Mathf.Max(0.001f, Mathf.Abs(ls.z)));
            }
            return go;
        }

        private static GameObject? PlaceCharacter(string assetPath, string goName, float targetH, Vector3 pos, float yawDeg)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(assetPath);
            if (prefab == null)
            {
                Debug.LogError($"[ORYON] Character failed to load: {assetPath}");
                return null;
            }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = goName;
            go.transform.rotation = Quaternion.Euler(0f, yawDeg, 0f);

            var legacy = go.GetComponentInChildren<Animation>(true);
            if (legacy == null)
            {
                var clips = AssetDatabase.LoadAllAssetsAtPath(assetPath).OfType<AnimationClip>().ToList();
                if (clips.Count > 0)
                {
                    legacy = go.AddComponent<Animation>();
                    foreach (var c in clips)
                    {
                        c.legacy = true;
                        legacy.AddClip(c, c.name);
                    }
                }
            }
            string idleName = "(none)";
            if (legacy != null)
            {
                string? picked = CompanionFollower.FindClip(legacy, new[] { "idle", "standing" });
                if (!string.IsNullOrEmpty(picked))
                {
                    var st = legacy[picked];
                    if (st != null && st.clip != null)
                    {
                        st.clip.SampleAnimation(legacy.gameObject, 0.25f);
                        legacy.clip = st.clip;
                        legacy.playAutomatically = true;
                        legacy.wrapMode = WrapMode.Loop;
                        idleName = picked;
                    }
                }
                else
                {
                    idleName = $"(clips={legacy.GetClipCount()})";
                }
            }

            NormalizeAndGround(go, targetHeight: targetH, targetPos: pos);
            LogBounds(goName, go);
            Debug.Log($"[ORYON] {goName}: idleClip={idleName}");
            return go;
        }

        private static void ApplyCottagePbrMaterials(GameObject root, Shader urpLit)
        {
            string texDir = "Assets/ThirdParty/HomeCottage/Textures";
            var prefixes = new[] { "Wood_Railling", "Floor_Rock", "Base", "Door", "Fench", "Lamp", "Metal", "Rock", "Roof", "Window", "Wood" };
            var matCache = new Dictionary<string, Material>();
            foreach (var pref in prefixes)
            {
                string mPath = $"{MatDir}/Cottage_{pref}.mat";
                if (AssetDatabase.LoadAssetAtPath<Material>(mPath) != null)
                    AssetDatabase.DeleteAsset(mPath);

                var mat = new Material(urpLit) { name = $"Cottage_{pref}" };
                var alb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{texDir}/{pref}_BaseColor.jpg");
                string nrmPath = $"{texDir}/{pref}_Normal.jpg";
                if (alb != null) mat.SetTexture("_BaseMap", alb);
                // Match Ahmad's Wooden Cottage Garden House reference: bright weathered whitewashed planks,
                // crisp white picket fence, warm terracotta red-orange roof, honey cedar trim!
                Color tint = pref switch
                {
                    "Wood" => new Color(1.0f, 0.90f, 0.78f), // warm weathered honey-cedar window frames, door trim & rails
                    "Base" => new Color(1.0f, 0.99f, 0.97f),
                    "Fench" => new Color(1.0f, 1.0f, 1.0f),
                    "Roof" => new Color(1.14f, 0.76f, 0.52f),
                    "Wood_Railling" => new Color(0.95f, 0.78f, 0.56f),
                    "Door" => new Color(0.84f, 0.96f, 0.86f),
                    _ => Color.white
                };
                mat.SetColor("_BaseColor", tint);
                if (File.Exists(Path.Combine(Directory.GetCurrentDirectory(), nrmPath)))
                {
                    ConfigureNormalMap(nrmPath);
                    var nrm = AssetDatabase.LoadAssetAtPath<Texture2D>(nrmPath);
                    if (nrm != null)
                    {
                        mat.SetTexture("_BumpMap", nrm);
                        mat.SetFloat("_BumpScale", 0.65f);
                        mat.EnableKeyword("_NORMALMAP");
                    }
                }
                bool isMetal = pref == "Metal" || pref == "Lamp";
                bool isWindow = pref == "Window";
                mat.SetFloat("_Metallic", isMetal ? 0.72f : 0.0f);
                mat.SetFloat("_Smoothness", isWindow ? 0.80f : (isMetal ? 0.55f : (pref == "Door" ? 0.30f : 0.16f)));
                mat.SetFloat("_SmoothnessTextureChannel", 0f);
                if (isWindow)
                {
                    mat.EnableKeyword("_EMISSION");
                    mat.SetColor("_EmissionColor", new Color(0.95f, 0.72f, 0.36f) * 0.65f); // cozy warm glowing windows at dusk!
                }
                AssetDatabase.CreateAsset(mat, mPath);
                matCache[pref] = mat;
            }

            // Keep weathered Base whitewood walls bright & crisp while keeping window/door frames warm honey-cedar!
            var baseWallTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{texDir}/Base_BaseColor.jpg");
            if (baseWallTex != null && matCache.TryGetValue("Base", out var baseMat))
            {
                baseMat.SetTexture("_BaseMap", baseWallTex);
                baseMat.SetColor("_BaseColor", new Color(1.0f, 0.99f, 0.97f));
                EditorUtility.SetDirty(baseMat);
            }

            foreach (var r in root.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                {
                    string mName = (mats[i] != null ? mats[i].name : "").ToLowerInvariant();
                    string rName = r.name.ToLowerInvariant();
                    mats[i] = matCache[PickCottageKey(mName, rName)];
                }
                r.sharedMaterials = mats;
            }
        }

        private static string PickCottageKey(string mName, string rName)
        {
            if (mName.Contains("wood_railling") || mName.Contains("raill")) return "Wood_Railling";
            if (mName.Contains("floor_rock") || mName.Contains("floor")) return "Floor_Rock";
            if (mName.Contains("roof")) return "Roof";
            if (mName.Contains("door")) return "Door";
            if (mName.Contains("fench") || mName.Contains("fence")) return "Fench";
            if (mName.Contains("lamp")) return "Lamp";
            if (mName.Contains("metal") || mName.Contains("standardsurface2")) return "Metal";
            if (mName.Contains("window")) return "Window";
            if (mName.Contains("rock")) return "Rock";
            if (mName.Contains("base")) return "Base";
            if (mName.Contains("wood")) return "Wood";
            if (rName.Contains("roof")) return "Roof";
            if (rName.Contains("handle")) return "Metal";
            if (rName.Contains("door")) return "Door";
            if (rName.Contains("window")) return "Window";
            if (rName.Contains("fench") || rName.Contains("fence")) return "Fench";
            return "Wood";
        }

        private static void ConfigureNormalMap(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti != null && ti.textureType != TextureImporterType.NormalMap)
            {
                ti.textureType = TextureImporterType.NormalMap;
                ti.SaveAndReimport();
            }
        }

        private static Material CreateSimpleMat(Shader shader, string name, Color col, float smoothness, float metallic = 0.0f)
        {
            var m = new Material(shader) { name = name, color = col };
            m.SetColor("_BaseColor", col);
            m.SetFloat("_Metallic", metallic);
            m.SetFloat("_Smoothness", smoothness);
            string p = $"{MatDir}/{name}.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(p) != null) AssetDatabase.DeleteAsset(p);
            AssetDatabase.CreateAsset(m, p);
            return m;
        }

        private static Material CreateEmissiveMat(Shader shader, string name, Color col, Color emission)
        {
            var m = CreateSimpleMat(shader, name, col, 0.85f, 0.0f);
            m.EnableKeyword("_EMISSION");
            m.SetColor("_EmissionColor", emission);
            EditorUtility.SetDirty(m);
            return m;
        }

        private static Bounds CalcBounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length == 0) return new Bounds(go.transform.position, Vector3.one);
            var b = rs[0].bounds;
            for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
            return b;
        }

        private static void NormalizeAndGround(GameObject go, float targetHeight = 0f, float targetMaxSpan = 0f, Vector3 targetPos = default)
        {
            var b0 = CalcBounds(go);
            float scale = 1f;
            if (targetHeight > 0f && b0.size.y > 0.001f) scale = targetHeight / b0.size.y;
            else if (targetMaxSpan > 0f)
            {
                float maxS = Mathf.Max(b0.size.x, Mathf.Max(b0.size.y, b0.size.z));
                if (maxS > 0.001f) scale = targetMaxSpan / maxS;
            }
            go.transform.localScale *= scale;
            var b1 = CalcBounds(go);
            Vector3 shift = new Vector3(targetPos.x - b1.center.x, targetPos.y - b1.min.y, targetPos.z - b1.center.z);
            go.transform.position += shift;
        }

        private static void LogBounds(string label, GameObject go)
        {
            var b = CalcBounds(go);
            int tris = go.GetComponentsInChildren<MeshFilter>(true).Sum(mf => mf.sharedMesh != null ? mf.sharedMesh.triangles.Length / 3 : 0);
            tris += go.GetComponentsInChildren<SkinnedMeshRenderer>(true).Sum(s => s.sharedMesh != null ? s.sharedMesh.triangles.Length / 3 : 0);
            Debug.Log($"[ORYON] {label}: size={b.size:F2}m minY={b.min.y:F3} tris={tris}");
        }

        private static void WarmUpCamera(Camera cam)
        {
            var rt = new RenderTexture(640, 360, 24, RenderTextureFormat.ARGB32);
            var prev = cam.targetTexture;
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            cam.targetTexture = prev;
            UnityEngine.Object.DestroyImmediate(rt);
        }

        private static void RenderShot(Camera cam, Vector3 pos, Vector3 lookAt, string outPath)
        {
            const int W = 1280, H = 720;
            cam.transform.position = pos;
            cam.transform.LookAt(lookAt);
            var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32);
            var prevTarget = cam.targetTexture;
            var prevActive = RenderTexture.active;
            cam.targetTexture = rt;
            cam.Render();
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(W, H, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, W, H), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outPath, tex.EncodeToPNG());
            cam.targetTexture = prevTarget;
            RenderTexture.active = prevActive;
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(tex);
            Debug.Log($"[ORYON] Screenshot saved: {outPath} ({new FileInfo(outPath).Length} bytes)");
        }

        private static Texture2D? BuildAndSaveMeadowTexture(string assetPath)
        {
            const int S = 256;
            var tex = new Texture2D(S, S, TextureFormat.RGB24, false);
            var rng = new System.Random(2026);
            for (int y = 0; y < S; y++)
            {
                for (int x = 0; x < S; x++)
                {
                    float n1 = Mathf.PerlinNoise(x * 0.06f, y * 0.06f);
                    float n2 = Mathf.PerlinNoise(x * 0.22f + 13f, y * 0.22f + 7f);
                    float fine = (float)(rng.NextDouble() * 0.08 - 0.04);
                    float g = 0.34f + n1 * 0.14f + n2 * 0.08f + fine;
                    float r = 0.17f + n1 * 0.09f + fine * 0.6f;
                    float b = 0.08f + n2 * 0.04f;
                    tex.SetPixel(x, y, new Color(Mathf.Clamp01(r), Mathf.Clamp01(g), Mathf.Clamp01(b)));
                }
            }
            tex.Apply();
            File.WriteAllBytes(Path.Combine(Directory.GetCurrentDirectory(), assetPath), tex.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(assetPath, ImportAssetOptions.ForceSynchronousImport);
            var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
            if (ti != null)
            {
                ti.wrapMode = TextureWrapMode.Repeat;
                ti.maxTextureSize = 512;
                ti.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(assetPath);
        }

        private static void BuildCottageFlowerGarden(Transform parent, Shader urpLit)
        {
            var gRoot = new GameObject("Cottage_FlowerGarden");
            gRoot.transform.SetParent(parent, false);

            var leafMat = CreateSimpleMat(urpLit, "Mat_GardenLeaf", new Color(0.16f, 0.42f, 0.14f), 0.14f);
            Color[] petals = {
                new(0.68f, 0.34f, 0.86f), // lavender
                new(0.94f, 0.46f, 0.66f), // rose pink
                new(0.98f, 0.96f, 0.90f), // daisy white
                new(0.98f, 0.78f, 0.22f), // marigold gold
            };
            Material[] pMats = new Material[petals.Length];
            for (int i = 0; i < petals.Length; i++)
                pMats[i] = CreateSimpleMat(urpLit, $"Mat_Flower_{i}", petals[i], 0.22f);

            var rng = new System.Random(707);
            // Beds hugging both sides of cobblestone walkway & outer white picket fence (clear of gate, driveways, Husky loop!)
            Vector3[] beds = {
                new(0.4f, 0f, 5.8f), new(4.8f, 0f, 5.8f),
                new(0.4f, 0f, 7.6f), new(4.8f, 0f, 7.6f),
                new(-12.2f, 0f, 4.8f), new(-10.5f, 0f, 4.8f), new(-8.8f, 0f, 4.8f),
                new( 7.6f, 0f, 4.8f), new( 9.2f, 0f, 4.8f),
                new(-13.4f, 0f, -2.5f), new(-13.4f, 0f, -6.5f), new(9.8f, 0f, -4.5f),
                // Sidewalk border blooms clear of driveways & Husky!
                new(-11.8f, 0f, 18.2f), new(-9.2f, 0f, 18.2f), new(-5.4f, 0f, 18.2f),
                new( 6.8f, 0f, 18.2f), new( 8.6f, 0f, 18.2f),
            };
            for (int i = 0; i < beds.Length; i++)
            {
                Vector3 c = beds[i];
                for (int j = 0; j < 4; j++)
                {
                    float ox = ((float)rng.NextDouble() - 0.5f) * 1.15f;
                    float oz = ((float)rng.NextDouble() - 0.5f) * 0.95f;
                    var mound = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    mound.name = $"Garden_Shrub_{i}_{j}";
                    mound.transform.SetParent(gRoot.transform, false);
                    mound.transform.position = c + new Vector3(ox, 0.14f, oz);
                    float sc = 0.34f + (float)rng.NextDouble() * 0.24f;
                    mound.transform.localScale = new Vector3(sc * 1.3f, sc * 0.85f, sc * 1.2f);
                    mound.GetComponent<Renderer>().sharedMaterial = leafMat;
                    UnityEngine.Object.DestroyImmediate(mound.GetComponent<Collider>());

                    var bloom = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    bloom.name = $"Garden_Bloom_{i}_{j}";
                    bloom.transform.SetParent(gRoot.transform, false);
                    bloom.transform.position = c + new Vector3(ox + (float)(rng.NextDouble() - 0.5) * 0.18f, 0.32f + (float)rng.NextDouble() * 0.18f, oz + (float)(rng.NextDouble() - 0.5) * 0.18f);
                    bloom.transform.localScale = Vector3.one * (0.14f + (float)rng.NextDouble() * 0.10f);
                    bloom.GetComponent<Renderer>().sharedMaterial = pMats[(i + j) % pMats.Length];
                    UnityEngine.Object.DestroyImmediate(bloom.GetComponent<Collider>());
                }
            }

            // Dense REAL photorealistic forest framing the cottage & carpeting the lower hills!
            Vector3[] backForest = {
                new(-36f,0,-26f), new(-26f,0,-28f), new(-16f,0,-30f), new(-6f,0,-32f), new(6f,0,-30f),
                new(16f,0,-34f), new(26f,0,-32f), new(-32f,0,-44f), new(-18f,0,-46f), new(-4f,0,-48f),
                new(12f,0,-46f), new(28f,0,-44f), new(-44f,0,-12f), new(-42f,0,4f), new(-40f,0,14f),
                new(-52f,0,-34f), new(-44f,0,-46f), new(-28f,0,-56f), new(-10f,0,-58f), new(8f,0,-56f),
                new(22f,0,-52f), new(46f,0,-42f), new(54f,0,-32f), new(60f,0,-18f), new(62f,0,-2f),
                new(-56f,0,-22f), new(-60f,0,-4f), new(-58f,0,12f), new(-48f,0,18f), new(-18f,0,-18f),
                new(-10f,0,-20f), new(4f,0,-20f), new(14f,0,-22f), new(24f,0,-18f)
            };
            for (int i = 0; i < backForest.Length; i++)
            {
                bool isPine = (i % 3 == 0);
                float h = isPine ? (14.0f + (float)rng.NextDouble() * 8.0f) : (9.5f + (float)rng.NextDouble() * 6.5f);
                RealisticNatureHelper.PlaceRealTree(gRoot.transform, $"BgForestTree_{i}", isPine, h, backForest[i], (float)rng.NextDouble() * 360f, false);
            }
        }
    }
}
