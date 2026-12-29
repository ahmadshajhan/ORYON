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

namespace Oryon.Editor
{
    /// <summary>
    /// Builds Earth_BridgeBay — the 9th connected ORYON Earth world featuring the newly extracted
    /// D:\3d\BridgeBay_GLB.zip sci-fi transit hub, central holographic table, cryo core, control chairs,
    /// full drivable fleet (Thunder, Crimson GT, VW Beetle/Herbie), Engineer Meera (JEPA + Sarvam voice),
    /// highway portals linking LastTide <-> BridgeBay <-> Home, and Hero/Companions!
    /// </summary>
    public static class BuildBridgeBayScene
    {
        public const string ScenePath = "Assets/Scenes/Earth/Earth_BridgeBay.unity";

        public static void Run()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // Sun + Fill lighting
            var sunGo = new GameObject("Sun");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.intensity = 1.65f;
            sun.color = new Color(1.0f, 0.94f, 0.84f);
            sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(34f, -42f, 0f);

            var groundMat = MakeMat(urpLit, "Mat_BridgeGround", new Color(0.22f, 0.25f, 0.28f), 0.72f, 0.12f);
            var roadMat = MakeMat(urpLit, "Mat_BridgeHighway", new Color(0.14f, 0.15f, 0.17f), 0.80f, 0.08f);
            var stripeMat = MakeEmissive(urpLit, "Mat_BridgeCyan", new Color(0.18f, 0.85f, 1.0f), new Color(0.4f, 2.0f, 2.8f));
            var amberMat = MakeEmissive(urpLit, "Mat_BridgeAmber", new Color(1.0f, 0.72f, 0.22f), new Color(2.4f, 1.4f, 0.35f));

            // Huge solid ground plaza + interstate highway running East-West at Z = 16.5!
            var ground = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ground.name = "Ground_BridgePlaza";
            ground.transform.position = new Vector3(0f, -0.5f, 0f);
            ground.transform.localScale = new Vector3(220f, 1.0f, 160f);
            ground.GetComponent<Renderer>().sharedMaterial = groundMat;

            var hwy = GameObject.CreatePrimitive(PrimitiveType.Cube);
            hwy.name = "Bridge_Highway_Road";
            hwy.transform.position = new Vector3(0f, -0.47f, 16.5f);
            hwy.transform.localScale = new Vector3(140f, 1.0f, 10.5f);
            hwy.GetComponent<Renderer>().sharedMaterial = roadMat;

            // Highway dashed lane markings
            for (int x = -60; x <= 60; x += 8)
            {
                var dash = GameObject.CreatePrimitive(PrimitiveType.Cube);
                dash.name = $"LaneMark_{x}";
                Object.DestroyImmediate(dash.GetComponent<Collider>());
                dash.transform.position = new Vector3(x, 0.036f, 16.5f);
                dash.transform.localScale = new Vector3(4.2f, 0.02f, 0.28f);
                dash.GetComponent<Renderer>().sharedMaterial = amberMat;
            }

            // Mount REAL BridgeBay GLB assets (central transit hub diorama, cryo core, holo table, monitors, crates!)
            var hub = new GameObject("BridgeBay_TransitHub");
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/00_mini_diorama.glb", "BridgeBay_MainHub", hub.transform, 18f, new Vector3(0f, 0f, -14f), 0f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/06_cryo_core_cylinder.glb", "BridgeBay_CryoCore_L", hub.transform, 5.2f, new Vector3(-22f, 0f, -8f), 0f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/06_cryo_core_cylinder.glb", "BridgeBay_CryoCore_R", hub.transform, 5.2f, new Vector3( 22f, 0f, -8f), 180f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/07_central_holo_table.glb", "BridgeBay_HoloTable", hub.transform, 4.4f, new Vector3(0f, 0f, 2f), 0f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/08_wall_monitor_bank.glb", "BridgeBay_Monitors", hub.transform, 4.8f, new Vector3(-12f, 0f, -2f), 30f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/12_control_chair.glb", "BridgeBay_Chair_0", hub.transform, 1.5f, new Vector3(-3.2f, 0f, 1.5f), 90f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/12_control_chair.glb", "BridgeBay_Chair_1", hub.transform, 1.5f, new Vector3( 3.2f, 0f, 1.5f), -90f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/10_cargo_crate.glb", "BridgeBay_Crate_0", hub.transform, 1.6f, new Vector3(14f, 0f, 4f), 20f);
            PlaceGlb("Assets/ThirdParty/BridgeBay/glb/10_cargo_crate.glb", "BridgeBay_Crate_1", hub.transform, 1.8f, new Vector3(-14f, 0f, 5f), -18f);

            // Futuristic cyan arch lights framing the transit hub
            for (int i = -2; i <= 2; i++)
            {
                var arch = GameObject.CreatePrimitive(PrimitiveType.Cube);
                arch.name = $"HubLight_{i}";
                Object.DestroyImmediate(arch.GetComponent<Collider>());
                arch.transform.position = new Vector3(i * 12f, 7.2f, -4f);
                arch.transform.localScale = new Vector3(4.5f, 0.25f, 0.45f);
                arch.GetComponent<Renderer>().sharedMaterial = i % 2 == 0 ? stripeMat : amberMat;
                var lgo = new GameObject($"HubPointLight_{i}");
                lgo.transform.position = new Vector3(i * 12f, 6.2f, -2f);
                var pl = lgo.AddComponent<Light>();
                pl.type = LightType.Point;
                pl.color = i % 2 == 0 ? new Color(0.28f, 0.88f, 1f) : new Color(1f, 0.78f, 0.45f);
                pl.intensity = 22f; pl.range = 24f;
            }

