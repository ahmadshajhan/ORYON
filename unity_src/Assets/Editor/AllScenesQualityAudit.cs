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
    public static class AllScenesQualityAudit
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
                if (!File.Exists(sp)) { sb.AppendLine($"MISSING: {sp}"); continue; }
                EditorSceneManager.OpenScene(sp, OpenSceneMode.Single);
                Physics.SyncTransforms();

                sb.AppendLine($"\n=== {Path.GetFileNameWithoutExtension(sp)} ===");
                int pink = 0, mCols = Object.FindObjectsByType<MeshCollider>().Length;
                foreach (var r in Object.FindObjectsByType<Renderer>())
                    foreach (var m in r.sharedMaterials)
                        if (m == null || m.shader == null || m.shader.name.Contains("Error")) pink++;
                sb.AppendLine($"pink={pink} meshColliders={mCols}");

                // Ground / Road / Slab tops
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    string n = go.name;
                    if (n.Contains("Ground") || n.Contains("Road") || n.Contains("Boulevard") || n.Contains("HarborDeck") || n.Contains("Highway") || n.Contains("Driveway") || n.Contains("Track") || n.Contains("Snow_Base") || n.Contains("Lot") || n.Contains("FrozenPond"))
                    {
                        var r = go.GetComponent<Renderer>();
                        var c = go.GetComponent<Collider>();
                        if (r != null && (r.bounds.size.x > 6f || r.bounds.size.z > 6f))
                            sb.AppendLine($"  SURF {n}: topY={r.bounds.max.y:F3} size=({r.bounds.size.x:F1},{r.bounds.size.y:F2},{r.bounds.size.z:F1}) col={(c!=null)}");
                    }
                }

                // Vehicles & ShowCars
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    if (!go.name.StartsWith("Vehicle_") && !go.name.StartsWith("ShowCar_")) continue;
                    var rs = go.GetComponentsInChildren<Renderer>(true);
                    if (rs.Length == 0) continue;
                    Bounds b = rs[0].bounds;
                    for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);

                    float groundY = RaycastGroundBelow(b.center.x, b.center.z, b.max.y + 1.0f, go.transform);
                    float diff = b.min.y - groundY;
                    var tvc = go.GetComponent<ThunderVehicleController>();
                    string flag = Mathf.Abs(diff) > 0.025f ? (diff < 0 ? " [SUNK]" : " [FLOAT]") : " [OK]";
                    string wInfo = tvc != null ? $" steer={tvc.FrontSteerPivots.Length} fSpin={tvc.FrontSpinPivots.Length} rSpin={tvc.RearSpinPivots.Length}" : " static";
                    sb.AppendLine($"  CAR  {go.name}: minY={b.min.y:F3} groundY={groundY:F3} delta={diff:+0.000;-0.000}{flag}{wInfo}");
                }

                // Characters & Animals
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    if (!go.name.StartsWith("Hero_") && !go.name.StartsWith("Companion_") && go.GetComponent<NpcBehaviorAI>() == null && go.GetComponent<AnimalBrainAI>() == null) continue;
                    var rs = go.GetComponentsInChildren<Renderer>(true);
                    if (rs.Length == 0) continue;
                    Bounds b = rs[0].bounds;
                    for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                    float groundY = RaycastGroundBelow(b.center.x, b.center.z, b.max.y + 1.0f, go.transform);
                    float diff = b.min.y - groundY;
                    if (Mathf.Abs(diff) > 0.04f)
                        sb.AppendLine($"  ACT  {go.name}: minY={b.min.y:F3} groundY={groundY:F3} delta={diff:+0.000;-0.000}");
                }

                // Check actor overlaps with cars
                var carBoxes = new System.Collections.Generic.List<(string, Bounds)>();
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    if (!go.name.StartsWith("Vehicle_") && !go.name.StartsWith("ShowCar_")) continue;
                    var c = go.GetComponent<Collider>();
                    if (c != null) carBoxes.Add((go.name, c.bounds));
                }
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    if (!go.name.StartsWith("Hero_") && !go.name.StartsWith("Companion_") && go.GetComponent<NpcBehaviorAI>() == null) continue;
                    var rs = go.GetComponentsInChildren<Renderer>(true);
                    if (rs.Length == 0) continue;
                    Bounds ab = rs[0].bounds;
                    for (int i = 1; i < rs.Length; i++) ab.Encapsulate(rs[i].bounds);
                    foreach (var (cn, cb) in carBoxes)
                        if (cb.Intersects(ab))
                            sb.AppendLine($"  OVERLAP {go.name} <-> {cn}!");
                }
            }

            string outPath = @"C:\Assistant\data\all_scenes_audit.txt";
            File.WriteAllText(outPath, sb.ToString());
            Debug.Log("[ORYON] AllScenesQualityAudit wrote " + outPath);
        }

        private static float RaycastGroundBelow(float x, float z, float startY, Transform ignore)
        {
            var hits = Physics.RaycastAll(new Vector3(x, startY, z), Vector3.down, 20f, ~0, QueryTriggerInteraction.Ignore);
            float best = -999f;
            foreach (var h in hits)
            {
                if (h.collider == null || h.collider.transform == ignore || h.collider.transform.IsChildOf(ignore)) continue;
                string n = h.collider.gameObject.name.ToLowerInvariant();
                if (n.Contains("ground") || n.Contains("road") || n.Contains("deck") || n.Contains("highway") || n.Contains("driveway") || n.Contains("track") || n.Contains("sidewalk") || n.Contains("lot") || n.Contains("snow") || n.Contains("floor") || n.Contains("base") || n.Contains("boulevard"))
                    if (h.point.y > best && h.point.y <= 0.5f) best = h.point.y;
            }
            return best < -100f ? 0f : best;
        }
    }
}
