#nullable enable
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Oryon.AI;
using Oryon.Input;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    /// <summary>
    /// Master upgrade pass across ALL 9 Earth scenes in ORYON:
    /// 1. Registers Earth_BridgeBay as the 9th enabled build scene.
    /// 2. Converts EVERY non-drivable ShowCar_* (including Herbie / VW Beetle, Sedan, Coupe!) into
    ///    a real drivable ThunderVehicleController with BoxCollider, Rigidbody, headlights, audio & speed!
    /// 3. Places physical glowing Interstate HighwayPortalGate arches at the East & West road ends
    ///    uniting ALL 9 Earth worlds into one seamless drivable loop!
    /// 4. Adds Cobalt City's walkable ocean sky-bridge pier + enterable Floating Citadel Command Deck
    ///    built with REAL BridgeBay sci-fi holo-table, monitors, cryo cores & control chairs!
    /// 5. Attaches JepaAgentVisual (with Sarvam voice metadata) to every Hero, Companion, NPC & Animal!
    /// 6. Grounds every vehicle/actor cleanly above terrain so zero cars sink or float!
    /// </summary>
    public static class UpgradeAllWorldsEditor
    {
        private readonly struct WorldLink
        {
            public readonly string ScenePath;
            public readonly string SceneName;
            public readonly float RoadZ;
            public readonly float WestX;
            public readonly float EastX;
            public readonly string WestTarget;
            public readonly string WestLabel;
            public readonly string EastTarget;
            public readonly string EastLabel;

            public WorldLink(string path, string name, float roadZ, float wx, float ex, string wt, string wl, string et, string el)
            {
                ScenePath = path; SceneName = name; RoadZ = roadZ; WestX = wx; EastX = ex;
                WestTarget = wt; WestLabel = wl; EastTarget = et; EastLabel = el;
            }
        }

        private static readonly WorldLink[] Loop = new[]
        {
            new WorldLink("Assets/Scenes/Earth/Earth_Home.unity",          "Earth_Home",          27.0f, -46f, 46f, "Earth_FantasyVillage", "FANTASY VILLAGE", "Earth_Puranadu",       "PURANADU"),
            new WorldLink("Assets/Scenes/Earth/Earth_Puranadu.unity",      "Earth_Puranadu",      18.0f, -44f, 44f, "Earth_Home",           "HOME",            "Earth_Camping",        "CAMPING"),
            new WorldLink("Assets/Scenes/Earth/Earth_Camping.unity",       "Earth_Camping",       16.5f, -42f, 42f, "Earth_Puranadu",       "PURANADU",        "Earth_Meadow",         "MEADOW"),
            new WorldLink("Assets/Scenes/Earth/Earth_Meadow.unity",        "Earth_Meadow",        16.5f, -44f, 44f, "Earth_Camping",        "CAMPING",         "Earth_MotelRoad",      "MOTEL ROAD"),
            new WorldLink("Assets/Scenes/Earth/Earth_MotelRoad.unity",     "Earth_MotelRoad",     16.5f, -44f, 44f, "Earth_Meadow",         "MEADOW",          "Earth_SnowPeak",       "SNOW PEAK"),
            new WorldLink("Assets/Scenes/Earth/Earth_SnowPeak.unity",      "Earth_SnowPeak",      17.0f, -44f, 44f, "Earth_MotelRoad",      "MOTEL ROAD",      "Earth_CobaltCity",     "COBALT CITY"),
            new WorldLink("Assets/Scenes/Earth/Earth_CobaltCity.unity",    "Earth_CobaltCity",    16.5f, -44f, 44f, "Earth_SnowPeak",       "SNOW PEAK",       "Earth_LastTide",       "LAST TIDE"),
            new WorldLink("Assets/Scenes/Earth/Earth_LastTide.unity",      "Earth_LastTide",      16.5f, -44f, 44f, "Earth_CobaltCity",     "COBALT CITY",     "Earth_BridgeBay",      "BRIDGE BAY"),
            new WorldLink("Assets/Scenes/Earth/Earth_BridgeBay.unity",     "Earth_BridgeBay",     16.5f, -48f, 48f, "Earth_LastTide",       "LAST TIDE",       "Earth_FantasticCity",  "FANTASTIC CITY"),
            new WorldLink("Assets/Scenes/Earth/Earth_FantasticCity.unity", "Earth_FantasticCity", 16.5f, -48f, 48f, "Earth_BridgeBay",      "BRIDGE BAY",      "Earth_AbandonedCity",  "ABANDONED CITY"),
            new WorldLink("Assets/Scenes/Earth/Earth_AbandonedCity.unity", "Earth_AbandonedCity", 16.5f, -48f, 48f, "Earth_FantasticCity",  "FANTASTIC CITY",  "Earth_FantasyVillage", "FANTASY VILLAGE"),
            new WorldLink("Assets/Scenes/Earth/Earth_FantasyVillage.unity","Earth_FantasyVillage",16.5f, -48f, 48f, "Earth_AbandonedCity",  "ABANDONED CITY",  "Earth_Home",           "HOME"),
        };

        public static void Run()
        {
            // Ensure 9th + 10th-12th Earth world scenes exist first!
            if (!File.Exists(BuildBridgeBayScene.ScenePath))
                BuildBridgeBayScene.Run();
            if (!File.Exists("Assets/Scenes/Earth/Earth_FantasticCity.unity") || !File.Exists("Assets/Scenes/Earth/Earth_AbandonedCity.unity") || !File.Exists("Assets/Scenes/Earth/Earth_FantasyVillage.unity"))
                BuildExtraWorldsEditor.Run();

            // Register ALL 9 Earth scenes in EditorBuildSettings!
            var list = new List<EditorBuildSettingsScene>();
            foreach (var w in Loop)
                if (File.Exists(w.ScenePath))
                    list.Add(new EditorBuildSettingsScene(w.ScenePath, true));
            EditorBuildSettings.scenes = list.ToArray();
            Debug.Log($"[ORYON] Registered {list.Count} enabled Earth worlds in BuildSettings.");

            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
            Directory.CreateDirectory("Assets/Resources/UpgradeMats");
            var gantryMat = GetOrCreateAssetMat("Assets/Resources/UpgradeMats/Mat_HighwayGantry.mat", urpLit, new Color(0.16f, 0.19f, 0.25f), 0.35f, 0.72f, null);
            var signGlowMat = GetOrCreateAssetMat("Assets/Resources/UpgradeMats/Mat_HighwayGlow.mat", urpLit, new Color(0.18f, 0.85f, 1.0f), 0.2f, 0.3f, new Color(0.55f, 2.2f, 3.0f));
            var asphaltMat = GetOrCreateAssetMat("Assets/Resources/UpgradeMats/Mat_ExtHighwayAsphalt.mat", urpLit, new Color(0.14f, 0.145f, 0.16f), 0.84f, 0.06f, null);
            var lineMat = GetOrCreateAssetMat("Assets/Resources/UpgradeMats/Mat_ExtHighwayLine.mat", urpLit, new Color(0.95f, 0.78f, 0.24f), 0.4f, 0.1f, new Color(0.45f, 0.35f, 0.08f));
            var railMat = GetOrCreateAssetMat("Assets/Resources/UpgradeMats/Mat_ExtHighwayRail.mat", urpLit, new Color(0.56f, 0.59f, 0.63f), 0.38f, 0.72f, null);
            AssetDatabase.SaveAssets();

            int upgradedCars = 0;
            int totalGates = 0;
            int totalJepa = 0;

            foreach (var wl in Loop)
            {
                if (!File.Exists(wl.ScenePath)) continue;
                var scene = EditorSceneManager.OpenScene(wl.ScenePath, OpenSceneMode.Single);
                Physics.SyncTransforms();

                // 1) Upgrade ALL ShowCar_* (including Beetle/Herbie!) -> real drivable ThunderVehicleController!
                upgradedCars += UpgradeAllCarsInScene(urpLit);

                // 2) Add East & West glowing Interstate HighwayPortalGate arches!
                var oldGates = GameObject.Find("ORYON_HighwayGates");
                if (oldGates != null) Object.DestroyImmediate(oldGates);
                var gatesRoot = new GameObject("ORYON_HighwayGates");
                BuildHighwayGate(gatesRoot.transform, "HighwayGate_West", new Vector3(wl.WestX, 0f, wl.RoadZ), wl.WestTarget, wl.WestLabel, new Vector3(32f, 0.05f, GetRoadZ(wl.WestTarget)), -90f, gantryMat, signGlowMat);
                BuildHighwayGate(gatesRoot.transform, "HighwayGate_East", new Vector3(wl.EastX, 0f, wl.RoadZ), wl.EastTarget, wl.EastLabel, new Vector3(-32f, 0.05f, GetRoadZ(wl.EastTarget)), 90f, gantryMat, signGlowMat);
                totalGates += 2;

                // 3) Cobalt City special upgrade: walkable ocean sky-bridge pier + enterable Citadel Command Deck!
                if (wl.SceneName == "Earth_CobaltCity")
                    BuildCobaltCitadelAccess(urpLit, gantryMat, signGlowMat);

                // 3b) Ground BridgeBay floating overhead strip lights cleanly inside the diorama ceiling (zero overhang!)
                if (wl.SceneName == "Earth_BridgeBay")
                    for (int i = -2; i <= 2; i++)
                    {
                        var hl = GameObject.Find($"HubLight_{i}");
                        if (hl != null)
                        {
                            if (Mathf.Abs(i) >= 2) hl.SetActive(false);
                            else hl.transform.position = new Vector3(i * 4.5f, 4.9f, -12f);
                        }
                        var pl = GameObject.Find($"HubPointLight_{i}");
                        if (pl != null) pl.transform.position = new Vector3(i * 8f, 4.2f, -6f);
                    }

                // 4) Refresh OryonInputController.Vehicles array & mount live on-device JEPA Brain + A* Pathfinding Grid!
                var sys = GameObject.Find("ORYON_System");
                if (sys != null)
                {
                    if (sys.GetComponent<OryonAStarGrid>() == null) sys.AddComponent<OryonAStarGrid>();
                    if (sys.GetComponent<OryonLocalJepaBrain>() == null) sys.AddComponent<OryonLocalJepaBrain>();
                }
                var inp = Object.FindFirstObjectByType<OryonInputController>();
                if (inp != null)
                    inp.Vehicles = Object.FindObjectsByType<ThunderVehicleController>();

                // 4b) Extend continuous asphalt highway deck smoothly past East/West gates (no road cut-offs!)
                ExtendContinuousHighwayDeck(wl.RoadZ, wl.WestX, wl.EastX, asphaltMat, lineMat, railMat);

                // 5) Attach JepaAgentVisual to every Hero, Companion, NPC, and Animal!
                totalJepa += AttachJepaAgents();

                EditorSceneManager.MarkSceneDirty(scene);
                EditorSceneManager.SaveScene(scene);
                Debug.Log($"[ORYON] Upgraded {wl.SceneName}");
            }

            AssetDatabase.SaveAssets();
            Debug.Log($"[ORYON] UpgradeAllWorldsEditor COMPLETE: scenes={list.Count} carsUpgraded={upgradedCars} gates={totalGates} jepaAgents={totalJepa}");
        }

        private static float GetRoadZ(string sceneName)
        {
            foreach (var w in Loop) if (w.SceneName == sceneName) return w.RoadZ;
            return 16.5f;
        }

        private static int UpgradeAllCarsInScene(Shader urpLit)
        {
            int count = 0;
            var allGos = Object.FindObjectsByType<GameObject>();
            foreach (var go in allGos)
            {
                if (go == null) continue;
                bool isShow = go.name.StartsWith("ShowCar_");
                bool isVeh = go.name.StartsWith("Vehicle_");
                if (!isShow && !isVeh) continue;

                // Ensure valid collider & rigidbody & ThunderVehicleController!
                var tvc = go.GetComponent<ThunderVehicleController>();
                if (tvc == null)
                {
                    var rs = go.GetComponentsInChildren<Renderer>(true);
                    if (rs.Length == 0) continue;
                    Bounds b = rs[0].bounds;
                    for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);

                    // Remove conflicting static child colliders that freeze OverlapBox
                    foreach (var cc in go.GetComponentsInChildren<Collider>(true))
                        Object.DestroyImmediate(cc);

                    var box = go.GetComponent<BoxCollider>();
                    if (box == null) box = go.AddComponent<BoxCollider>();
                    Vector3 s = go.transform.lossyScale;
                    box.size = new Vector3(
                        Mathf.Clamp(b.size.x / Mathf.Max(0.01f, Mathf.Abs(s.x)), 1.2f, 5.2f),
                        Mathf.Clamp(b.size.y / Mathf.Max(0.01f, Mathf.Abs(s.y)), 0.9f, 3.0f),
                        Mathf.Clamp(b.size.z / Mathf.Max(0.01f, Mathf.Abs(s.z)), 1.2f, 6.5f));
                    box.center = go.transform.InverseTransformPoint(b.center);

                    var rb = go.GetComponent<Rigidbody>();
                    if (rb == null) rb = go.AddComponent<Rigidbody>();
                    rb.useGravity = false; rb.isKinematic = true;

                    tvc = go.AddComponent<ThunderVehicleController>();
                    string ln = go.name.ToLowerInvariant();
                    if (ln.Contains("beetle") || ln.Contains("herbie"))
                    {
                        tvc.DisplayName = "Herbie Beetle";
                        tvc.DriveSpeed = 30f; tvc.AccelerationRate = 13f; tvc.CanFly = true;
                    }
                    else if (ln.Contains("sedan"))
                    {
                        tvc.DisplayName = "City Sedan";
                        tvc.DriveSpeed = 31f; tvc.AccelerationRate = 12f; tvc.CanFly = false;
                    }
                    else if (ln.Contains("coupe") || ln.Contains("gt") || ln.Contains("sport"))
                    {
                        tvc.DisplayName = "Sport Coupe";
                        tvc.DriveSpeed = 36f; tvc.AccelerationRate = 15f; tvc.CanFly = false;
                    }
                    else
                    {
                        tvc.DisplayName = go.name.Replace("ShowCar_", "").Replace("Vehicle_", "").Replace("_", " ");
                        tvc.DriveSpeed = 29f; tvc.CanFly = false;
                    }
                    tvc.HideRidersInsideCabin = true;
                    tvc.RiderSeatScale = 0.45f;

                    // Rename cleanly so tests & minimap see every drivable car
                    if (isShow) go.name = go.name.Replace("ShowCar_", "Vehicle_");

                    // Ground tires cleanly above surface
                    float gy = FindGroundY(b.center.x, b.center.z, b.max.y + 1.0f, go.transform);
                    float delta = gy - b.min.y;
                    if (Mathf.Abs(delta) > 0.005f && Mathf.Abs(delta) < 3.0f)
                        go.transform.position += Vector3.up * (delta + 0.01f);

                    // Add glowing headlight spots so night driving looks awesome!
                    var hlL = new GameObject("Headlight_L"); hlL.transform.SetParent(go.transform, false);
                    hlL.transform.localPosition = new Vector3(-0.6f, 0.7f, 1.8f);
                    var slL = hlL.AddComponent<Light>(); slL.type = LightType.Spot; slL.range = 32f; slL.spotAngle = 52f; slL.intensity = 18f; slL.color = new Color(1f, 0.96f, 0.84f);
                    var hlR = new GameObject("Headlight_R"); hlR.transform.SetParent(go.transform, false);
                    hlR.transform.localPosition = new Vector3(0.6f, 0.7f, 1.8f);
                    var slR = hlR.AddComponent<Light>(); slR.type = LightType.Spot; slR.range = 32f; slR.spotAngle = 52f; slR.intensity = 18f; slR.color = new Color(1f, 0.96f, 0.84f);
                    tvc.Headlights = new[] { slL, slR };
                    go.AddComponent<VehicleAudioEngine>();
                    count++;
                }
                else
                {
                    // Boost speed/responsiveness on existing Thunder / Crimson GT too!
                    if (tvc.DriveSpeed < 30f) tvc.DriveSpeed = 32f;
                    if (tvc.AccelerationRate < 12f) tvc.AccelerationRate = 12.5f;
                    if (tvc.TurnSpeed < 112f) tvc.TurnSpeed = 115f;
                }
            }
            return count;
        }

        private static void ExtendContinuousHighwayDeck(float roadZ, float westX, float eastX, Material asphalt, Material lineMat, Material railMat)
        {
            var old = GameObject.Find("ORYON_HighwayExtension");
            if (old != null) Object.DestroyImmediate(old);
            var root = new GameObject("ORYON_HighwayExtension");

            float span = (eastX - westX) + 84f;
            float cx = (eastX + westX) * 0.5f;
            var deck = GameObject.CreatePrimitive(PrimitiveType.Cube);
            deck.name = "Highway_ContinuousDeck";
            deck.transform.SetParent(root.transform, false);
            deck.transform.position = new Vector3(cx, -0.48f, roadZ);
            deck.transform.localScale = new Vector3(span, 1.0f, 11.4f);
            deck.GetComponent<Renderer>().sharedMaterial = asphalt;

            // Continuous double yellow edge dashes + steel highway guardrails past both gates!
            for (float x = westX - 38f; x <= eastX + 38f; x += 6f)
            {
                var dash = GameObject.CreatePrimitive(PrimitiveType.Cube);
                dash.name = "HwyDash";
                Object.DestroyImmediate(dash.GetComponent<Collider>());
                dash.transform.SetParent(root.transform, false);
                dash.transform.position = new Vector3(x, 0.025f, roadZ);
                dash.transform.localScale = new Vector3(3.2f, 0.015f, 0.22f);
                dash.GetComponent<Renderer>().sharedMaterial = lineMat;
            }
            foreach (float side in new[] { -6.1f, 6.1f })
            {
                // Place highway guardrails strictly outside town center so driveways & footpaths stay 100% open!
                foreach (float segX in new[] { westX - 22f, eastX + 22f })
                {
                    var rail = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    rail.name = side < 0 ? "Highway_Guardrail_S" : "Highway_Guardrail_N";
                    rail.transform.SetParent(root.transform, false);
                    rail.transform.position = new Vector3(segX, 0.55f, roadZ + side);
                    rail.transform.localScale = new Vector3(44f, 0.24f, 0.16f);
                    rail.GetComponent<Renderer>().sharedMaterial = railMat;
                }
            }
        }

        private static void BuildHighwayGate(
            Transform parent, string name, Vector3 pos,
            string targetScene, string targetLabel, Vector3 arrivalPos, float arrivalYaw,
            Material steelMat, Material glowMat)
        {
            var g = new GameObject(name);
            g.transform.SetParent(parent, false);
            g.transform.position = pos;

            // Tall twin steel highway pylons + overhead glowing cyan interstate arch (spans width of highway!)
            for (int s = -1; s <= 1; s += 2)
            {
                var p = GameObject.CreatePrimitive(PrimitiveType.Cube);
                p.name = $"{name}_Pillar_{s}";
                Object.DestroyImmediate(p.GetComponent<Collider>());
                p.transform.SetParent(g.transform, false);
                p.transform.localPosition = new Vector3(0f, 3.6f, s * 6.2f);
                p.transform.localScale = new Vector3(0.6f, 7.2f, 0.6f);
                p.GetComponent<Renderer>().sharedMaterial = steelMat;
            }
            var bar = GameObject.CreatePrimitive(PrimitiveType.Cube);
            bar.name = $"{name}_Arch";
            Object.DestroyImmediate(bar.GetComponent<Collider>());
            bar.transform.SetParent(g.transform, false);
            bar.transform.localPosition = new Vector3(0f, 7.0f, 0f);
            bar.transform.localScale = new Vector3(0.7f, 0.7f, 13.0f);
            bar.GetComponent<Renderer>().sharedMaterial = steelMat;

            var neon = GameObject.CreatePrimitive(PrimitiveType.Cube);
            neon.name = $"{name}_Neon";
            Object.DestroyImmediate(neon.GetComponent<Collider>());
            neon.transform.SetParent(g.transform, false);
            neon.transform.localPosition = new Vector3(0f, 6.55f, 0f);
            neon.transform.localScale = new Vector3(0.85f, 0.22f, 11.8f);
            neon.GetComponent<Renderer>().sharedMaterial = glowMat;

            var gate = g.AddComponent<HighwayPortalGate>();
            gate.TargetSceneName = targetScene;
            gate.TargetLabel = targetLabel;
            gate.ArrivalPosition = arrivalPos;
            gate.ArrivalYaw = arrivalYaw;
            gate.TriggerRadius = 7.0f;
        }

        private static void BuildCobaltCitadelAccess(Shader urpLit, Material steelMat, Material glowMat)
        {
            var old = GameObject.Find("Cobalt_Citadel_Access");
            if (old != null) Object.DestroyImmediate(old);
            var root = new GameObject("Cobalt_Citadel_Access");

            // 1) Walkable elevated Sky-Bridge Pier connecting Seawall (z=-10) straight out toward the floating Citadel landing ring (z=-82)!
            var pier = GameObject.CreatePrimitive(PrimitiveType.Cube);
            pier.name = "Cobalt_SkyBridge_Deck";
            pier.transform.SetParent(root.transform, false);
            pier.transform.position = new Vector3(0f, -0.15f, -46f);
            pier.transform.localScale = new Vector3(8.5f, 0.45f, 74f);
            pier.GetComponent<Renderer>().sharedMaterial = steelMat;

            for (int z = -14; z >= -76; z -= 12)
            {
                for (int s = -1; s <= 1; s += 2)
                {
                    var rail = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    rail.name = $"PierLight_{z}_{s}";
                    Object.DestroyImmediate(rail.GetComponent<Collider>());
                    rail.transform.SetParent(root.transform, false);
                    rail.transform.position = new Vector3(s * 4.1f, 0.95f, z);
                    rail.transform.localScale = new Vector3(0.22f, 0.22f, 7.0f);
                    rail.GetComponent<Renderer>().sharedMaterial = glowMat;
                }
            }

            // 2) Panoramic Floating Citadel Command Deck Platform floating clearly in FRONT of the grand dome at (0, 14, -84)!
            var deck = GameObject.CreatePrimitive(PrimitiveType.Cube);
            deck.name = "Cobalt_Citadel_SkyDeck";
            deck.transform.SetParent(root.transform, false);
            deck.transform.position = new Vector3(0f, 13.75f, -84f);
            deck.transform.localScale = new Vector3(32f, 0.6f, 24f);
            deck.GetComponent<Renderer>().sharedMaterial = steelMat;

            // Populate Sky-Deck with REAL BridgeBay command room hardware!
            TryPlacePrefab("Assets/ThirdParty/BridgeBay/glb/07_central_holo_table.glb", "Citadel_HoloTable", root.transform, 4.5f, new Vector3(0f, 14.05f, -84f), 0f);
            TryPlacePrefab("Assets/ThirdParty/BridgeBay/glb/08_wall_monitor_bank.glb", "Citadel_MonitorBank", root.transform, 5.2f, new Vector3(0f, 14.05f, -93f), 0f);
            TryPlacePrefab("Assets/ThirdParty/BridgeBay/glb/06_cryo_core_cylinder.glb", "Citadel_CryoCore_L", root.transform, 5.0f, new Vector3(-11f, 14.05f, -88f), 0f);
            TryPlacePrefab("Assets/ThirdParty/BridgeBay/glb/06_cryo_core_cylinder.glb", "Citadel_CryoCore_R", root.transform, 5.0f, new Vector3( 11f, 14.05f, -88f), 180f);
            TryPlacePrefab("Assets/ThirdParty/BridgeBay/glb/12_control_chair.glb", "Citadel_Chair", root.transform, 1.6f, new Vector3(0f, 14.05f, -79f), 180f);

            var dkLight = new GameObject("CitadelDeck_Light");
            dkLight.transform.SetParent(root.transform, false);
            dkLight.transform.position = new Vector3(0f, 20f, -84f);
            var lt = dkLight.AddComponent<Light>();
            lt.type = LightType.Point; lt.color = new Color(0.32f, 0.90f, 1.0f); lt.intensity = 42f; lt.range = 42f;

            // 3) Enter/Exit boarding portals (Seawall Dock <-> Floating Citadel Sky-Deck!)
            var enterGo = new GameObject("Cobalt_Citadel_Enter");
            enterGo.transform.SetParent(root.transform, false);
            enterGo.transform.position = new Vector3(0f, 0.2f, -10.5f);
            var ep = enterGo.AddComponent<BuildingDoorPortal>();
            ep.Label = "Cobalt Ocean Citadel"; ep.PromptAction = "board";
            ep.DestinationPosition = new Vector3(0f, 14.1f, -76f); ep.DestinationYaw = 180f;
            ep.InteractRadius = 6.5f;

            var enterFar = new GameObject("Cobalt_Citadel_EnterPier");
            enterFar.transform.SetParent(root.transform, false);
            enterFar.transform.position = new Vector3(0f, 0.2f, -78f);
            var ep2 = enterFar.AddComponent<BuildingDoorPortal>();
            ep2.Label = "Cobalt Ocean Citadel"; ep2.PromptAction = "board";
            ep2.DestinationPosition = new Vector3(0f, 14.1f, -76f); ep2.DestinationYaw = 180f;
            ep2.InteractRadius = 7.5f;

            var exitGo = new GameObject("Cobalt_Citadel_Exit");
            exitGo.transform.SetParent(root.transform, false);
            exitGo.transform.position = new Vector3(0f, 14.1f, -74f);
            var xp = exitGo.AddComponent<BuildingDoorPortal>();
            xp.Label = "Harbor Promenade"; xp.PromptAction = "return to";
            xp.DestinationPosition = new Vector3(0f, 0.05f, -7.5f); xp.DestinationYaw = 0f;
            xp.InteractRadius = 5.5f; xp.IsExitDoor = true;
        }

        private static int AttachJepaAgents()
        {
            int count = 0;
            foreach (var go in Object.FindObjectsByType<GameObject>())
            {
                if (go == null) continue;
                string n = go.name;
                string? aid = null, dname = null, role = null, lang = "en-IN";
                if (n == "Hero_Raccoon") { aid = "raccoon"; dname = "Raccoon"; role = "Lead Explorer"; }
                else if (n == "Companion_Robot") { aid = "robot"; dname = "ORYON Robot"; role = "AI Systems Architect"; }
                else if (n == "Companion_George") { aid = "george"; dname = "George"; role = "Chief Mechanic"; }
                else if (n == "Companion_Leela") { aid = "leela"; dname = "Leela"; role = "Bilingual Guide"; lang = "ml-IN"; }
                else if (n.Contains("Officer_Stan")) { aid = "officer_stan"; dname = "Officer Stan"; role = "Citadel Commander"; }
                else if (n.Contains("Meera")) { aid = "bridge_engineer"; dname = "Meera"; role = "Bridge Engineer"; }
                else if (go.GetComponent<NpcBehaviorAI>() != null)
                {
                    var npc = go.GetComponent<NpcBehaviorAI>();
                    aid = npc.NpcName.ToLowerInvariant().Replace(" ", "_");
                    dname = npc.NpcName; role = "Citizen";
                }
                else if (go.GetComponent<AnimalBrainAI>() != null)
                {
                    var ab = go.GetComponent<AnimalBrainAI>();
                    aid = ab.Species.ToLowerInvariant();
                    dname = ab.Species; role = "Wildlife";
                }

                if (aid == null) continue;
                var jv = go.GetComponent<JepaAgentVisual>();
                if (jv == null) jv = go.AddComponent<JepaAgentVisual>();
                jv.AgentId = aid;
                jv.DisplayName = dname!;
                jv.Role = role!;
                jv.DefaultLang = lang;
                count++;
            }
            return count;
        }

        private static void TryPlacePrefab(string path, string name, Transform parent, float size, Vector3 pos, float yaw)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) return;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
            go.name = name; go.transform.SetParent(parent, false);
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length > 0)
            {
                Bounds b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                float maxD = Mathf.Max(0.01f, Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z)));
                go.transform.localScale = Vector3.one * (size / maxD);
                b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                go.transform.position = new Vector3(pos.x, pos.y - b.min.y, pos.z);
                go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            }
        }

        private static float FindGroundY(float x, float z, float topY, Transform ignore)
        {
            var hits = Physics.RaycastAll(new Vector3(x, topY, z), Vector3.down, 12f, ~0, QueryTriggerInteraction.Ignore);
            float best = -999f;
            foreach (var h in hits)
            {
                if (h.collider == null || h.collider.transform == ignore || h.collider.transform.IsChildOf(ignore)) continue;
                if (OryonWorldBounds.IsWalkableSurface(h.collider) && h.point.y > best && h.point.y <= 1.0f)
                    best = h.point.y;
            }
            return best > -100f ? best : 0f;
        }

        private static Material GetOrCreateAssetMat(string assetPath, Shader sh, Color c, float rough, float met, Color? em)
        {
            var existing = AssetDatabase.LoadAssetAtPath<Material>(assetPath);
            if (existing != null)
            {
                existing.shader = sh;
                existing.SetColor("_BaseColor", c);
                existing.SetFloat("_Smoothness", 1f - rough);
                existing.SetFloat("_Metallic", met);
                if (em.HasValue) { existing.EnableKeyword("_EMISSION"); existing.SetColor("_EmissionColor", em.Value); }
                EditorUtility.SetDirty(existing);
                return existing;
            }
            var m = new Material(sh);
            m.SetColor("_BaseColor", c);
            m.SetFloat("_Smoothness", 1f - rough);
            m.SetFloat("_Metallic", met);
            if (em.HasValue) { m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", em.Value); }
            AssetDatabase.CreateAsset(m, assetPath);
            return m;
        }

        private static Material MakeMat(Shader sh, string n, Color c, float rough, float met)
        {
            var m = new Material(sh) { name = n };
            m.SetColor("_BaseColor", c);
            m.SetFloat("_Smoothness", 1f - rough);
            m.SetFloat("_Metallic", met);
            return m;
        }

        private static Material MakeEmissive(Shader sh, string n, Color c, Color em)
        {
            var m = MakeMat(sh, n, c, 0.2f, 0.3f);
            m.EnableKeyword("_EMISSION");
            m.SetColor("_EmissionColor", em);
            return m;
        }
    }
}
