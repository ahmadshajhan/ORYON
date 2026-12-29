#nullable enable
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    public static class FixExtraWorldsOrientation
    {
        public static void Run()
        {
            FixScene("Assets/Scenes/Earth/Earth_FantasticCity.unity", new[] {
                ("FantasticCity_Main",      new Vector3(0f, 0f, -24f),  68f,  90f, 0f),
                ("FantasticCity_Skyline_W", new Vector3(-34f, 0f, -20f), 42f, -90f, 0f),
                ("FantasticCity_Skyline_E", new Vector3( 34f, 0f, -20f), 42f, -90f, 180f),
            });
            FixScene("Assets/Scenes/Earth/Earth_AbandonedCity.unity", new[] {
                ("AbandonedCity_Street",    new Vector3(0f, 0f, -16f),  62f, -90f, 0f),
            });
            FixScene("Assets/Scenes/Earth/Earth_FantasyVillage.unity", new[] {
                ("Fantasy_Cabin_Main",      new Vector3(0f, 0f, -10f),  16f, 0f, 180f),
                ("Fantasy_Cabin_East",      new Vector3(20f, 0f, -12f), 14f, 0f, 150f),
                ("Fantasy_Palms_W",         new Vector3(-16f, 0f, -4f), 28f, -90f, 0f),
                ("Fantasy_Palms_E",         new Vector3( 16f, 0f, -4f), 28f, -90f, 90f),
            });

            // Re-capture QA shots
            CaptureNew4QA.Run();
            Debug.Log("[ORYON] FixExtraWorldsOrientation DONE");
        }

        private static void FixScene(string path, (string name, Vector3 pos, float size, float rx, float ry)[] items)
        {
            var sc = EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
            foreach (var it in items)
            {
                var go = GameObject.Find(it.name);
                if (go == null) continue;
                go.transform.localScale = Vector3.one;
                go.transform.rotation = Quaternion.Euler(it.rx, it.ry, 0f);
                go.transform.position = Vector3.zero;

                var rs = go.GetComponentsInChildren<Renderer>(true);
                if (rs.Length == 0) continue;
                Bounds b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                float maxDim = Mathf.Max(0.01f, Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z)));
                go.transform.localScale = Vector3.one * (it.size / maxDim);
                Physics.SyncTransforms();

                b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                go.transform.position = new Vector3(it.pos.x - b.center.x, it.pos.y - b.min.y, it.pos.z - b.center.z);

                var bc = go.GetComponent<BoxCollider>();
                if (bc != null)
                {
                    bc.center = go.transform.InverseTransformPoint(new Vector3(it.pos.x, (b.size.y) * 0.5f, it.pos.z));
                    bc.size = new Vector3(
                        Mathf.Max(0.5f, b.size.x / go.transform.localScale.x),
                        Mathf.Max(0.5f, b.size.y / go.transform.localScale.y),
                        Mathf.Max(0.5f, b.size.z / go.transform.localScale.z));
                }
            }
            EditorSceneManager.MarkSceneDirty(sc);
            EditorSceneManager.SaveScene(sc);
        }
    }
}
