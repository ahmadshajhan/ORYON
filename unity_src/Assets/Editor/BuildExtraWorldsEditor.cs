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
    /// Builds 3 brand-new playable Earth worlds from unused D:\3d GLBs (bringing ORYON to 12 connected Earth worlds!):
    /// 10. Earth_FantasticCity (FantasticCity.glb + LowPolyCity.glb)
    /// 11. Earth_AbandonedCity (AbandonedCity.glb)
    /// 12. Earth_FantasyVillage (FantasyCabin.glb + PalmSet.glb)
    /// </summary>
    public static class BuildExtraWorldsEditor
    {
        public static void Run()
        {
            BuildWorld("Assets/Scenes/Earth/Earth_FantasticCity.unity", "Fantastic City",
                new Color(0.24f, 0.28f, 0.34f), new Color(0.75f, 0.88f, 1.0f), 1.55f, 36f, -38f,
                new[] {
                    ("Assets/ThirdParty/ExtraWorlds/FantasticCity.glb", "FantasticCity_Main", 52f, new Vector3(0f, 0f, -20f), 0f),
                    ("Assets/ThirdParty/ExtraWorlds/LowPolyCity.glb", "FantasticCity_Skyline_W", 36f, new Vector3(-36f, 0f, -24f), 90f),
                    ("Assets/ThirdParty/ExtraWorlds/LowPolyCity.glb", "FantasticCity_Skyline_E", 36f, new Vector3( 36f, 0f, -24f), -90f),
                },
                "Nova", new Color(0.95f, 0.96f, 0.99f));

            BuildWorld("Assets/Scenes/Earth/Earth_AbandonedCity.unity", "Abandoned City",
                new Color(0.26f, 0.22f, 0.19f), new Color(1.0f, 0.78f, 0.56f), 1.40f, 22f, -125f,
                new[] {
                    ("Assets/ThirdParty/ExtraWorlds/AbandonedCity.glb", "AbandonedCity_Street", 48f, new Vector3(0f, 0f, -18f), 0f),
                },
                "Victor", new Color(0.20f, 0.42f, 0.58f));

            BuildWorld("Assets/Scenes/Earth/Earth_FantasyVillage.unity", "Fantasy Village",
                new Color(0.18f, 0.34f, 0.16f), new Color(1.0f, 0.94f, 0.80f), 1.65f, 32f, -48f,
                new[] {
                    ("Assets/ThirdParty/ExtraWorlds/FantasyCabin.glb", "Fantasy_Cabin_Main", 16f, new Vector3(0f, 0f, -10f), 180f),
                    ("Assets/ThirdParty/ExtraWorlds/FantasyCabin.glb", "Fantasy_Cabin_East", 13f, new Vector3(22f, 0f, -12f), 155f),
                    ("Assets/ThirdParty/ExtraWorlds/PalmSet.glb", "Fantasy_Palms_W", 12f, new Vector3(-16f, 0f, -6f), 0f),
                    ("Assets/ThirdParty/ExtraWorlds/PalmSet.glb", "Fantasy_Palms_E", 12f, new Vector3( 14f, 0f, -2f), 110f),
                },
                "Tara", new Color(0.84f, 0.24f, 0.18f));

            AssetDatabase.SaveAssets();
            Debug.Log("[ORYON] BuildExtraWorldsEditor COMPLETE (3 new Earth worlds built!)");
        }

        private static void BuildWorld(
            string scenePath, string label,
            Color groundCol, Color sunCol, float sunInt, float sunPitch, float sunYaw,
            (string path, string name, float size, Vector3 pos, float yaw)[] props,
            string npcName, Color car2Color)
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var urpLit = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            var sunGo = new GameObject("Sun");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional; sun.color = sunCol; sun.intensity = sunInt; sun.shadows = LightShadows.Soft;
            sunGo.transform.rotation = Quaternion.Euler(sunPitch, sunYaw, 0f);

            var gMat = MakeMat(urpLit, $"Mat_{label.Replace(" ", "")}_Ground", groundCol, 0.85f, 0.05f);
            var rMat = MakeMat(urpLit, $"Mat_{label.Replace(" ", "")}_Road", new Color(0.14f, 0.145f, 0.16f), 0.82f, 0.06f);

            var ground = GameObject.CreatePrimitive(PrimitiveType.Cube);
            ground.name = $"Ground_{label.Replace(" ", "")}";
            ground.transform.position = new Vector3(0f, -0.5f, 0f);
            ground.transform.localScale = new Vector3(240f, 1.0f, 180f);
            ground.GetComponent<Renderer>().sharedMaterial = gMat;

            var road = GameObject.CreatePrimitive(PrimitiveType.Cube);
            road.name = $"{label.Replace(" ", "")}_Highway_Road";
            road.transform.position = new Vector3(0f, -0.47f, 16.5f);
            road.transform.localScale = new Vector3(140f, 1.0f, 10.6f);
            road.GetComponent<Renderer>().sharedMaterial = rMat;

            var root = new GameObject($"{label.Replace(" ", "")}_Architecture");
            foreach (var pr in props)
                PlaceGlb(pr.path, pr.name, root.transform, pr.size, pr.pos, pr.yaw);

            // Drivable fleet (Herbie Beetle + Sedan!)
            var fleet = new GameObject("Vehicles");
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.BeetlePath, "Vehicle_VW_Beetle", fleet.transform, 4.15f, new Vector3(-9.5f, 0.03f, 16.5f), 90f, car2Color, urpLit);
            RealisticNatureHelper.PlaceShowCar(RealisticNatureHelper.FleetSedanPath, "Vehicle_Sedan", fleet.transform, 4.65f, new Vector3(9.5f, 0.03f, 16.5f), -90f, new Color(0.16f, 0.56f, 0.72f), urpLit);

            // Hero, Companions & local citizen NPC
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
            var npc = PlaceActor("Assets/ThirdParty/Companions/George.glb", $"Citizen_{npcName}", 1.74f, new Vector3(5.0f, 0f, 3.0f), 180f);
            if (npc != null)
            {
                var ai = npc.AddComponent<NpcBehaviorAI>();
                ai.NpcName = npcName; ai.Archetype = NpcArchetype.FriendlyNeighbor;
                ai.PlayerHero = hero != null ? hero.transform : null;
                ai.Waypoints = new[] { new Vector3(5.0f, 0f, 3.0f), new Vector3(-5.0f, 0f, 3.5f) };
            }

            // Camera & System
            var camGo = new GameObject("Main Camera");
            camGo.tag = "MainCamera";
            var cam = camGo.AddComponent<Camera>();
            cam.nearClipPlane = 0.2f; cam.farClipPlane = 700f;
            camGo.transform.position = new Vector3(0f, 4.2f, 18.0f);
            camGo.transform.LookAt(new Vector3(0f, 2.0f, -4f));

            var sys = new GameObject("ORYON_System");
            var atmo = sys.AddComponent<DayNightAtmosphere>();
            var wx = sys.AddComponent<DecemberAtmosphere>();
            var bat = sys.AddComponent<LaptopBatteryMonitor>();
            var bridge = sys.AddComponent<OryonBackendBridge>();
            var travel = sys.AddComponent<SceneTravelManager>();
            travel.ActiveSceneLabel = label;
            var inp = sys.AddComponent<OryonInputController>();
            inp.Hero = hero != null ? hero.transform : null;
            inp.Companions = comps.ToArray();
            inp.Atmosphere = atmo; inp.Weather = wx; inp.Battery = bat;
            inp.MainCam = cam; inp.Bridge = bridge;
            sys.AddComponent<NatureAudioEngine>();

            Directory.CreateDirectory(Path.GetDirectoryName(scenePath)!);
            EditorSceneManager.SaveScene(scene, scenePath);
            Debug.Log($"[ORYON] Saved {scenePath}");
        }

        private static GameObject? PlaceGlb(string path, string name, Transform parent, float targetSize, Vector3 pos, float yaw)
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) { Debug.LogWarning("[ExtraWorlds] Missing " + path); return null; }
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
                bc.size = new Vector3(
                    Mathf.Max(0.5f, b.size.x / Mathf.Max(0.01f, go.transform.localScale.x)),
                    Mathf.Max(0.5f, b.size.y / Mathf.Max(0.01f, go.transform.localScale.y)),
                    Mathf.Max(0.5f, b.size.z / Mathf.Max(0.01f, go.transform.localScale.z)));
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
                go.transform.localScale = Vector3.one * (targetH / Mathf.Max(0.01f, b.size.y));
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
            string dir = "Assets/Resources/UpgradeMats";
            Directory.CreateDirectory(dir);
            string p = $"{dir}/{n}.mat";
            var ex = AssetDatabase.LoadAssetAtPath<Material>(p);
            if (ex != null) return ex;
            var m = new Material(sh);
            m.SetColor("_BaseColor", c);
            m.SetFloat("_Smoothness", 1f - rough);
            m.SetFloat("_Metallic", met);
            AssetDatabase.CreateAsset(m, p);
            return m;
        }
    }
}
