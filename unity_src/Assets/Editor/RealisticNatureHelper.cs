#nullable enable
using System.Collections.Generic;
using Oryon.AI;
using Oryon.World;
using UnityEditor;
using UnityEngine;

namespace Oryon.Editor
{
    /// <summary>
    /// Shared photorealistic D:\3d foliage, Megascans rock/log, wildlife & parked show-car builder
    /// used across Earth_Home, Earth_Puranadu & Earth_Camping so zero cartoon blob trees remain!
    /// </summary>
    public static class RealisticNatureHelper
    {
        public const string DeciduousPath = "Assets/ThirdParty/Camping/Realistic/RealTree_Deciduous.glb";
        public const string PinePath      = "Assets/ThirdParty/Camping/Realistic/RealTree_Pine.glb";
        public const string RockTreePath  = "Assets/ThirdParty/Camping/Realistic/RealRock_Tree.glb";
        public const string MsBankPath    = "Assets/ThirdParty/Camping/Realistic/Megascans_MossyBank.glb";
        public const string MsLogPath     = "Assets/ThirdParty/Camping/Realistic/Megascans_MossyLog.glb";
        public const string MsStumpPath   = "Assets/ThirdParty/Camping/Realistic/Megascans_Stump.glb";

        public const string LionessPath   = "Assets/ThirdParty/Wildlife/Lioness.glb";
        public const string RabbitPath    = "Assets/ThirdParty/Wildlife/Rabbit.glb";
        public const string KiwiPath      = "Assets/ThirdParty/Wildlife/Kiwi.glb";
        public const string StagPath      = "Assets/ThirdParty/Wildlife/Stag.glb";
        public const string FrogPath      = "Assets/ThirdParty/Wildlife/Frog.glb";
        public const string CatPath       = "Assets/ThirdParty/Wildlife/Cat.glb";
        public const string DonkeyPath    = "Assets/ThirdParty/Wildlife/Donkey.glb";
        public const string MushroomPath  = "Assets/ThirdParty/Wildlife/Mushroom.glb";

        public const string BeetlePath    = "Assets/ThirdParty/Vehicles/VW_Beetle.glb";
        public const string FleetSuvPath  = "Assets/ThirdParty/Vehicles/FleetCar_SUV.glb";
        public const string FleetSedanPath= "Assets/ThirdParty/Vehicles/FleetCar_Sedan.glb";
        public const string FleetCoupePath= "Assets/ThirdParty/Vehicles/FleetCar_Coupe.glb";

        public const string CrowPath      = "Assets/ThirdParty/Meadow/bird_01.fbx";
        public const string TvPath        = "Assets/ThirdParty/Furniture/TV.glb";

        public const string HomeScenePath     = "Assets/Scenes/Earth/Earth_Home.unity";
        public const string PuranaduScenePath = "Assets/Scenes/Earth/Earth_Puranadu.unity";
        public const string CampingScenePath  = "Assets/Scenes/Earth/Earth_Camping.unity";
        public const string MeadowScenePath   = "Assets/Scenes/Earth/Earth_Meadow.unity";
        public const string MotelScenePath    = "Assets/Scenes/Earth/Earth_MotelRoad.unity";
        public const string SnowPeakScenePath   = "Assets/Scenes/Earth/Earth_SnowPeak.unity";
        public const string CobaltCityScenePath = "Assets/Scenes/Earth/Earth_CobaltCity.unity";
        public const string LastTideScenePath   = "Assets/Scenes/Earth/Earth_LastTide.unity";
        public const string BridgeBayScenePath      = "Assets/Scenes/Earth/Earth_BridgeBay.unity";
        public const string FantasticCityScenePath  = "Assets/Scenes/Earth/Earth_FantasticCity.unity";
        public const string AbandonedCityScenePath  = "Assets/Scenes/Earth/Earth_AbandonedCity.unity";
        public const string FantasyVillageScenePath = "Assets/Scenes/Earth/Earth_FantasyVillage.unity";
        public const string SolarSystemScenePath    = "Assets/Scenes/Space/Space_SolarSystem.unity";
        public const string OrbitStationScenePath   = "Assets/Scenes/Space/Space_OrbitStation.unity";
        public const string MoonScenePath           = "Assets/Scenes/Space/Space_Moon.unity";
        public const string TarisScenePath          = "Assets/Scenes/Space/Space_Taris.unity";

