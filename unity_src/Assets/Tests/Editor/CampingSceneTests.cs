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
    public class CampingSceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Camping.unity";

        [OneTimeSetUp]
        public void OpenCamping()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void AllThreeScenesRegisteredWithHomeFirst()
        {
            Assert.AreEqual("Assets/Scenes/Earth/Earth_Home.unity", EditorBuildSettings.scenes[0].path);
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == "Assets/Scenes/Earth/Earth_Puranadu.unity" && s.enabled));
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == ScenePath && s.enabled));
        }

        [Test]
        public void ZeroMissingOrErrorMaterialsAndZeroMeshColliders()
        {
            var rs = Object.FindObjectsByType<Renderer>();
            Assert.Greater(rs.Length, 80);
            foreach (var r in rs)
                foreach (var m in r.sharedMaterials)
                {
                    Assert.IsNotNull(m, $"Null mat on {r.name}");
                    Assert.IsFalse(m.shader.name.Contains("Error"), $"Error shader on {r.name}");
                }
            Assert.AreEqual(0, Object.FindObjectsByType<MeshCollider>().Length);
        }

        [Test]
        public void CampfireForestRidgesCrewAndVehiclesExistWithSolidColliders()
        {
            string[] req = {
                "Camping_Main_FBX", "tent1_Plane.005", "tent2_Plane.009",
                "Campfire_Hearth", "Flame_Core", "Camp_Pond", "Palm_0",
                "Camp_Chair_L", "Camp_Chair_R",
                "Vehicle_Thunder", "Vehicle_Crimson_GT",
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Camper_Maya"
            };
            foreach (var n in req)
                Assert.IsNotNull(GameObject.Find(n), $"Missing Camping object: {n}");

            Assert.IsNotNull(GameObject.Find("Campfire_Hearth").GetComponent<CampfireFlicker>());
            for (int r = 0; r < 5; r++)
            {
                var ridge = GameObject.Find($"Camp_Ridge_{r}");
                Assert.IsNotNull(ridge?.GetComponent<BoxCollider>(), $"Camp_Ridge_{r} needs solid BoxCollider!");
            }
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12, "Camping needs Boids crow flock!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 12, "Camping needs GrazingPatches!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 9, "Camping needs AnimalBrainAI wildlife!");
            Assert.IsNull(GameObject.Find("Camping_SmartTV"), "Tents should stay natural (no TV in forest tents)!");
        }

        [Test]
        public void CamperMayaAndCrewHaveBoneBoundLegacyClips()
        {
            foreach (var name in new[] { "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Camper_Maya" })
            {
                var anim = GameObject.Find(name).GetComponentInChildren<Animation>(true);
                Assert.IsNotNull(anim, $"{name} missing Legacy Animation component");
                Assert.IsNotNull(anim.clip, $"{name} missing default Idle clip");
            }
        }

        [Test]
        public void ThunderCollidesSolidlyWithCampfireHearth()
        {
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var savedPos = thunder.transform.position;
            var savedRot = thunder.transform.rotation;
            try
            {
                thunder.transform.position = new Vector3(0f, 0f, 8.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 30; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop solidly at Campfire_Hearth! hit={thunder.LastBlockingObject}");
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
