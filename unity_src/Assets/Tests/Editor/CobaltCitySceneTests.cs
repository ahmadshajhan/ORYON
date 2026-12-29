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
    public class CobaltCitySceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_CobaltCity.unity";

        [OneTimeSetUp]
        public void OpenCobalt()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void AllSevenEarthScenesRegisteredWithHomeFirst()
        {
            Assert.AreEqual("Assets/Scenes/Earth/Earth_Home.unity", EditorBuildSettings.scenes[0].path);
            Assert.GreaterOrEqual(EditorBuildSettings.scenes.Length, 7);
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
        public void CitadelOceanTerminalTVPalmsBoidsAndCarsExist()
        {
            string[] req = {
                "CobaltCity_Megastructure", "Cobalt_Ocean", "Cobalt_HarborDeck", "Cobalt_Boulevard",
                "Cobalt_HarborCafe", "Cobalt_Terminal", "Cobalt_Terminal_Enter", "Cobalt_Terminal_Exit", "Cobalt_SmartTV",
                "Palm_0", "Vehicle_Thunder", "Vehicle_Crimson_GT", "Vehicle_VW_Beetle", "Vehicle_Sedan", "Vehicle_Coupe",
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Cobalt_Officer_Stan"
            };
            foreach (var n in req)
                Assert.IsNotNull(GameObject.Find(n), $"Missing CobaltCity object: {n}");

            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 10);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);
            Assert.IsNotNull(GameObject.Find("Cobalt_SmartTV").GetComponent<InteractiveTV>());
            Assert.IsNotNull(GameObject.Find("Cobalt_Terminal_Enter").GetComponent<BuildingDoorPortal>());

            var citadel = GameObject.Find("CobaltCity_Megastructure");
            Assert.Less(citadel.transform.position.y, -10f, "Citadel flat grey baseplate must stay submerged below ocean!");
            var anim = Object.FindFirstObjectByType<CobaltCitadelAnimator>();
            Assert.IsNotNull(anim, "CobaltCitadelAnimator missing!");
            Assert.GreaterOrEqual(anim.Shuttles.Length, 3, "Expected >= 3 orbiting shuttles!");
            Assert.GreaterOrEqual(anim.HoloRings.Length, 2, "Expected >= 2 holographic beacon rings!");
            Assert.IsNotNull(anim.OceanRenderer, "OceanRenderer must be wired for scrolling wave ripples!");
        }

        [Test]
        public void ThunderCollidesSolidlyWithCobaltTerminal()
        {
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var term = GameObject.Find("Cobalt_Terminal").GetComponent<BoxCollider>();
            var savedPos = thunder.transform.position;
            var savedRot = thunder.transform.rotation;
            try
            {
                thunder.transform.position = new Vector3(term.bounds.center.x, 0f, term.bounds.max.z + 6.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 40; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop solidly at Cobalt_Terminal! hit={thunder.LastBlockingObject}");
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
