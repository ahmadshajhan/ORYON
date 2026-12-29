#nullable enable
using System.Collections.Generic;
using System.IO;
using System.Text;
using Oryon.Vehicles;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    /// <summary>
    /// Universal visual-surface vehicle grounder + strict road-overlay audit across ALL 7 Earth scenes.
    /// Measures every flat visual road/driveway/lot/track/deck/pond overlay (even col=False!) so zero
    /// tires ever sink into asphalt, dirt, gravel, or snow.
    /// </summary>
    public static class FixAllScenesGrounding
    {
        public static void Run()
        {
            var sb = new StringBuilder();
            string[] scenes = {
                "Assets/Scenes/Earth/Earth_Home.unity",
                "Assets/Scenes/Earth/Earth_Puranadu.unity",
                "Assets/Scenes/Earth/Earth_Camping.unity",
                "Assets/Scenes/Earth/Earth_Meadow.unity",
                "Assets/Scenes/Earth/Earth_MotelRoad.unity",
                "Assets/Scenes/Earth/Earth_SnowPeak.unity",
                "Assets/Scenes/Earth/Earth_CobaltCity.unity"
            };

            foreach (var sp in scenes)
            {
                if (!File.Exists(sp)) continue;
                var scene = EditorSceneManager.OpenScene(sp, OpenSceneMode.Single);
                Physics.SyncTransforms();

                var overlays = new List<Bounds>();
                foreach (var r in Object.FindObjectsByType<Renderer>())
                {
                    if (r == null || r is ParticleSystemRenderer) continue;
                    string n = r.gameObject.name.ToLowerInvariant();
                    if (!(n.Contains("road") || n.Contains("highway") || n.Contains("driveway") || n.Contains("parkinglot")
                        || n.Contains("boulevard") || n.Contains("track") || n.Contains("lane") || n.Contains("crosswalk")
                        || n.Contains("snow_pass") || n.Contains("frozenpond") || n.Contains("ground") || n.Contains("deck")))
                        continue;
                    Bounds b = r.bounds;
                    if (Mathf.Max(b.size.x, b.size.z) >= 3.5f && b.max.y >= -0.05f && b.max.y <= 0.20f)
                        overlays.Add(b);
                }

                bool dirty = false;
                sb.AppendLine($"\n=== {Path.GetFileNameWithoutExtension(sp)} ===");
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    if (!go.name.StartsWith("Vehicle_") && !go.name.StartsWith("ShowCar_")) continue;
                    var rs = go.GetComponentsInChildren<Renderer>(true);
                    if (rs.Length == 0) continue;
                    Bounds vb = rs[0].bounds;
                    for (int i = 1; i < rs.Length; i++) vb.Encapsulate(rs[i].bounds);

                    float bestTop = 0f;
                    foreach (var ov in overlays)
                    {
                        if (vb.center.x >= ov.min.x && vb.center.x <= ov.max.x && vb.center.z >= ov.min.z && vb.center.z <= ov.max.z)
                            if (ov.max.y > bestTop && ov.max.y <= 0.20f) bestTop = ov.max.y;
                    }
                    float delta = vb.min.y - bestTop;
                    if (delta < -0.003f || delta > 0.03f)
                    {
                        float shift = (bestTop + 0.002f) - vb.min.y;
                        go.transform.position += new Vector3(0f, shift, 0f);
                        dirty = true;
                        sb.AppendLine($"  FIXED {go.name}: was minY={vb.min.y:F3} vs visualTop={bestTop:F3} (delta={delta:+0.000;-0.000}) -> shifted {shift:+0.000;-0.000}m");
                    }
                    else
                    {
                        sb.AppendLine($"  OK    {go.name}: minY={vb.min.y:F3} visualTop={bestTop:F3} delta={delta:+0.000;-0.000}");
                    }
                }
                if (dirty)
                {
                    EditorSceneManager.SaveScene(scene, sp);
                    sb.AppendLine($"  SAVED {sp}");
                }

                // Re-render key showcase shots for Home & Meadow & MotelRoad so we inspect updated wheels!
                var cam = Camera.main;
                if (cam != null)
                {
                    if (sp.Contains("Earth_Meadow"))
                    {
                        var rtW = new RenderTexture(640, 360, 24); cam.targetTexture = rtW; cam.Render(); cam.Render();
                        cam.targetTexture = null; RenderTexture.active = null; rtW.Release(); Object.DestroyImmediate(rtW);
                        RenderShot(cam, new Vector3(0.0f, 3.8f, 28.0f), new Vector3(-2.0f, 2.5f, 0.0f), @"C:\Assistant\data\unity_meadow_vehicles_birds.png");
                    }
                    if (sp.Contains("Earth_MotelRoad"))
                        RenderShot(cam, new Vector3(-16f, 3.2f, 15.5f), new Vector3(4f, 1.8f, -1f), @"C:\Assistant\data\unity_motel_beetle_crew.png");
                }
            }
            string outPath = @"C:\Assistant\data\all_scenes_audit_v2.txt";
            File.WriteAllText(outPath, sb.ToString());
            AssetDatabase.SaveAssets();
            Debug.Log("[ORYON] FixAllScenesGrounding complete -> " + outPath);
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
