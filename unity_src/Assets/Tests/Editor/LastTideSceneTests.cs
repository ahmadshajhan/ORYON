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
    public class LastTideSceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_LastTide.unity";

        [OneTimeSetUp]
        public void OpenLastTide()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void AllEightEarthScenesRegisteredWithHomeFirst()
        {
            Assert.AreEqual("Assets/Scenes/Earth/Earth_Home.unity", EditorBuildSettings.scenes[0].path);
            Assert.AreEqual(16, EditorBuildSettings.scenes.Length);
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == ScenePath && s.enabled));
        }

        [Test]
        public void ZeroMissingOrErrorMaterialsAndZeroMeshColliders()
        {
            var rs = Object.FindObjectsByType<Renderer>();
            Assert.Greater(rs.Length, 100);
            foreach (var r in rs)
                foreach (var m in r.sharedMaterials)
                {
                    Assert.IsNotNull(m, $"Null mat on {r.name}");
                    Assert.IsFalse(m.shader.name.Contains("Error"), $"Error shader on {r.name}");
                }
            Assert.AreEqual(0, Object.FindObjectsByType<MeshCollider>().Length);
        }

        [Test]
        public void ShipwreckAnchorRocksCabinTVBoidsAndCarsExist()
        {
            string[] req = {
                "LastTide_Shipwreck", "LastTide_Anchor", "LastTide_Ocean", "LastTide_ShoreGround",
                "LastTide_HarborCabin", "LastTide_Cabin_Enter", "LastTide_Cabin_Exit", "LastTide_SmartTV",
                "LastTide_Bonfire", "Palm_0", "Vehicle_Thunder", "Vehicle_Crimson_GT",
                "Vehicle_VW_Beetle", "Vehicle_Sedan", "Vehicle_Coupe", "Hero_Raccoon", "LastTide_Captain_Stan"
            };
            foreach (var n in req)
                Assert.IsNotNull(GameObject.Find(n), $"Missing LastTide object: {n}");
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 10);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);
            Assert.IsNotNull(GameObject.Find("LastTide_SmartTV").GetComponent<InteractiveTV>());
        }

        [Test]
        public void ThunderCollidesSolidlyWithHarborCabin()
        {
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var cabin = GameObject.Find("LastTide_HarborCabin").GetComponent<BoxCollider>();
            var sp = thunder.transform.position; var sr = thunder.transform.rotation;
            try
            {
                thunder.transform.position = new Vector3(cabin.bounds.center.x, 0f, cabin.bounds.max.z + 6.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 40; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop solidly at LastTide_HarborCabin! hit={thunder.LastBlockingObject}");
            }
            finally
            {
                thunder.transform.position = sp; thunder.transform.rotation = sr; Physics.SyncTransforms();
            }
        }
    }
}