        public const string GrassTexPath  = "Assets/ThirdParty/Camping/Textures/grass_clump_cutout.png";
        public const string ReedTexPath   = "Assets/ThirdParty/Camping/Textures/pond_reed_cutout.png";
        private const string SharedMatDir = "Assets/ThirdParty/Camping/Materials";

        /// <summary>
        /// Keeps all 16 built Earth & Space scenes registered in deterministic order
        /// so rebuilding any single scene never drops the others from EditorBuildSettings.
        /// </summary>
        public static void EnsureAllFourBuildScenes()
        {
            var list = new List<EditorBuildSettingsScene>();
            string[] ordered = {
                HomeScenePath, PuranaduScenePath, CampingScenePath, MeadowScenePath,
                MotelScenePath, SnowPeakScenePath, CobaltCityScenePath, LastTideScenePath,
                BridgeBayScenePath, FantasticCityScenePath, AbandonedCityScenePath, FantasyVillageScenePath,
                SolarSystemScenePath, OrbitStationScenePath, MoonScenePath, TarisScenePath
            };
            foreach (var p in ordered)
                if (System.IO.File.Exists(p))
                    list.Add(new EditorBuildSettingsScene(p, true));
            EditorBuildSettings.scenes = list.ToArray();
        }

        public static List<BoidsFlockAI> SpawnBoidsFlock(
            Transform parent, Transform? hero, Vector3 flockCenter, float radius,
            float minAlt, float maxAlt, int skyCount, Vector3[] perchSpots, Shader urpLit)
        {
            var result = new List<BoidsFlockAI>();
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(CrowPath);
            if (pf == null) { Debug.LogWarning($"[ORYON] Missing crow prefab: {CrowPath}"); return result; }

            string matPath = $"{SharedMatDir}/Mat_SharedCrow.mat";
            var crowMat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (crowMat == null)
            {
                crowMat = new Material(urpLit) { name = "Mat_SharedCrow" };
                AssetDatabase.CreateAsset(crowMat, matPath);
            }
            crowMat.SetColor("_BaseColor", new Color(0.06f, 0.08f, 0.12f));
            if (crowMat.HasProperty("_Smoothness")) crowMat.SetFloat("_Smoothness", 0.48f);
            if (crowMat.HasProperty("_Metallic")) crowMat.SetFloat("_Metallic", 0.36f);
            EditorUtility.SetDirty(crowMat);

            void MakeCrow(string nm, Vector3 pos, float scale, bool perched, bool canPeck)
            {
                var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
                go.name = nm;
                go.transform.SetParent(parent, false);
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
                    leg.playAutomatically = true;
                    leg.wrapMode = WrapMode.Loop;
                }
                var b = go.AddComponent<BoidsFlockAI>();
                b.PlayerHero = hero;
                b.FlockCenter = flockCenter;
                b.FlockRadius = radius;
                b.MinAltitude = minAlt;
                b.MaxAltitude = maxAlt;
                b.StartsPerched = perched;
                b.CanSwoopPeck = canPeck;
                result.Add(b);
            }

            for (int i = 0; i < skyCount; i++)
            {
                float a = (i / (float)Mathf.Max(1, skyCount)) * Mathf.PI * 2f;
                Vector3 pos = new Vector3(
                    flockCenter.x + Mathf.Cos(a) * (radius * 0.45f),
                    Mathf.Lerp(minAlt + 2.0f, maxAlt - 2.0f, (i % 3) / 2f),
                    flockCenter.z + Mathf.Sin(a) * (radius * 0.35f));
                MakeCrow($"BoidCrow_Sky_{i}", pos, 1.32f + (i % 2) * 0.24f, perched: false, canPeck: (i < 3));
            }
            for (int i = 0; i < perchSpots.Length; i++)
                MakeCrow($"BoidCrow_Perch_{i}", perchSpots[i], 0.72f, perched: true, canPeck: true);

