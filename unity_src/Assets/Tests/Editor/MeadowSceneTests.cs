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
    public class MeadowSceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Meadow.unity";

        [OneTimeSetUp]
        public void OpenMeadow()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void AllFourScenesRegisteredWithHomeFirst()
        {
            Assert.AreEqual("Assets/Scenes/Earth/Earth_Home.unity", EditorBuildSettings.scenes[0].path);
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == "Assets/Scenes/Earth/Earth_Puranadu.unity" && s.enabled));
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == "Assets/Scenes/Earth/Earth_Camping.unity" && s.enabled));
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == ScenePath && s.enabled));
        }

        [Test]
        public void ZeroMissingOrErrorMaterialsAndZeroMeshColliders()
        {
            var rs = Object.FindObjectsByType<Renderer>();
            Assert.Greater(rs.Length, 120);
            foreach (var r in rs)
                foreach (var m in r.sharedMaterials)
                {
                    Assert.IsNotNull(m, $"Null mat on {r.name}");
                    Assert.IsFalse(m.shader.name.Contains("Error"), $"Error shader on {r.name}");
                }
            Assert.AreEqual(0, Object.FindObjectsByType<MeshCollider>().Length);
        }

        [Test]
        public void CozyCabinTVBoidsGrazingHillsWildlifeAndCarsExist()
        {
            string[] req = {
                "Meadow_CozyCabin", "Meadow_Cabin_Enter", "Meadow_Cabin_Exit", "Cabin_SmartTV",
                "Meadow_Pond", "Pond_Water", "Fence_LaneW", "Fence_LaneE",
                "Palm_0", "Wild_Lioness_Ridge", "Wild_Rabbit_0", "Wild_Kiwi", "Meadow_Horse_0", "Meadow_Cow_0",
                "GrazingGrass_0", "BoidCrow_Sky_0", "BoidCrow_Perch_0",
                "Vehicle_Thunder", "Vehicle_Crimson_GT", "Vehicle_VW_Beetle", "Vehicle_Sedan",
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Meadow_Ranger_Mike"
            };
            foreach (var n in req)
                Assert.IsNotNull(GameObject.Find(n), $"Missing Meadow object: {n}");

            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 14, "Expected real Boids crow flock!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 14, "Expected renewable grazing patches!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 10, "Expected algorithmic AnimalBrainAI on wildlife!");
            Assert.IsNotNull(GameObject.Find("Cabin_SmartTV").GetComponent<InteractiveTV>());
            Assert.IsNotNull(GameObject.Find("Meadow_Cabin_Enter").GetComponent<BuildingDoorPortal>());
            for (int r = 0; r < 5; r++)
                Assert.IsNotNull(GameObject.Find($"Meadow_Hill_{r}")?.GetComponent<BoxCollider>());
        }

        [Test]
        public void RangerMikeAndCrewHaveBoneBoundLegacyClips()
        {
            foreach (var name in new[] { "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Meadow_Ranger_Mike" })
            {
                var anim = GameObject.Find(name).GetComponentInChildren<Animation>(true);
                Assert.IsNotNull(anim, $"{name} missing Legacy Animation");
                Assert.IsNotNull(anim.clip, $"{name} missing default Idle clip");
            }
        }

        [Test]
        public void ThunderCollidesSolidlyWithCozyCabin()
        {
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var cabin = GameObject.Find("Meadow_CozyCabin").GetComponent<BoxCollider>();
            var savedPos = thunder.transform.position;
            var savedRot = thunder.transform.rotation;
            try
            {
                thunder.transform.position = new Vector3(cabin.bounds.center.x, 0f, cabin.bounds.max.z + 6.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 40; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop solidly at Meadow_CozyCabin! hit={thunder.LastBlockingObject}");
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
