#nullable enable
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    public static class CaptureNew4QA
    {
        public static void Run()
        {
            string d = @"C:\OryonScratch\oryon_final\new4_shots";
            Directory.CreateDirectory(d);
            Shot("Assets/Scenes/Earth/Earth_BridgeBay.unity",      new Vector3(-14f, 5.5f, 22f),  new Vector3(0f, 1.8f, -4f),  Path.Combine(d, "01_BridgeBay_Fixed.jpg"));
            Shot("Assets/Scenes/Earth/Earth_FantasticCity.unity",  new Vector3(-16f, 8.5f, 22f),  new Vector3(0f, 5.0f, -18f), Path.Combine(d, "02_FantasticCity.jpg"));
            Shot("Assets/Scenes/Earth/Earth_AbandonedCity.unity",  new Vector3(-12f, 5.2f, 24f),  new Vector3(0f, 3.0f, -16f), Path.Combine(d, "03_AbandonedCity.jpg"));
            Shot("Assets/Scenes/Earth/Earth_FantasyVillage.unity", new Vector3(-14f, 5.2f, 22f),  new Vector3(2f, 2.2f, -8f),  Path.Combine(d, "04_FantasyVillage.jpg"));
            Debug.Log("[ORYON] CaptureNew4QA DONE");
        }

        private static void Shot(string sp, Vector3 pos, Vector3 look, string outp)
        {
            EditorSceneManager.OpenScene(sp, OpenSceneMode.Single);
            var go = new GameObject("_C4");
            var cam = go.AddComponent<Camera>();
            cam.fieldOfView = 55f; cam.nearClipPlane = 0.2f; cam.farClipPlane = 700f;
            go.transform.position = pos; go.transform.LookAt(look);
            var rt = new RenderTexture(1280, 720, 24);
            cam.targetTexture = rt;
            var prev = RenderTexture.active; RenderTexture.active = rt;
            cam.Render();
            var tex = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); tex.Apply();
            File.WriteAllBytes(outp, tex.EncodeToJPG(86));
            RenderTexture.active = prev; cam.targetTexture = null;
            Object.DestroyImmediate(rt); Object.DestroyImmediate(tex); Object.DestroyImmediate(go);
        }
    }
}