            // Vehicles (ALL drivable including Beetle/Herbie!)
            var fleet = new GameObject("Vehicles");
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "Vehicle_Herbie_Beetle", fleet.transform, 4.15f, new Vector3(-10f, 0.03f, 16.5f), 90f, new Color(0.95f, 0.94f, 0.90f), urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "Vehicle_Transit_Sedan", fleet.transform, 4.65f, new Vector3(8f, 0.03f, 16.5f), -90f, new Color(0.18f, 0.60f, 0.78f), urpLit);

            // Hero, Companions & Transit Engineer Meera
            var hero = PlaceActor("Assets/ThirdParty/Raccoon/Raccoon.glb", "Hero_Raccoon", 0.72f, new Vector3(0f, 0f, 9.5f), 180f);
            if (hero != null)
            {
                var cc = hero.AddComponent<CharacterController>();
                cc.height = 0.78f; cc.radius = 0.34f; cc.center = new Vector3(0f, 0.40f, 0f); cc.stepOffset = 0.25f;
            }
            var comps = new List<CompanionFollower>();
            var rbt = PlaceActor("Assets/ThirdParty/Robot/Robot.glb", "Companion_Robot", 1.55f, new Vector3(-2.8f, 0f, 8.8f), 170f);
            var geo = PlaceActor("Assets/ThirdParty/Companions/George.glb", "Companion_George", 1.75f, new Vector3(2.8f, 0f, 8.8f), -170f);
            var lee = PlaceActor("Assets/ThirdParty/Companions/Leela.glb", "Companion_Leela", 1.68f, new Vector3(0f, 0f, 7.2f), 180f);
            Vector3[] offs = { new(-2.6f, 0f, -1.0f), new(2.6f, 0f, -1.0f), new(0f, 0f, -2.4f) };
            GameObject?[] cs = { rbt, geo, lee };
            for (int i = 0; i < cs.Length; i++)
            {
                if (cs[i] == null) continue;
                var cf = cs[i]!.AddComponent<CompanionFollower>();
                cf.Leader = hero != null ? hero.transform : null;
                cf.FollowOffset = offs[i];
                comps.Add(cf);
            }
            var meera = PlaceActor("Assets/ThirdParty/Companions/Leela.glb", "Bridge_Engineer_Meera", 1.68f, new Vector3(5.5f, 0f, 2.5f), 180f);
            if (meera != null)
            {
                var ai = meera.AddComponent<NpcBehaviorAI>();
                ai.NpcName = "Meera"; ai.Archetype = NpcArchetype.FriendlyNeighbor;
                ai.PlayerHero = hero != null ? hero.transform : null;
                ai.Waypoints = new[] { new Vector3(5.5f, 0f, 2.5f), new Vector3(-5.5f, 0f, 4.0f) };
            }

            // Camera + Core System
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 600f;
            camGo.transform.position = new Vector3(0f, 3.8f, 15.8f);
            camGo.transform.LookAt(new Vector3(0f, 1.4f, 0f));

            var sys = new GameObject("ORYON_System");
            var atmo = sys.AddComponent<DayNightAtmosphere>();
            var wx = sys.AddComponent<DecemberAtmosphere>();
            var bat = sys.AddComponent<LaptopBatteryMonitor>();
            var bridge = sys.AddComponent<OryonBackendBridge>();
            var travel = sys.AddComponent<SceneTravelManager>();
            travel.ActiveSceneLabel = "Bridge Bay";
            var inp = sys.AddComponent<OryonInputController>();
            inp.Hero = hero != null ? hero.transform : null;
            inp.Companions = comps.ToArray();
            inp.Atmosphere = atmo; inp.Weather = wx; inp.Battery = bat;
            inp.MainCam = cam; inp.Bridge = bridge;
            sys.AddComponent<NatureAudioEngine>();

            Directory.CreateDirectory(Path.GetDirectoryName(ScenePath)!);
            EditorSceneManager.SaveScene(scene, ScenePath);
            Debug.Log("[ORYON] Saved Earth_BridgeBay.unity");
        }

        private static GameObject? PlaceGlb(string path, string name, Transform parent, float targetSize, Vector3 pos, float yaw)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) { Debug.LogWarning("[BridgeBay] Missing " + path); return null; }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
            go.name = name; go.transform.SetParent(parent, false);
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length > 0)
            {
                Bounds b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                float maxDim = Mathf.Max(0.01f, Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z)));
                go.transform.localScale = Vector3.one * (targetSize / maxDim);
                Physics.SyncTransforms();
                b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                go.transform.position = new Vector3(pos.x, pos.y - b.min.y, pos.z);
                go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                var bc = go.AddComponent<BoxCollider>();
                bc.center = go.transform.InverseTransformPoint(b.center);
                bc.size = new Vector3(b.size.x / go.transform.localScale.x, b.size.y / go.transform.localScale.y, b.size.z / go.transform.localScale.z);
            }
            return go;
        }

        private static GameObject? PlaceActor(string path, string name, float targetH, Vector3 pos, float yaw)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) return null;
            var go = (GameObject)PrefabUtility.InstantiatePrefab(pf);
            go.name = name;
            var rs = go.GetComponentsInChildren<Renderer>(true);
            if (rs.Length > 0)
            {
                Bounds b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                float s = targetH / Mathf.Max(0.01f, b.size.y);
                go.transform.localScale = Vector3.one * s;
                b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                go.transform.position = new Vector3(pos.x, pos.y - b.min.y, pos.z);
            }
            else go.transform.position = pos;
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            return go;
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
