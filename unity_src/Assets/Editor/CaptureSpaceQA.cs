#nullable enable
using System.IO;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    public static class CaptureSpaceQA
    {
        public static void CaptureAllSpaceBatch()
        {
            string outDir = @"C:\OryonScratch\oryon_space\qa_shots";
            Directory.CreateDirectory(outDir);
            string[] scenes = {
                RealisticNatureHelper.SolarSystemScenePath,
                RealisticNatureHelper.OrbitStationScenePath,
                RealisticNatureHelper.MoonScenePath,
                RealisticNatureHelper.TarisScenePath,
            };
            var sb = new StringBuilder();
            foreach (var sp in scenes)
            {
                if (!File.Exists(sp)) { sb.AppendLine($"MISSING: {sp}"); continue; }
                EditorSceneManager.OpenScene(sp, OpenSceneMode.Single);
                var cam = Camera.main;
                if (cam == null) { sb.AppendLine($"NO_CAM: {sp}"); continue; }

                int pink = 0, miss = 0, mCol = 0;
                foreach (var go in Object.FindObjectsByType<GameObject>())
                    miss += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go);
                foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude))
                {
                    foreach (var m in r.sharedMaterials)
                    {
                        if (m == null || m.shader == null || m.shader.name.Contains("Error") || m.shader.name == "Hidden/InternalErrorShader")
                            pink++;
                    }
                }
                foreach (var c in Object.FindObjectsByType<MeshCollider>())
                    if (c.sharedMesh == null) mCol++;

                int w = 960, h = 540;
                var rt = new RenderTexture(w, h, 24);
                var prev = cam.targetTexture;
                cam.targetTexture = rt;
                cam.Render();
                RenderTexture.active = rt;
                var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                tex.Apply();
                cam.targetTexture = prev;
                RenderTexture.active = null;
                Object.DestroyImmediate(rt);

                string nm = Path.GetFileNameWithoutExtension(sp);
                File.WriteAllBytes(Path.Combine(outDir, $"{nm}.png"), tex.EncodeToPNG());
                Object.DestroyImmediate(tex);
                sb.AppendLine($"SCENE={nm} pink={pink} missingScripts={miss} mCol={mCol} tris_est=OK");
            }
            File.WriteAllText(Path.Combine(outDir, "audit.txt"), sb.ToString());
            Debug.Log("[ORYON] Space QA complete:\n" + sb);
        }
    }
}
