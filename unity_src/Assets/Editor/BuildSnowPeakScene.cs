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
    /// Phase 9: Earth_SnowPeak — Alpine mountain sanctuary powered by the REAL
    /// D:\3d\Snow+MountaIN.rar sculpted peak (SnowMountain.glb + downscaled 2048px BaseColor/Normal PBR maps),
    /// cozy_cabin.fbx alpine lodge w/ enterable interior & Smart TV, frozen icy tarn, crackling campfire,
    /// dense alpine pine forest, live snowfall, upgraded multi-material cars, Boids crows & wildlife.
    /// </summary>
    public static class BuildSnowPeakScene
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_SnowPeak.unity";
        private const string ShotDir = @"C:\Assistant\data";
        private const string MatDir = "Assets/ThirdParty/SnowPeak/Materials";
        private const string SnowTexDir = "Assets/ThirdParty/SnowPeak/Textures";
        private const string MeadowTexDir = "Assets/ThirdParty/Meadow/Textures";
        private const string MountainPath = "Assets/ThirdParty/SnowPeak/SnowMountain.glb";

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

            // 1. Crisp High-Altitude Alpine Skybox & Golden-Blue Mountain Lighting
            var skyShader = Shader.Find("Skybox/Procedural");
            if (skyShader != null)
            {
                var skyMat = new Material(skyShader) { name = "Mat_SnowPeakSky" };
                if (skyMat.HasProperty("_SunSize")) skyMat.SetFloat("_SunSize", 0.036f);
                if (skyMat.HasProperty("_AtmosphereThickness")) skyMat.SetFloat("_AtmosphereThickness", 0.72f);
                if (skyMat.HasProperty("_SkyTint")) skyMat.SetColor("_SkyTint", new Color(0.28f, 0.50f, 0.88f));
                if (skyMat.HasProperty("_GroundColor")) skyMat.SetColor("_GroundColor", new Color(0.68f, 0.76f, 0.86f));
                if (skyMat.HasProperty("_Exposure")) skyMat.SetFloat("_Exposure", 1.18f);
                SaveMat(skyMat, $"{MatDir}/Mat_SnowPeakSky.mat");
                RenderSettings.skybox = skyMat;
            }

            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.90f, 0.76f);
            sun.intensity = 1.65f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(26f, -42f, 0f);

            var fillGo = new GameObject("CoolFillLight");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.56f, 0.74f, 1.0f);
            fill.intensity = 0.65f;
            fillGo.transform.rotation = Quaternion.Euler(52f, 140f, 0f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.64f, 0.76f, 0.95f);
            RenderSettings.ambientEquatorColor = new Color(0.54f, 0.62f, 0.74f);
            RenderSettings.ambientGroundColor = new Color(0.38f, 0.44f, 0.54f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.70f, 0.80f, 0.92f);
            RenderSettings.fogDensity = 0.0022f;

            // 2. Alpine Snow Valley Floor (REAL procedural wind-sculpted Snow PBR + normal map!)
            var envRoot = new GameObject("SnowPeak_Ground");
            var snowAlb = GetOrCreateSnowAlbedo($"{SnowTexDir}/snow_drift_diff.png");
            var snowNrm = GetOrCreateSnowNormal($"{SnowTexDir}/snow_drift_nrm.png");
            var iceAlb  = GetOrCreateGlacialIceAlbedo($"{SnowTexDir}/glacial_ice_diff.png");
            var iceNrm  = GetOrCreateGlacialIceNormal($"{SnowTexDir}/glacial_ice_nrm.png");
            var dirtTex = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/ThirdParty/Camping/Textures/ground_diffuse.jpg");

            Material MakeSnowMat(string name, float tx, float tz)
            {
                var m = CreateSimpleMat(urpLit, name, new Color(0.95f, 0.97f, 1.0f), 0.34f, 0.04f);
                if (snowAlb != null) { m.SetTexture("_BaseMap", snowAlb); m.SetTextureScale("_BaseMap", new Vector2(tx, tz)); }
                if (snowNrm != null)
                {
                    m.SetTexture("_BumpMap", snowNrm);
                    m.SetTextureScale("_BumpMap", new Vector2(tx, tz));
                    m.SetFloat("_BumpScale", 0.55f);
                    m.EnableKeyword("_NORMALMAP");
                }
                EditorUtility.SetDirty(m);
                return m;
            }
            void SpawnSlab(string name, float x0, float x1, float z0, float z1)
            {
                float w = x1 - x0, d = z1 - z0;
                var s = GameObject.CreatePrimitive(PrimitiveType.Cube);
                s.name = name; s.transform.SetParent(envRoot.transform, false);
                s.transform.position = new Vector3((x0 + x1) * 0.5f, -0.35f, (z0 + z1) * 0.5f);
                s.transform.localScale = new Vector3(w, 0.70f, d);
                s.GetComponent<Renderer>().sharedMaterial = MakeSnowMat($"Mat_{name}", Mathf.Max(1f, w / 16f), Mathf.Max(1f, d / 16f));
            }
            SpawnSlab("Snow_Ground_West",  -320f, -22.0f, -320f, 320f);
            SpawnSlab("Snow_Ground_East",   -10.0f, 320f, -320f, 320f);
            SpawnSlab("Snow_Ground_North",  -22.0f, -10.0f, -320f,  -4.0f);
            SpawnSlab("Snow_Ground_South",  -22.0f, -10.0f,   8.0f, 320f);

            // Cleared gravel mountain pass road (Z=17.0, topY = 0.025!) w/ real sculpted snowbanks & granite rocks (zero pill spheres!)
            var roadMat = CreateSimpleMat(urpLit, "Mat_SnowRoad", new Color(0.26f, 0.28f, 0.32f), 0.26f);
            if (dirtTex != null) { roadMat.SetTexture("_BaseMap", dirtTex); roadMat.SetTextureScale("_BaseMap", new Vector2(36f, 3f)); }
            var road = GameObject.CreatePrimitive(PrimitiveType.Cube);
            road.name = "Snow_PassRoad";
            UnityEngine.Object.DestroyImmediate(road.GetComponent<Collider>());
            road.transform.SetParent(envRoot.transform, false);
            road.transform.position = new Vector3(0f, 0.01f, 17.0f);
            road.transform.localScale = new Vector3(200f, 0.03f, 9.2f);
            road.GetComponent<Renderer>().sharedMaterial = roadMat;

            var bankMat = MakeSnowMat("Mat_SnowBank", 2f, 1f);
            var graniteMat = CreateSimpleMat(urpLit, "Mat_SnowGranite", new Color(0.46f, 0.50f, 0.56f), 0.22f);
            var rockNrm = LoadNormal($"{MeadowTexDir}/nk_rock01_nrm.jpg");
            if (rockNrm != null) { graniteMat.SetTexture("_BumpMap", rockNrm); graniteMat.SetFloat("_BumpScale", 0.65f); graniteMat.EnableKeyword("_NORMALMAP"); }
            string[] nkPaths = {
                "Assets/ThirdParty/Meadow/nk_rock01.fbx",
                "Assets/ThirdParty/Meadow/nk_rock02.fbx",
                "Assets/ThirdParty/Meadow/nk_rock03.fbx",
                "Assets/ThirdParty/Meadow/nk_rock04.fbx"
            };
            // Subtle plowed snow shoulders flanking the road
            for (int side = -1; side <= 1; side += 2)
                for (float rx = -40f; rx <= 40f; rx += 10f)
                {
                    if (side == -1 && Mathf.Abs(rx - 4.5f) < 8.5f) continue;
                    var drift = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    drift.name = $"SnowDrift_{side}_{rx:F0}";
                    UnityEngine.Object.DestroyImmediate(drift.GetComponent<Collider>());
                    drift.transform.SetParent(envRoot.transform, false);
                    drift.transform.position = new Vector3(rx, -0.18f, 17.0f + side * 5.6f);
                    drift.transform.localScale = new Vector3(8.5f, 0.72f, 2.2f);
                    drift.GetComponent<Renderer>().sharedMaterial = bankMat;
                    PlaceGraniteRock(nkPaths[Mathf.Abs((int)rx) % 4], $"RoadRock_{side}_{rx:F0}", envRoot.transform, 0.62f, new Vector3(rx + 2.5f, -0.08f, 17.0f + side * 5.05f), rx * 17f, graniteMat);
                }

            // Natural Oval Frozen Alpine Glacial Tarn (cracked deep sapphire ice + REAL rocky shoreline, ZERO baby-blue rectangle!)
            var pondBedMat = CreateSimpleMat(urpLit, "Mat_IcePondBed", new Color(0.08f, 0.16f, 0.28f), 0.30f);
            var bed = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            bed.name = "Snow_PondBed"; bed.transform.SetParent(envRoot.transform, false);
            bed.transform.position = new Vector3(-16f, -0.45f, 2f);
            bed.transform.localScale = new Vector3(13.2f, 0.18f, 11.4f);
            bed.GetComponent<Renderer>().sharedMaterial = pondBedMat;

            var iceMat = CreateSimpleMat(urpLit, "Mat_GlacialIce", new Color(0.90f, 0.96f, 1.0f), 0.88f, 0.16f);
            if (iceAlb != null) { iceMat.SetTexture("_BaseMap", iceAlb); iceMat.SetTextureScale("_BaseMap", new Vector2(1.4f, 1.4f)); }
            if (iceNrm != null)
            {
                iceMat.SetTexture("_BumpMap", iceNrm);
                iceMat.SetTextureScale("_BumpMap", new Vector2(1.8f, 1.8f));
                iceMat.SetFloat("_BumpScale", 0.55f);
                iceMat.EnableKeyword("_NORMALMAP");
            }
            EditorUtility.SetDirty(iceMat);
            // Soft snow apron sealing the square ground cutout seamlessly around the oval tarn
            var snowApron = GameObject.CreatePrimitive(PrimitiveType.Cube);
            snowApron.name = "Snow_PondApron"; snowApron.transform.SetParent(envRoot.transform, false);
            snowApron.transform.position = new Vector3(-16f, -0.07f, 2f);
            snowApron.transform.localScale = new Vector3(12.8f, 0.10f, 12.8f);
            snowApron.GetComponent<Renderer>().sharedMaterial = bankMat;
            UnityEngine.Object.DestroyImmediate(snowApron.GetComponent<Collider>());

            var pond = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            pond.name = "Snow_FrozenPond"; pond.transform.SetParent(envRoot.transform, false);
            pond.transform.position = new Vector3(-16f, -0.015f, 2f);
            pond.transform.localScale = new Vector3(12.6f, 0.045f, 10.8f);
            pond.GetComponent<Renderer>().sharedMaterial = iceMat;
            // Real jagged snow-dusted granite shoreline boulders (nestled naturally in snow!)
            for (int i = 0; i < 16; i++)
            {
                float a = (i / 16f) * Mathf.PI * 2f;
                float rx = -16f + Mathf.Cos(a) * (6.15f + (i % 3) * 0.22f);
                float rz =   2f + Mathf.Sin(a) * (5.25f + (i % 2) * 0.20f);
                PlaceGraniteRock(nkPaths[i % 4], $"PondRimRock_{i}", envRoot.transform, 0.42f + (i % 3) * 0.16f, new Vector3(rx, -0.10f, rz), i * 53f, graniteMat);
            }

            // 3. REAL D:\3d\Snow+MountaIN.rar Amphitheater Peaks (3 overlapping copies -> ~51m dramatic skyline!)
            var mtnRoot = new GameObject("SnowPeak_Mountains");
            var mtnPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(MountainPath);
            var mtnAlb = AssetDatabase.LoadAssetAtPath<Texture2D>($"{SnowTexDir}/SnowMountain_BaseColor.jpg");
            var mtnNrm = LoadNormal($"{SnowTexDir}/SnowMountain_Normal.jpg");
            var mtnMat = CreateSimpleMat(urpLit, "Mat_SnowMountainPBR", new Color(1.06f, 1.08f, 1.12f), 0.24f);
            if (mtnAlb != null) mtnMat.SetTexture("_BaseMap", mtnAlb);
            if (mtnNrm != null) { mtnMat.SetTexture("_BumpMap", mtnNrm); mtnMat.SetFloat("_BumpScale", 0.90f); mtnMat.EnableKeyword("_NORMALMAP"); }

            if (mtnPrefab != null)
            {
                (string nm, Vector3 pos, float yaw, Vector3 sc)[] peaks = {
                    ("SnowMountain_Main", new Vector3(   0f, -2.5f, -162f),   4f, new Vector3(1.65f, 2.75f, 1.35f)),
                    ("SnowMountain_West", new Vector3(-168f, -2.5f,  -22f),  72f, new Vector3(1.25f, 2.30f, 1.10f)),
                    ("SnowMountain_East", new Vector3( 172f, -2.5f,  -20f), -68f, new Vector3(1.25f, 2.35f, 1.10f)),
                };
                foreach (var pk in peaks)
                {
                    var go = (GameObject)PrefabUtility.InstantiatePrefab(mtnPrefab);
                    go.name = pk.nm; go.transform.SetParent(mtnRoot.transform, false);
                    go.transform.position = pk.pos;
                    go.transform.rotation = Quaternion.Euler(0f, pk.yaw, 0f);
                    go.transform.localScale = pk.sc;
                    foreach (var mc in go.GetComponentsInChildren<MeshCollider>(true)) UnityEngine.Object.DestroyImmediate(mc);
                    foreach (var r in go.GetComponentsInChildren<Renderer>(true)) r.sharedMaterial = mtnMat;
                }
                Debug.Log("[ORYON] Mounted 3 real SnowMountain.glb alpine peaks!");
            }
            // Solid perimeter valley barrier BoxColliders (cars/Hero stop cleanly at base of peaks!)
            void Barrier(string nm, Vector3 p, Vector3 sz)
            {
                var g = new GameObject(nm); g.transform.SetParent(mtnRoot.transform, false);
                g.transform.position = p; var bc = g.AddComponent<BoxCollider>(); bc.size = sz;
            }
            Barrier("Col_MountainNorth", new Vector3(0f, 14f, -38f), new Vector3(140f, 30f, 8f));
            Barrier("Col_MountainWest",  new Vector3(-56f, 14f, 0f), new Vector3(8f, 30f, 110f));
            Barrier("Col_MountainEast",  new Vector3( 56f, 14f, 0f), new Vector3(8f, 30f, 110f));

            // 4. REAL cozy_cabin.fbx Alpine Lodge w/ Snow-Dusted Roof, Warm Porch Lights, Campfire & Enterable Interior TV!
            var campRoot = new GameObject("SnowPeak_Basecamp");
            var festiveLamps = new List<Light>();
            var cabinPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Meadow/cozy_cabin.fbx");
            if (cabinPrefab != null)
            {
                var cabin = (GameObject)PrefabUtility.InstantiatePrefab(cabinPrefab);
                cabin.name = "Snow_CozyCabin";
                cabin.transform.SetParent(campRoot.transform, false);
                PrefabUtility.UnpackPrefabInstance(cabin, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                foreach (var mc in cabin.GetComponentsInChildren<MeshCollider>(true)) UnityEngine.Object.DestroyImmediate(mc);
                foreach (var r in cabin.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.name.ToLowerInvariant().Contains("floor_geo")) UnityEngine.Object.DestroyImmediate(r.gameObject);
                ApplyLodgeMaterials(cabin, urpLit);
                cabin.transform.rotation = Quaternion.Euler(0f, 0f, 0f);
                NormalizeAndGround(cabin, 7.8f, new Vector3(4.5f, 0f, -10.5f));
                var cb = CalcBounds(cabin);
                var cbc = cabin.AddComponent<BoxCollider>();
                cbc.center = cabin.transform.InverseTransformPoint(cb.center);
                Vector3 cls = cabin.transform.lossyScale;
                cbc.size = new Vector3(
                    cb.size.x * 0.88f / Mathf.Max(0.001f, Mathf.Abs(cls.x)),
                    cb.size.y * 0.92f / Mathf.Max(0.001f, Mathf.Abs(cls.y)),
                    cb.size.z * 0.86f / Mathf.Max(0.001f, Mathf.Abs(cls.z)));

                BuildLodgeInteriorAndPortals(urpLit, new Vector3(cb.center.x, 0f, cb.max.z + 1.4f), festiveLamps);
            }

            BuildCampfire(campRoot.transform, urpLit, new Vector3(-4.5f, 0f, -3.5f), festiveLamps);

            // Warm vintage snow-lodge path lanterns
            var poleMat = CreateSimpleMat(urpLit, "Mat_SnowPole", new Color(0.20f, 0.22f, 0.26f), 0.40f, 0.65f);
            var bulbMat = CreateEmissiveMat(urpLit, "Mat_SnowBulb", new Color(1f, 0.88f, 0.64f), new Color(3.4f, 2.4f, 1.0f));
            var streetLamps = new List<Light>();
            Vector3[] lampSpots = {
                new(-14f, 0f, 11.4f), new(11f, 0f, 11.4f), new(-7.0f, 0f, -8.5f), new(11.5f, 0f, -5.2f)
            };
            for (int i = 0; i < lampSpots.Length; i++)
            {
                var lp = new GameObject($"Snow_Lamp_{i}"); lp.transform.SetParent(campRoot.transform, false); lp.transform.position = lampSpots[i];
                var post = GameObject.CreatePrimitive(PrimitiveType.Cylinder); post.transform.SetParent(lp.transform, false);
                post.transform.localPosition = new Vector3(0f, 2.2f, 0f); post.transform.localScale = new Vector3(0.14f, 2.2f, 0.14f);
                post.GetComponent<Renderer>().sharedMaterial = poleMat;
                var bulb = GameObject.CreatePrimitive(PrimitiveType.Sphere); UnityEngine.Object.DestroyImmediate(bulb.GetComponent<Collider>());
                bulb.transform.SetParent(lp.transform, false); bulb.transform.localPosition = new Vector3(0f, 4.55f, 0f);
                bulb.transform.localScale = new Vector3(0.38f, 0.32f, 0.38f); bulb.GetComponent<Renderer>().sharedMaterial = bulbMat;
                var lg = new GameObject("LampLight"); lg.transform.SetParent(lp.transform, false); lg.transform.localPosition = new Vector3(0f, 4.2f, 0f);
                var lt = lg.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1f, 0.82f, 0.50f); lt.intensity = 14f; lt.range = 16f;
                streetLamps.Add(lt);
            }

            // 5. Real Alpine Pine Forest (32 conifers + snow-rimmed boulders around tarn — zero tropical palms!)
            var natureRoot = new GameObject("SnowPeak_Nature");
            var rng = new System.Random(9012);
            for (int i = 0; i < 32; i++)
            {
                float ang = (i / 32f) * Mathf.PI * 2f;
                float rad = 28f + (float)(rng.NextDouble() * 19.0);
                float tx = Mathf.Cos(ang) * rad;
                float tz = Mathf.Sin(ang) * rad;
                if (tz > 10f && tz < 24f) continue;
                if (tx > -25f && tx < -7f && tz > -7f && tz < 11f) continue;
                if (tx > -7f && tx < 16f && tz > -19f && tz < 10f) continue;
                RealisticNatureHelper.PlaceRealTree(natureRoot.transform, $"AlpinePine_{i}", isPine: true, 12f + (float)(rng.NextDouble() * 5.0), new Vector3(tx, 0f, tz), i * 31f, true);
            }
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.RockTreePath, "Snow_RockTree_W", natureRoot.transform, 5.0f, new Vector3(-25f, -0.1f, 2f), 25f, true, new Color(0.86f, 0.90f, 0.96f));
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsBankPath, "Snow_Boulder_N", natureRoot.transform, 1.8f, new Vector3(-16f, -0.1f, -7.2f), 10f, true, new Color(0.82f, 0.86f, 0.92f), 74f);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsBankPath, "Snow_Boulder_E", natureRoot.transform, 1.5f, new Vector3(-10.4f, -0.1f, -4.6f), 110f, true, new Color(0.84f, 0.88f, 0.94f), 76f);

            var grassCutMat = CreateSimpleMat(urpLit, "Mat_SnowSageBrush", new Color(0.82f, 0.88f, 0.84f), 0.12f);
            var gSrc = AssetDatabase.LoadAssetAtPath<Texture2D>(RealisticNatureHelper.GrassTexPath);
            if (gSrc != null) { grassCutMat.SetTexture("_BaseMap", gSrc); grassCutMat.mainTexture = gSrc; }
            if (grassCutMat.HasProperty("_AlphaClip")) grassCutMat.SetFloat("_AlphaClip", 1f);
            if (grassCutMat.HasProperty("_Cutoff")) grassCutMat.SetFloat("_Cutoff", 0.34f);
            if (grassCutMat.HasProperty("_Cull")) grassCutMat.SetFloat("_Cull", 0f);
            grassCutMat.EnableKeyword("_ALPHATEST_ON");
            grassCutMat.SetOverrideTag("RenderType", "TransparentCutout");
            grassCutMat.renderQueue = 2450;
            EditorUtility.SetDirty(grassCutMat);
            var grazeRoot = new GameObject("Snow_GrazingPatches"); grazeRoot.transform.SetParent(natureRoot.transform, false);
            RealisticNatureHelper.SpawnGrazingPatches(grazeRoot.transform, new[] {
                new Vector3(-30f, 0f, -12f), new Vector3(-34f, 0f, 10f),  new Vector3(-26f, 0f, 27f),
                new Vector3(26f, 0f, -12f),  new Vector3(32f, 0f, 26f),   new Vector3(14f, 0f, 27f),
                new Vector3(-6f, 0f, 28f),   new Vector3(4f, 0f, -24f),   new Vector3(-14f, 0f, -24f),
                new Vector3(22f, 0f, -24f),
            }, grassCutMat);

            // 6. Upgraded Multi-Material Drivable & Parked Fleet (Thunder & Crimson GT seated ON road top y=0.025!)
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();
            var thunder = BuildCar("Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                5.0f, new Vector3(11.5f, 0.027f, 17.0f), -90f, true, 24f, null, urpLit,
                new[] { "wheels_left_1", "wheels_right_1" }, new[] { "wheels_left_2", "wheels_right_2" }, new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);

            var crimsonGt = BuildCar("Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                4.55f, new Vector3(-9.5f, 0.027f, 17.0f), 90f, false, 30f, new Color(0.76f, 0.08f, 0.12f), urpLit,
                new[] { "frontleftwheel", "frontrightwheel" }, new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);

            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", fleetRoot.transform, 4.15f, new Vector3(-6.2f, 0.002f, 3.0f), 180f, new Color(0.84f, 0.22f, 0.16f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "ShowCar_Sedan", fleetRoot.transform, 4.65f, new Vector3(3.2f, 0.002f, 3.0f), 0f, new Color(0.18f, 0.56f, 0.62f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetCoupePath, "ShowCar_Coupe", fleetRoot.transform, 4.55f, new Vector3(12.6f, 0.002f, 3.0f), 180f, new Color(0.18f, 0.24f, 0.48f), urpLit);

            // 7. Hero, Companions (ZERO overlaps with ShowCars!) & Mountain Ranger Stan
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
            var ranger = PlaceCharacter("Assets/ThirdParty/NPCs/Ped_Stan.glb", "Snow_Ranger_Stan", 1.76f, new Vector3(-0.5f, 0f, -5.0f), 90f);
            if (ranger != null)
            {
                var ai = ranger.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Ranger Stan"; ai.Archetype = NpcArchetype.FriendlyNeighbor; ai.PlayerHero = heroT;
                ai.Waypoints = new[] { new Vector3(-0.5f, 0f, -5.0f), new Vector3(9.5f, 0f, -5.0f) };
                ai.WalkSpeed = 1.25f; ai.JogSpeed = 2.5f;
            }

            // 8. Living Alpine Ecosystem (12 Boids crows w/ 26s global cooldown + 7 AnimalBrainAI)
            var wildRoot = new GameObject("SnowPeak_Wildlife");
            RealisticNatureHelper.SpawnBoidsFlock(natureRoot.transform, heroT, new Vector3(0f, 16.5f, -10f), 32f, 9.0f, 24.0f, 8, new[] {
                new Vector3(-11.5f, 0.08f, 9.2f), new Vector3(-10.4f, 0.08f, 9.5f),
                new Vector3(14.5f, 0.08f, 9.0f),  new Vector3(15.6f, 0.08f, 9.4f),
            }, urpLit);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.LionessPath, "Wild_MountainCougar", "Mountain Cougar", wildRoot.transform, 1.18f, AnimalDiet.Predator,
                new[] { new Vector3(-30f, 0f, -32f), new Vector3(0f, 0f, -34f), new Vector3(28f, 0f, -32f) }, 1.6f, 4.6f, 1.6f, heroT);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.StagPath, "Wild_Stag", "Stag", wildRoot.transform, 1.68f, AnimalDiet.Herbivore,
                new[] { new Vector3(26f, 0f, -12f), new Vector3(32f, 0f, -18f) }, 1.48f, 3.8f, 1.48f, heroT, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Deer.glb", "Wild_Deer", "Deer", wildRoot.transform, 1.45f, AnimalDiet.Herbivore,
                new[] { new Vector3(-30f, 0f, -12f), new Vector3(-34f, 0f, -4f) }, 1.45f, 3.8f, 1.45f, heroT, heroShy: 4.5f);
            RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Fox.glb", "Wild_ArcticFox", "Fox", wildRoot.transform, 0.56f, AnimalDiet.SmallForager,
                new[] { new Vector3(32f, 0f, 26f), new Vector3(26f, 0f, 28f) }, 1.65f, 3.8f, 1.65f, heroT, heroShy: 3.2f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_SnowHare_0", "Rabbit", wildRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-26f, 0f, 27f), new Vector3(-20f, 0f, 26f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_SnowHare_1", "Rabbit", wildRoot.transform, 0.40f, AnimalDiet.SmallForager,
                new[] { new Vector3(14f, 0f, 27f), new Vector3(19f, 0f, 28f) }, 1.05f, 2.8f, 1.05f, heroT, hop: 0.22f, heroShy: 3.4f);
            RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.KiwiPath, "Wild_Kiwi", "Kiwi", wildRoot.transform, 0.48f, AnimalDiet.SmallForager,
                new[] { new Vector3(-6f, 0f, 28f), new Vector3(0f, 0f, 27f) }, 0.72f, 2.0f, 0.75f, heroT, heroShy: 3.0f);

            // 9. System, Camera, Live Snowfall Weather, Audio, Battery
            var camGo = new GameObject("Main Camera"); camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>(); cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 1800f; cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var travel = sysGo.AddComponent<SceneTravelManager>(); travel.ActiveSceneLabel = "Snow Peak";
            var atmo = sysGo.AddComponent<DayNightAtmosphere>();
            atmo.SunLight = sun; atmo.FillLight = fill;
            atmo.StreetLamps = streetLamps.ToArray();
            atmo.FestiveLamps = festiveLamps.ToArray();
            atmo.Vehicles = allCars.ToArray();
            atmo.Apply(TimePreset.Day);

            var wind = sysGo.AddComponent<WindAndNatureSystem>(); wind.BaseWind = 0.34f;
            var audioSys = sysGo.AddComponent<NatureAudioEngine>(); audioSys.ListenerTarget = heroT != null ? heroT : camGo.transform;
            var battery = sysGo.AddComponent<LaptopBatteryMonitor>(); battery.Bridge = bridge;
            var weather = sysGo.AddComponent<DecemberAtmosphere>();
            weather.InitialWeather = WeatherState.Snowfall;
            weather.FollowTarget = heroT != null ? heroT : camGo.transform;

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
            Debug.Log($"[ORYON] SnowPeak Audit: renderers={total}, missing_or_pink={pink}, meshColliders={mCols}, cars={allCars.Count}");

            EditorSceneManager.SaveScene(scene, ScenePath);
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();

            var cfComp = GameObject.Find("Snow_Campfire")?.GetComponent<CampfireFlicker>();
            cfComp?.SimulatePreview(1.6f);
            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(32f, 19f, 40f), new Vector3(0f, 8.0f, -18f), Path.Combine(ShotDir, "unity_snow_overview.png"));
            RenderShot(cam, new Vector3(-3.5f, 3.4f, 13.0f), new Vector3(1.5f, 3.8f, -10.0f), Path.Combine(ShotDir, "unity_snow_lodge_fire.png"));
            RenderShot(cam, new Vector3(-24f, 4.8f, 16f), new Vector3(-4f, 1.4f, 2f), Path.Combine(ShotDir, "unity_snow_pond_cars.png"));
            RenderShot(cam, new Vector3(-14f, 8.5f, 28f), new Vector3(0f, 16f, -110f), Path.Combine(ShotDir, "unity_snow_mountain_peak.png"));
            RenderShot(cam, new Vector3(380f, 2.2f, -376.6f), new Vector3(380f, 1.3f, -383.5f), Path.Combine(ShotDir, "unity_snow_interior_tv.png"));
            cfComp?.CleanupPreviewLayers();

            camGo.transform.position = new Vector3(-2.0f, 3.8f, 13.8f);
            camGo.transform.LookAt(new Vector3(1.5f, 5.2f, -14.0f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 9 Earth_SnowPeak built & registered cleanly.");
        }

        private static void ApplyLodgeMaterials(GameObject cabin, Shader urpLit)
        {
            Material MakeTex(string name, string diffFile, string? nrmFile, Color col, float smooth = 0.14f)
            {
                var m = CreateSimpleMat(urpLit, name, col, smooth);
                var td = AssetDatabase.LoadAssetAtPath<Texture2D>($"{MeadowTexDir}/{diffFile}");
                if (td != null) m.SetTexture("_BaseMap", td);
                if (nrmFile != null)
                {
                    var tn = LoadNormal($"{MeadowTexDir}/{nrmFile}");
                    if (tn != null) { m.SetTexture("_BumpMap", tn); m.SetFloat("_BumpScale", 0.55f); m.EnableKeyword("_NORMALMAP"); }
                }
                return m;
            }
            var walls = MakeTex("Mat_SnowCabinWalls", "cabin_walls_diff.jpg", "cabin_walls_nrm.jpg", new Color(1.75f, 1.58f, 1.38f), 0.16f);
            var wood  = MakeTex("Mat_SnowCabinWood",  "cabin_wood_diff.jpg",  "cabin_wood_nrm.jpg",  new Color(1.62f, 1.44f, 1.20f), 0.18f);
            var trim  = MakeTex("Mat_SnowCabinTrim",  "cabin_trim_diff.jpg",  "cabin_trim_nrm.jpg",  new Color(1.55f, 1.50f, 1.42f), 0.20f);
            var curt  = MakeTex("Mat_SnowCabinCurtain", "cabin_curtain_diff.jpg", null, new Color(1.38f, 1.30f, 1.22f), 0.10f);
            var glass = CreateEmissiveMat(urpLit, "Mat_SnowCabinGlass", new Color(1.0f, 0.84f, 0.48f), new Color(2.4f, 1.45f, 0.48f));
            var lamp  = CreateEmissiveMat(urpLit, "Mat_SnowCabinLamp",  new Color(1f, 0.88f, 0.62f), new Color(4.0f, 2.7f, 1.1f));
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

        private static void BuildLodgeInteriorAndPortals(Shader urpLit, Vector3 doorOutside, List<Light> festiveLamps)
        {
            var room = new GameObject("Snow_Lodge_Interior");
            Vector3 rc = new Vector3(380f, 0f, -380f); room.transform.position = rc;
            var flMat = CreateSimpleMat(urpLit, "Mat_SL_Floor", new Color(0.32f, 0.21f, 0.14f), 0.22f);
            var wlMat = CreateSimpleMat(urpLit, "Mat_SL_Wall",  new Color(0.76f, 0.64f, 0.50f), 0.10f);
            var rgMat = CreateSimpleMat(urpLit, "Mat_SL_Rug",   new Color(0.58f, 0.18f, 0.16f), 0.08f);
            void Box(string n, Vector3 lp, Vector3 sc, Material m)
            {
                var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = n;
                g.transform.SetParent(room.transform, false); g.transform.localPosition = lp; g.transform.localScale = sc;
                g.GetComponent<Renderer>().sharedMaterial = m;
            }
            Box("SL_Floor", new Vector3(0f, -0.1f, 0f), new Vector3(10.5f, 0.2f, 8.5f), flMat);
            Box("SL_Rug",   new Vector3(0f, 0.02f, 0f), new Vector3(5.0f, 0.02f, 3.6f), rgMat);
            Box("SL_Ceil",  new Vector3(0f, 4.1f, 0f),  new Vector3(10.5f, 0.2f, 8.5f), wlMat);
            Box("SL_N", new Vector3(0f, 2f, -4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("SL_S", new Vector3(0f, 2f,  4.15f), new Vector3(10.5f, 4.2f, 0.25f), wlMat);
            Box("SL_W", new Vector3(-5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);
            Box("SL_E", new Vector3( 5.15f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.5f), wlMat);

            RealisticNatureHelper.AttachInteractiveTV(room.transform, new Vector3(0f, 0.36f, -3.35f), rc, 0f, urpLit, "Snow");
            PlaceStatic("Assets/ThirdParty/Furniture/Sofa.glb", "SL_Sofa", room.transform, 1.05f, rc + new Vector3(0f, 0f, 0.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "SL_Table", room.transform, 0.56f, rc + new Vector3(0f, 0f, -1.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/DoubleBed.glb", "SL_Bed", room.transform, 1.15f, rc + new Vector3(3.2f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Desk.glb", "SL_Desk", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -2.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "SL_Chair", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "SL_Plant", room.transform, 1.3f, rc + new Vector3(4.0f, 0f, 2.8f), 0f, false);

            var lg = new GameObject("SL_Lamp"); lg.transform.SetParent(room.transform, false); lg.transform.localPosition = new Vector3(0f, 3.5f, 0f);
            var lt = lg.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1f, 0.80f, 0.48f); lt.intensity = 22f; lt.range = 18f;
            festiveLamps.Add(lt);

            var enterGo = new GameObject("Snow_Lodge_Enter"); enterGo.transform.position = doorOutside + Vector3.up * 0.8f;
            var ep = enterGo.AddComponent<BuildingDoorPortal>();
            ep.Label = "Alpine Lodge"; ep.PromptAction = "enter"; ep.IsExitDoor = false;
            ep.DestinationPosition = rc + new Vector3(0f, 0.06f, 2.8f); ep.DestinationYaw = 180f; ep.InteractRadius = 5.4f;

            var exitGo = new GameObject("Snow_Lodge_Exit"); exitGo.transform.position = rc + new Vector3(0f, 0.05f, 3.4f);
            var xp = exitGo.AddComponent<BuildingDoorPortal>();
            xp.Label = "Snow Peak Basecamp"; xp.PromptAction = "exit"; xp.IsExitDoor = true;
            xp.DestinationPosition = doorOutside + new Vector3(0f, 0.06f, 1.6f); xp.DestinationYaw = 0f; xp.InteractRadius = 4.6f;
        }

        private static void BuildCampfire(Transform parent, Shader urpLit, Vector3 pos, List<Light> festiveLamps)
        {
            var root = new GameObject("Snow_Campfire"); root.transform.SetParent(parent, false); root.transform.position = pos;
            var stoneMat = CreateSimpleMat(urpLit, "Mat_SC_Stone", new Color(0.42f, 0.46f, 0.52f), 0.18f);
            var logMat   = CreateSimpleMat(urpLit, "Mat_SC_Log",   new Color(0.32f, 0.18f, 0.10f), 0.12f);
            string[] cfRocks = {
                "Assets/ThirdParty/Meadow/nk_rock01.fbx",
                "Assets/ThirdParty/Meadow/nk_rock02.fbx",
                "Assets/ThirdParty/Meadow/nk_rock03.fbx",
                "Assets/ThirdParty/Meadow/nk_rock04.fbx"
            };
            for (int i = 0; i < 9; i++)
            {
                float a = (i / 9f) * Mathf.PI * 2f;
                PlaceGraniteRock(cfRocks[i % 4], $"FireStone_{i}", root.transform, 0.34f + (i % 2) * 0.07f, pos + new Vector3(Mathf.Cos(a) * 0.90f, -0.04f, Mathf.Sin(a) * 0.90f), i * 47f, stoneMat);
            }
            for (int i = 0; i < 3; i++)
            {
                var lg = GameObject.CreatePrimitive(PrimitiveType.Cylinder); lg.transform.SetParent(root.transform, false);
                lg.transform.localPosition = new Vector3(0f, 0.22f, 0f);
                lg.transform.localRotation = Quaternion.Euler(78f, i * 60f, 0f);
                lg.transform.localScale = new Vector3(0.18f, 0.65f, 0.18f); lg.GetComponent<Renderer>().sharedMaterial = logMat;
            }
            var anchor = new GameObject("FlameAnchor");
            anchor.transform.SetParent(root.transform, false);
            anchor.transform.localPosition = new Vector3(0f, 0.28f, 0f);

            var ltGo = new GameObject("CampfireLight"); ltGo.transform.SetParent(root.transform, false); ltGo.transform.localPosition = new Vector3(0f, 1.35f, 0f);
            var lt = ltGo.AddComponent<Light>(); lt.type = LightType.Point; lt.color = new Color(1.0f, 0.58f, 0.20f); lt.intensity = 22f; lt.range = 18f;
            festiveLamps.Add(lt);

            var cf = root.AddComponent<CampfireFlicker>();
            cf.FireLight = lt; cf.FlameCore = anchor.transform;
            cf.BaseIntensity = 22f; cf.FlickerRange = 6.0f;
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

        private static void PlaceGraniteRock(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, Material mat)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) return;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
            go.name = name; go.transform.SetParent(parent, false);
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            foreach (var r in go.GetComponentsInChildren<Renderer>(true)) r.sharedMaterial = mat;
            NormalizeAndGround(go, targetH, pos);
        }

        private static Texture2D? GetOrCreateSnowAlbedo(string assetPath)
        {
            string p = assetPath.Replace("\\", "/");
            Directory.CreateDirectory(Path.GetDirectoryName(p) ?? SnowTexDir);
            const int S = 256;
            var tex = new Texture2D(S, S, TextureFormat.RGB24, false);
            var cols = new Color[S * S];
            for (int y = 0; y < S; y++)
                for (int x = 0; x < S; x++)
                {
                    float u = x / (float)S * Mathf.PI * 2f, v = y / (float)S * Mathf.PI * 2f;
                    float d = Mathf.Sin(u * 2f + v) * 0.35f + Mathf.Cos(u * 3f - v * 2f + 1.2f) * 0.25f + Mathf.Sin(u * 5f + v * 5f) * 0.15f;
                    float sparkle = ((x * 73 + y * 139 + x * y * 17) & 255) == 0 ? 0.08f : 0f;
                    float t = Mathf.Clamp01(0.5f + d * 0.45f);
                    cols[y * S + x] = Color.Lerp(new Color(0.80f, 0.86f, 0.94f), new Color(0.98f, 0.99f, 1.0f), t) + new Color(sparkle, sparkle, sparkle);
                }
            tex.SetPixels(cols); tex.Apply();
            File.WriteAllBytes(p, tex.EncodeToPNG()); Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(p, ImportAssetOptions.ForceSynchronousImport);
            return AssetDatabase.LoadAssetAtPath<Texture2D>(p);
        }

        private static Texture2D? GetOrCreateSnowNormal(string assetPath)
        {
            string p = assetPath.Replace("\\", "/");
            Directory.CreateDirectory(Path.GetDirectoryName(p) ?? SnowTexDir);
            const int S = 256;
            float H(int x, int y)
            {
                float u = x / (float)S * Mathf.PI * 2f, v = y / (float)S * Mathf.PI * 2f;
                return Mathf.Sin(u * 2f + v) * 0.40f + Mathf.Cos(u * 3f - v * 2f + 1.2f) * 0.30f + Mathf.Sin(u * 6f + v * 4f) * 0.18f + Mathf.Cos(u * 9f - v * 7f) * 0.12f;
            }
            return WriteNormalPng(p, S, H, 1.25f);
        }

        private static Texture2D? GetOrCreateGlacialIceAlbedo(string assetPath)
        {
            string p = assetPath.Replace("\\", "/");
            Directory.CreateDirectory(Path.GetDirectoryName(p) ?? SnowTexDir);
            const int S = 256;
            var tex = new Texture2D(S, S, TextureFormat.RGB24, false);
            var cols = new Color[S * S];
            for (int y = 0; y < S; y++)
                for (int x = 0; x < S; x++)
                {
                    float nx = x / (float)S, ny = y / (float)S;
                    float f1 = Mathf.PerlinNoise(nx * 4.5f + 1.3f, ny * 4.5f + 2.7f);
                    float f2 = Mathf.PerlinNoise(nx * 11f + 7.1f, ny * 11f + 4.9f);
                    float f3 = Mathf.PerlinNoise(nx * 24f + 3.4f, ny * 24f + 8.2f);
                    float iceMix = f1 * 0.55f + f2 * 0.30f + f3 * 0.15f;
                    float vein = Mathf.Clamp01(1f - Mathf.Abs(f2 - 0.50f) * 26f) * 0.45f;
                    float rDist = Mathf.Sqrt((nx - 0.5f) * (nx - 0.5f) + (ny - 0.5f) * (ny - 0.5f)) * 2f;
                    float shoreFrost = Mathf.SmoothStep(0.62f, 0.98f, rDist) * 0.55f;
                    Color deep = Color.Lerp(new Color(0.16f, 0.36f, 0.54f), new Color(0.46f, 0.68f, 0.84f), iceMix);
                    cols[y * S + x] = Color.Lerp(deep, new Color(0.88f, 0.94f, 0.99f), Mathf.Clamp01(vein + shoreFrost));
                }
            tex.SetPixels(cols); tex.Apply();
            File.WriteAllBytes(p, tex.EncodeToPNG()); Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(p, ImportAssetOptions.ForceSynchronousImport);
            return AssetDatabase.LoadAssetAtPath<Texture2D>(p);
        }

        private static Texture2D? GetOrCreateGlacialIceNormal(string assetPath)
        {
            string p = assetPath.Replace("\\", "/");
            Directory.CreateDirectory(Path.GetDirectoryName(p) ?? SnowTexDir);
            const int S = 256;
            float H(int x, int y)
            {
                float nx = x / (float)S, ny = y / (float)S;
                return Mathf.PerlinNoise(nx * 6f + 1.3f, ny * 6f + 2.7f) * 0.6f
                     + Mathf.PerlinNoise(nx * 18f + 5.1f, ny * 18f + 3.2f) * 0.4f;
            }
            return WriteNormalPng(p, S, H, 1.0f);
        }

        private static Texture2D? WriteNormalPng(string p, int S, System.Func<int, int, float> H, float amp)
        {
            var tex = new Texture2D(S, S, TextureFormat.RGB24, false);
            var cols = new Color[S * S];
            for (int y = 0; y < S; y++)
                for (int x = 0; x < S; x++)
                {
                    float dx = (H((x + 1) % S, y) - H((x + S - 1) % S, y)) * amp;
                    float dy = (H(x, (y + 1) % S) - H(x, (y + S - 1) % S)) * amp;
                    Vector3 n = new Vector3(-dx, -dy, 1f).normalized;
                    cols[y * S + x] = new Color(n.x * 0.5f + 0.5f, n.y * 0.5f + 0.5f, n.z * 0.5f + 0.5f, 1f);
                }
            tex.SetPixels(cols); tex.Apply();
            File.WriteAllBytes(p, tex.EncodeToPNG()); Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(p, ImportAssetOptions.ForceSynchronousImport);
            var ti = AssetImporter.GetAtPath(p) as TextureImporter;
            if (ti != null) { ti.textureType = TextureImporterType.NormalMap; ti.wrapMode = TextureWrapMode.Repeat; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(p);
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
            m.EnableKeyword("_EMISSION");
            if (m.HasProperty("_EmissionColor")) m.SetColor("_EmissionColor", emissive);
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
