#nullable enable
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    public static class CaptureUpgradeQA
    {
        public static void Run()
        {
            string dir = @"C:\OryonScratch\oryon_final\qa_shots";
            Directory.CreateDirectory(dir);

            Shot("Assets/Scenes/Earth/Earth_Home.unity", new Vector3(1.8f, 1.55f, 15.8f), new Vector3(-0.2f, 0.55f, 13.0f), Path.Combine(dir, "01_home_new_raccoon.jpg"));
            Shot("Assets/Scenes/Earth/Earth_Home.unity", new Vector3(31f, 6.2f, 34f), new Vector3(46f, 3.6f, 27f), Path.Combine(dir, "02_home_highway_gate.jpg"));
            Shot("Assets/Scenes/Earth/Earth_CobaltCity.unity", new Vector3(14f, 19.5f, -66f), new Vector3(0f, 14.5f, -88f), Path.Combine(dir, "03_cobalt_citadel_deck.jpg"));
            Shot("Assets/Scenes/Earth/Earth_CobaltCity.unity", new Vector3(-12f, 6.5f, -2f), new Vector3(0f, 2.0f, -72f), Path.Combine(dir, "04_cobalt_skybridge.jpg"));
            Shot("Assets/Scenes/Earth/Earth_BridgeBay.unity", new Vector3(-12f, 5.2f, 20.5f), new Vector3(0f, 1.8f, -2f), Path.Combine(dir, "05_bridgebay_overview.jpg"));
            Shot("Assets/Scenes/Earth/Earth_BridgeBay.unity", new Vector3(-2.5f, 2.0f, 19.8f), new Vector3(-9.5f, 0.8f, 16.5f), Path.Combine(dir, "06_bridgebay_herbie.jpg"));

            AllScenesQualityAudit.Run();
            Debug.Log("[ORYON] CaptureUpgradeQA DONE");
        }

        private static void Shot(string scenePath, Vector3 pos, Vector3 lookAt, string outPath)
        {
            if (!File.Exists(scenePath)) return;
            EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            var go = new GameObject("_QACam");
            var cam = go.AddComponent<Camera>();
            cam.fieldOfView = 54f; cam.nearClipPlane = 0.15f; cam.farClipPlane = 700f;
            go.transform.position = pos; go.transform.LookAt(lookAt);

            var rt = new RenderTexture(1280, 720, 24);
            cam.targetTexture = rt;
            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            cam.Render();
            var tex = new Texture2D(1280, 720, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0);
            tex.Apply();
            File.WriteAllBytes(outPath, tex.EncodeToJPG(88));
            RenderTexture.active = prev;
            cam.targetTexture = null;
            Object.DestroyImmediate(rt);
            Object.DestroyImmediate(tex);
            Object.DestroyImmediate(go);
        }
    }
}
