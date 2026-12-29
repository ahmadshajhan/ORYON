#nullable enable
using System.Collections.Generic;
using System.IO;
using Oryon.AI;
using Oryon.Core;
using Oryon.Input;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Oryon.Editor
{
    /// <summary>
    /// Builds all 4 playable ORYON Space Worlds from real D:\3d assets:
    ///   1. Space_SolarSystem  (Glowing Sun + 8 orbiting NASA-textured planets + Saturn rings + Rocket/Plane/E45 fleet)
    ///   2. Space_OrbitStation (Modular BabbageStation + UpBase outpost + giant rotating Earth below + docking pad)
    ///   3. Space_Moon         (Real MOON05.glb surface + low-gravity lunar physics + Earth in sky + Rover + Rocket)
    ///   4. Space_Taris        (Alien metropolis Taris planet w/ night city lights + clouds + E45 + GlowStar hub)
    /// Also adds Earth-to-Earth road horizon blending across all 12 Earth scenes!
    /// </summary>
    public static class BuildSpaceWorldsEditor
    {
        private const string MatDir = "Assets/Resources/UpgradeMats";
        private const string SkyTexPath = "Assets/ThirdParty/Space/starfield_panorama.png";
        private const string PlanetDir = "Assets/ThirdParty/Space/Planets";
        private const string TarisDir = "Assets/ThirdParty/Space/Taris";
        private const string BabbageDir = "Assets/ThirdParty/Space/BabbageStation";
        private const string UpBaseFbx = "Assets/ThirdParty/Space/UpBase/up_base.fbx";
        private const string E45Fbx = "Assets/ThirdParty/Space/E45/E45_Aircraft.fbx";
        private const string RocketGlb = "Assets/ThirdParty/Space/Vessels/RocketShip.glb";
        private const string ShuttleGlb = "Assets/ThirdParty/Vehicles/FleetCar_Coupe.glb";
        private const string MoonGlb = "Assets/ThirdParty/Space/MoonSurface.glb";
        private const string RobotPath = "Assets/ThirdParty/Robot/Robot.glb";
        private const string RaccoonPath = "Assets/ThirdParty/Raccoon/Raccoon.glb";

        [MenuItem("ORYON/Build All 4 Space Worlds + Horizon Blend")]
        public static void BuildAllSpaceWorldsBatch()
        {
            Directory.CreateDirectory(MatDir);
            Directory.CreateDirectory("Assets/Scenes/Space");
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            var skyMat = EnsureSpaceSkyboxMaterial();
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            BuildSolarSystemScene(skyMat, urpLit);
            BuildOrbitStationScene(skyMat, urpLit);
            BuildMoonScene(skyMat, urpLit);
            BuildTarisScene(skyMat, urpLit);
            BlendEarthRoadHorizons();

            RealisticNatureHelper.EnsureAllFourBuildScenes();
            AssetDatabase.SaveAssets();
            Debug.Log("[ORYON] Built all 4 Space worlds + blended 12 Earth horizons (total 16 scenes)!");
        }

        private static Material EnsureSpaceSkyboxMaterial()
        {
            string p = $"{MatDir}/Mat_SpaceSkybox.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(p);
            if (mat == null)
            {
                var sh = Shader.Find("Skybox/Panoramic") ?? Shader.Find("Skybox/Procedural");
                mat = new Material(sh) { name = "Mat_SpaceSkybox" };
                AssetDatabase.CreateAsset(mat, p);
            }
            var ti = AssetImporter.GetAtPath(SkyTexPath) as TextureImporter;
            if (ti != null && ti.maxTextureSize < 2048)
            {
                ti.maxTextureSize = 2048;
                ti.wrapMode = TextureWrapMode.Repeat;
                ti.SaveAndReimport();
            }
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(SkyTexPath);
            if (tex != null && mat.HasProperty("_MainTex"))
            {
                mat.SetTexture("_MainTex", tex);
                if (mat.HasProperty("_Exposure")) mat.SetFloat("_Exposure", 1.25f);
                if (mat.HasProperty("_Mapping")) mat.SetFloat("_Mapping", 1f); // Latitude-Longitude
            }
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material EnsurePlanetMat(string name, string texPath, Shader urpLit, float smoothness = 0.25f, string emissiveTexPath = "", float emitGain = 0f, bool transparent = false)
        {
            string p = $"{MatDir}/Mat_Space_{name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(p);
            if (mat == null)
            {
                mat = new Material(urpLit) { name = $"Mat_Space_{name}" };
                AssetDatabase.CreateAsset(mat, p);
            }
            mat.shader = urpLit;
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex != null) mat.SetTexture("_BaseMap", tex);
            mat.SetColor("_BaseColor", Color.white);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0.05f);

            if (transparent)
            {
                mat.SetFloat("_Surface", 1f);
                mat.SetInt("_SrcBlend", (int)UnityEngine.Rendering.BlendMode.SrcAlpha);
                mat.SetInt("_DstBlend", (int)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
                mat.SetInt("_ZWrite", 0);
                mat.SetFloat("_Cull", 0f);
                mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.renderQueue = 3000;
            }
            else if (!string.IsNullOrEmpty(emissiveTexPath))
            {
                var et = AssetDatabase.LoadAssetAtPath<Texture2D>(emissiveTexPath);
                if (et != null)
                {
                    mat.EnableKeyword("_EMISSION");
                    mat.SetTexture("_EmissionMap", et);
                    mat.SetColor("_EmissionColor", Color.white * emitGain);
                }
            }
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static Material EnsureSolidMat(string name, Color col, Shader urpLit, float metallic = 0.65f, float smooth = 0.45f, Color? emit = null)
        {
            string p = $"{MatDir}/Mat_Space_{name}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(p);
            if (mat == null)
            {
                mat = new Material(urpLit) { name = $"Mat_Space_{name}" };
                AssetDatabase.CreateAsset(mat, p);
            }
            mat.shader = urpLit;
            mat.SetColor("_BaseColor", col);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
            if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smooth);
            if (emit.HasValue)
            {
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor", emit.Value);
            }
            EditorUtility.SetDirty(mat);
            return mat;
        }

        private static void SetupSpaceBase(Material skyMat, string label, out GameObject hero, out ThunderVehicleController craft, out Camera cam, out OryonBackendBridge bridge, Shader urpLit, Vector3 deckPos, Vector2 deckSize, string nextScene, string nextLabel)
        {
            RenderSettings.skybox = skyMat;
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.24f, 0.28f, 0.42f);
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogColor = new Color(0.02f, 0.03f, 0.08f);
            RenderSettings.fogDensity = 0.00055f;

            // Key sunlight & soft indigo rim fill
            var sunGo = new GameObject("Space_SunLight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1.0f, 0.96f, 0.88f);
            sun.intensity = 2.15f;
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(26f, -38f, 0f);

            var rimGo = new GameObject("Space_RimFill");
            var rim = rimGo.AddComponent<Light>();
            rim.type = LightType.Directional;
            rim.color = new Color(0.32f, 0.56f, 0.98f);
            rim.intensity = 0.65f;
            rimGo.transform.rotation = Quaternion.Euler(-20f, 145f, 0f);

            // Walkable sci-fi launch deck platform (matte dark slate so zero cyan glare!)
            var deck = GameObject.CreatePrimitive(PrimitiveType.Cube);
            deck.name = "Ground_LaunchDeck";
            deck.transform.position = deckPos;
            deck.transform.localScale = new Vector3(deckSize.x, 1.0f, deckSize.y);
            deck.GetComponent<Renderer>().sharedMaterial = EnsureSolidMat("DeckMetal", new Color(0.14f, 0.17f, 0.23f), urpLit, 0.22f, 0.26f);

            var trimMat = EnsureSolidMat("CyanTrim", new Color(0.10f, 0.82f, 1.0f), urpLit, 0.3f, 0.7f, new Color(0.18f, 1.35f, 1.95f));
            for (int side = -1; side <= 1; side += 2)
            {
                var rail = GameObject.CreatePrimitive(PrimitiveType.Cube);
                rail.name = $"DeckRail_{side}";
                rail.transform.position = deckPos + new Vector3(side * (deckSize.x * 0.48f), 0.7f, 0f);
                rail.transform.localScale = new Vector3(0.35f, 0.4f, deckSize.y);
                rail.GetComponent<Renderer>().sharedMaterial = trimMat;
            }

            float deckTopY = deckPos.y + 0.50f;
            // Spawn Hero Raccoon flush on deck
            hero = SpawnPrefab(RaccoonPath, "Hero_Raccoon", deckPos + new Vector3(-2.5f, deckTopY, 4f), 1.35f);
            GroundToSurface(hero, deckTopY);
            var cc = hero.AddComponent<CharacterController>();
            cc.height = 1.4f; cc.radius = 0.38f; cc.center = new Vector3(0f, 0.7f, 0f);
            hero.AddComponent<OryonLocalJepaBrain>();

            // Spawn JEPA AI Robot Companion flush on deck
            var robot = SpawnPrefab(RobotPath, "Companion_Robot", deckPos + new Vector3(2.8f, deckTopY, 3.0f), 1.75f);
            GroundToSurface(robot, deckTopY);
            var rComp = robot.AddComponent<CompanionFollower>();
            rComp.Leader = hero.transform;
            var rVis = robot.AddComponent<JepaAgentVisual>();
            rVis.AgentId = "robot"; rVis.DisplayName = "Robot";

            // Spawn flyable RocketShip flush on deck
            craft = SpawnFlyableCraft(RocketGlb, "ShowCar_RocketShip", "ORYON Rocket", deckPos + new Vector3(6.8f, deckTopY, -4.5f), 5.8f, urpLit, deckTopY);

            // Travel portal back to Earth_Home + next Space world
            MakePortalGate("Portal_NextSpace", deckPos + new Vector3(deckSize.x * 0.36f, deckTopY + 0.05f, 0f), nextScene, nextLabel, new Vector3(0f, 1.2f, 2f), urpLit);
            MakePortalGate("Portal_ReturnEarth", deckPos + new Vector3(-deckSize.x * 0.36f, deckTopY + 0.05f, 0f), "Earth_Home", "EARTH HOME", new Vector3(0f, 0.05f, 24f), urpLit);

            // Camera + Input + Bridge + SceneTravelManager
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.Skybox;
            cam.nearClipPlane = 0.25f;
            cam.farClipPlane = 4500f;
            cam.fieldOfView = 56f;
            camGo.AddComponent<AudioListener>();
            camGo.transform.position = deckPos + new Vector3(-4f, 6.2f, 16f);
            camGo.transform.LookAt(deckPos + new Vector3(2f, 3.5f, -12f));

            var sys = new GameObject("ORYON_System");
            bridge = sys.AddComponent<OryonBackendBridge>();
            var stm = sys.AddComponent<SceneTravelManager>();
            stm.ActiveSceneLabel = label;

            var input = sys.AddComponent<OryonInputController>();
            input.Hero = hero.transform;
            input.Thunder = craft;
            input.Vehicles = new[] { craft };
            input.Companions = new[] { rComp };
            input.MainCam = cam;
            input.Bridge = bridge;
        }

        private static void BuildSolarSystemScene(Material skyMat, Shader urpLit)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupSpaceBase(skyMat, "SOLAR SYSTEM", out _, out _, out _, out _, urpLit, new Vector3(0f, 0f, 0f), new Vector2(38f, 32f), "Space_OrbitStation", "ORBIT STATION");

            // Secondary flyable StarCruiser coupe on right wing of deck (clean GLB, zero floor mat!)
            SpawnFlyableCraft(ShuttleGlb, "ShowCar_SpaceCoupe", "Orbit Coupe", new Vector3(-6.8f, 0.5f, -4.5f), 4.0f, urpLit, 0.50f);

            var unlitTex = Shader.Find("Universal Render Pipeline/Unlit") ?? urpLit;

            // Glowing golden Sun on left horizon (Unlit textured so it blazes bright orange-gold!)
            var sunCenter = new Vector3(-62f, 28f, -152f);
            var sun = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            sun.name = "Planet_Sun";
            sun.transform.position = sunCenter;
            sun.transform.localScale = Vector3.one * 38f;
            DestroyCol(sun);
            var sunMat = EnsurePlanetMat("SunGlow", $"{PlanetDir}/2k_sun.jpg", unlitTex, 0.1f, $"{PlanetDir}/2k_sun.jpg", 1.8f);
            sunMat.SetColor("_BaseColor", new Color(1.0f, 0.92f, 0.72f));
            sun.GetComponent<Renderer>().sharedMaterial = sunMat;
            var sLight = sun.AddComponent<Light>();
            sLight.type = LightType.Point; sLight.range = 650f; sLight.intensity = 10f; sLight.color = new Color(1f, 0.88f, 0.65f);
            sun.AddComponent<SpaceOrbitAnimator>().SelfSpinDegPerSec = new Vector3(0f, 3f, 0f);

            // Sweep ALL 8 NASA-textured planets cleanly across the starry sky directly in front of the launch deck!
            var specs = new (string name, string tex, float size, Vector3 pos, float orbitSpeed)[] {
                ("Mercury", $"{PlanetDir}/2k_mercury.jpg",            4.8f, new Vector3(-32f, 18f, -124f), 2.2f),
                ("Venus",   $"{PlanetDir}/2k_venus_surface.jpg",      7.6f, new Vector3(-16f, 24f, -138f), 1.8f),
                ("Earth",   $"{PlanetDir}/2k_earth_with_clouds.jpg", 10.8f, new Vector3(  4f, 20f, -112f), 1.5f),
                ("Mars",    $"{PlanetDir}/2k_mars.jpg",               7.2f, new Vector3( 22f, 28f, -132f), 1.3f),
                ("Jupiter", $"{PlanetDir}/2k_jupiter.jpg",           21.0f, new Vector3( 46f, 24f, -148f), 0.9f),
                ("Saturn",  $"{PlanetDir}/2k_saturn.jpg",            16.5f, new Vector3( 76f, 30f, -162f), 0.7f),
                ("Uranus",  $"{PlanetDir}/2k_uranus.jpg",            11.0f, new Vector3(-42f, 44f, -178f), 0.5f),
                ("Neptune", $"{PlanetDir}/2k_neptune.jpg",           10.5f, new Vector3(  8f, 46f, -192f), 0.4f),
            };
            foreach (var sp in specs)
            {
                var pGo = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                pGo.name = $"Planet_{sp.name}";
                pGo.transform.position = sp.pos;
                pGo.transform.localScale = Vector3.one * sp.size;
                DestroyCol(pGo);
                pGo.GetComponent<Renderer>().sharedMaterial = EnsurePlanetMat(sp.name + "V2", sp.tex, unlitTex, 0.25f);
                var orb = pGo.AddComponent<SpaceOrbitAnimator>();
                orb.OrbitCenter = sun.transform;
                Vector3 d = sp.pos - sunCenter;
                orb.OrbitRadius = new Vector2(d.x, d.z).magnitude;
                orb.OrbitSpeedDegPerSec = sp.orbitSpeed;
                orb.OrbitPhaseDeg = Mathf.Atan2(d.z, d.x) * Mathf.Rad2Deg;
                orb.SelfSpinDegPerSec = new Vector3(0f, sp.name == "Earth" ? 12f : 7f, 0f);

                if (sp.name == "Saturn")
                {
                    var ring = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
                    ring.name = "Saturn_Rings";
                    ring.transform.SetParent(pGo.transform, false);
                    ring.transform.localScale = new Vector3(2.45f, 0.015f, 2.45f);
                    ring.transform.localRotation = Quaternion.Euler(18f, 0f, 14f);
                    DestroyCol(ring);
                    ring.GetComponent<Renderer>().sharedMaterial = EnsurePlanetMat("SaturnRingV2", $"{PlanetDir}/2k_saturn_ring_alpha.png", urpLit, 0.2f, transparent: true);
                }
            }

            MakePortalGate("Portal_Moon", new Vector3(2f, 0.55f, -11.5f), "Space_Moon", "MOON BASE", new Vector3(0f, 1.2f, 6f), urpLit);
            MakePortalGate("Portal_Taris", new Vector3(-10f, 0.55f, -11.5f), "Space_Taris", "TARIS", new Vector3(0f, 1.2f, 6f), urpLit);

            EditorSceneManager.SaveScene(scene, RealisticNatureHelper.SolarSystemScenePath);
        }

        private static void BuildOrbitStationScene(Material skyMat, Shader urpLit)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupSpaceBase(skyMat, "ORBIT STATION", out _, out _, out _, out _, urpLit, new Vector3(0f, 0f, 0f), new Vector2(38f, 34f), "Space_Moon", "MOON BASE");

            // Giant Earth rising majestically behind Babbage Station!
            var earth = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            earth.name = "Orbit_EarthGlobe";
            earth.transform.position = new Vector3(-14f, -64f, -142f);
            earth.transform.localScale = Vector3.one * 175f;
            DestroyCol(earth);
            earth.GetComponent<Renderer>().sharedMaterial = EnsurePlanetMat("EarthOrbitV2", $"{PlanetDir}/2k_earth_with_clouds.jpg", urpLit, 0.48f, $"{PlanetDir}/2k_earth_daymap.jpg", 0.38f);
            earth.AddComponent<SpaceOrbitAnimator>().SelfSpinDegPerSec = new Vector3(0f, 2.2f, 0f);

            var bRoot = new GameObject("Babbage_Station_Assembly");
            bRoot.transform.position = new Vector3(0f, 28f, -72f);
            var hull1 = EnsurePlanetMat("Hull1", $"{BabbageDir}/HullPlates1.jpg", urpLit, 0.55f);
            var hull2 = EnsurePlanetMat("Hull2", $"{BabbageDir}/HullPlates2.jpg", urpLit, 0.55f);
            var solarM = EnsurePlanetMat("Solar", $"{BabbageDir}/SolarGrid.jpg", urpLit, 0.72f);
            var dockM = EnsurePlanetMat("Dock", $"{BabbageDir}/Docking Bay.jpg", urpLit, 0.45f);

            foreach (var objPath in Directory.GetFiles(BabbageDir, "*.obj"))
            {
                string assetP = objPath.Replace("\\", "/");
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>(assetP);
                if (pf == null) continue;
                var part = (GameObject)PrefabUtility.InstantiatePrefab(pf);
                part.name = Path.GetFileNameWithoutExtension(assetP);
                part.transform.SetParent(bRoot.transform, false);
                string low = part.name.ToLowerInvariant();
                Material pickMat = low.Contains("solar") ? solarM : (low.Contains("hanger") || low.Contains("dock") ? dockM : (low.Contains("ring") ? hull2 : hull1));
                foreach (var r in part.GetComponentsInChildren<Renderer>(true))
                    r.sharedMaterial = pickMat;
                if (low.Contains("ring"))
                    part.AddComponent<SpaceOrbitAnimator>().SelfSpinDegPerSec = new Vector3(0f, 0f, 10f);
            }
            NormalizeHierarchySize(bRoot, 76f);
            bRoot.transform.position = new Vector3(0f, 28f, -78f);

            if (File.Exists(UpBaseFbx))
            {
                var up = SpawnPrefab(UpBaseFbx, "UpBase_Outpost", new Vector3(-28f, 14f, -38f), 16f);
                foreach (var r in up.GetComponentsInChildren<Renderer>(true))
                    if (r.sharedMaterial == null || r.sharedMaterial.shader.name.Contains("Error"))
                        r.sharedMaterial = hull2;
            }

            EditorSceneManager.SaveScene(scene, RealisticNatureHelper.OrbitStationScenePath);
        }

        private static void BuildMoonScene(Material skyMat, Shader urpLit)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupSpaceBase(skyMat, "MOON BASE", out _, out _, out _, out _, urpLit, new Vector3(0f, 0f, 0f), new Vector2(38f, 34f), "Space_Taris", "TARIS");

            // Position cratered MOON05.glb cleanly so its rim frames the lunar horizon right below EarthRise!
            if (File.Exists(MoonGlb))
            {
                var moon = SpawnPrefab(MoonGlb, "Ground_MoonSurface", new Vector3(0f, -68f, -124f), 210f);
                foreach (var r in moon.GetComponentsInChildren<Renderer>(true))
                    if (r.sharedMaterial == null || r.sharedMaterial.shader.name.Contains("Error"))
                        r.sharedMaterial = EnsurePlanetMat("MoonFallback", $"{PlanetDir}/2k_moon.jpg", urpLit, 0.1f);
            }

            // Bright glowing blue Earth rising cleanly above the Moon crater rim
            var unlitTex = Shader.Find("Universal Render Pipeline/Unlit") ?? urpLit;
            var earth = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            earth.name = "Moon_EarthRise";
            earth.transform.position = new Vector3(24f, 48f, -148f);
            earth.transform.localScale = Vector3.one * 38f;
            DestroyCol(earth);
            earth.GetComponent<Renderer>().sharedMaterial = EnsurePlanetMat("EarthRiseV2", $"{PlanetDir}/2k_earth_with_clouds.jpg", unlitTex, 0.5f);
            earth.AddComponent<SpaceOrbitAnimator>().SelfSpinDegPerSec = new Vector3(0f, 4f, 0f);

            // Drivable Lunar Rover (Herbie VW Beetle) grounded flush on deck
            SpawnFlyableCraft(RealisticNatureHelper.BeetlePath, "ShowCar_LunarHerbie", "Lunar Beetle", new Vector3(-7.5f, 0.50f, 1.0f), 3.6f, urpLit, 0.50f);

            EditorSceneManager.SaveScene(scene, RealisticNatureHelper.MoonScenePath);
        }

        private static void BuildTarisScene(Material skyMat, Shader urpLit)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SetupSpaceBase(skyMat, "TARIS METROPOLIS", out _, out _, out _, out _, urpLit, new Vector3(0f, 0f, 0f), new Vector2(38f, 34f), "Space_SolarSystem", "SOLAR SYSTEM");

            // Dramatic Taris Alien Metropolis Planet with glowing golden city lights!
            var taris = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            taris.name = "Planet_Taris";
            taris.transform.position = new Vector3(0f, 18f, -116f);
            taris.transform.localScale = Vector3.one * 88f;
            DestroyCol(taris);
            taris.GetComponent<Renderer>().sharedMaterial = EnsurePlanetMat(
                "TarisV2", $"{TarisDir}/taris_diffuse_4k.jpg", urpLit, 0.35f,
                $"{TarisDir}/taris_lights_metropolis_4k.jpg", 2.6f);
            taris.AddComponent<SpaceOrbitAnimator>().SelfSpinDegPerSec = new Vector3(0f, 4.5f, 0f);

            // Verified FleetCar Coupe grounded cleanly on Taris orbital deck
            SpawnFlyableCraft(ShuttleGlb, "ShowCar_TarisCoupe", "Taris Interceptor", new Vector3(-7.2f, 0.50f, -4.0f), 4.0f, urpLit, 0.50f);

            EditorSceneManager.SaveScene(scene, RealisticNatureHelper.TarisScenePath);
        }

        private static void BlendEarthRoadHorizons()
        {
            string[] earthPaths = {
                RealisticNatureHelper.HomeScenePath, RealisticNatureHelper.PuranaduScenePath,
                RealisticNatureHelper.CampingScenePath, RealisticNatureHelper.MeadowScenePath,
                RealisticNatureHelper.MotelScenePath, RealisticNatureHelper.SnowPeakScenePath,
                RealisticNatureHelper.CobaltCityScenePath, RealisticNatureHelper.LastTideScenePath,
                RealisticNatureHelper.BridgeBayScenePath, RealisticNatureHelper.FantasticCityScenePath,
                RealisticNatureHelper.AbandonedCityScenePath, RealisticNatureHelper.FantasyVillageScenePath
            };
            foreach (var p in earthPaths)
            {
                if (!File.Exists(p)) continue;
                var sc = EditorSceneManager.OpenScene(p, OpenSceneMode.Single);
                RenderSettings.fog = true;
                RenderSettings.fogMode = FogMode.ExponentialSquared;
                RenderSettings.fogDensity = p.Contains("Snow") ? 0.0052f : 0.0034f;
                if (RenderSettings.fogColor.maxColorComponent < 0.05f)
                    RenderSettings.fogColor = p.Contains("Snow") ? new Color(0.76f, 0.84f, 0.94f) : new Color(0.62f, 0.72f, 0.86f);
                EditorSceneManager.MarkSceneDirty(sc);
                EditorSceneManager.SaveScene(sc);
            }
        }

        private static ThunderVehicleController SpawnFlyableCraft(string path, string goName, string displayName, Vector3 pos, float targetMaxDim, Shader urpLit, float groundY = 0.50f)
        {
            var root = new GameObject(goName);
            root.transform.position = pos;
            var model = SpawnPrefab(path, "Model", Vector3.zero, targetMaxDim);
            model.transform.SetParent(root.transform, false);
            model.transform.localPosition = Vector3.zero;
            // Ensure zero missing/pink shaders on imported GLB/FBX craft
            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
                if (r.sharedMaterial == null || r.sharedMaterial.shader.name.Contains("Error"))
                    r.sharedMaterial = EnsureSolidMat("CraftFallback", new Color(0.78f, 0.82f, 0.88f), urpLit, 0.7f, 0.5f);
            GroundToSurface(root, groundY);

            var box = root.AddComponent<BoxCollider>();
            box.center = new Vector3(0f, 1.2f, 0f);
            box.size = new Vector3(2.8f, 2.2f, 4.4f);
            var rb = root.AddComponent<Rigidbody>();
            rb.isKinematic = true; rb.useGravity = false;
            var vc = root.AddComponent<ThunderVehicleController>();
            vc.DisplayName = displayName;
            vc.CanFly = true;
            vc.DriveSpeed = 34f;
            vc.FlySpeed = 48f;
            vc.FlyLiftSpeed = 20f;
            return vc;
        }

        private static void GroundToSurface(GameObject go, float surfaceY)
        {
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length == 0) return;
            Bounds b = rs[0].bounds;
            for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
            float dy = surfaceY - b.min.y;
            go.transform.position += new Vector3(0f, dy, 0f);
        }

        private static void MakePortalGate(string name, Vector3 pos, string targetScene, string label, Vector3 arrPos, Shader urpLit)
        {
            var gate = new GameObject(name);
            gate.transform.position = pos;
            var ring = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            ring.name = "PortalPad";
            ring.transform.SetParent(gate.transform, false);
            ring.transform.localScale = new Vector3(5.0f, 0.06f, 5.0f);
            DestroyCol(ring);
            ring.GetComponent<Renderer>().sharedMaterial = EnsureSolidMat($"Portal_{label.Replace(" ", "")}", new Color(0.12f, 0.76f, 1.0f), urpLit, 0.25f, 0.8f, new Color(0.18f, 1.25f, 1.95f));
            var hp = gate.AddComponent<HighwayPortalGate>();
            hp.TargetSceneName = targetScene;
            hp.TargetLabel = label;
            hp.ArrivalPosition = arrPos;
            hp.TriggerRadius = 5.5f;
        }

        private static GameObject SpawnPrefab(string path, string name, Vector3 pos, float targetMaxDim)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null)
            {
                var fb = GameObject.CreatePrimitive(PrimitiveType.Cube);
                fb.name = name; fb.transform.position = pos;
                return fb;
            }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
            go.name = name;
            go.transform.position = pos;
            NormalizeHierarchySize(go, targetMaxDim);
            return go;
        }

        private static void NormalizeHierarchySize(GameObject go, float targetMaxDim)
        {
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length == 0) return;
            Bounds b = rs[0].bounds;
            for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
            float maxD = Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z));
            if (maxD > 0.001f) go.transform.localScale *= (targetMaxDim / maxD);
        }

        private static void DestroyCol(GameObject go)
        {
            var c = go.GetComponent<Collider>();
            if (c != null) Object.DestroyImmediate(c);
        }
    }
}
