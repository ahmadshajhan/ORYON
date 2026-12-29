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
    public static class BuildCampingScene
    {
        private const string HomeScenePath = "Assets/Scenes/Earth/Earth_Home.unity";
        private const string PuranaduScenePath = "Assets/Scenes/Earth/Earth_Puranadu.unity";
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Camping.unity";
        private const string MatDir = "Assets/ThirdParty/Camping/Materials";
        private const string TexDir = "Assets/ThirdParty/Camping/Textures";
        private const string ShotDir = @"C:\Assistant\data";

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

            // 1. Cozy Golden Forest Twilight Sky & Lighting
            var skyShader = Shader.Find("Skybox/Procedural");
            if (skyShader != null)
            {
                var skyMat = new Material(skyShader) { name = "Mat_CampingSky" };
                if (skyMat.HasProperty("_SunSize")) skyMat.SetFloat("_SunSize", 0.036f);
                if (skyMat.HasProperty("_AtmosphereThickness")) skyMat.SetFloat("_AtmosphereThickness", 0.95f);
                if (skyMat.HasProperty("_SkyTint")) skyMat.SetColor("_SkyTint", new Color(0.24f, 0.36f, 0.62f));
                if (skyMat.HasProperty("_GroundColor")) skyMat.SetColor("_GroundColor", new Color(0.14f, 0.22f, 0.14f));
                if (skyMat.HasProperty("_Exposure")) skyMat.SetFloat("_Exposure", 1.0f);
                SaveMat(skyMat, $"{MatDir}/Mat_CampingSky.mat");
                RenderSettings.skybox = skyMat;
            }

            var sunGo = new GameObject("SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.80f, 0.56f);
            sun.intensity = 1.38f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(24f, -38f, 0f);

            var fillGo = new GameObject("CoolFillLight");
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.56f, 0.72f, 0.96f);
            fill.intensity = 0.46f;
            fillGo.transform.rotation = Quaternion.Euler(48f, 142f, 0f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.46f, 0.56f, 0.76f);
            RenderSettings.ambientEquatorColor = new Color(0.36f, 0.40f, 0.30f);
            RenderSettings.ambientGroundColor = new Color(0.20f, 0.28f, 0.16f);
            RenderSettings.fog = true;
            RenderSettings.fogColor = new Color(0.30f, 0.40f, 0.40f);
            RenderSettings.fogDensity = 0.0044f;

            // 2. Ground Forest Meadow split cleanly around recessed Pond Basin (X=10.8..22.2, Z=-8.2..3.2)
            //    Using organic woodland floor ground_diffuse.jpg + normal map (NOT striped blade atlas!)
            //    and REAL landscape.rar Dirt02 PBR for the woodland track! (4 BoxCollider slabs -> 0 MeshColliders!)
            var envRoot = new GameObject("Camping_Ground");
            var groundTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/ground_diffuse.jpg");
            var groundNrm = LoadNormal($"{TexDir}/ground_normal.jpg");
            var dirtTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/land_dirt_diff.jpg")
                ?? AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/ground_diffuse.jpg");
            var dirtNrm = LoadNormal($"{TexDir}/land_dirt_nrm.jpg") ?? groundNrm;

            Material MakeGroundSlabMat(string name, float tileX, float tileZ)
            {
                var m = new Material(urpLit) { name = name };
                if (groundTex != null) { m.SetTexture("_BaseMap", groundTex); m.SetTextureScale("_BaseMap", new Vector2(tileX, tileZ)); }
                if (groundNrm != null) { m.SetTexture("_BumpMap", groundNrm); m.SetFloat("_BumpScale", 0.50f); m.EnableKeyword("_NORMALMAP"); }
                m.SetColor("_BaseColor", new Color(0.84f, 0.96f, 0.72f));
                m.SetFloat("_Smoothness", 0.08f);
                SaveMat(m, $"{MatDir}/{name}.mat");
                return m;
            }
            void SpawnGroundSlab(string name, float x0, float x1, float z0, float z1)
            {
                float w = x1 - x0, d = z1 - z0;
                var slab = GameObject.CreatePrimitive(PrimitiveType.Cube);
                slab.name = name;
                slab.transform.SetParent(envRoot.transform, false);
                slab.transform.position = new Vector3((x0 + x1) * 0.5f, -0.35f, (z0 + z1) * 0.5f);
                slab.transform.localScale = new Vector3(w, 0.70f, d);
                slab.GetComponent<Renderer>().sharedMaterial = MakeGroundSlabMat($"Mat_{name}", Mathf.Max(1f, w / 10f), Mathf.Max(1f, d / 10f));
            }
            SpawnGroundSlab("Camp_Ground_West",  -210f,  10.8f, -210f,  210f);
            SpawnGroundSlab("Camp_Ground_East",   22.2f, 210f,  -210f,  210f);
            SpawnGroundSlab("Camp_Ground_North",  10.8f,  22.2f, -210f,  -8.2f);
            SpawnGroundSlab("Camp_Ground_South",  10.8f,  22.2f,   3.2f,  210f);

            var mossMat = CreateSimpleMat(urpLit, "Mat_CampMoss", new Color(0.18f, 0.34f, 0.14f), 0.06f);
            var dirtMat = CreateSimpleMat(urpLit, "Mat_CampDirt", new Color(0.38f, 0.29f, 0.20f), 0.08f);

            var trailMat = new Material(urpLit) { name = "Mat_CampTrail" };
            if (dirtTex != null) { trailMat.SetTexture("_BaseMap", dirtTex); trailMat.SetTextureScale("_BaseMap", new Vector2(16f, 2.4f)); }
            if (dirtNrm != null) { trailMat.SetTexture("_BumpMap", dirtNrm); trailMat.SetFloat("_BumpScale", 0.55f); trailMat.EnableKeyword("_NORMALMAP"); }
            trailMat.SetColor("_BaseColor", new Color(0.92f, 0.80f, 0.66f));
            trailMat.SetFloat("_Smoothness", 0.08f);
            SaveMat(trailMat, $"{MatDir}/Mat_CampTrail.mat");

            var clearPad = GameObject.CreatePrimitive(PrimitiveType.Cube);
            clearPad.name = "Camp_Trail_Clearing";
            UnityEngine.Object.DestroyImmediate(clearPad.GetComponent<Collider>());
            clearPad.transform.SetParent(envRoot.transform);
            clearPad.transform.position = new Vector3(0f, 0.008f, 15.0f);
            clearPad.transform.localScale = new Vector3(130f, 0.025f, 9.2f);
            clearPad.GetComponent<Renderer>().sharedMaterial = trailMat;

            // Natural border stones edging the woodland dirt road
            var curbStoneMat = CreateSimpleMat(urpLit, "Mat_TrailStone", new Color(0.36f, 0.33f, 0.29f), 0.10f);
            var curbRng = new System.Random(101);
            for (int side = -1; side <= 1; side += 2)
            {
                for (float cx = -28f; cx <= 28f; cx += 4.2f)
                {
                    if (side == -1 && Mathf.Abs(cx) < 8.0f) continue; // open entrance to camp hearth
                    var st = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    st.name = $"TrailBorder_{side}_{cx:F0}";
                    UnityEngine.Object.DestroyImmediate(st.GetComponent<Collider>());
                    st.transform.SetParent(envRoot.transform, false);
                    st.transform.position = new Vector3(cx + (float)(curbRng.NextDouble() * 0.6 - 0.3), 0.06f, 15.0f + side * 4.65f);
                    st.transform.localScale = new Vector3(0.55f + (float)curbRng.NextDouble() * 0.35f, 0.22f, 0.42f);
                    st.GetComponent<Renderer>().sharedMaterial = curbStoneMat;
                }
            }

            // 3. REAL D:\3d\camping(1).rar campsite — rotate -90° Y so BOTH tent openings face +Z toward our crew & campfire!
            //    Align the pack's own campfirestick cluster directly onto (0, 0, 1.5) so real bench logs ring the hearth!
            var campRoot = new GameObject("Camping_AssetPack");
            var festiveLamps = new List<Light>();
            var campPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Camping/camping_clean.glb");
            if (campPrefab != null)
            {
                var camp = (GameObject)PrefabUtility.InstantiatePrefab(campPrefab);
                camp.name = "Camping_Main_FBX";
                camp.transform.SetParent(campRoot.transform, false);
                PrefabUtility.UnpackPrefabInstance(camp, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                foreach (var mc in camp.GetComponentsInChildren<MeshCollider>(true))
                    UnityEngine.Object.DestroyImmediate(mc);
                ApplyCampingMaterials(camp, urpLit);

                foreach (var r in camp.GetComponentsInChildren<Renderer>(true).ToList())
                {
                    string rn = r.name.ToLowerInvariant();
                    if (rn.StartsWith("ground") || rn.Contains("tree2_sc_deciduous") || rn.Contains("tree1_sc_conifer"))
                        UnityEngine.Object.DestroyImmediate(r.gameObject);
                }

                camp.transform.localScale = Vector3.one * 1.35f;
                camp.transform.rotation = Quaternion.Euler(0f, -90f, 0f);
                var sb = CalcBounds(camp);
                var fireSticks = camp.GetComponentsInChildren<Renderer>(true)
                    .Where(r => r.name.ToLowerInvariant().Contains("campfirestick")).ToList();
                Vector3 anchorRef = sb.center;
                if (fireSticks.Count > 0)
                {
                    var fbSticks = fireSticks[0].bounds;
                    for (int k = 1; k < fireSticks.Count; k++) fbSticks.Encapsulate(fireSticks[k].bounds);
                    anchorRef = fbSticks.center;
                }
                // Ground directly on tent1 bottom (NOT sb.min.y which includes sunk conifer roots!),
                // and align the pack's campfiresticks squarely inside our stone hearth at (0, 0, 1.5)!
                float floorY = sb.min.y;
                var tentRef = camp.GetComponentsInChildren<Renderer>(true)
                    .FirstOrDefault(r => r.name.ToLowerInvariant().StartsWith("tent1"));
                if (tentRef != null) floorY = tentRef.bounds.min.y;
                camp.transform.position += new Vector3(0f - anchorRef.x, -floorY, 1.5f - anchorRef.z);
                var finalB = CalcBounds(camp);
                Debug.Log($"[ORYON] camping_clean.glb placed size={finalB.size:F2}m bounds={finalB.min:F1}..{finalB.max:F1} floorOffset={floorY:F2} renderers={camp.GetComponentsInChildren<Renderer>(true).Length}");
                foreach (var r in camp.GetComponentsInChildren<Renderer>(true))
                    if (r.name.ToLowerInvariant().StartsWith("wood_cylinder"))
                        Debug.Log($"[ORYON] {r.name} bounds={r.bounds.min:F1}..{r.bounds.max:F1}");

                // Warm cozy glow lighting up both tent fronts & red pillows + slim solid tent colliders
                foreach (var r in camp.GetComponentsInChildren<Renderer>(true))
                {
                    string rn = r.name.ToLowerInvariant();
                    if (rn.StartsWith("tent1") || rn.StartsWith("tent2"))
                    {
                        var tb = r.bounds;
                        Debug.Log($"[ORYON] {r.name} bounds={tb.min:F1}..{tb.max:F1}");
                        var tCol = campRoot.AddComponent<BoxCollider>();
                        tCol.center = campRoot.transform.InverseTransformPoint(tb.center);
                        tCol.size = new Vector3(tb.size.x * 0.85f, tb.size.y * 0.90f, tb.size.z * 0.85f);

                        var tGlow = new GameObject($"{r.name}_WarmGlow");
                        tGlow.transform.SetParent(campRoot.transform, false);
                        tGlow.transform.position = new Vector3(tb.center.x, 1.15f, tb.max.z + 0.95f);
                        var tgl = tGlow.AddComponent<Light>();
                        tgl.type = LightType.Point; tgl.color = new Color(1.0f, 0.72f, 0.36f); tgl.intensity = 7.5f; tgl.range = 8.5f;
                        festiveLamps.Add(tgl);
                    }
                }
            }

            // 4. Open-Sky Volumetric Campfire Hearth (NO plastic sphere! Real layered flames, smoke, sparks & burn recoil!)
            var fireGo = BuildAnimatedCampfire(urpLit, new Vector3(0f, 0f, 1.5f));
            var fireLight = fireGo.GetComponentInChildren<Light>();
            if (fireLight != null) festiveLamps.Add(fireLight);

            // Cozy Camp Seating & Warm Lanterns flanking wide clearing (no floating extra log behind fire!)
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Camp_Chair_L", campRoot.transform, 0.95f, new Vector3(-4.2f, 0f, 3.0f), 115f, true);
            PlaceStatic("Assets/ThirdParty/Props/Chair.glb", "Camp_Chair_R", campRoot.transform, 0.95f, new Vector3(4.2f, 0f, 3.0f), -115f, true);
            PlaceStatic("Assets/ThirdParty/Props/Lantern.glb", "Camp_Lantern_W", campRoot.transform, 0.95f, new Vector3(-5.2f, 0f, 4.8f), 0f, false);
            PlaceStatic("Assets/ThirdParty/Props/Lantern.glb", "Camp_Lantern_E", campRoot.transform, 0.95f, new Vector3(5.2f, 0f, 4.8f), 0f, false);

            var lW = new GameObject("LanternGlow_W"); lW.transform.SetParent(campRoot.transform, false); lW.transform.position = new Vector3(-5.2f, 1.2f, 4.8f);
            var lwL = lW.AddComponent<Light>(); lwL.type = LightType.Point; lwL.color = new Color(1f, 0.74f, 0.36f); lwL.intensity = 10f; lwL.range = 14f; festiveLamps.Add(lwL);
            var lE = new GameObject("LanternGlow_E"); lE.transform.SetParent(campRoot.transform, false); lE.transform.position = new Vector3(5.2f, 1.2f, 4.8f);
            var leL = lE.AddComponent<Light>(); leL.type = LightType.Point; leL.color = new Color(1f, 0.74f, 0.36f); leL.intensity = 10f; leL.range = 14f; festiveLamps.Add(leL);

            // 5. REAL Recessed Animated Woodland Pond (16.5, 0, -2.5) w/ Oryon/RealisticWater HLSL Shader + Megascans Rocks!
            BuildPond(urpLit, dirtTex, dirtNrm, new Vector3(16.5f, 0f, -2.5f));

            // 6. 6 Climbable Curved Coconut Palms framing the Pond & Camp Clearing (firmly on solid grass slabs!)
            BuildCampPalms(urpLit);

            // 7. REAL Photorealistic Forest (D:\3d Tree+1.glb & blendertimer-pine-tree-6099.glb — ZERO Quaternius blob trees!)
            var natureRoot = new GameObject("Camping_Forest");
            (Vector3 pos, Vector3 scale)[] ridges = {
                (new Vector3(-72f, -12f, -72f), new Vector3(115f, 46f, 70f)),
                (new Vector3( 12f, -14f, -86f), new Vector3(145f, 52f, 76f)),
                (new Vector3( 88f, -12f, -68f), new Vector3(115f, 44f, 70f)),
                (new Vector3(-104f, -14f, 0f), new Vector3(84f, 40f, 140f)),
                (new Vector3( 108f, -14f, 0f), new Vector3(84f, 40f, 140f)),
            };
            for (int r = 0; r < ridges.Length; r++)
            {
                var h = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                h.name = $"Camp_Ridge_{r}";
                h.transform.SetParent(natureRoot.transform);
                h.transform.position = ridges[r].pos;
                h.transform.localScale = ridges[r].scale;
                h.GetComponent<Renderer>().sharedMaterial = mossMat;
                UnityEngine.Object.DestroyImmediate(h.GetComponent<Collider>());
                var bc = h.AddComponent<BoxCollider>();
                bc.size = new Vector3(0.84f, 0.90f, 0.80f);
            }

            var foliageCache = new Dictionary<string, Material>();
            const string realDecid = "Assets/ThirdParty/Camping/Realistic/RealTree_Deciduous.glb";
            const string realPine  = "Assets/ThirdParty/Camping/Realistic/RealTree_Pine.glb";
            const string realRockTree = "Assets/ThirdParty/Camping/Realistic/RealRock_Tree.glb";
            const string msBank = "Assets/ThirdParty/Camping/Realistic/Megascans_MossyBank.glb";
            const string msLog  = "Assets/ThirdParty/Camping/Realistic/Megascans_MossyLog.glb";
            const string msStump = "Assets/ThirdParty/Camping/Realistic/Megascans_Stump.glb";

            var rng = new System.Random(2029);
            for (int i = 0; i < 42; i++)
            {
                float ang = (i / 42f) * Mathf.PI * 2f + (float)(rng.NextDouble() * 0.09);
                float rad = (i % 2 == 0) ? (21f + (float)rng.NextDouble() * 13f) : (34f + (float)rng.NextDouble() * 20f);
                float tx = Mathf.Cos(ang) * rad;
                float tz = Mathf.Sin(ang) * rad;
                if (tz > 10f && Mathf.Abs(tx) < 19f) continue;
                if (Vector2.Distance(new Vector2(tx, tz), new Vector2(16.5f, -2.5f)) < 8.8f) continue;
                bool isPine = (i % 3 == 0);
                float hgt = isPine ? (14.5f + (float)rng.NextDouble() * 8.5f) : (9.5f + (float)rng.NextDouble() * 6.5f);
                var tr = PlaceStatic(isPine ? realPine : realDecid, $"BgTree_{i}", natureRoot.transform,
                    hgt, new Vector3(tx, 0f, tz), (float)rng.NextDouble() * 360f, false);
                if (tr != null)
                {
                    FixFoliageMaterials(tr, isPine, foliageCache);
                    if (!isPine) tr.transform.position += new Vector3(0f, -0.35f, 0f);
                    var cap = tr.AddComponent<CapsuleCollider>();
                    cap.center = new Vector3(0f, 1.8f, 0f); cap.radius = 0.44f; cap.height = 3.8f;
                }
            }

            // Realistic Megascans Mossy Outcrops, Mossy Fallen Log, Lichen Stump & Gnarled Bonsai Boulder!
            PlaceStatic(msStump, "Camp_Megascans_Stump", natureRoot.transform, 1.05f, new Vector3(-6.4f, 0f, -2.8f), 42f, true);
            PlaceStatic(msLog, "Camp_Megascans_Log_W", natureRoot.transform, 0.72f, new Vector3(-9.2f, 0f, 3.8f), 118f, true);
            var heroRockTree = PlaceStatic(realRockTree, "Camp_RockTree_NW", natureRoot.transform, 6.2f, new Vector3(-11.5f, 0f, -10.5f), 28f, true);
            if (heroRockTree != null) heroRockTree.transform.position += new Vector3(0f, -0.15f, 0f);

            for (int i = 0; i < 10; i++)
            {
                float ang = i * (Mathf.PI * 2f / 10f) + 0.25f;
                float rad = 14f + (float)rng.NextDouble() * 11f;
                float bx = Mathf.Cos(ang) * rad;
                float bz = Mathf.Sin(ang) * rad - 2f;
                if (bz > 8.5f && Mathf.Abs(bx) < 15f) continue;
                if (Vector2.Distance(new Vector2(bx, bz), new Vector2(16.5f, -2.5f)) < 7.6f) continue;
                var sap = PlaceStatic(realDecid, $"ForestSapling_{i}", natureRoot.transform, 3.2f + (float)rng.NextDouble() * 1.4f, new Vector3(bx, 0f, bz), i * 53f, false);
                if (sap != null) { FixFoliageMaterials(sap, false, foliageCache); sap.transform.position += new Vector3(0f, -0.25f, 0f); }
            }
            for (int i = 0; i < 6; i++)
            {
                float ang = i * 1.05f + 0.4f;
                float rad = 12f + (float)rng.NextDouble() * 9f;
                float rx = Mathf.Cos(ang) * rad;
                float rz = Mathf.Sin(ang) * rad - 3f;
                if (rz > 8.5f && Mathf.Abs(rx) < 15f) continue;
                if (Vector2.Distance(new Vector2(rx, rz), new Vector2(16.5f, -2.5f)) < 7.2f) continue;
                var rk = PlaceStatic(msBank, $"ForestRock_{i}", natureRoot.transform, 0.85f + (float)rng.NextDouble() * 0.55f, new Vector3(rx, -0.08f, rz), i * 71f, true);
            }

            // REAL alpha-cutout multi-blade curved grass & pond reed crossed-quad clumps (ZERO blocky green sticks!)
            var grassCutMat = MakeCutoutMat(urpLit, "Mat_GrassClumpCutout", $"{TexDir}/grass_clump_cutout.png", 0.34f);
            var reedCutMat  = MakeCutoutMat(urpLit, "Mat_PondReedCutout", $"{TexDir}/pond_reed_cutout.png", 0.32f);
            for (int i = 0; i < 88; i++)
            {
                float gx = (float)(rng.NextDouble() * 56.0 - 28.0);
                float gz = (float)(rng.NextDouble() * 44.0 - 24.0);
                if (gz > 9.3f && gz < 20.8f) continue;
                if (Vector2.Distance(new Vector2(gx, gz), new Vector2(0f, 1.5f)) < 3.6f) continue;
                if (Vector2.Distance(new Vector2(gx, gz), new Vector2(0f, -3.5f)) < 3.6f) continue;
                if (Vector2.Distance(new Vector2(gx, gz), new Vector2(16.5f, -2.5f)) < 6.2f) continue;
                SpawnCutoutClump(natureRoot.transform, $"GrassClump_{i}", new Vector3(gx, 0f, gz),
                    1.10f + (float)rng.NextDouble() * 0.75f, 0.65f + (float)rng.NextDouble() * 0.40f, grassCutMat, (float)rng.NextDouble() * 180f);
            }
            for (int i = 0; i < 24; i++)
            {
                float ang = i * (Mathf.PI * 2f / 24f);
                Vector3 rp = new Vector3(16.5f + Mathf.Cos(ang) * 5.65f, -0.04f, -2.5f + Mathf.Sin(ang) * 5.65f);
                SpawnCutoutClump(natureRoot.transform, $"PondReed_{i}", rp, 1.35f + (float)rng.NextDouble() * 0.45f, 1.15f + (float)rng.NextDouble() * 0.45f, reedCutMat, i * 27f);
            }
            // Extra dense reed clusters explicitly tucking away all 4 slab corners!
            Vector3[] pondCorners = {
                new(11.1f, -0.04f,  2.9f), new(21.9f, -0.04f,  2.9f),
                new(11.1f, -0.04f, -7.9f), new(21.9f, -0.04f, -7.9f),
            };
            for (int c = 0; c < pondCorners.Length; c++)
            {
                SpawnCutoutClump(natureRoot.transform, $"PondCornerReedA_{c}", pondCorners[c], 1.85f, 1.40f, reedCutMat, c * 40f);
                SpawnCutoutClump(natureRoot.transform, $"PondCornerReedB_{c}", pondCorners[c] + new Vector3(c < 2 ? 0.8f : -0.8f, 0f, c % 2 == 0 ? -0.6f : 0.6f), 1.65f, 1.25f, grassCutMat, c * 75f);
            }

            // 8. Drivable Vehicles (Thunder flying UAZ + Crimson GT on wide south dirt clearing!)
            var fleetRoot = new GameObject("Vehicles");
            var allCars = new List<ThunderVehicleController>();
            var thunder = BuildCar(
                "Assets/ThirdParty/Thunder/Thunder_UAZ.glb", "Vehicle_Thunder", "Thunder", fleetRoot.transform,
                5.0f, new Vector3(10.5f, 0f, 15.0f), -90f, true, 24f, null, urpLit,
                new[] { "wheels_left_1", "wheels_right_1" }, new[] { "wheels_left_2", "wheels_right_2" }, new[] { "_whels" });
            if (thunder != null) allCars.Add(thunder);

            var crimsonGt = BuildCar(
                "Assets/ThirdParty/Vehicles/SportsCar.glb", "Vehicle_Crimson_GT", "Crimson GT", fleetRoot.transform,
                4.55f, new Vector3(-10.5f, 0f, 15.0f), 90f, false, 30f, new Color(0.72f, 0.06f, 0.10f), urpLit,
                new[] { "frontleftwheel", "frontrightwheel" }, new[] { "backwheels" });
            if (crimsonGt != null) allCars.Add(crimsonGt);

            // Extra real D:\3d fleet vehicles parked along the woodland road shoulders (clear of main drive lane!)
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "ShowCar_VW_Beetle", fleetRoot.transform, 4.2f, new Vector3(22.5f, 0f, 15.0f), -90f, new Color(0.92f, 0.78f, 0.34f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetCoupePath, "ShowCar_Coupe", fleetRoot.transform, 4.6f, new Vector3(-22.5f, 0f, 15.0f), 90f, new Color(0.22f, 0.42f, 0.68f), urpLit);

            // REAL D:\3d WILDLIFE with FULL Utility AI AnimalBrainAI + GrazingPatch + Boids Crows!
            var grazeRoot = new GameObject("Camping_GrazingPatches");
            grazeRoot.transform.SetParent(natureRoot.transform, false);
            RealisticNatureHelper.SpawnGrazingPatches(grazeRoot.transform, new[] {
                new Vector3(7.2f, 0f, 4.0f),   new Vector3(9.4f, 0f, 1.6f),   new Vector3(6.8f, 0f, -1.2f),
                new Vector3(-7.6f, 0f, -0.4f), new Vector3(-11.4f, 0f, 2.2f), new Vector3(-9.2f, 0f, 6.2f),
                new Vector3(13.8f, 0f, 6.2f),  new Vector3(18.6f, 0f, 5.6f),  new Vector3(10.2f, 0f, -2.5f),
                new Vector3(-18f, 0f, -6f),    new Vector3(-24f, 0f, 2f),     new Vector3(-19f, 0f, 8f),
            }, grassCutMat);

            var flockList = RealisticNatureHelper.SpawnBoidsFlock(natureRoot.transform, null, new Vector3(2f, 13.5f, -2f), 26f, 7.5f, 20.5f, 8, new[] {
                new Vector3(-10.2f, 0.08f, 10.6f), new Vector3(-9.4f, 0.08f, 11.2f),
                new Vector3(10.6f, 0.08f, 7.8f),   new Vector3(11.4f, 0.08f, 8.4f),
            }, urpLit);

            var wildRoot = new GameObject("Camping_Wildlife");
            var brainList = new List<AnimalBrainAI?>();
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.LionessPath, "Wild_Lioness_0", "Lioness", wildRoot.transform, 1.15f, AnimalDiet.Predator,
                new[] { new Vector3(-19f, 0f, -15f), new Vector3(2f, 0f, -19f), new Vector3(14f, 0f, -17f), new Vector3(-14f, 0f, -12f) }, 1.65f, 4.6f, 1.65f, null));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.LionessPath, "Wild_Lioness_1", "Lioness", wildRoot.transform, 1.12f, AnimalDiet.Predator,
                new[] { new Vector3(28f, 0f, -10f), new Vector3(31f, 0f, 6f), new Vector3(26f, 0f, 11f), new Vector3(25f, 0f, -14f) }, 1.45f, 4.5f, 1.45f, null));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_0", "Rabbit", wildRoot.transform, 0.44f, AnimalDiet.SmallForager,
                new[] { new Vector3(7.2f, 0f, 4.2f), new Vector3(9.4f, 0f, 1.8f), new Vector3(6.8f, 0f, -1.2f), new Vector3(5.6f, 0f, 2.4f) }, 1.15f, 2.9f, 1.15f, null, hop: 0.24f, heroShy: 3.4f));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_1", "Rabbit", wildRoot.transform, 0.40f, AnimalDiet.SmallForager,
                new[] { new Vector3(-7.6f, 0f, -0.4f), new Vector3(-11.4f, 0f, 2.2f), new Vector3(-9.2f, 0f, 6.2f) }, 1.05f, 2.8f, 1.05f, null, hop: 0.22f, heroShy: 3.4f));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.RabbitPath, "Wild_Rabbit_2", "Rabbit", wildRoot.transform, 0.42f, AnimalDiet.SmallForager,
                new[] { new Vector3(13.8f, 0f, 6.2f), new Vector3(18.6f, 0f, 5.6f), new Vector3(16.2f, 0f, 8.0f) }, 1.10f, 2.8f, 1.10f, null, hop: 0.22f, heroShy: 3.4f));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.KiwiPath, "Wild_Kiwi", "Kiwi", wildRoot.transform, 0.50f, AnimalDiet.SmallForager,
                new[] { new Vector3(10.2f, 0f, -2.5f), new Vector3(9.6f, 0f, -5.8f), new Vector3(11.6f, 0f, -8.8f) }, 0.72f, 2.1f, 0.75f, null, heroShy: 3.0f));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.StagPath, "Wild_Stag", "Stag", wildRoot.transform, 1.65f, AnimalDiet.Herbivore,
                new[] { new Vector3(-18f, 0f, -6f), new Vector3(-24f, 0f, 2f), new Vector3(-19f, 0f, 8f) }, 1.45f, 3.8f, 1.45f, null, heroShy: 4.5f));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain("Assets/ThirdParty/Animals/Fox.glb", "Wild_Fox", "Fox", wildRoot.transform, 0.58f, AnimalDiet.Predator,
                new[] { new Vector3(8.0f, 0f, -7.5f), new Vector3(4.5f, 0f, -12.0f), new Vector3(12.5f, 0f, -13.0f) }, 1.70f, 3.9f, 1.70f, null));
            brainList.Add(RealisticNatureHelper.AddAnimalBrain(RealisticNatureHelper.FrogPath, "Wild_PondFrog", "Frog", wildRoot.transform, 0.30f, AnimalDiet.SmallForager,
                new[] { new Vector3(10.4f, 0f, 0.8f), new Vector3(10.8f, 0f, 2.2f) }, 0.55f, 1.6f, 0.65f, null, hop: 0.14f));
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MushroomPath, "Wild_Mushrooms_0", wildRoot.transform, 0.42f, new Vector3(-5.8f, 0f, -2.1f), 15f, false);
            RealisticNatureHelper.PlaceRealProp(RealisticNatureHelper.MushroomPath, "Wild_Mushrooms_1", wildRoot.transform, 0.38f, new Vector3(10.2f, 0f, 4.8f), 125f, false);

            // 9. Hero, Companions (open sky clearing in front of campfire!) & Walking Camper Maya (clear looping route!)
            var hero = PlaceCharacter("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(0f, 0f, 6.2f), 180f);
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f; cc.radius = 0.34f; cc.center = new Vector3(0f, 0.40f, 0f); cc.stepOffset = 0.25f;
                var flick = fireGo.GetComponent<CampfireFlicker>();
                if (flick != null) flick.HeroTarget = hero.transform;
                foreach (var fl in flockList) fl.PlayerHero = hero.transform;
                foreach (var br in brainList) if (br != null) br.PlayerHero = hero.transform;
            }
            var robot = PlaceCharacter("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-3.0f, 0f, 5.8f), 145f);
            var george = PlaceCharacter("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(3.0f, 0f, 5.6f), -145f);
            var leela = PlaceCharacter("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(5.6f, 0f, 5.2f), -130f);

            var compList = new List<CompanionFollower>();
            var offsets = new[] { new Vector3(-2.8f, 0f, -0.8f), new Vector3(2.8f, 0f, -0.8f), new Vector3(5.0f, 0f, -1.5f) };
            var compObjs = new[] { robot, george, leela };
            for (int i = 0; i < compObjs.Length; i++)
            {
                if (compObjs[i] == null) continue;
                var cf = compObjs[i]!.AddComponent<CompanionFollower>();
                cf.Leader = hero != null ? hero.transform : null;
                cf.FollowOffset = offsets[i];
                compList.Add(cf);
            }

            // Wide-open unobstructed loop so Maya ALWAYS walks & greets smoothly (never hits chairs or campfire!)
            var camper = PlaceCharacter("Assets/ThirdParty/NPCs/Ped_Female.glb", "Camper_Maya", 1.68f, new Vector3(-7.6f, 0f, 8.8f), 90f);
            if (camper != null)
            {
                var ai = camper.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Maya";
                ai.Archetype = NpcArchetype.Stroller;
                ai.PlayerHero = hero != null ? hero.transform : null;
                ai.Waypoints = new[] {
                    new Vector3(-7.6f, 0f, 8.8f),
                    new Vector3( 7.6f, 0f, 8.8f),
                    new Vector3( 8.6f, 0f, 2.2f),
                    new Vector3(-7.8f, 0f, 2.2f)
                };
                ai.WalkSpeed = 1.25f; ai.JogSpeed = 2.5f;
            }

            // 10. System, Camera, Travel, Weather, Wind, Gentle Audio, Battery
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 1500f; cam.fieldOfView = 52f;
            camGo.AddComponent<AudioListener>();

            var sysGo = new GameObject("ORYON_System");
            var bridge = sysGo.AddComponent<OryonBackendBridge>();
            var travel = sysGo.AddComponent<SceneTravelManager>();
            travel.ActiveSceneLabel = "Camping";
            var atmo = sysGo.AddComponent<DayNightAtmosphere>();
            atmo.SunLight = sun; atmo.FillLight = fill;
            atmo.FestiveLamps = festiveLamps.ToArray();
            atmo.Vehicles = allCars.ToArray();
            atmo.Apply(TimePreset.Dusk);

            var wind = sysGo.AddComponent<WindAndNatureSystem>(); wind.BaseWind = 0.26f;
            var audioSys = sysGo.AddComponent<NatureAudioEngine>();
            audioSys.ListenerTarget = hero != null ? hero.transform : camGo.transform;
            var battery = sysGo.AddComponent<LaptopBatteryMonitor>(); battery.Bridge = bridge;
            var weather = sysGo.AddComponent<DecemberAtmosphere>();
            weather.FollowTarget = hero != null ? hero.transform : camGo.transform;

            var input = sysGo.AddComponent<OryonInputController>();
            input.Hero = hero != null ? hero.transform : null;
            input.Thunder = thunder;
            input.Vehicles = allCars.ToArray();
            input.Companions = compList.ToArray();
            input.Atmosphere = atmo;
            input.Weather = weather;
            input.Battery = battery;
            input.MainCam = cam;
            input.Bridge = bridge;

            camGo.transform.position = new Vector3(0.0f, 3.6f, 13.0f);
            camGo.transform.LookAt(new Vector3(0f, 1.5f, -1.5f));

            int pink = 0, total = 0;
            foreach (var r in UnityEngine.Object.FindObjectsByType<Renderer>())
            {
                total++;
                foreach (var m in r.sharedMaterials)
                    if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name.Contains("InternalError"))
                        pink++;
            }
            int mCols = UnityEngine.Object.FindObjectsByType<MeshCollider>().Length;
            Debug.Log($"[ORYON] Camping Audit: renderers={total}, missing_or_pink={pink}, meshColliders={mCols}, cars={allCars.Count}");

            EditorSceneManager.SaveScene(scene, ScenePath);
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();

            var flickComp = fireGo.GetComponent<CampfireFlicker>();
            flickComp?.SimulatePreview(1.6f);
            WarmUpCamera(cam);
            RenderShot(cam, new Vector3(6f, 22f, 26f), new Vector3(3f, 1.0f, -2f), Path.Combine(ShotDir, "unity_camping_overview.png"));
            RenderShot(cam, new Vector3(0.0f, 3.3f, 12.2f), new Vector3(0f, 1.5f, -2.2f), Path.Combine(ShotDir, "unity_camping_fire_crew.png"));
            RenderShot(cam, new Vector3(10.5f, 4.4f, 8.2f), new Vector3(16.8f, -0.3f, -2.8f), Path.Combine(ShotDir, "unity_camping_pond_palms.png"));
            RenderShot(cam, new Vector3(0.0f, 4.8f, 29.5f), new Vector3(0f, 1.4f, 10.0f), Path.Combine(ShotDir, "unity_camping_vehicles.png"));
            flickComp?.CleanupPreviewLayers();

            camGo.transform.position = new Vector3(0.0f, 3.3f, 12.2f);
            camGo.transform.LookAt(new Vector3(0f, 1.5f, -2.2f));
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Phase 5.5 v7 Earth_Camping built & registered cleanly.");
        }

        private static GameObject BuildAnimatedCampfire(Shader urpLit, Vector3 pos)
        {
            var root = new GameObject("Campfire_Hearth");
            root.transform.position = pos;
            var stoneMat = CreateSimpleMat(urpLit, "Mat_FireStone", new Color(0.28f, 0.27f, 0.26f), 0.12f);
            var logMat = CreateSimpleMat(urpLit, "Mat_FireLog", new Color(0.22f, 0.13f, 0.07f), 0.08f);
            var ashMat = CreateSimpleMat(urpLit, "Mat_FireAsh", new Color(0.14f, 0.12f, 0.10f), 0.06f);

            var ash = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            ash.name = "Fire_AshBed";
            UnityEngine.Object.DestroyImmediate(ash.GetComponent<Collider>());
            ash.transform.SetParent(root.transform, false);
            ash.transform.localPosition = new Vector3(0f, 0.04f, 0f);
            ash.transform.localScale = new Vector3(1.25f, 0.04f, 1.25f);
            ash.GetComponent<Renderer>().sharedMaterial = ashMat;

            for (int i = 0; i < 10; i++)
            {
                float ang = i * Mathf.PI * 2f / 10f;
                var st = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                st.name = $"FireStone_{i}";
                UnityEngine.Object.DestroyImmediate(st.GetComponent<Collider>());
                st.transform.SetParent(root.transform, false);
                st.transform.localPosition = new Vector3(Mathf.Cos(ang) * 0.78f, 0.14f, Mathf.Sin(ang) * 0.78f);
                st.transform.localScale = new Vector3(0.36f, 0.26f, 0.34f);
                st.GetComponent<Renderer>().sharedMaterial = stoneMat;
            }
            for (int i = 0; i < 5; i++)
            {
                var log = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                log.name = $"FireLog_{i}";
                UnityEngine.Object.DestroyImmediate(log.GetComponent<Collider>());
                log.transform.SetParent(root.transform, false);
                log.transform.localPosition = new Vector3(0f, 0.18f, 0f);
                log.transform.localRotation = Quaternion.Euler(78f, i * 36f, 0f);
                log.transform.localScale = new Vector3(0.13f, 0.62f, 0.13f);
                log.GetComponent<Renderer>().sharedMaterial = logMat;
            }

            // Placeholder tiny ember glow anchor named Flame_Core for test compatibility (NO giant plastic egg!)
            var anchor = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            anchor.name = "Flame_Core";
            UnityEngine.Object.DestroyImmediate(anchor.GetComponent<Collider>());
            anchor.transform.SetParent(root.transform, false);
            anchor.transform.localPosition = new Vector3(0f, 0.14f, 0f);
            anchor.transform.localScale = new Vector3(0.38f, 0.12f, 0.38f);
            anchor.GetComponent<Renderer>().sharedMaterial = CreateEmissiveMat(urpLit, "Mat_FlameCore", new Color(1f, 0.34f, 0.05f), new Color(3.2f, 1.0f, 0.12f));

            var lg = new GameObject("Campfire_Light");
            lg.transform.SetParent(root.transform, false);
            lg.transform.localPosition = new Vector3(0f, 1.35f, 0f);
            var fl = lg.AddComponent<Light>();
            fl.type = LightType.Point; fl.color = new Color(1.0f, 0.56f, 0.18f); fl.intensity = 22f; fl.range = 24f;

            var col = root.AddComponent<CapsuleCollider>();
            col.center = new Vector3(0f, 0.55f, 0f); col.radius = 0.88f; col.height = 1.2f;

            var flick = root.AddComponent<CampfireFlicker>();
            flick.FireLight = fl;
            flick.FlameCore = anchor.transform;
            return root;
        }

        private static void BuildPond(Shader urpLit, Texture2D? dirtTex, Texture2D? dirtNrm, Vector3 center)
        {
            var root = new GameObject("Camp_Pond");
            root.transform.position = center;

            // Sunken sandy/pebbly pond basin bed at Y=-0.72 (solid BoxCollider, visible through translucent water!)
            var bedMat = new Material(urpLit) { name = "Mat_PondBed" };
            if (dirtTex != null) { bedMat.SetTexture("_BaseMap", dirtTex); bedMat.SetTextureScale("_BaseMap", new Vector2(3.5f, 3.5f)); }
            if (dirtNrm != null) { bedMat.SetTexture("_BumpMap", dirtNrm); bedMat.SetFloat("_BumpScale", 0.65f); bedMat.EnableKeyword("_NORMALMAP"); }
            bedMat.SetColor("_BaseColor", new Color(0.46f, 0.42f, 0.34f));
            bedMat.SetFloat("_Smoothness", 0.25f);
            SaveMat(bedMat, $"{MatDir}/Mat_PondBed.mat");

            var bed = GameObject.CreatePrimitive(PrimitiveType.Cube);
            bed.name = "Pond_Bed";
            bed.transform.SetParent(root.transform, false);
            bed.transform.localPosition = new Vector3(0f, -0.78f, 0f);
            bed.transform.localScale = new Vector3(12.6f, 0.24f, 12.6f);
            bed.GetComponent<Renderer>().sharedMaterial = bedMat;

            // REAL animated HLSL URP water surface (rippling normals, Fresnel sky/tree reflections, soft foam edges, transparency!)
            Shader waterShader = Shader.Find("Oryon/RealisticWater") ?? urpLit;
            var waterMat = new Material(waterShader) { name = "Mat_RealisticPondWater" };
            if (waterMat.HasProperty("_ShallowColor")) waterMat.SetColor("_ShallowColor", new Color(0.06f, 0.36f, 0.34f, 0.56f));
            if (waterMat.HasProperty("_DeepColor")) waterMat.SetColor("_DeepColor", new Color(0.02f, 0.14f, 0.22f, 0.88f));
            if (waterMat.HasProperty("_SkyReflectColor")) waterMat.SetColor("_SkyReflectColor", new Color(0.56f, 0.72f, 0.90f, 1.0f));
            if (waterMat.HasProperty("_FoamColor")) waterMat.SetColor("_FoamColor", new Color(0.84f, 0.94f, 0.92f, 0.42f));
            if (waterMat.HasProperty("_SunColor")) waterMat.SetColor("_SunColor", new Color(1.0f, 0.85f, 0.58f, 1.0f));
            if (waterMat.HasProperty("_WaveSpeed")) waterMat.SetFloat("_WaveSpeed", 0.32f);
            if (waterMat.HasProperty("_WaveScale")) waterMat.SetFloat("_WaveScale", 2.4f);
            if (waterMat.HasProperty("_WaveStrength")) waterMat.SetFloat("_WaveStrength", 0.22f);
            if (waterMat.HasProperty("_FresnelPower")) waterMat.SetFloat("_FresnelPower", 2.8f);
            if (waterMat.HasProperty("_EdgeFade")) waterMat.SetFloat("_EdgeFade", 0.22f);
            SaveMat(waterMat, $"{MatDir}/Mat_RealisticPondWater.mat");

            var surface = GameObject.CreatePrimitive(PrimitiveType.Plane);
            surface.name = "Pond_Water";
            UnityEngine.Object.DestroyImmediate(surface.GetComponent<Collider>());
            surface.transform.SetParent(root.transform, false);
            surface.transform.localPosition = new Vector3(0f, -0.06f, 0f);
            surface.transform.localScale = new Vector3(1.20f, 1.0f, 1.20f); // 12m x 12m tucked neatly into bank slabs
            surface.GetComponent<Renderer>().sharedMaterial = waterMat;
            surface.GetComponent<Renderer>().shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;

            // Floating pink-lotus Lilypads on the animated water surface
            var padPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/Lilypad.glb");
            for (int i = 0; i < 5; i++)
            {
                if (padPrefab == null) break;
                float ang = i * 1.25f;
                Vector3 lp = center + new Vector3(Mathf.Cos(ang) * 2.7f, -0.02f, Mathf.Sin(ang) * 2.4f);
                var pad = (GameObject)PrefabUtility.InstantiatePrefab(padPrefab);
                pad.name = $"Pond_Lilypad_{i}";
                pad.transform.SetParent(root.transform, false);
                pad.transform.rotation = Quaternion.Euler(0f, i * 60f, 0f);
                var pb = CalcBounds(pad);
                float span = Mathf.Max(pb.size.x, pb.size.z);
                if (span > 0.001f) pad.transform.localScale *= (1.0f / span);
                var pb1 = CalcBounds(pad);
                pad.transform.position += new Vector3(lp.x - pb1.center.x, lp.y - pb1.min.y, lp.z - pb1.center.z);
                var ws = pad.AddComponent<WaterShifter>(); ws.OrbitSwim = false; ws.PhaseOffset = i * 1.1f; ws.BobHeight = 0.022f;
            }
            // Swimming fish visibly inside translucent teal water!
            for (int i = 0; i < 4; i++)
            {
                var fp = center + new Vector3(Mathf.Cos(i * 1.6f) * 2.0f, -0.26f, Mathf.Sin(i * 1.6f) * 2.0f);
                var fish = PlaceCharacter("Assets/ThirdParty/Puranadu/Fish.glb", $"Pond_Fish_{i}", 0.38f, fp, 0f);
                if (fish != null)
                {
                    fish.transform.SetParent(root.transform, true);
                    fish.transform.position = fp;
                    var ws = fish.AddComponent<WaterShifter>();
                    ws.OrbitSwim = true; ws.OrbitCenter = center + Vector3.down * 0.26f; ws.OrbitRadius = 1.85f + i * 0.45f; ws.SwimSpeed = 0.72f; ws.PhaseOffset = i * 1.57f;
                }
            }

            // REAL Quixel Megascans Mossy Embankment rocks laid naturally flat around ALL 12 shore points + 4 corners!
            const string msBank = "Assets/ThirdParty/Camping/Realistic/Megascans_MossyBank.glb";
            const string msLog  = "Assets/ThirdParty/Camping/Realistic/Megascans_MossyLog.glb";
            const string realRockTree = "Assets/ThirdParty/Camping/Realistic/RealRock_Tree.glb";
            void BrightenMegascans(GameObject? go, Color tint)
            {
                if (go == null) return;
                foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                    foreach (var m in r.sharedMaterials)
                        if (m != null && m.HasProperty("_BaseColor"))
                        {
                            var cl = new Material(m) { name = m.name + "_Lit" };
                            cl.SetColor("_BaseColor", tint);
                            if (cl.HasProperty("_Smoothness")) cl.SetFloat("_Smoothness", 0.22f);
                            r.sharedMaterial = cl;
                        }
            }
            for (int i = 0; i < 12; i++)
            {
                float ang = i * (Mathf.PI * 2f / 12f) + 0.12f;
                float r = 5.45f + (i % 2 == 0 ? 0.35f : -0.15f);
                float h = 1.05f + (i % 3) * 0.28f;
                var bk = PlaceStatic(msBank, $"Pond_MegascansBank_{i}", root.transform, h,
                    center + new Vector3(Mathf.Cos(ang) * r, -0.45f, Mathf.Sin(ang) * r), ang * Mathf.Rad2Deg + 90f, true);
                if (bk != null)
                {
                    bk.transform.rotation = Quaternion.Euler(78f, ang * Mathf.Rad2Deg + 90f, 0f);
                    var bkb = CalcBounds(bk);
                    bk.transform.position += new Vector3(0f, -0.35f - bkb.min.y, 0f);
                    BrightenMegascans(bk, new Color(1.30f, 1.38f, 1.15f));
                }
            }
            // Extra corner boulders covering all 4 square basin corners seamlessly
            Vector3[] cBoulders = {
                new(11.0f, -0.25f,  3.0f), new(22.0f, -0.25f,  3.0f),
                new(11.0f, -0.25f, -8.0f), new(22.0f, -0.25f, -8.0f),
            };
            for (int c = 0; c < cBoulders.Length; c++)
            {
                var cb = PlaceStatic(msBank, $"Pond_CornerBoulder_{c}", root.transform, 1.35f, cBoulders[c], c * 90f + 45f, true);
                if (cb != null)
                {
                    cb.transform.rotation = Quaternion.Euler(75f, c * 90f + 45f, 0f);
                    var cbb = CalcBounds(cb);
                    cb.transform.position += new Vector3(0f, -0.30f - cbb.min.y, 0f);
                    BrightenMegascans(cb, new Color(1.30f, 1.38f, 1.15f));
                }
            }
            // Underwater mossy stones peeking up cleanly on pond bed
            for (int i = 0; i < 3; i++)
            {
                float ang = i * 2.1f + 0.5f;
                var ust = PlaceStatic(msBank, $"Pond_UnderwaterStone_{i}", root.transform, 0.55f,
                    center + new Vector3(Mathf.Cos(ang) * 2.4f, -0.68f, Mathf.Sin(ang) * 2.2f), i * 85f, false);
                BrightenMegascans(ust, new Color(1.15f, 1.25f, 1.10f));
            }
            // Half-submerged mossy log dipping into SW shore + gnarled bonsai mossy boulder overhanging NE bank!
            var sLog = PlaceStatic(msLog, "Pond_ShoreLog", root.transform, 0.78f, center + new Vector3(-4.2f, -0.20f, 3.6f), 40f, true);
            BrightenMegascans(sLog, new Color(1.25f, 1.28f, 1.10f));
            PlaceStatic(realRockTree, "Pond_HeroBonsaiRock", root.transform, 6.4f, center + new Vector3(5.6f, -0.18f, -4.4f), 145f, true);
        }

        private static void FixFoliageMaterials(GameObject tree, bool isPine, Dictionary<string, Material> cache)
        {
            foreach (var r in tree.GetComponentsInChildren<Renderer>(true))
            {
                var ms = r.sharedMaterials;
                for (int i = 0; i < ms.Length; i++)
                {
                    var m = ms[i];
                    if (m == null) continue;
                    string mn = m.name.ToLowerInvariant();
                    bool isLeaf = mn.Contains("graswald") || mn.Contains("leaf") || mn.Contains("leaves") || mn.Contains("needle");
                    string key = (isPine ? "pine_" : "dec_") + (isLeaf ? "leaf" : "bark");
                    if (cache.TryGetValue(key, out var cached)) { ms[i] = cached; continue; }

                    var clone = new Material(m) { name = $"Mat_{key}" };
                    if (isLeaf)
                    {
                        if (clone.HasProperty("_AlphaClip")) clone.SetFloat("_AlphaClip", 1f);
                        if (clone.HasProperty("_Cutoff")) clone.SetFloat("_Cutoff", isPine ? 0.34f : 0.36f);
                        if (clone.HasProperty("_Cull")) clone.SetFloat("_Cull", 0f);
                        if (clone.HasProperty("_Smoothness")) clone.SetFloat("_Smoothness", 0.14f);
                        if (clone.HasProperty("_BaseColor"))
                            clone.SetColor("_BaseColor", isPine ? new Color(1.25f, 1.50f, 0.96f, 1f) : new Color(1.08f, 1.22f, 0.92f, 1f));
                        clone.EnableKeyword("_ALPHATEST_ON");
                        clone.SetOverrideTag("RenderType", "TransparentCutout");
                        clone.renderQueue = 2450;
                        clone.doubleSidedGI = true;
                    }
                    else
                    {
                        if (clone.HasProperty("_Smoothness")) clone.SetFloat("_Smoothness", 0.08f);
                        if (clone.HasProperty("_BaseColor") && isPine) clone.SetColor("_BaseColor", new Color(0.75f, 0.58f, 0.44f, 1f));
                    }
                    SaveMat(clone, $"{MatDir}/Mat_{key}.mat");
                    cache[key] = clone;
                    ms[i] = clone;
                }
                r.sharedMaterials = ms;
            }
        }

        private static Material MakeCutoutMat(Shader urpLit, string name, string texPath, float cutoff)
        {
            var m = new Material(urpLit) { name = name };
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex != null) { m.SetTexture("_BaseMap", tex); m.mainTexture = tex; }
            m.SetColor("_BaseColor", Color.white);
            if (m.HasProperty("_AlphaClip")) m.SetFloat("_AlphaClip", 1f);
            if (m.HasProperty("_Cutoff")) m.SetFloat("_Cutoff", cutoff);
            if (m.HasProperty("_Cull")) m.SetFloat("_Cull", 0f);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0.08f);
            m.EnableKeyword("_ALPHATEST_ON");
            m.SetOverrideTag("RenderType", "TransparentCutout");
            m.renderQueue = 2450;
            SaveMat(m, $"{MatDir}/{name}.mat");
            return m;
        }

        private static void SpawnCutoutClump(Transform parent, string name, Vector3 pos, float width, float height, Material mat, float yaw)
        {
            var root = new GameObject(name);
            root.transform.SetParent(parent, false);
            root.transform.position = pos;
            root.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            for (int k = 0; k < 3; k++)
            {
                var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
                UnityEngine.Object.DestroyImmediate(q.GetComponent<Collider>());
                q.transform.SetParent(root.transform, false);
                q.transform.localPosition = new Vector3(0f, height * 0.46f, 0f);
                q.transform.localRotation = Quaternion.Euler(0f, k * 60f, 0f);
                q.transform.localScale = new Vector3(width, height, 1f);
                var mr = q.GetComponent<MeshRenderer>();
                mr.sharedMaterial = mat;
                mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
        }

        private static void BuildCampPalms(Shader urpLit)
        {
            var palmsRoot = new GameObject("Camping_Palms");
            var barkMat = CreateSimpleMat(urpLit, "Mat_CampPalmBark", new Color(0.32f, 0.21f, 0.13f), 0.08f);
            var leafMat = CreateSimpleMat(urpLit, "Mat_CampPalmLeaf", new Color(0.14f, 0.38f, 0.11f), 0.16f);
            var nutMat = CreateSimpleMat(urpLit, "Mat_CampCoconut", new Color(0.28f, 0.16f, 0.08f), 0.14f);
            Vector4[] spots = {
                new(  9.4f, 0f,   4.0f,  9.8f),
                new( 24.4f, 0f,   1.6f, 10.6f),
                new( 23.0f, 0f, -10.2f, 10.2f),
                new( 10.8f, 0f, -10.0f,  9.8f),
                new(-14.5f, 0f,  -3.5f, 10.0f),
                new(-13.8f, 0f,   6.2f,  9.5f),
            };
            var palmPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/ThirdParty/Puranadu/CoconutPalm.glb");
            for (int i = 0; i < spots.Length; i++)
            {
                if (palmPrefab == null) break;
                var sp = spots[i];
                var palm = (GameObject)PrefabUtility.InstantiatePrefab(palmPrefab);
                palm.name = $"Palm_{i}";
                palm.transform.SetParent(palmsRoot.transform, false);
                PrefabUtility.UnpackPrefabInstance(palm, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                palm.transform.rotation = Quaternion.Euler(0f, i * 54f, 0f);
                foreach (var r in palm.GetComponentsInChildren<Renderer>(true).ToList())
                    if (r.sharedMaterials.Any(m => m != null && m.name.Contains("Material.002")))
                        UnityEngine.Object.DestroyImmediate(r.gameObject);
                NormalizeAndGround(palm, targetHeight: sp.w, targetPos: new Vector3(sp.x, sp.y, sp.z));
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
                float sAvg = Mathf.Max(0.01f, (Mathf.Abs(ls.x) + Mathf.Abs(ls.z)) * 0.5f);
                float radL = 0.50f / sAvg;
                int[] sa = { 0, 2, 4 }, sb = { 2, 4, 5 };
                for (int s = 0; s < sa.Length; s++)
                {
                    var cap = palm.AddComponent<CapsuleCollider>();
                    cap.center = (pts[sa[s]] + pts[sb[s]]) * 0.5f;
                    cap.radius = radL;
                    cap.height = Mathf.Max(radL * 2.1f, Mathf.Abs(pts[sb[s]].y - pts[sa[s]].y) + radL * 1.4f);
                }
                var climb = palm.AddComponent<PalmClimber>();
                climb.Label = $"Camp Coconut Tree #{i + 1}";
                climb.ClimbHeight = sp.w * 0.72f;
                climb.TrunkOffsetRadius = 0.58f;
                climb.InteractRadius = 4.2f;
                climb.LocalTrunkPoints = pts;
            }
        }

        private static Vector3[] SampleCurvedTrunkLocal(GameObject palm, int slices)
        {
            MeshFilter? mf = null;
            foreach (var r in palm.GetComponentsInChildren<Renderer>(true))
            {
                if (r.sharedMaterials.Any(m => m != null && m.name.Contains("CampPalmBark")))
                {
                    mf = r.GetComponent<MeshFilter>();
                    if (mf != null && mf.sharedMesh != null) break;
                }
            }
            if (mf == null || mf.sharedMesh == null)
            {
                var fb = new Vector3[slices];
                for (int i = 0; i < slices; i++) fb[i] = new Vector3(0f, i * 1.1f, 0f);
                return fb;
            }
            Vector3[] vs = mf.sharedMesh.vertices;
            var lv = new Vector3[vs.Length];
            float minY = float.MaxValue, maxY = float.MinValue;
            for (int i = 0; i < vs.Length; i++)
            {
                lv[i] = palm.transform.InverseTransformPoint(mf.transform.TransformPoint(vs[i]));
                if (lv[i].y < minY) minY = lv[i].y;
                if (lv[i].y > maxY) maxY = lv[i].y;
            }
            Vector3[] pts = new Vector3[slices];
            float span = Mathf.Max(0.01f, maxY - minY);
            for (int s = 0; s < slices; s++)
            {
                float y0 = minY + span * s / slices, y1 = minY + span * (s + 1) / slices;
                Vector3 sum = Vector3.zero; int c = 0;
                for (int i = 0; i < lv.Length; i++)
                    if (lv[i].y >= y0 && lv[i].y <= y1 + (s == slices - 1 ? 0.01f : 0f)) { sum += lv[i]; c++; }
                pts[s] = c > 0 ? sum / c : new Vector3(0f, (y0 + y1) * 0.5f, 0f);
            }
            pts[0].y = minY;
            return pts;
        }

        private static void ApplyCampingMaterials(GameObject camp, Shader urpLit)
        {
            var woodTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/roundwood.jpg");
            var sw1 = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/swamp1_albedo.jpg");
            var sw1n = LoadNormal($"{TexDir}/swamp1_normal.jpg");
            var sw2 = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/swamp2_albedo.jpg");
            var sw6 = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/swamp6_albedo.jpg");
            var sw7 = AssetDatabase.LoadAssetAtPath<Texture2D>($"{TexDir}/swamp7_albedo.jpg");
            Material MakeTex(string name, Texture2D? alb, Texture2D? nrm, Color col, float smooth = 0.14f)
            {
                var m = CreateSimpleMat(urpLit, name, col, smooth);
                if (alb != null) m.SetTexture("_BaseMap", alb);
                if (nrm != null) { m.SetTexture("_BumpMap", nrm); m.SetFloat("_BumpScale", 0.55f); m.EnableKeyword("_NORMALMAP"); }
                return m;
            }
            var tentMat = CreateSimpleMat(urpLit, "Mat_CampTent", new Color(0.86f, 0.64f, 0.34f), 0.12f);
            if (tentMat.HasProperty("_Cull")) tentMat.SetFloat("_Cull", 0f); // Double-sided tent canvas!
            tentMat.doubleSidedGI = true;
            EditorUtility.SetDirty(tentMat);
            var map = new Dictionary<string, Material>
            {
                ["tent"] = tentMat,
                ["tentground"] = CreateSimpleMat(urpLit, "Mat_TentGround", new Color(0.28f, 0.25f, 0.20f), 0.08f),
                ["bantal"] = CreateSimpleMat(urpLit, "Mat_CampPillow", new Color(0.76f, 0.26f, 0.22f), 0.10f),
                ["roundwood"] = MakeTex("Mat_Roundwood", woodTex, null, Color.white, 0.12f),
                ["wood"] = MakeTex("Mat_CampWood", woodTex, null, new Color(0.82f, 0.68f, 0.52f), 0.12f),
                ["campfire"] = CreateEmissiveMat(urpLit, "Mat_CampEmber", new Color(1f, 0.45f, 0.12f), new Color(2.8f, 1.0f, 0.12f)),
                ["wetland1"] = MakeTex("Mat_Wetland1", sw1, sw1n, Color.white, 0.20f),
                ["material.002"] = MakeTex("Mat_SwampBranch", sw2, null, Color.white, 0.12f),
                ["material.009"] = MakeTex("Mat_SwampStump", sw6, null, Color.white, 0.12f),
                ["material.013"] = MakeTex("Mat_SwampRock", sw7, null, Color.white, 0.16f),
                ["pine"] = CreateSimpleMat(urpLit, "Mat_CampPine", new Color(0.11f, 0.28f, 0.12f), 0.10f),
                ["leaf"] = CreateSimpleMat(urpLit, "Mat_CampLeaf", new Color(0.18f, 0.38f, 0.12f), 0.12f),
                ["grass"] = CreateSimpleMat(urpLit, "Mat_CampGrass", new Color(0.22f, 0.42f, 0.12f), 0.08f),
                ["dead"] = CreateSimpleMat(urpLit, "Mat_DeadLeaf", new Color(0.42f, 0.24f, 0.10f), 0.08f),
                ["flower"] = CreateSimpleMat(urpLit, "Mat_CampFlower", new Color(0.95f, 0.72f, 0.16f), 0.20f),
                ["bark"] = CreateSimpleMat(urpLit, "Mat_CampBark", new Color(0.24f, 0.16f, 0.10f), 0.08f),
                ["metal"] = CreateSimpleMat(urpLit, "Mat_CampMetal", new Color(0.55f, 0.56f, 0.58f), 0.55f, 0.75f),
            };
            foreach (var r in camp.GetComponentsInChildren<Renderer>(true))
            {
                string rn = r.name.ToLowerInvariant();
                var ms = r.sharedMaterials;
                for (int i = 0; i < ms.Length; i++)
                {
                    string mn = (ms[i] != null ? ms[i].name : "").ToLowerInvariant();
                    string key = mn.Contains("default") || string.IsNullOrEmpty(mn) ? rn : (mn + " " + rn);
                    if (key.Contains("tentground") || key.Contains("plane.005")) ms[i] = map["tentground"];
                    else if (key.Contains("tent")) ms[i] = map["tent"];
                    else if (key.Contains("bantal") || key.Contains("pillow")) ms[i] = map["bantal"];
                    else if (key.Contains("woodcampfire") || key.Contains("roundwood") || key.Contains("campfirestick")) ms[i] = map["roundwood"];
                    else if (key.Contains("campfire")) ms[i] = map["campfire"];
                    else if (key.Contains("material.002") || key.Contains("brokenbranch")) ms[i] = map["material.002"];
                    else if (key.Contains("material.009") || key.Contains("brokentree")) ms[i] = map["material.009"];
                    else if (key.Contains("material.013") || key.Contains("stick_")) ms[i] = map["material.013"];
                    else if (key.Contains("wetland") || key.Contains("mossyrock")) ms[i] = map["wetland1"];
                    else if (key.Contains("conifer") || key.Contains("pine") || key.Contains("tree1")) ms[i] = map["pine"];
                    else if (key.Contains("yellowflower") || key.Contains("yellowdandelion")) ms[i] = map["flower"];
                    else if (key.Contains("dead")) ms[i] = map["dead"];
                    else if (key.Contains("grass") || key.Contains("meadow")) ms[i] = map["grass"];
                    else if (key.Contains("leaf") || key.Contains("leaves") || key.Contains("dandelion")) ms[i] = map["leaf"];
                    else if (key.Contains("tree") || key.Contains("stem")) ms[i] = map["bark"];
                    else if (key.Contains("metal") || key.Contains("frame")) ms[i] = map["metal"];
                    else if (key.Contains("wood")) ms[i] = map["wood"];
                    else if (key.Contains("ground")) ms[i] = map["tentground"];
                    else ms[i] = map["leaf"];
                }
                r.sharedMaterials = ms;
            }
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
            if (paintOverride.HasValue) StyleCarMats(model, goName, paintOverride.Value, urpLit);
            var rawB = CalcBounds(model);
            float maxS = Mathf.Max(rawB.size.x, Mathf.Max(rawB.size.y, rawB.size.z));
            if (maxS > 0.001f) model.transform.localScale *= (targetMaxSpan / maxS);
            var sb = CalcBounds(model);
            model.transform.position += new Vector3(-sb.center.x, -sb.min.y, -sb.center.z);
            var fNodes = FindWheelNodes(model, frontKeys, ignoreKeys);
            var rNodes = FindWheelNodes(model, rearKeys, ignoreKeys);
            var allW = fNodes.Concat(rNodes).ToList();
            if (allW.Count > 0) model.transform.position += new Vector3(0f, -allW.Min(w => CalcBounds(w.gameObject).min.y), 0f);
            var fSt = new List<Transform>(); var fSp = new List<Transform>(); var fR = new List<float>();
            foreach (var wn in fNodes) { var (st, sp, rad) = WrapPivot(root.transform, wn); fSt.Add(st); fSp.Add(sp); fR.Add(rad); }
            var rSp = new List<Transform>(); var rR = new List<float>();
            foreach (var wn in rNodes) { var (_, sp, rad) = WrapPivot(root.transform, wn); rSp.Add(sp); rR.Add(rad); }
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
            var st = new GameObject($"{wn.name}_SteerPivot"); st.transform.SetParent(root, false); st.transform.position = wb.center; st.transform.rotation = root.rotation;
            var sp = new GameObject($"{wn.name}_SpinPivot"); sp.transform.SetParent(st.transform, false); wn.SetParent(sp.transform, true);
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
                    UnityEngine.Object.DestroyImmediate(lens.GetComponent<Collider>()); lens.transform.SetParent(root, false);
                    lens.transform.localPosition = new Vector3(side * b.extents.x * 0.56f, b.min.y + b.size.y * 0.37f, b.max.z - 0.14f);
                    lens.transform.localRotation = Quaternion.Euler(90, 0, 0); lens.transform.localScale = new Vector3(0.15f, 0.025f, 0.15f);
                    lens.GetComponent<Renderer>().sharedMaterial = hlMat; hlL.Add(lens.GetComponent<Renderer>());
                    var tail = GameObject.CreatePrimitive(PrimitiveType.Cube); tail.name = $"TL_{side}";
                    UnityEngine.Object.DestroyImmediate(tail.GetComponent<Collider>()); tail.transform.SetParent(root, false);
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
            if (prefab == null) return null;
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
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name; go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            var legacy = go.GetComponentInChildren<Animation>(true);
            if (legacy != null)
            {
                string? idle = CompanionFollower.FindClip(legacy, new[] { "idle", "standing" });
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