            return result;
        }

        public static List<GrazingPatch> SpawnGrazingPatches(Transform parent, Vector3[] spots, Material grassCutMat)
        {
            var list = new List<GrazingPatch>();
            for (int i = 0; i < spots.Length; i++)
            {
                var gp = new GameObject($"GrazingGrass_{i}");
                gp.transform.SetParent(parent, false);
                gp.transform.position = spots[i];
                SpawnGrassClump(gp.transform, "Blades", Vector3.zero, 1.65f, 0.92f, grassCutMat, i * 37f);
                var comp = gp.AddComponent<GrazingPatch>();
                comp.Biomass = 1.0f;
                comp.EatRadius = 1.9f;
                comp.RegrowPerSecond = 0.02f;
                list.Add(comp);
            }
            return list;
        }

        public static AnimalBrainAI? AddAnimalBrain(
            string path, string name, string species, Transform parent, float targetH,
            AnimalDiet diet, Vector3[] pts, float walkSpd, float runSpd, float stride,
            Transform? hero, float hop = 0f, float heroShy = 0f)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) { Debug.LogWarning($"[ORYON] Missing animal prefab: {path}"); return null; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
            go.name = name;
            go.transform.SetParent(parent, false);

            var leg = go.GetComponentInChildren<Animation>(true);
            if (leg != null)
            {
                string? idle = CompanionFollower.FindClip(leg, new[] { "idle", "eating", "standing" });
                if (!string.IsNullOrEmpty(idle) && leg[idle]?.clip != null)
                {
                    leg[idle].clip.SampleAnimation(leg.gameObject, 0.25f);
                    leg.clip = leg[idle].clip;
                    leg.playAutomatically = true;
                    leg.wrapMode = WrapMode.Loop;
                }
            }
            if (pts.Length > 1)
            {
                Vector3 d = pts[1] - pts[0]; d.y = 0f;
                if (d.sqrMagnitude > 0.01f) go.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up);
            }
            NormalizeGround(go, targetH, pts[0]);

            var br = go.AddComponent<AnimalBrainAI>();
            br.Species = species;
            br.Diet = diet;
            br.PlayerHero = hero;
            br.PatrolPoints = pts;
            br.WalkSpeed = walkSpd;
            br.RunSpeed = runSpd;
            br.StrideSpeed = stride;
            br.HopHeight = hop;
            br.HeroShyRadius = heroShy;
            br.Hunger = 0.65f;
            return br;
        }

        public static InteractiveTV? AttachInteractiveTV(
            Transform roomRoot, Vector3 consoleLocalPos, Vector3 roomCenterWorld, float tvYaw, Shader urpLit, string namePrefix = "Home")
        {
            string consoleMatPath = $"{SharedMatDir}/Mat_SharedTVConsole.mat";
            var woodMat = AssetDatabase.LoadAssetAtPath<Material>(consoleMatPath);
            if (woodMat == null)
            {
                woodMat = new Material(urpLit) { name = "Mat_SharedTVConsole" };
                woodMat.SetColor("_BaseColor", new Color(0.28f, 0.18f, 0.10f));
                if (woodMat.HasProperty("_Smoothness")) woodMat.SetFloat("_Smoothness", 0.24f);
                AssetDatabase.CreateAsset(woodMat, consoleMatPath);
            }

            var console = GameObject.CreatePrimitive(PrimitiveType.Cube);
            console.name = "TV_Console";
            console.transform.SetParent(roomRoot, false);
            console.transform.localPosition = consoleLocalPos;
            console.transform.localRotation = Quaternion.Euler(0f, tvYaw, 0f);
            console.transform.localScale = new Vector3(2.4f, 0.72f, 0.65f);
            console.GetComponent<Renderer>().sharedMaterial = woodMat;

            var tvPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(TvPath);
            if (tvPrefab == null) { Debug.LogWarning($"[ORYON] Missing TV prefab: {TvPath}"); return null; }
            var tvGo = (GameObject)PrefabUtility.InstantiatePrefab(tvPrefab);
            tvGo.name = $"{namePrefix}_SmartTV";
            tvGo.transform.SetParent(roomRoot, false);
            tvGo.transform.rotation = Quaternion.Euler(0f, tvYaw, 0f);
            NormalizeGround(tvGo, 1.05f, roomCenterWorld + new Vector3(consoleLocalPos.x, consoleLocalPos.y + 0.36f, consoleLocalPos.z + 0.03f));

            var tvComp = tvGo.AddComponent<InteractiveTV>();
            Renderer? screenR = null;
            foreach (var r in tvGo.GetComponentsInChildren<Renderer>(true))
                if (r.name.ToLowerInvariant().Contains("screen")) { screenR = r; break; }
            tvComp.ScreenRenderer = screenR;
            // Subtle warm-blue standby glow so EditMode screenshots also show a crisp lit screen!
            if (screenR != null && screenR.sharedMaterial != null)
            {
                string scrMatPath = $"{SharedMatDir}/Mat_TVScreen_{namePrefix}.mat";
                var scrMat = new Material(screenR.sharedMaterial) { name = $"Mat_TVScreen_{namePrefix}" };
                Color c = new Color(0.18f, 0.56f, 0.96f);
                if (scrMat.HasProperty("_BaseColor")) scrMat.SetColor("_BaseColor", c);
                scrMat.EnableKeyword("_EMISSION");
                if (scrMat.HasProperty("_EmissionColor")) scrMat.SetColor("_EmissionColor", c * 1.4f);
                if (AssetDatabase.LoadAssetAtPath<Material>(scrMatPath) != null)
                    AssetDatabase.DeleteAsset(scrMatPath);
                AssetDatabase.CreateAsset(scrMat, scrMatPath);
                screenR.sharedMaterial = scrMat;
            }

            var tg = new GameObject("TV_ScreenGlow");
            tg.transform.SetParent(tvGo.transform, false);
            tg.transform.localPosition = new Vector3(0f, 0.55f, 0.45f);
            var tl = tg.AddComponent<Light>();
            tl.type = LightType.Point;
            tl.color = new Color(0.18f, 0.56f, 0.96f);
            tl.range = 7.5f;
            tl.intensity = 6.0f;
            tvComp.ScreenGlow = tl;
            return tvComp;
        }

        public static GameObject? PlaceRealTree(Transform parent, string name, bool isPine, float targetH, Vector3 pos, float yaw, bool addTrunkCollider)
        {
            string path = isPine ? PinePath : DeciduousPath;
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            NormalizeGround(go, targetH, pos);
            ApplySharedFoliageMats(go, isPine);
            if (!isPine) go.transform.position += new Vector3(0f, -0.32f, 0f);
            if (addTrunkCollider)
            {
                var cap = go.AddComponent<CapsuleCollider>();
                cap.center = new Vector3(0f, 1.8f, 0f);
                cap.radius = 0.44f;
                cap.height = 3.8f;
            }
            return go;
        }

        public static void ApplySharedFoliageMats(GameObject tree, bool isPine)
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
                    string matPath = $"{SharedMatDir}/Mat_{(isPine ? "pine" : "dec")}_{(isLeaf ? "leaf" : "bark")}.mat";
                    var shared = AssetDatabase.LoadAssetAtPath<Material>(matPath);
                    if (shared != null) { ms[i] = shared; continue; }

                    var clone = new Material(m) { name = $"Mat_{(isPine ? "pine" : "dec")}_{(isLeaf ? "leaf" : "bark")}" };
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
                    AssetDatabase.CreateAsset(clone, matPath);
                    ms[i] = clone;
                }
                r.sharedMaterials = ms;
            }
        }

        public static GameObject? PlaceRealProp(string path, string name, Transform parent, float targetH, Vector3 pos, float yaw, bool addBoxCol, Color? tint = null, float tiltX = 0f)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.rotation = Quaternion.Euler(tiltX, yaw, 0f);
            NormalizeGround(go, targetH, pos);
            if (tint.HasValue)
            {
                foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                {
                    var m = r.sharedMaterial;
                    if (m != null && m.HasProperty("_BaseColor"))
                    {
                        var cl = new Material(m) { name = m.name + "_Tint" };
                        cl.SetColor("_BaseColor", tint.Value);
                        if (cl.HasProperty("_Smoothness")) cl.SetFloat("_Smoothness", 0.18f);
                        r.sharedMaterial = cl;
                    }
                }
            }
            if (addBoxCol)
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

        public static Material GetOrCreateCutoutMat(Shader urpLit, string matName, string texPath, float cutoff)
        {
            string path = $"{SharedMatDir}/{matName}.mat";
            var existing = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (existing != null) return existing;
            var m = new Material(urpLit) { name = matName };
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
            AssetDatabase.CreateAsset(m, path);
            return m;
        }

        public static void SpawnGrassClump(Transform parent, string name, Vector3 pos, float width, float height, Material mat, float yaw)
        {
            var root = new GameObject(name);
            root.transform.SetParent(parent, false);
            root.transform.position = pos;
            root.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            for (int k = 0; k < 3; k++)
            {
                var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
                Object.DestroyImmediate(q.GetComponent<Collider>());
                q.transform.SetParent(root.transform, false);
                q.transform.localPosition = new Vector3(0f, height * 0.46f, 0f);
                q.transform.localRotation = Quaternion.Euler(0f, k * 60f, 0f);
                q.transform.localScale = new Vector3(width, height, 1f);
                var mr = q.GetComponent<MeshRenderer>();
                mr.sharedMaterial = mat;
                mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            }
        }

        public static GameObject? PlaceProceduralWildlife(string path, string name, Transform parent, float targetH, WildlifeMotion mode, Vector3[] wps, float speed, float bobHeight, float bobFreq, float pauseSec = 2.0f)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name;
            go.transform.SetParent(parent, false);
            if (wps.Length > 1)
            {
                Vector3 d = wps[1] - wps[0]; d.y = 0f;
                if (d.sqrMagnitude > 0.01f) go.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up);
            }
            NormalizeGround(go, targetH, wps[0]);
            var ai = go.AddComponent<WildlifeMotionAI>();
            ai.Mode = mode;
            ai.Waypoints = wps;
            ai.MoveSpeed = speed;
            ai.BobHeight = bobHeight;
            ai.BobFrequency = bobFreq;
            ai.PauseSeconds = pauseSec;
            return go;
        }

        public static GameObject? PlaceAnimatedAnimal(string path, string name, Transform parent, float targetH, Vector3[] wps, float speed, float strideSpeed)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name;
            go.transform.SetParent(parent, false);
            var leg = go.GetComponentInChildren<Animation>(true);
            if (leg != null)
            {
                string? idle = CompanionFollower.FindClip(leg, new[] { "idle", "eating", "standing" });
                if (!string.IsNullOrEmpty(idle) && leg[idle]?.clip != null)
                {
                    leg[idle].clip.SampleAnimation(leg.gameObject, 0.25f);
                    leg.clip = leg[idle].clip;
                    leg.playAutomatically = true;
                    leg.wrapMode = WrapMode.Loop;
                }
            }
            if (wps.Length > 1)
            {
                Vector3 d = wps[1] - wps[0]; d.y = 0f;
                if (d.sqrMagnitude > 0.01f) go.transform.rotation = Quaternion.LookRotation(d.normalized, Vector3.up);
            }
            NormalizeGround(go, targetH, wps[0]);
            var w = go.AddComponent<AmbientWalker>();
            w.Waypoints = wps;
            w.MoveSpeed = speed;
            w.NaturalStrideSpeed = strideSpeed;
            w.YieldForObstacles = false;
            w.WalkKeywords = new[] { "walk", "trot" };
            w.IdleKeywords = new[] { "idle", "eating" };
            return go;
        }

        public static GameObject? PlaceShowCar(string path, string name, Transform parent, float targetLength, Vector3 pos, float yaw, Color bodyColor, Shader urpLit)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            var b0 = CalcBounds(go);
            float maxSpan = Mathf.Max(b0.size.x, b0.size.z);
            if (maxSpan > 0.001f) go.transform.localScale *= (targetLength / maxSpan);
            var b1 = CalcBounds(go);
            go.transform.position += new Vector3(pos.x - b1.center.x, pos.y - b1.min.y, pos.z - b1.center.z);

            var paint = new Material(urpLit) { name = $"Mat_{name}_Paint" };
            paint.SetColor("_BaseColor", bodyColor);
            paint.SetFloat("_Metallic", 0.32f);
            paint.SetFloat("_Smoothness", 0.82f);
            var tire = new Material(urpLit) { name = $"Mat_{name}_Tire" };
            tire.SetColor("_BaseColor", new Color(0.09f, 0.09f, 0.10f));
            tire.SetFloat("_Metallic", 0.0f);
            tire.SetFloat("_Smoothness", 0.18f);
            var glass = new Material(urpLit) { name = $"Mat_{name}_Glass" };
            glass.SetColor("_BaseColor", new Color(0.08f, 0.13f, 0.18f));
            glass.SetFloat("_Metallic", 0.25f);
            glass.SetFloat("_Smoothness", 0.94f);
            var chrome = new Material(urpLit) { name = $"Mat_{name}_Chrome" };
            chrome.SetColor("_BaseColor", new Color(0.80f, 0.82f, 0.85f));
            chrome.SetFloat("_Metallic", 0.92f);
            chrome.SetFloat("_Smoothness", 0.90f);

            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                var ms = r.sharedMaterials;
                for (int i = 0; i < ms.Length; i++)
                {
                    string mn = (ms[i] != null ? ms[i].name : "").ToLowerInvariant();
                    if (mn.Contains("tire") || mn.Contains("tyre") || mn.Contains("rubber") || mn.Contains("black")) ms[i] = tire;
                    else if (mn.Contains("glass") || mn.Contains("window") || mn.Contains("windshield")) ms[i] = glass;
                    else if (mn.Contains("chrome") || mn.Contains("metal") || mn.Contains("rim") || mn.Contains("silver") || mn.Contains("alloy")) ms[i] = chrome;
                    else ms[i] = paint;
                }
                r.sharedMaterials = ms;
            }

            var fb = CalcBounds(go);
            Debug.Log($"[ORYON] ShowCar {name} size={fb.size:F2} minY={fb.min.y:F2}");
            var bc = go.AddComponent<BoxCollider>();
            bc.center = go.transform.InverseTransformPoint(fb.center);
            Vector3 ls = go.transform.lossyScale;
            bc.size = new Vector3(
                fb.size.x * 0.92f / Mathf.Max(0.001f, Mathf.Abs(ls.x)),
                fb.size.y * 0.90f / Mathf.Max(0.001f, Mathf.Abs(ls.y)),
                fb.size.z * 0.92f / Mathf.Max(0.001f, Mathf.Abs(ls.z)));
            return go;
        }

        private static Bounds CalcBounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length == 0) return new Bounds(go.transform.position, Vector3.one);
            var b = rs[0].bounds;
            for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
            return b;
        }

        private static void NormalizeGround(GameObject go, float targetH, Vector3 pos)
        {
            var b0 = CalcBounds(go);
            if (targetH > 0f && b0.size.y > 0.001f) go.transform.localScale *= (targetH / b0.size.y);
            var b1 = CalcBounds(go);
            go.transform.position += new Vector3(pos.x - b1.center.x, pos.y - b1.min.y, pos.z - b1.center.z);
        }
    }
}
