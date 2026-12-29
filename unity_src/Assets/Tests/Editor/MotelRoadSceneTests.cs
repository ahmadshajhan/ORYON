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
    public class MotelRoadSceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_MotelRoad.unity";

        [OneTimeSetUp]
        public void OpenMotel()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void AllFiveEarthScenesRegisteredWithHomeFirst()
        {
            Assert.AreEqual("Assets/Scenes/Earth/Earth_Home.unity", EditorBuildSettings.scenes[0].path);
            Assert.GreaterOrEqual(EditorBuildSettings.scenes.Length, 5);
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
        public void MotelBuildingNeonSignTVBoidsGrazingAndCarsExist()
        {
            string[] req = {
                "Motel_MainBuilding", "Motel_Body", "Motel_NeonSign", "Motel_Diner", "Motel_RoadMart",
                "Motel_Room_Enter", "Motel_Room_Exit", "Motel_SmartTV",
                "Highway_Road", "Palm_0", "Vehicle_Thunder", "Vehicle_Crimson_GT",
                "Vehicle_Thunder", "Vehicle_Crimson_GT", "Vehicle_VW_Beetle", "Vehicle_Sedan", "Vehicle_Coupe",
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Motel_Clerk_Stan"
            };
            foreach (var n in req)
                Assert.IsNotNull(GameObject.Find(n), $"Missing MotelRoad object: {n}");

            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 10);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);
            Assert.IsNotNull(GameObject.Find("Motel_SmartTV").GetComponent<InteractiveTV>());
            Assert.IsNotNull(GameObject.Find("Motel_Room_Enter").GetComponent<BuildingDoorPortal>());
        }

        [Test]
        public void ThunderCollidesSolidlyWithMotelBuilding()
        {
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var motel = GameObject.Find("Motel_Body").GetComponent<BoxCollider>();
            var savedPos = thunder.transform.position;
            var savedRot = thunder.transform.rotation;
            try
            {
                thunder.transform.position = new Vector3(motel.bounds.center.x, 0f, motel.bounds.max.z + 6.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 40; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop solidly at Motel_Body! hit={thunder.LastBlockingObject}");
            }
            finally
            {
                thunder.transform.position = savedPos;
                thunder.transform.rotation = savedRot;
                Physics.SyncTransforms();
            }
        }
    }
}
