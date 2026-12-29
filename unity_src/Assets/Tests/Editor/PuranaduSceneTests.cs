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
    public class PuranaduSceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Puranadu.unity";

        [OneTimeSetUp]
        public void OpenPuranadu()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void BothHomeAndPuranaduRegisteredInBuildSettings()
        {
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == "Assets/Scenes/Earth/Earth_Home.unity" && s.enabled));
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
        public void All10CoconutPalmsGroundedAndPalm0Climbable()
        {
            for (int i = 0; i < 10; i++)
            {
                var p = GameObject.Find($"Palm_{i}");
                Assert.IsNotNull(p, $"Missing Palm_{i}");
                var caps = p.GetComponents<CapsuleCollider>();
                Assert.GreaterOrEqual(caps.Length, 3, $"Palm_{i} needs 3 curved-trunk CapsuleColliders!");
                var climb = p.GetComponent<PalmClimber>();
                Assert.IsNotNull(climb, $"Palm_{i} must have PalmClimber!");
                Assert.GreaterOrEqual(climb.LocalTrunkPoints.Length, 5, $"Palm_{i} missing sampled curved trunk points!");
                Assert.Greater(climb.ClimbHeight, 5f);
            }
        }

        [Test]
        public void LakeRocketFarmsAnimalsAndEnterableHutExist()
        {
            string[] req = {
                "Village_KeralaHut", "Puranadu_Lake", "Lake_WaterSurface", "Lake_Fish_0", "Lake_Lilypad_0",
                "LaunchRocket", "Farm_Windmill", "Farm_BigBarn", "Farm_OpenBarn", "Farm_Silo", "Farm_SmallBarn",
                "Farm_Cow", "Farm_WhiteHorse", "Farm_Chicken", "Vehicle_Thunder", "Vehicle_Crimson_GT",
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Villager_Arjun"
            };
            foreach (var n in req)
                Assert.IsNotNull(GameObject.Find(n), $"Missing Puranadu object: {n}");

            Assert.IsNotNull(GameObject.Find("Puranadu_Hut_Enter")?.GetComponent<BuildingDoorPortal>());
            Assert.IsNotNull(GameObject.Find("Puranadu_Hut_Exit")?.GetComponent<BuildingDoorPortal>());
            Assert.IsNotNull(GameObject.Find("Puranadu_SmartTV")?.GetComponent<InteractiveTV>(), "Missing Puranadu_SmartTV!");
            Assert.IsNotNull(GameObject.Find("ORYON_System")?.GetComponent<SceneTravelManager>());
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12, "Puranadu needs Boids crow flock!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 12, "Puranadu needs GrazingPatches!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 9, "Puranadu needs AnimalBrainAI ecosystem!");
        }

        [Test]
        public void ThunderCollidesSolidlyWithRocketAndVillageHut()
        {
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var hut = GameObject.Find("Village_KeralaHut").GetComponent<BoxCollider>();
            var enterPortal = GameObject.Find("Puranadu_Hut_Enter");
            Assert.IsNotNull(hut, "Village_KeralaHut needs a tight BoxCollider");
            Assert.IsFalse(hut.bounds.Contains(enterPortal.transform.position),
                $"Puranadu_Hut_Enter ({enterPortal.transform.position}) must sit outside hut collider ({hut.bounds})!");

            var savedPos = thunder.transform.position;
            var savedRot = thunder.transform.rotation;
            try
            {
                // 1) Drive clearly from open courtyard into Village_KeralaHut
                thunder.transform.position = new Vector3(hut.bounds.center.x, 0f, hut.bounds.max.z + 6.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 40; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop at Village_KeralaHut! pos={thunder.transform.position} hit={thunder.LastBlockingObject}");

                // 2) Drive clearly from open meadow into LaunchRocket
                var rocket = GameObject.Find("LaunchRocket").GetComponent<CapsuleCollider>();
                thunder.transform.position = new Vector3(rocket.bounds.min.x - 6.5f, 0f, rocket.bounds.center.z);
                thunder.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 40; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop at LaunchRocket! pos={thunder.transform.position} hit={thunder.LastBlockingObject}");
            }
            finally
            {
                thunder.transform.position = savedPos;
                thunder.transform.rotation = savedRot;
                Physics.SyncTransforms();
            }
        }

        [Test]
        public void PuranaduAnimalsAndVillagerHaveBoneBoundLegacyClips()
        {
            foreach (var name in new[] { "Farm_Cow", "Farm_WhiteHorse", "Farm_Chicken", "Villager_Arjun" })
            {
                var anim = GameObject.Find(name).GetComponentInChildren<Animation>(true);
                Assert.IsNotNull(anim, $"{name} missing Legacy Animation component");
                Assert.IsNotNull(anim.clip, $"{name} missing default Idle clip");
            }
        }
    }
}
