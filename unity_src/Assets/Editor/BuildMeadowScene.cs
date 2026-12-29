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
    /// Phase 7: Earth_Meadow built from inspected & optimized D:\3d\naturekit2.unitypackage
    /// (cozy_cabin.fbx PBR cabin, rock01..04.fbx, seamless groundgrass01, flying bird flocks)
    /// unified with realistic D:\3d forest, Oryon/RealisticWater pond, Megascans, wildlife & cars.
    /// </summary>
    public static class BuildMeadowScene
    {
        private const string HomeScenePath = "Assets/Scenes/Earth/Earth_Home.unity";
        private const string PuranaduScenePath = "Assets/Scenes/Earth/Earth_Puranadu.unity";
        private const string CampingScenePath = "Assets/Scenes/Earth/Earth_Camping.unity";
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Meadow.unity";
        private const string MatDir = "Assets/ThirdParty/Meadow/Materials";
        private const string TexDir = "Assets/ThirdParty/Meadow/Textures";
        private const string ShotDir = @"C:\Assistant\data";

        public static void Run()
        {
            Directory.CreateDirectory(ShotDir);
            Directory.CreateDirectory(MatDir);
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            bool prevAsync = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            try { BuildSceneInternal(); }
            finally { ShaderUtil.allowAsyncCompilation = prevAsync; }
        }

        private static void BuildSceneInternal()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Shader urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // 1. Bright Sunlit Highland Meadow Skybox & Lighting
            var skyShader = Shader.Find("Skybox/Procedural");
            if (skyShader != null)
            {
                var skyMat = new Material(skyShader) { name = "Mat_MeadowSky" };
                if (skyMat.HasProperty("_SunSize")) skyMat.SetFloat("_SunSize", 0.032f);
                if (skyMat.HasProperty("_AtmosphereThickness")) skyMat.SetFloat("_AtmosphereThickness", 0.80f);
                if (skyMat.HasProperty("_SkyTint")) skyMat.SetColor("_SkyTint", new Color(0.32f, 0.56f, 0.92f));
                if (skyMat.HasProperty("_GroundColor")) skyMat.SetColor("_GroundColor", new Color(0.28f, 0.42f, 0.24f));
                if (skyMat.HasProperty("_Exposure")) skyMat.SetFloat("_Exposure", 1.15f);
                SaveMat(skyMat, $"{MatDir}/Mat_MeadowSky.mat");
                RenderSettings.skybox = skyMat;
            }

            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.95f, 0.84f);
            sun.intensity = 1.65f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(42f, -34f, 0f);

            var fillGo = new GameObject("CoolFillLight");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.62f, 0.78f, 1.0f);
            fill.intensity = 0.45f;
            fillGo.transform.rotation = Quaternion.Euler(48f, 145f, 0f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.58f, 0.72f, 0.92f);
            RenderSettings.ambientEquatorColor = new Color(0.46f, 0.54f, 0.36f);
            RenderSettings.ambientGroundColor = new Color(0.26f, 0.34f, 0.18f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.66f, 0.78f, 0.88f);
            RenderSettings.fogDensity = 0.0028f;

            // 2. Seamless naturekit2 Meadow Floor (4 solid BoxCollider slabs around recessed pond X=-20.0..-9.0, Z=-3.5..7.5!)
            var envRoot = new GameObject("Meadow_Ground");
            var grassTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/meadow_grass_diff.jpg");
            var grassNrm = LoadNormal($"{TexDir}/meadow_grass_nrm.jpg");
            var dirtTex = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/ThirdParty/Camping/Textures/land_dirt_diff.jpg");
            var dirtNrm = LoadNormal("Assets/ThirdParty/Camping/Textures/land_dirt_nrm.jpg");

            Material MakeSlabMat(string name, float tx, float tz)
            {
                var m = new Material(urpLit) { name = name };
                if (grassTex != null) { m.SetTexture("_BaseMap", grassTex); m.SetTextureScale("_BaseMap", new Vector2(tx, tz)); }
                if (grassNrm != null) { m.SetTexture("_BumpMap", grassNrm); m.SetFloat("_BumpScale", 0.48f); m.EnableKeyword("_NORMALMAP"); }
                m.SetColor("_BaseColor", new Color(0.92f, 1.0f, 0.84f));
                m.SetFloat("_Smoothness", 0.08f);
                SaveMat(m, $"{MatDir}/{name}.mat");
                return m;
            }
            void SpawnSlab(string name, float x0, float x1, float z0, float z1)
            {
                float w = x1 - x0, d = z1 - z0;
                var s = GameObject.CreatePrimitive(PrimitiveType.Cube);
                s.name = name; s.transform.SetParent(envRoot.transform, false);
                s.transform.position = new Vector3((x0 + x1) * 0.5f, -0.35f, (z0 + z1) * 0.5f);
                s.transform.localScale = new Vector3(w, 0.70f, d);
                s.GetComponent<Renderer>().sharedMaterial = MakeSlabMat($"Mat_{name}", Mathf.Max(1f, w / 8f), Mathf.Max(1f, d / 8f));
            }
            SpawnSlab("Meadow_Ground_West",  -210f, -20.0f, -210f, 210f);
            SpawnSlab("Meadow_Ground_East",    -9.0f, 210f, -210f, 210f);
            SpawnSlab("Meadow_Ground_North",  -20.0f,  -9.0f, -210f,  -3.5f);
            SpawnSlab("Meadow_Ground_South",  -20.0f,  -9.0f,   7.5f, 210f);

            // Textured landscape.rar Dirt02 Highland Lane (Z=16.5) + border stones
            var trailMat = new Material(urpLit) { name = "Mat_MeadowTrail" };
            if (dirtTex != null) { trailMat.SetTexture("_BaseMap", dirtTex); trailMat.SetTextureScale("_BaseMap", new Vector2(16f, 2.2f)); }
            if (dirtNrm != null) { trailMat.SetTexture("_BumpMap", dirtNrm); trailMat.SetFloat("_BumpScale", 0.50f); trailMat.EnableKeyword("_NORMALMAP"); }
            trailMat.SetColor("_BaseColor", new Color(0.95f, 0.84f, 0.68f));
            trailMat.SetFloat("_Smoothness", 0.08f);
            SaveMat(trailMat, $"{MatDir}/Mat_MeadowTrail.mat");

            var lane = GameObject.CreatePrimitive(PrimitiveType.Cube);
            lane.name = "Meadow_DirtLane";
            UnityEngine.Object.DestroyImmediate(lane.GetComponent<Collider>());
            lane.transform.SetParent(envRoot.transform, false);
            lane.transform.position = new Vector3(0f, 0.01f, 16.5f);
            lane.transform.localScale = new Vector3(135f, 0.025f, 8.6f);
            lane.GetComponent<Renderer>().sharedMaterial = trailMat;

            var stoneMat = CreateSimpleMat(urpLit, "Mat_MeadowStone", new Color(0.46f, 0.44f, 0.40f), 0.10f);
            for (int side = -1; side <= 1; side += 2)
                for (float cx = -28f; cx <= 28f; cx += 4.6f)
                {
                    if (side == -1 && Mathf.Abs(cx - 4.5f) < 6.5f) continue;
                    var st = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    st.name = $"LaneStone_{side}_{cx:F0}";
                    UnityEngine.Object.DestroyImmediate(st.GetComponent<Collider>());
                    st.transform.SetParent(envRoot.transform, false);
                    st.transform.position = new Vector3(cx, 0.06f, 16.5f + side * 4.4f);
                    st.transform.localScale = new Vector3(0.62f, 0.22f, 0.44f);
                    st.GetComponent<Renderer>().sharedMaterial = stoneMat;
                }

            // 3. REAL naturekit2.unitypackage Cozy Cabin (cozy_cabin.fbx) w/ PBR textures + enterable door portal!
            var cabinRoot = new GameObject("Meadow_Village");
            var festiveLamps = new List<Light>();
            var cabinPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Meadow/cozy_cabin.fbx");
            if (cabinPrefab != null)
            {
                var cabin = (GameObject)PrefabUtility.InstantiatePrefab(cabinPrefab);
                cabin.name = "Meadow_CozyCabin";
                cabin.transform.SetParent(cabinRoot.transform, false);
                PrefabUtility.UnpackPrefabInstance(cabin, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                foreach (var mc in cabin.GetComponentsInChildren<MeshCollider>(true))
                    UnityEngine.Object.DestroyImmediate(mc);
                // Strip giant dark circular display turntable (floor_geo) & face porch/door/lamp straight toward +Z crew/camera!
                foreach (var r in cabin.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.name.ToLowerInvariant().Contains("floor_geo"))
                        UnityEngine.Object.DestroyImmediate(r.gameObject);
                ApplyCabinMaterials(cabin, urpLit);
                cabin.transform.rotation = Quaternion.Euler(0f, 0f, 0f);
                NormalizeAndGround(cabin, 7.6f, new Vector3(4.5f, 0f, -8.5f));
                var cb = CalcBounds(cabin);
                var cbc = cabin.AddComponent<BoxCollider>();
                cbc.center = cabin.transform.InverseTransformPoint(cb.center);
                Vector3 cls = cabin.transform.lossyScale;
                cbc.size = new Vector3(
                    cb.size.x * 0.88f / Mathf.Max(0.001f, Mathf.Abs(cls.x)),
                    cb.size.y * 0.92f / Mathf.Max(0.001f, Mathf.Abs(cls.y)),
                    cb.size.z * 0.86f / Mathf.Max(0.001f, Mathf.Abs(cls.z)));
                Debug.Log($"[ORYON] CozyCabin size={cb.size:F2} bounds={cb.min:F1}..{cb.max:F1}");

                BuildCabinInteriorAndPortals(urpLit, new Vector3(cb.center.x, 0f, cb.max.z + 1.4f), cabin.transform, festiveLamps);
            }

            // Wooden split-rail pasture fence + stone corner pillars framing the cabin & cow meadow (wide open lane gate!)
            BuildMeadowFences(urpLit, cabinRoot.transform);

            // Cozy cabin porch seating & glowing lantern
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "Meadow_PorchTable", cabinRoot.transform, 0.85f, new Vector3(11.0f, 0f, -1.8f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Meadow_PorchChair_1", cabinRoot.transform, 0.95f, new Vector3(9.6f, 0f, -1.8f), 90f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Meadow_PorchChair_2", cabinRoot.transform, 0.95f, new Vector3(12.4f, 0f, -1.8f), -90f, true);
            PlaceStatic("Assets/ThirdParty/Props/Lantern.glb", "Meadow_Lantern", cabinRoot.transform, 0.95f, new Vector3(1.8f, 0f, -1.2f), 0f, false);
            var lg = new GameObject("MeadowLanternGlow"); lg.transform.SetParent(cabinRoot.transform, false); lg.transform.position = new Vector3(1.8f, 1.3f, -1.2f);
            var lgl = lg.AddComponent<Light>(); lgl.type = LightType.Point; lgl.color = new Color(1f, 0.78f, 0.42f); lgl.intensity = 10f; lgl.range = 14f; festiveLamps.Add(lgl);

            // 4. Recessed HLSL Animated Meadow Pond (-14.5, 0, 2.0) w/ Megascans, Reeds, Lilypads, Fish & Bonsai Rock!
            BuildMeadowPond(urpLit, dirtTex, dirtNrm, new Vector3(-14.5f, 0f, 2.0f));

            // 5. 4 Climbable Curved Coconut Palms framing the sunny pond bank
            BuildMeadowPalms(urpLit);

            // 6. Rolling Emerald Hills (solid BoxColliders!), REAL Tree+1 & Pine Forest, naturekit2 Boulders & Cutout Grass!
            var natureRoot = new GameObject("Meadow_Nature");
            var hillMat = CreateSimpleMat(urpLit, "Mat_MeadowHill", new Color(0.24f, 0.46f, 0.18f), 0.06f);
            (Vector3 pos, Vector3 scale)[] hills = {
                (new Vector3(-78f, -12f, -76f), new Vector3(125f, 48f, 74f)),
                (new Vector3( 14f, -14f, -92f), new Vector3(155f, 56f, 82f)),
                (new Vector3( 94f, -12f, -70f), new Vector3(122f, 44f, 74f)),
                (new Vector3(-112f, -14f, -4f), new Vector3(88f, 42f, 146f)),
                (new Vector3( 116f, -14f, -4f), new Vector3(88f, 42f, 146f)),
            };
            for (int r = 0; r < hills.Length; r++)
            {
                var h = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                h.name = $"Meadow_Hill_{r}";
                h.transform.SetParent(natureRoot.transform, false);
                h.transform.position = hills[r].pos;
                h.transform.localScale = hills[r].scale;
                h.GetComponent<Renderer>().sharedMaterial = hillMat;
                UnityEngine.Object.DestroyImmediate(h.GetComponent<Collider>());
                var bc = h.AddComponent<BoxCollider>();
                bc.size = new Vector3(0.84f, 0.90f, 0.80f);
            }

            var rng = new System.Random(7711);
            for (int i = 0; i < 44; i++)
            {
                float ang = (i / 44f) * Mathf.PI * 2f + (float)(rng.NextDouble() * 0.08);
                float rad = (i % 2 == 0) ? (24f + (float)rng.NextDouble() * 14f) : (38f + (float)rng.NextDouble() * 20f);
                float tx = Mathf.Cos(ang) * rad;
                float tz = Mathf.Sin(ang) * rad;
                if (tz > 10f && Mathf.Abs(tx) < 20f) continue;
                if (Vector2.Distance(new Vector2(tx, tz), new Vector2(-14.5f, 2.0f)) < 8.5f) continue;
                bool isPine = (i % 3 == 0);
                float h = isPine ? (14.5f + (float)rng.NextDouble() * 8.0f) : (9.5f + (float)rng.NextDouble() * 6.0f);
                RealisticNatureHelper.PlaceRealTree(natureRoot.transform, $"BgTree_{i}", isPine, h, new Vector3(tx, 0f, tz), (float)rng.NextDouble() * 360f, true);
            }

            // REAL naturekit2.unitypackage boulders (nk_rock01..04.fbx) textured w/ mossy stone albedo + rock normal map!
            var rockAlb = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/ThirdParty/Camping/Textures/ground_diffuse.jpg");
            var rockNrm1 = LoadNormal($"{TexDir}/nk_rock01_nrm.jpg");
            var rockMat = new Material(urpLit) { name = "Mat_NK_Rock" };
            if (rockAlb != null) { rockMat.SetTexture("_BaseMap", rockAlb); rockMat.SetTextureScale("_BaseMap", new Vector2(2f, 2f)); }
            rockMat.SetColor("_BaseColor", new Color(0.88f, 0.92f, 0.80f));
            if (rockNrm1 != null) { rockMat.SetTexture("_BumpMap", rockNrm1); rockMat.SetFloat("_BumpScale", 1.0f); rockMat.EnableKeyword("_NORMALMAP"); }
            rockMat.SetFloat("_Smoothness", 0.16f);
            SaveMat(rockMat, $"{MatDir}/Mat_NK_Rock.mat");
            string[] nkRocks = {
                "Assets/ThirdParty/Meadow/nk_rock01.fbx", "Assets/ThirdParty/Meadow/nk_rock02.fbx",
                "Assets/ThirdParty/Meadow/nk_rock03.fbx", "Assets/ThirdParty/Meadow/nk_rock04.fbx"
            };
            Vector3[] rSpots = {
                new(19.5f, 0f, -11.5f), new(-23.5f, 0f, -12.5f), new(16.0f, 0f, 7.5f),
                new(-26.0f, 0f, 8.2f), new(24.5f, 0f, 1.5f), new(-4.5f, 0f, -18.5f),
            };
            for (int i = 0; i < rSpots.Length; i++)
            {
                var rk = PlaceStatic(nkRocks[i % nkRocks.Length], $"Meadow_Rock_{i}", natureRoot.transform, 1.8f + (i % 3) * 0.5f, rSpots[i], i * 62f, true);
                if (rk != null)
                    foreach (var rr in rk.GetComponentsInChildren<Renderer>(true))
                        rr.sharedMaterial = rockMat;
            }
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsStumpPath, "Meadow_Stump", natureRoot.transform, 0.95f, new Vector3(13.8f, 0f, -6.5f), 25f, true);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsLogPath, "Meadow_Log", natureRoot.transform, 0.72f, new Vector3(-2.5f, 0f, -4.5f), 110f, true, new Color(1.22f, 1.25f, 1.08f));
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MushroomPath, "Meadow_Mushrooms", natureRoot.transform, 0.44f, new Vector3(14.4f, 0f, -5.8f), 30f, false);

            var grassCutMat = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_GrassClumpCutout", RealisticNatureHelper.GrassTexPath, 0.34f);
            var reedCutMat  = RealisticNatureHelper.GetOrCreateCutoutMat(urpLit, "Mat_PondReedCutout", RealisticNatureHelper.ReedTexPath, 0.32f);
            for (int i = 0; i < 72; i++)
            {
                float gx = (float)(rng.NextDouble() * 56.0 - 28.0);
                float gz = (float)(rng.NextDouble() * 44.0 - 24.0);
                if (gz > 11.4f && gz < 21.6f) continue;
                if (Vector2.Distance(new Vector2(gx, gz), new Vector2(4.5f, -8.5f)) < 6.0f) continue;
                if (Vector2.Distance(new Vector2(gx, gz), new Vector2(-14.5f, 2.0f)) < 6.2f) continue;
                RealisticNatureHelper.SpawnGrassClump(natureRoot.transform, $"MeadowGrass_{i}", new Vector3(gx, 0f, gz), 1.15f + (float)rng.NextDouble() * 0.6f, 0.65f + (float)rng.NextDouble() * 0.35f, grassCutMat, i * 41f);
            }
            for (int i = 0; i < 20; i++)
            {
                float ang = i * (Mathf.PI * 2f / 20f);
                RealisticNatureHelper.SpawnGrassClump(natureRoot.transform, $"PondReed_{i}",
                    new Vector3(-14.5f + Mathf.Cos(ang) * 5.6f, -0.04f, 2.0f + Mathf.Sin(ang) * 5.6f), 1.4f, 1.25f, reedCutMat, i * 29f);
            }

            // 7. REAL Craig Reynolds Boids Flocking + Perched Swoop-Peck Crows (16 individual rigged bird_01.fbx!)
            var crowMat = CreateSimpleMat(urpLit, "Mat_MeadowBirds", new Color(0.11f, 0.12f, 0.15f), 0.25f);
            var heroRefObj = GameObject.Find("Hero_Raccoon"); // assigned cleanly after hero spawn below
            var flockList = new List<BoidsFlockAI>();
            void SpawnCrow(string name, Vector3 pos, float scale, bool perched, bool canPeck)
            {
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Meadow/bird_01.fbx");
                if (pf == null) return;
                var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
                go.name = name; go.transform.SetParent(natureRoot.transform, false);
                var b0 = CalcBounds(go);
                float sp = Mathf.Max(b0.size.x, b0.size.z);
                if (sp > 0.001f) go.transform.localScale *= (scale / sp);
                go.transform.position = pos;
                foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                    r.sharedMaterial = crowMat;
                var leg = go.GetComponentInChildren<Animation>(true);
                if (leg != null && leg.GetClipCount() > 0)
                {
                    foreach (AnimationState st in leg)
                    {
                        if (st.clip != null) { st.clip.wrapMode = WrapMode.Loop; leg.clip = st.clip; break; }
                    }
                    leg.playAutomatically = true; leg.wrapMode = WrapMode.Loop;
                }
                var b = go.AddComponent<BoidsFlockAI>();
                b.FlockCenter = new Vector3(0f, 13.5f, -4f);
                b.FlockRadius = 26f; b.MinAltitude = 7.5f; b.MaxAltitude = 20.5f;
                b.StartsPerched = perched; b.CanSwoopPeck = canPeck;
                flockList.Add(b);
            }
            for (int i = 0; i < 10; i++)
            {
                float a = (i / 10f) * Mathf.PI * 2f;
                SpawnCrow($"BoidCrow_Sky_{i}", new Vector3(Mathf.Cos(a) * 11f, 11.5f + (i % 3) * 2.4f, -5f + Mathf.Sin(a) * 8f), 1.35f + (i % 2) * 0.25f, perched: false, canPeck: (i < 3));
            }
            Vector3[] perchSpots = {
                new(-6.8f, 0.08f, 11.2f), new(-5.9f, 0.08f, 11.8f), new(-7.4f, 0.08f, 12.0f),
                new(12.2f, 0.08f,  9.8f), new(13.0f, 0.08f, 10.4f), new( 4.5f, 7.62f, -8.5f),
            };
            for (int i = 0; i < perchSpots.Length; i++)
                SpawnCrow($"BoidCrow_Perch_{i}", perchSpots[i], 0.72f, perched: true, canPeck: true);

            // 7b. Renewable REAL Grazing Grass & Wild Scrub Patches (Cows, Horses, Stag, Deer & Rabbits walk over and eat!)
            var grazeRoot = new GameObject("Meadow_GrazingPatches");
            Vector3[] grazeSpots = {
                new(14.5f, 0f, -15.0f), new(19.0f, 0f, -12.5f), new(17.5f, 0f, -18.0f),
                new(-22.5f, 0f, -14.5f), new(-19.5f, 0f, -18.0f), new(-25.5f, 0f, -18.5f),
                new(-6.0f, 0f, 5.0f), new(-4.0f, 0f, 7.2f), new(9.2f, 0f, 5.2f),
                new(11.6f, 0f, 6.8f), new(-27.0f, 0f, -6.8f), new(22.5f, 0f, 5.8f),
                new(-8.0f, 0f, 1.2f), new(1.2f, 0f, -19.5f), new(-16.5f, 0f, -12.5f),
                new(20.5f, 0f, -7.2f),
            };
            for (int i = 0; i < grazeSpots.Length; i++)
            {
                var gp = new GameObject($"GrazingGrass_{i}");
                gp.transform.SetParent(grazeRoot.transform, false);
                gp.transform.position = grazeSpots[i];
                RealisticNatureHelper.SpawnGrassClump(gp.transform, "Blades", Vector3.zero, 1.65f, 0.92f, grassCutMat, i * 37f);
                var gComp = gp.AddComponent<GrazingPatch>();
                gComp.Biomass = 1.0f; gComp.EatRadius = 1.9f; gComp.RegrowPerSecond = 0.02f;
            }

            // 8. FULL ALGORITHMIC ANIMAL BRAINS (Utility AI + FSM + Hunger/Grazing + Car/Predator Fear + Stalking!)
            var wildRoot = new GameObject("Meadow_Wildlife");
            var brainList = new List<AnimalBrainAI>();
            void AddBrain(string path, string name, string species, float h, AnimalDiet diet, Vector3[] pts, float walkSpd, float runSpd, float stride, float hop = 0f, float heroShy = 0f)
            {
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (pf == null) return;
                var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
                go.name = name; go.transform.SetParent(wildRoot.transform, false);
                var leg = go.GetComponentInChildren<Animation>(true);
                if (leg != null)
                {
                    string? idle = CompanionFollower.FindClip(leg, new[] { "idle", "eating", "standing" });
                    if (!string.IsNullOrEmpty(idle) && leg[idle]?.clip != null)
                    { leg[idle].clip.SampleAnimation(leg.gameObject, 0.25f); leg.clip = leg[idle].clip; leg.playAutomatically = true; leg.wrapMode = WrapMode.Loop; }
                }
                if (pts.Length > 1)
                { Vector3 d = pts[1] - pts[0]; d.y = 0f; if (d.sqrMagnitude > 0.01f) go.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up); }
                NormalizeAndGround(go, h, pts[0]);
                var br = go.AddComponent<AnimalBrainAI>();
                br.Species = species; br.Diet = diet; br.PatrolPoints = pts;
                br.WalkSpeed = walkSpd; br.RunSpeed = runSpd; br.StrideSpeed = stride;
                br.HopHeight = hop; br.HeroShyRadius = heroShy;
                br.Hunger = UnityEngine.Random.Range(0.55f, 0.90f);
                brainList.Add(br);
            }
            AddBrain("Assets/ThirdParty/Puranadu/WhiteHorse.glb", "Meadow_Horse_0", "Horse", 1.82f, AnimalDiet.Herbivore,
                new[] { new Vector3(14f, 0f, -15f), new Vector3(20f, 0f, -12f), new Vector3(18f, 0f, -19f) }, 1.55f, 4.2f, 1.55f);
            AddBrain("Assets/ThirdParty/Puranadu/Cow.glb", "Meadow_Cow_0", "Cow", 1.56f, AnimalDiet.Herbivore,
                new[] { new Vector3(-23f, 0f, -15f), new Vector3(-19f, 0f, -19f), new Vector3(-25f, 0f, -18f) }, 0.95f, 2.8f, 1.0f);
            AddBrain("Assets/ThirdParty/Puranadu/Cow.glb", "Meadow_Cow_1", "Cow", 1.50f, AnimalDiet.Herbivore,
                new[] { new Vector3(-16f, 0f, -12f), new Vector3(-21f, 0f, -14f) }, 0.90f, 2.6f, 1.0f);
            AddBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_0", "Rabbit", 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(-6.0f, 0f, 5.2f), new Vector3(-3.8f, 0f, 7.6f), new Vector3(-7.4f, 0f, 8.2f) }, 1.1f, 2.9f, 1.1f, hop: 0.22f, heroShy: 3.4f);
            AddBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_1", "Rabbit", 0.40f, AnimalDiet.SmallForager,
                new[] { new Vector3(8.5f, 0f, 4.8f), new Vector3(11.4f, 0f, 7.2f), new Vector3(7.6f, 0f, 8.5f) }, 1.05f, 2.8f, 1.1f, hop: 0.22f, heroShy: 3.4f);
            AddBrain(RealisticNatureHelper.KiwiPath, "Wild_Kiwi", "Kiwi", 0.48f, AnimalDiet.SmallForager,
                new[] { new Vector3(-8.2f, 0f, 1.5f), new Vector3(-7.5f, 0f, -2.5f) }, 0.72f, 2.1f, 0.75f, heroShy: 3.0f);
            AddBrain(RealisticNatureHelper.LionessPath, "Wild_Lioness_Ridge", "Lioness", 1.16f, AnimalDiet.Predator,
                new[] { new Vector3(-16f, 0f, -28f), new Vector3(12f, 0f, -30f), new Vector3(26f, 0f, -24f) }, 1.58f, 4.8f, 1.6f);
            AddBrain(RealisticNatureHelper.StagPath, "Wild_Stag", "Stag", 1.66f, AnimalDiet.Herbivore,
                new[] { new Vector3(-27f, 0f, -6f), new Vector3(-24f, 0f, -14f) }, 1.48f, 3.8f, 1.48f, heroShy: 4.5f);
            AddBrain("Assets/ThirdParty/Animals/Deer.glb", "Wild_Deer", "Deer", 1.45f, AnimalDiet.Herbivore,
                new[] { new Vector3(22f, 0f, 5f), new Vector3(26f, 0f, 10f) }, 1.45f, 3.9f, 1.45f, heroShy: 4.5f);
            AddBrain("Assets/ThirdParty/Animals/Fox.glb", "Wild_Fox", "Fox", 0.56f, AnimalDiet.Predator,
                new[] { new Vector3(1.5f, 0f, -20f), new Vector3(-5.5f, 0f, -22f) }, 1.65f, 3.9f, 1.65f);
            AddBrain(RealisticNatureHelper.FrogPath, "Wild_Frog", "Frog", 0.30f, AnimalDiet.SmallForager,
                new[] { new Vector3(-8.8f, 0f, 5.2f), new Vector3(-9.2f, 0f, 3.8f) }, 0.55f, 1.6f, 0.65f, hop: 0.14f);

            // 9. Drivable Vehicles (Thunder + Crimson GT) + Parked Show Cars (Mint VW Beetle + Burgundy Sedan)
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();
            var thunder = BuildCar("Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                5.0f, new Vector3(12.5f, 0f, 16.5f), -90f, true, 24f, null, urpLit,
                new[] { "wheels_left_1", "wheels_right_1" }, new[] { "wheels_left_2", "wheels_right_2" }, new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);

            var crimsonGt = BuildCar("Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                4.55f, new Vector3(-10.5f, 0f, 16.5f), 90f, false, 30f, new Color(0.72f, 0.06f, 0.10f), urpLit,
                new[] { "frontleftwheel", "frontrightwheel" }, new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);

            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", fleetRoot.transform, 4.15f, new Vector3(23.5f, 0f, 16.5f), 180f, new Color(0.32f, 0.78f, 0.62f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "ShowCar_Sedan", fleetRoot.transform, 4.65f, new Vector3(-23.5f, 0f, 16.5f), 90f, new Color(0.56f, 0.12f, 0.22f), urpLit);

            // 10. Hero, Companions & Ranger Mike (Utility AI!)
            var hero = PlaceCharacter("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(0.5f, 0f, 7.2f), 180f);
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f; cc.radius = 0.34f; cc.center = new Vector3(0f, 0.40f, 0f); cc.stepOffset = 0.25f;
                foreach (var fl in flockList) fl.PlayerHero = hero.transform;
                foreach (var br in brainList) br.PlayerHero = hero.transform;
            }
            var robot = PlaceCharacter("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-2.4f, 0f, 6.8f), 155f);
            var george = PlaceCharacter("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(3.4f, 0f, 6.6f), -155f);
            var leela = PlaceCharacter("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(5.8f, 0f, 6.0f), -140f);
            var compList = new List<CompanionFollower>();
            var offs = new[] { new Vector3(-2.8f, 0f, -0.8f), new Vector3(2.8f, 0f, -0.8f), new Vector3(5.0f, 0f, -1.5f) };
            var cos = new[] { robot, george, leela };
            for (int i = 0; i < cos.Length; i++)
            {
                if (cos[i] == null) continue;
                var cf = cos[i]!.AddComponent<CompanionFollower>();
                cf.Leader = hero != null ? hero.transform : null; cf.FollowOffset = offs[i];
                compList.Add(cf);
            }
            var ranger = PlaceCharacter("Assets/ThirdParty/NPCs/Ped_Mike.glb", "Meadow_Ranger_Mike", 1.76f, new Vector3(-5.2f, 0f, 10.2f), 90f);
            if (ranger != null)
            {
                var ai = ranger.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Mike"; ai.Archetype = NpcArchetype.FriendlyNeighbor;
                ai.PlayerHero = hero != null ? hero.transform : null;
                ai.Waypoints = new[] { new Vector3(-5.2f, 0f, 10.2f), new Vector3(11.5f, 0f, 10.2f) };
                ai.WalkSpeed = 1.25f; ai.JogSpeed = 2.6f;
            }

            // 11. System, Camera, Travel, Weather, Wind, Gentle Audio, Battery
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 1500f; cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var travel = sysGo.AddComponent<SceneTravelManager>();
            travel.ActiveSceneLabel = "Meadow";
            var atmo = sysGo.AddComponent<DayNightAtmosphere>();
            atmo.SunLight = sun; atmo.FillLight = fill;
            atmo.FestiveLamps = festiveLamps.ToArray();
            atmo.Vehicles = allCars.ToArray();
            atmo.Apply(TimePreset.Day);

            var wind = sysGo.AddComponent<WindAndNatureSystem>(); wind.BaseWind = 0.24f;
            var audioSys = sysGo.AddComponent<NatureAudioEngine>();
            audioSys.ListenerTarget = hero != null ? hero.transform : camGo.transform;
            var battery = sysGo.AddComponent<LaptopBatteryMonitor>(); battery.Bridge = bridge;
            var weather = sysGo.AddComponent<DecemberAtmosphere>();
            weather.FollowTarget = hero != null ? hero.transform : camGo.transform;

            var input = sysGo.AddComponent<OryonInputController>();
            input.Hero = hero != null ? hero.transform : null;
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
            Debug.Log($"[ORYON] Meadow Audit: renderers={total}, missing_or_pink={pink}, meshColliders={mCols}, cars={allCars.Count}");

            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] {
                new EditorBuildSettingsScene(HomeScenePath, true),
                new EditorBuildSettingsScene(PuranaduScenePath, true),
                new EditorBuildSettingsScene(CampingScenePath, true),
                new EditorBuildSettingsScene(ScenePath, true)
            };
            AssetDatabase.SaveAssets();

            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(16f, 24f, 34f), new Vector3(-2f, 1.5f, -4f), Path.Combine(ShotDir, "unity_meadow_overview.png"));
            RenderShot(cam, new Vector3(2.2f, 3.6f, 12.2f), new Vector3(4.0f, 2.5f, -8.5f), Path.Combine(ShotDir, "unity_meadow_cabin_crew.png"));
            RenderShot(cam, new Vector3(-11.2f, 4.4f, 10.6f), new Vector3(-15.5f, -0.2f, 1.5f), Path.Combine(ShotDir, "unity_meadow_pond_wildlife.png"));
            RenderShot(cam, new Vector3(0.0f, 6.2f, 33.5f), new Vector3(0f, 5.2f, 4.0f), Path.Combine(ShotDir, "unity_meadow_vehicles_birds.png"));
            RenderShot(cam, new Vector3(135f, 2.2f, -132.2f), new Vector3(135f, 1.3f, -138.2f), Path.Combine(ShotDir, "unity_meadow_interior_tv.png"));

            camGo.transform.position = new Vector3(2.2f, 3.6f, 14.2f);
            camGo.transform.LookAt(new Vector3(3.0f, 2.0f, -6.5f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 7 Earth_Meadow built & registered cleanly.");
        }

        private static void ApplyCabinMaterials(GameObject cabin, Shader urpLit)
        {
            Material MakeTex(string name, string diffFile, string? nrmFile, Color col, float smooth = 0.14f)
            {
                var m = CreateSimpleMat(urpLit, name, col, smooth);
                var td = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/{diffFile}");
                if (td != null) m.SetTexture("_BaseMap", td);
                if (nrmFile != null)
                {
                    var tn = LoadNormal($"{TexDir}/{nrmFile}");
                    if (tn != null) { m.SetTexture("_BumpMap", tn); m.SetFloat("_BumpScale", 0.55f); m.EnableKeyword("_NORMALMAP"); }
                }
                return m;
            }
            var walls = MakeTex("Mat_CabinWalls", "cabin_walls_diff.jpg", "cabin_walls_nrm.jpg", new Color(1.42f, 1.36f, 1.24f), 0.14f);
            var wood  = MakeTex("Mat_CabinWood",  "cabin_wood_diff.jpg",  "cabin_wood_nrm.jpg",  new Color(1.38f, 1.26f, 1.10f), 0.16f);
            var trim  = MakeTex("Mat_CabinTrim",  "cabin_trim_diff.jpg",  "cabin_trim_nrm.jpg",  new Color(1.35f, 1.30f, 1.20f), 0.18f);
            var curt  = MakeTex("Mat_CabinCurtain","cabin_curtain_diff.jpg", null, new Color(1.25f, 1.20f, 1.12f), 0.10f);
            var glass = CreateEmissiveMat(urpLit, "Mat_CabinGlass", new Color(0.88f, 0.72f, 0.42f), new Color(1.1f, 0.80f, 0.36f));
            var lamp  = CreateEmissiveMat(urpLit, "Mat_CabinLamp", new Color(1f, 0.88f, 0.62f), new Color(3.2f, 2.2f, 1.0f));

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

        private static void BuildMeadowFences(Shader urpLit, Transform parent)
        {
            var woodMat = CreateSimpleMat(urpLit, "Mat_FenceWood", new Color(0.46f, 0.32f, 0.20f), 0.10f);
            var stoneMat = CreateSimpleMat(urpLit, "Mat_FenceStone", new Color(0.48f, 0.46f, 0.42f), 0.10f);
            void Segment(Vector3 a, Vector3 b, string tag)
            {
                Vector3 d = b - a; float len = d.magnitude;
                if (len < 0.5f) return;
                Vector3 mid = (a + b) * 0.5f;
                float yaw = Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
                var seg = new GameObject($"Fence_{tag}");
                seg.transform.SetParent(parent, false);
                seg.transform.position = mid;
                seg.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                for (int r = 0; r < 2; r++)
                {
                    var rail = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    UnityEngine.Object.DestroyImmediate(rail.GetComponent<Collider>());
                    rail.transform.SetParent(seg.transform, false);
                    rail.transform.localPosition = new Vector3(0f, r == 0 ? 0.55f : 1.02f, 0f);
                    rail.transform.localScale = new Vector3(0.10f, 0.12f, len);
                    rail.GetComponent<Renderer>().sharedMaterial = woodMat;
                }
                int posts = Mathf.Max(2, Mathf.CeilToInt(len / 3.2f) + 1);
                for (int p = 0; p < posts; p++)
                {
                    float z = -len * 0.5f + len * p / (posts - 1);
                    var post = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    UnityEngine.Object.DestroyImmediate(post.GetComponent<Collider>());
                    post.transform.SetParent(seg.transform, false);
                    post.transform.localPosition = new Vector3(0f, 0.62f, z);
                    post.transform.localScale = new Vector3(0.18f, 1.24f, 0.18f);
                    post.GetComponent<Renderer>().sharedMaterial = (p == 0 || p == posts - 1) ? stoneMat : woodMat;
                }
                var col = seg.AddComponent<BoxCollider>();
                col.center = new Vector3(0f, 0.65f, 0f);
                col.size = new Vector3(0.24f, 1.3f, len);
            }
            // Split-rail pasture fence flanking the meadow lane (leaving wide 12m central entrance gate!)
            Segment(new Vector3(-28f, 0f, 11.2f), new Vector3(-4.5f, 0f, 11.2f), "LaneW");
            Segment(new Vector3( 11.5f, 0f, 11.2f), new Vector3(28f, 0f, 11.2f), "LaneE");
            Segment(new Vector3(-28f, 0f, -22f), new Vector3(28f, 0f, -22f), "NorthBack");
            Segment(new Vector3(28f, 0f, -22f), new Vector3(28f, 0f, 11.2f), "EastSide");
        }

        private static void BuildCabinInteriorAndPortals(Shader urpLit, Vector3 doorOutside, Transform cabinTransform, List<Light> festiveLamps)
        {
            var room = new GameObject("Meadow_Cabin_Interior");
            Vector3 rc = new Vector3(135f, 0f, -135f);
            room.transform.position = rc;
            var floorMat = CreateSimpleMat(urpLit, "Mat_CabFloor", new Color(0.42f, 0.28f, 0.16f), 0.20f);
            var wallMat  = CreateSimpleMat(urpLit, "Mat_CabWall",  new Color(0.90f, 0.84f, 0.74f), 0.08f);
            var rugMat   = CreateSimpleMat(urpLit, "Mat_CabRug",   new Color(0.24f, 0.46f, 0.30f), 0.06f);
            var woodMat  = CreateSimpleMat(urpLit, "Mat_CabConsole", new Color(0.28f, 0.18f, 0.10f), 0.24f);
            void Box(string n, Vector3 lp, Vector3 sc, Material m)
            {
                var b = GameObject.CreatePrimitive(PrimitiveType.Cube);
                b.name = n; b.transform.SetParent(room.transform, false);
                b.transform.localPosition = lp; b.transform.localScale = sc; b.GetComponent<Renderer>().sharedMaterial = m;
            }
            Box("CabFloor", new Vector3(0f, -0.1f, 0f), new Vector3(10.0f, 0.2f, 8.2f), floorMat);
            Box("CabRug",   new Vector3(0f, 0.02f, 0f), new Vector3(4.8f, 0.02f, 3.4f), rugMat);
            Box("CabCeil",  new Vector3(0f, 4.1f, 0f),  new Vector3(10.0f, 0.2f, 8.2f), wallMat);
            Box("CabN", new Vector3(0f, 2f, -4.0f), new Vector3(10.0f, 4.2f, 0.25f), wallMat);
            Box("CabS", new Vector3(0f, 2f,  4.0f), new Vector3(10.0f, 4.2f, 0.25f), wallMat);
            Box("CabW", new Vector3(-4.9f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.2f), wallMat);
            Box("CabE", new Vector3( 4.9f, 2f, 0f), new Vector3(0.25f, 4.2f, 8.2f), wallMat);

            // Real D:\3d Interactive TV on wooden media console straight across from Sofa!
            Box("TV_Console", new Vector3(0f, 0.36f, -3.25f), new Vector3(2.4f, 0.72f, 0.65f), woodMat);
            var tvGo = PlaceStatic("Assets/ThirdParty/Furniture/TV.glb", "Cabin_SmartTV", room.transform, 1.05f, rc + new Vector3(0f, 0.72f, -3.22f), 0f, false);
            if (tvGo != null)
            {
                var tvComp = tvGo.AddComponent<InteractiveTV>();
                Renderer? screenR = null;
                foreach (var r in tvGo.GetComponentsInChildren<Renderer>(true))
                    if (r.name.ToLowerInvariant().Contains("screen")) { screenR = r; break; }
                tvComp.ScreenRenderer = screenR;
                var tg = new GameObject("TV_ScreenGlow"); tg.transform.SetParent(tvGo.transform, false); tg.transform.localPosition = new Vector3(0f, 0.55f, 0.45f);
                var tl = tg.AddComponent<Light>(); tl.type = LightType.Point; tl.range = 7f; tl.intensity = 5.5f;
                tvComp.ScreenGlow = tl;
            }

            PlaceStatic("Assets/ThirdParty/Furniture/Sofa.glb", "Cab_Sofa", room.transform, 1.05f, rc + new Vector3(0f, 0f, 0.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Props/Table.glb", "Cab_CoffeeTable", room.transform, 0.55f, rc + new Vector3(0f, 0f, -1.2f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/DoubleBed.glb", "Cab_Bed", room.transform, 1.15f, rc + new Vector3(3.1f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Bookcase.glb", "Cab_Bookcase", room.transform, 2.2f, rc + new Vector3(-4.1f, 0f, 0.4f), 90f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Desk.glb", "Cab_Desk", room.transform, 0.95f, rc + new Vector3(-3.4f, 0f, -2.5f), 0f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Cab_DeskChair", room.transform, 0.92f, rc + new Vector3(-3.4f, 0f, -1.6f), 180f, true);
            PlaceStatic("Assets/ThirdParty/Furniture/Houseplant.glb", "Cab_Plant", room.transform, 1.35f, rc + new Vector3(4.0f, 0f, 2.8f), 0f, false);
            var il = new GameObject("CabLamp"); il.transform.SetParent(room.transform, false); il.transform.localPosition = new Vector3(0f, 3.6f, 0f);
            var pl = il.AddComponent<Light>(); pl.type = LightType.Point; pl.color = new Color(1f, 0.88f, 0.68f); pl.intensity = 22f; pl.range = 18f; festiveLamps.Add(pl);

            // Real animated swinging wooden door hinge attached directly to Meadow_CozyCabin door!
            DoorHingeAnimator? hingeComp = null;
            foreach (var t in cabinTransform.GetComponentsInChildren<Transform>(true))
            {
                if (t.name.ToLowerInvariant().Contains("door_mesh"))
                {
                    var pivot = new GameObject("Cabin_DoorHinge");
                    pivot.transform.SetParent(t.parent, true);
                    pivot.transform.position = t.position;
                    t.SetParent(pivot.transform, true);
                    hingeComp = pivot.AddComponent<DoorHingeAnimator>();
                    break;
                }
            }

            var enterGo = new GameObject("Meadow_Cabin_Enter"); enterGo.transform.position = doorOutside;
            var ep = enterGo.AddComponent<BuildingDoorPortal>();
            ep.Label = "Cozy Meadow Cabin"; ep.PromptAction = "enter"; ep.IsExitDoor = false;
            ep.DestinationPosition = rc + new Vector3(0f, 0.06f, 2.8f); ep.DestinationYaw = 180f; ep.InteractRadius = 5.4f;
            ep.DoorHinge = hingeComp;
            var exitGo = new GameObject("Meadow_Cabin_Exit"); exitGo.transform.position = rc + new Vector3(0f, 0.05f, 3.4f);
            var xp = exitGo.AddComponent<BuildingDoorPortal>();
            xp.Label = "Meadow Exterior"; xp.PromptAction = "exit"; xp.IsExitDoor = true;
            xp.DestinationPosition = doorOutside + new Vector3(0f, 0.06f, 1.2f); xp.DestinationYaw = 0f; xp.InteractRadius = 4.5f;
        }

        private static void BuildMeadowPond(Shader urpLit, Texture2D? dirtTex, Texture2D? dirtNrm, Vector3 center)
        {
            var root = new GameObject("Meadow_Pond");
            root.transform.position = center;
            var bedMat = new Material(urpLit) { name = "Mat_MeadowPondBed" };
            if (dirtTex != null) { bedMat.SetTexture("_BaseMap", dirtTex); bedMat.SetTextureScale("_BaseMap", new Vector2(3.5f, 3.5f)); }
            if (dirtNrm != null) { bedMat.SetTexture("_BumpMap", dirtNrm); bedMat.SetFloat("_BumpScale", 0.65f); bedMat.EnableKeyword("_NORMALMAP"); }
            bedMat.SetColor("_BaseColor", new Color(0.46f, 0.42f, 0.34f));
            bedMat.SetFloat("_Smoothness", 0.25f);
            SaveMat(bedMat, $"{MatDir}/Mat_MeadowPondBed.mat");

            var bed = GameObject.CreatePrimitive(PrimitiveType.Cube);
            bed.name = "Pond_Bed"; bed.transform.SetParent(root.transform, false);
            bed.transform.localPosition = new Vector3(0f, -0.78f, 0f);
            bed.transform.localScale = new Vector3(12.2f, 0.24f, 12.2f);
            bed.GetComponent<Renderer>().sharedMaterial = bedMat;

            var waterMat = AssetDatabase.LoadAssetAtPath<Material>("Assets/ThirdParty/Camping/Materials/Mat_RealisticPondWater.mat")
                ?? new Material(Shader.Find("Oryon/RealisticWater") ?? urpLit);
            var surface = GameObject.CreatePrimitive(PrimitiveType.Plane);
            surface.name = "Pond_Water";
            UnityEngine.Object.DestroyImmediate(surface.GetComponent<Collider>());
            surface.transform.SetParent(root.transform, false);
            surface.transform.localPosition = new Vector3(0f, -0.06f, 0f);
            surface.transform.localScale = new Vector3(1.16f, 1.0f, 1.16f);
            surface.GetComponent<Renderer>().sharedMaterial = waterMat;
            surface.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;

            var padPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/Lilypad.glb");
            for (int i = 0; i < 5; i++)
            {
                if (padPrefab == null) break;
                float ang = i * 1.25f;
                Vector3 lp = center + new Vector3(Mathf.Cos(ang) * 2.5f, -0.02f, Mathf.Sin(ang) * 2.2f);
                var pad = (GameObject)PrefabUtility.InstantiatePrefab(padPrefab);
                pad.name = $"Pond_Lilypad_{i}"; pad.transform.SetParent(root.transform, false);
                pad.transform.rotation = Quaternion.Euler(0f, i * 60f, 0f);
                var pb = CalcBounds(pad);
                float sp = Mathf.Max(pb.size.x, pb.size.z);
                if (sp > 0.001f) pad.transform.localScale *= (1.0f / sp);
                var pb1 = CalcBounds(pad);
                pad.transform.position += new Vector3(lp.x - pb1.center.x, lp.y - pb1.min.y, lp.z - pb1.center.z);
                var ws = pad.AddComponent<WaterShifter>(); ws.OrbitSwim = false; ws.PhaseOffset = i * 1.1f; ws.BobHeight = 0.022f;
            }
            for (int i = 0; i < 4; i++)
            {
                var fp = center + new Vector3(Mathf.Cos(i * 1.6f) * 1.9f, -0.26f, Mathf.Sin(i * 1.6f) * 1.9f);
                var fish = PlaceCharacter("Assets/ThirdParty/Puranadu/Fish.glb", $"Pond_Fish_{i}", 0.36f, fp, 0f);
                if (fish != null)
                {
                    fish.transform.SetParent(root.transform, true); fish.transform.position = fp;
                    var ws = fish.AddComponent<WaterShifter>();
                    ws.OrbitSwim = true; ws.OrbitCenter = center + Vector3.down * 0.26f; ws.OrbitRadius = 1.75f + i * 0.42f; ws.SwimSpeed = 0.72f; ws.PhaseOffset = i * 1.57f;
                }
            }
            for (int i = 0; i < 12; i++)
            {
                float ang = i * (Mathf.PI * 2f / 12f) + 0.12f;
                RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsBankPath, $"Pond_Bank_{i}", root.transform,
                    1.0f + (i % 3) * 0.25f, center + new Vector3(Mathf.Cos(ang) * 5.2f, -0.35f, Mathf.Sin(ang) * 5.2f), ang * Mathf.Rad2Deg + 90f, true, new Color(1.30f, 1.38f, 1.15f), 78f);
            }
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MsLogPath, "Pond_Log", root.transform, 0.76f, center + new Vector3(4.0f, -0.18f, 3.2f), 135f, true, new Color(1.25f, 1.28f, 1.10f));
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.RockTreePath, "Pond_BonsaiRock", root.transform, 6.2f, center + new Vector3(-4.8f, -0.15f, -4.4f), 38f, true);
        }

        private static void BuildMeadowPalms(Shader urpLit)
        {
            var palmsRoot = new GameObject("Meadow_Palms");
            var barkMat = CreateSimpleMat(urpLit, "Mat_MeadowPalmBark", new Color(0.32f, 0.21f, 0.13f), 0.08f);
            var leafMat = CreateSimpleMat(urpLit, "Mat_MeadowPalmLeaf", new Color(0.14f, 0.38f, 0.11f), 0.16f);
            var nutMat = CreateSimpleMat(urpLit, "Mat_MeadowCoconut", new Color(0.28f, 0.16f, 0.08f), 0.14f);
            Vector4[] spots = {
                new(-7.4f, 0f,  8.6f, 10.0f), new(-21.8f, 0f,  8.2f, 10.4f),
                new(-21.6f, 0f, -5.2f, 9.8f), new(18.5f, 0f,  6.5f, 10.2f),
            };
            var palmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/CoconutPalm.glb");
            for (int i = 0; i < spots.Length; i++)
            {
                if (palmPrefab == null) break;
                var sp = spots[i];
                var palm = (GameObject)PrefabUtility.InstantiatePrefab(palmPrefab);
                palm.name = $"Palm_{i}"; palm.transform.SetParent(palmsRoot.transform, false);
                PrefabUtility.UnpackPrefabInstance(palm, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                palm.transform.rotation = Quaternion.Euler(0f, i * 67f, 0f);
                foreach (var r in palm.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.sharedMaterials.Any(m => m != null && m.name.Contains("Material.002")))
                        UnityEngine.Object.DestroyImmediate(r.gameObject);
                NormalizeAndGround(palm, sp.w, new Vector3(sp.x, sp.y, sp.z));
                foreach (var r in palm.GetComponentsInChildren<Renderer>(true))
                {
                    var ms = r.sharedMaterials;
                    for (int k = 0; k < ms.Length; k++)
                    {
                        string mn = ms[k] != null ? ms[k].name : "";
                        ms[k] = mn.Contains("Material.003") ? leafMat : (mn.Contains("Material.004") ? nutMat : barkMat);
                    }
                    r.sharedMaterials = ms;
                }
                Vector3[] pts = SampleCurvedTrunkLocal(palm, 6);
                Vector3 ls = palm.transform.lossyScale;
                float radL = 0.50f / Mathf.Max(0.01f, (Mathf.Abs(ls.x) + Mathf.Abs(ls.z)) * 0.5f);
                int[] sa = { 0, 2, 4 }, sb = { 2, 4, 5 };
                for (int s = 0; s < sa.Length; s++)
                {
                    var cap = palm.AddComponent<CapsuleCollider>();
                    cap.center = (pts[sa[s]] + pts[sb[s]]) * 0.5f; cap.radius = radL;
                    cap.height = Mathf.Max(radL * 2.1f, Mathf.Abs(pts[sb[s]].y - pts[sa[s]].y) + radL * 1.4f);
                }
                var cl = palm.AddComponent<PalmClimber>();
                cl.Label = $"Meadow Coconut Tree #{i + 1}"; cl.ClimbHeight = sp.w * 0.72f;
                cl.TrunkOffsetRadius = 0.58f; cl.InteractRadius = 4.2f; cl.LocalTrunkPoints = pts;
            }
        }

        private static Vector3[] SampleCurvedTrunkLocal(GameObject palm, int slices)
        {
            MeshFilter? mf = null;
            foreach (var r in palm.GetComponentsInChildren<Renderer>(true))
                if (r.sharedMaterials.Any(m => m != null && m.name.Contains("MeadowPalmBark")))
                { mf = r.GetComponent<MeshFilter>(); if (mf != null && mf.sharedMesh != null) break; }
            if (mf == null || mf.sharedMesh == null)
            { var fb = new Vector3[slices]; for (int i = 0; i < slices; i++) fb[i] = new Vector3(0f, i * 1.1f, 0f); return fb; }
            Vector3[] vs = mf.sharedMesh.vertices; var lv = new Vector3[vs.Length];
            float minY = float.MaxValue, maxY = float.MinValue;
            for (int i = 0; i < vs.Length; i++)
            {
                lv[i] = palm.transform.InverseTransformPoint(mf.transform.TransformPoint(vs[i]));
                if (lv[i].y < minY) minY = lv[i].y; if (lv[i].y > maxY) maxY = lv[i].y;
            }
            Vector3[] pts = new Vector3[slices]; float span = Mathf.Max(0.01f, maxY - minY);
            for (int s = 0; s < slices; s++)
            {
                float y0 = minY + span * s / slices, y1 = minY + span * (s + 1) / slices;
                Vector3 sum = Vector3.zero; int c = 0;
                for (int i = 0; i < lv.Length; i++) if (lv[i].y >= y0 && lv[i].y <= y1 + (s == slices - 1 ? 0.01f : 0f)) { sum += lv[i]; c++; }
                pts[s] = c > 0 ? sum / c : new Vector3(0f, (y0 + y1) * 0.5f, 0f);
            }
            pts[0].y = minY; return pts;
        }

        private static Texture2D? LoadNormal(string path)
        {
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti != null && ti.textureType != TextureImporterType.NormalMap) { ti.textureType = TextureImporterType.NormalMap; ti.SaveAndReimport(); }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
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
                var paint = CreateSimpleMat(urpLit, $"{goName}_Paint", paintOverride.Value, 0.86f, 0.65f);
                var tire = CreateSimpleMat(urpLit, $"{goName}_Tire", new Color(0.11f, 0.11f, 0.12f), 0.18f);
                var glass = CreateSimpleMat(urpLit, $"{goName}_Glass", new Color(0.12f, 0.18f, 0.25f), 0.94f, 0.55f);
                var rim = CreateSimpleMat(urpLit, $"{goName}_Rim", new Color(0.75f, 0.77f, 0.80f), 0.88f, 0.85f);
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
                        else if (mn.Contains("white") || mn.Contains("paint")) ms[i] = paint;
                        else if (mn.Contains("grey") || mn.Contains("gray")) ms[i] = rim;
                    }
                    r.sharedMaterials = ms;
                }
            }
            var rawB = CalcBounds(model);
            float maxS = Mathf.Max(rawB.size.x, Mathf.Max(rawB.size.y, rawB.size.z));
            if (maxS > 0.001f) model.transform.localScale *= (targetMaxSpan / maxS);
            var sb = CalcBounds(model);
            model.transform.position += new Vector3(-sb.center.x, -sb.min.y, -sb.center.z);
            List<Transform> FindWheels(string[] keys)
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
            var fNodes = FindWheels(frontKeys); var rNodes = FindWheels(rearKeys);
            var allW = fNodes.Concat(rNodes).ToList();
            if (allW.Count > 0) model.transform.position += new Vector3(0f, -allW.Min(w => CalcBounds(w.gameObject).min.y), 0f);
            (Transform st, Transform sp, float rad) Wrap(Transform wn)
            {
                var wb = CalcBounds(wn.gameObject);
                var st = new GameObject($"{wn.name}_SteerPivot"); st.transform.SetParent(root.transform, false); st.transform.position = wb.center; st.transform.rotation = root.transform.rotation;
                var sp = new GameObject($"{wn.name}_SpinPivot"); sp.transform.SetParent(st.transform, false); wn.SetParent(sp.transform, true);
                return (st.transform, sp.transform, Mathf.Max(0.20f, wb.extents.y));
            }
            var fSt = new List<Transform>(); var fSp = new List<Transform>(); var fR = new List<float>();
            foreach (var wn in fNodes) { var (st, sp, rad) = Wrap(wn); fSt.Add(st); fSp.Add(sp); fR.Add(rad); }
            var rSp = new List<Transform>(); var rR = new List<float>();
            foreach (var wn in rNodes) { var (_, sp, rad) = Wrap(wn); rSp.Add(sp); rR.Add(rad); }
            var fb = CalcBounds(root);
            var bc = root.AddComponent<BoxCollider>();
            bc.center = root.transform.InverseTransformPoint(fb.center);
            bc.size = new Vector3(fb.size.x * 0.96f, fb.size.y * 0.92f, fb.size.z * 0.96f);
            var rb = root.AddComponent<Rigidbody>();
            rb.useGravity = false; rb.isKinematic = true; rb.interpolation = RigidbodyInterpolation.Interpolate;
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
            var hls = new List<Light>();
            for (int side = -1; side <= 1; side += 2)
            {
                var sl = new GameObject($"Spot_{side}"); sl.transform.SetParent(root.transform, false);
                sl.transform.localPosition = new Vector3(side * fb.extents.x * 0.65f, fb.min.y + 0.72f, fb.max.z + 0.05f);
                sl.transform.localRotation = Quaternion.Euler(8f, 0f, 0f);
                var spL = sl.AddComponent<Light>(); spL.type = LightType.Spot; spL.color = new Color(1f, 0.94f, 0.78f);
                spL.intensity = 18f; spL.range = 32f; spL.spotAngle = 56f; spL.enabled = true; hls.Add(spL);
            }
            ctrl.Headlights = hls.ToArray();
            root.transform.position = pos; root.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            return ctrl;
        }

        private static GameObject? PlaceStatic(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, bool addBoxCollider)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name; go.transform.SetParent(parent, false);
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            NormalizeAndGround(go, targetH, pos);
            if (addBoxCollider)
            {
                var b = CalcBounds(go); var bc = go.AddComponent<BoxCollider>();
                bc.center = go.transform.InverseTransformPoint(b.center);
                Vector3 ls = go.transform.lossyScale;
                bc.size = new Vector3(b.size.x / Mathf.Max(0.001f, Mathf.Abs(ls.x)), b.size.y / Mathf.Max(0.001f, Mathf.Abs(ls.y)), b.size.z / Mathf.Max(0.001f, Mathf.Abs(ls.z)));
            }
            return go;
        }

        private static GameObject? PlaceCharacter(string path, string name, float targetH, Vector3 pos, float yaw)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name; go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            var legacy = go.GetComponentInChildren<Animation>(true);
            if (legacy != null)
            {
                string? idle = CompanionFollower.FindClip(legacy, new[] { "idle", "standing" });
                if (!string.IsNullOrEmpty(idle) && legacy[idle]?.clip != null)
                { legacy[idle].clip.SampleAnimation(legacy.gameObject, 0.25f); legacy.clip = legacy[idle].clip; legacy.playAutomatically = true; legacy.wrapMode = WrapMode.Loop; }
            }
            NormalizeAndGround(go, targetH, pos);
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
            m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", emission); EditorUtility.SetDirty(m); return m;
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
            var b0 = CalcBounds(go);
            if (targetH > 0f && b0.size.y > 0.001f) go.transform.localScale *= (targetH / b0.size.y);
            var b1 = CalcBounds(go);
            go.transform.position += new Vector3(pos.x - b1.center.x, pos.y - b1.min.y, pos.z - b1.center.z);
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
