#nullable enable
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using Oryon.AI;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Tests.Editor
{
    /// <summary>
    /// White-box QA invariants verified across ALL 9 compiled ORYON Earth worlds.
    /// </summary>
    public class FullQASceneTests
    {
        private static readonly string[] AllWorlds = {
            "Earth_Home", "Earth_Puranadu", "Earth_Camping", "Earth_Meadow",
            "Earth_MotelRoad", "Earth_SnowPeak", "Earth_CobaltCity", "Earth_LastTide",
            "Earth_BridgeBay", "Earth_FantasticCity", "Earth_AbandonedCity", "Earth_FantasyVillage"
        };

        [Test]
        public void All12Worlds_HaveValidHighwayLoop_Brain_AStar_AndZeroMissingScripts()
        {
            var registered = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => Path.GetFileNameWithoutExtension(s.path)).ToHashSet();
            Assert.AreEqual(16, registered.Count, "Exactly 16 Earth+Space worlds must be enabled in BuildSettings");

            var visitedTargets = new HashSet<string>();
            foreach (var w in AllWorlds)
            {
                EditorSceneManager.OpenScene($"Assets/Scenes/Earth/{w}.unity", OpenSceneMode.Single);
                Assert.IsNotNull(Object.FindFirstObjectByType<OryonLocalJepaBrain>(), $"{w} missing OryonLocalJepaBrain");
                Assert.IsNotNull(Object.FindFirstObjectByType<OryonAStarGrid>(), $"{w} missing OryonAStarGrid");

                int missingScripts = 0;
                foreach (var go in Object.FindObjectsByType<GameObject>())
                    missingScripts += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go);
                Assert.AreEqual(0, missingScripts, $"{w} has {missingScripts} missing script component(s)!");

                var gates = Object.FindObjectsByType<HighwayPortalGate>();
                Assert.GreaterOrEqual(gates.Length, 2, $"{w} must have >=2 highway portal gates");
                foreach (var g in gates)
                {
                    Assert.IsTrue(registered.Contains(g.TargetSceneName), $"{w} gate points to unregistered scene {g.TargetSceneName}");
                    visitedTargets.Add(g.TargetSceneName);
                }

                // Every car must have a BoxCollider, Rigidbody, and non-zero DriveSpeed
                var cars = Object.FindObjectsByType<ThunderVehicleController>();
                Assert.GreaterOrEqual(cars.Length, 2, $"{w} must have >=2 drivable vehicles");
                foreach (var c in cars)
                {
                    Assert.IsNotNull(c.GetComponent<BoxCollider>(), $"{w}/{c.name} missing BoxCollider");
                    Assert.IsNotNull(c.GetComponent<Rigidbody>(), $"{w}/{c.name} missing Rigidbody");
                    Assert.GreaterOrEqual(c.DriveSpeed, 28f, $"{w}/{c.name} sluggish DriveSpeed={c.DriveSpeed}");
                }
            }
            Assert.AreEqual(12, visitedTargets.Count, "Highway loop must reach ALL 12 Earth worlds!");
        }

        [Test]
        public void All9Worlds_HaveZeroPinkShaders_AndZeroMeshColliders()
        {
            foreach (var w in AllWorlds)
            {
                EditorSceneManager.OpenScene($"Assets/Scenes/Earth/{w}.unity", OpenSceneMode.Single);
                Assert.AreEqual(0, Object.FindObjectsByType<MeshCollider>().Length, $"{w} has slow/buggy MeshCollider!");
                int pink = 0;
                foreach (var r in Object.FindObjectsByType<Renderer>())
                    foreach (var m in r.sharedMaterials)
                        if (m == null || m.shader == null || m.shader.name.Contains("Error"))
                            pink++;
                Assert.AreEqual(0, pink, $"{w} has {pink} pink/error materials!");
            }
        }
    }
}
