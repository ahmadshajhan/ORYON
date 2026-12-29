#nullable enable
using System.IO;
using System.Text;
using Oryon.AI;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    /// <summary>
    /// Full 9-World Visual Regression + Performance Complexity + Missing-Script Integrity Audit.
    /// Outputs:
    /// - C:\OryonScratch\oryon_final\all9_shots\w0..w8.jpg
    /// - C:\Assistant\data\full_9world_perf_qa.txt
    /// </summary>
    public static class FullAll9VisualAndPerfAudit
    {
        private readonly struct ViewSpec
        {
            public readonly string Path;
            public readonly string Tag;
            public readonly Vector3 CamPos;
            public readonly Vector3 LookAt;
            public ViewSpec(string p, string t, Vector3 c, Vector3 l) { Path = p; Tag = t; CamPos = c; LookAt = l; }
        }

        private static readonly ViewSpec[] Views = new[]
        {
            new ViewSpec("Assets/Scenes/Earth/Earth_Home.unity",       "01_Home",       new Vector3(-12f, 5.5f, 34f),   new Vector3(0f, 1.5f, 4f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_Puranadu.unity",   "02_Puranadu",   new Vector3(-10f, 5.5f, 28f),   new Vector3(12f, 2.0f, 0f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_Camping.unity",    "03_Camping",    new Vector3(-10f, 4.5f, 15f),   new Vector3(0f, 1.2f, -2f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_Meadow.unity",     "04_Meadow",     new Vector3(-10f, 4.8f, 25f),   new Vector3(4f, 1.5f, -6f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_MotelRoad.unity",  "05_MotelRoad",  new Vector3(-14f, 4.8f, 25f),   new Vector3(2f, 2.0f, -8f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_SnowPeak.unity",   "06_SnowPeak",   new Vector3(-14f, 5.8f, 27f),   new Vector3(2f, 2.5f, -10f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_CobaltCity.unity", "07_CobaltCity", new Vector3(-16f, 8.5f, 12f),   new Vector3(0f, 6.0f, -92f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_LastTide.unity",   "08_LastTide",   new Vector3(-12f, 5.2f, 26f),   new Vector3(2f, 2.0f, -8f)),
            new ViewSpec("Assets/Scenes/Earth/Earth_BridgeBay.unity",  "09_BridgeBay",  new Vector3(-14f, 5.5f, 22f),   new Vector3(0f, 1.8f, -4f)),
        };

        public static void Run()
        {
            string outDir = @"C:\OryonScratch\oryon_final\all9_shots";
            Directory.CreateDirectory(outDir);
            var sb = new StringBuilder();
            sb.AppendLine("=== ORYON PHASE 12 — 9-WORLD PERFORMANCE & INTEGRITY AUDIT ===");
            int totalMissingScripts = 0, totalPink = 0, totalCars = 0, totalGates = 0, totalAgents = 0;

            foreach (var v in Views)
            {
                if (!File.Exists(v.Path)) { sb.AppendLine($"MISSING: {v.Path}"); continue; }
                EditorSceneManager.OpenScene(v.Path, OpenSceneMode.Single);
                Physics.SyncTransforms();

                int renderers = 0, tris = 0, verts = 0, pink = 0, missingScripts = 0;
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    int ms = GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go);
                    missingScripts += ms;
                }
                foreach (var r in Object.FindObjectsByType<Renderer>())
                {
                    renderers++;
                    foreach (var m in r.sharedMaterials)
                        if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name.Contains("InternalError"))
                            pink++;
                    if (r is MeshRenderer mr)
                    {
                        var mf = mr.GetComponent<MeshFilter>();
                        if (mf != null && mf.sharedMesh != null)
                        {
                            verts += mf.sharedMesh.vertexCount;
                            tris += mf.sharedMesh.triangles.Length / 3;
                        }
                    }
                    else if (r is SkinnedMeshRenderer smr && smr.sharedMesh != null)
                    {
                        verts += smr.sharedMesh.vertexCount;
                        tris += smr.sharedMesh.triangles.Length / 3;
                    }
                }
                int lights = Object.FindObjectsByType<Light>().Length;
                int cols = Object.FindObjectsByType<Collider>().Length;
                int mCols = Object.FindObjectsByType<MeshCollider>().Length;
                int cars = Object.FindObjectsByType<ThunderVehicleController>().Length;
                int gates = Object.FindObjectsByType<HighwayPortalGate>().Length;
                int agents = Object.FindObjectsByType<JepaAgentVisual>().Length;
                bool hasJepa = Object.FindFirstObjectByType<OryonLocalJepaBrain>() != null;
                bool hasAStar = Object.FindFirstObjectByType<OryonAStarGrid>() != null;
                int cams = Object.FindObjectsByType<Camera>().Length;

                totalMissingScripts += missingScripts;
                totalPink += pink;
                totalCars += cars;
                totalGates += gates;
                totalAgents += agents;

                sb.AppendLine($"{v.Tag,-14} | r={renderers,4} tris={tris/1000,5}k verts={verts/1000,5}k | lights={lights,2} cols={cols,3} mCol={mCols} | pink={pink} missScr={missingScripts} cams={cams} | cars={cars} gates={gates} jepa={agents} localBrain={hasJepa} astar={hasAStar}");

                // Capture clean 1280x720 screenshot
                var cgo = new GameObject("_QA9Cam");
                var cam = cgo.AddComponent<Camera>();
                cam.fieldOfView = 55f; cam.nearClipPlane = 0.2f; cam.farClipPlane = 750f;
                cgo.transform.position = v.CamPos;
                cgo.transform.LookAt(v.LookAt);
                var rt = new RenderTexture(1280, 720, 24);
                cam.targetTexture = rt;
                var prev = RenderTexture.active;
                RenderTexture.active = rt;
                cam.Render();
                var tex = new Texture2D(1280, 720, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0);
                tex.Apply();
                File.WriteAllBytes(Path.Combine(outDir, $"{v.Tag}.jpg"), tex.EncodeToJPG(86));
                RenderTexture.active = prev;
                cam.targetTexture = null;
                Object.DestroyImmediate(rt);
                Object.DestroyImmediate(tex);
                Object.DestroyImmediate(cgo);
            }

            sb.AppendLine($"TOTALS | missingScripts={totalMissingScripts} pink={totalPink} drivableCars={totalCars} highwayGates={totalGates} jepaAgents={totalAgents}");
            string rep = @"C:\Assistant\data\full_9world_perf_qa.txt";
            File.WriteAllText(rep, sb.ToString());
            Debug.Log("[ORYON] FullAll9VisualAndPerfAudit:\n" + sb.ToString());
        }
    }
}
