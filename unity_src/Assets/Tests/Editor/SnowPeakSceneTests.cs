using System.IO;
using System.Linq;
using NUnit.Framework;
using Oryon.AI;
using Oryon.Core;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Tests.Editor
{
    public class SnowPeakSceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_SnowPeak.unity";

        [OneTimeSetUp]
        public void OpenSnowPeak()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void AllSixEarthScenesRegisteredWithHomeFirst()
        {
            Assert.AreEqual("Assets/Scenes/Earth/Earth_Home.unity", EditorBuildSettings.scenes[0].path);
            Assert.GreaterOrEqual(EditorBuildSettings.scenes.Length, 6);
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
        public void SnowMountainLodgeTVPondCampfireBoidsAndCarsExist()
        {
            string[] req = {
                "SnowMountain_Main", "SnowMountain_West", "SnowMountain_East",
                "Snow_CozyCabin", "Snow_Lodge_Enter", "Snow_Lodge_Exit", "Snow_SmartTV",
                "Snow_FrozenPond", "Snow_Campfire", "Snow_PassRoad",
                "Vehicle_Thunder", "Vehicle_Crimson_GT", "Vehicle_VW_Beetle", "Vehicle_Sedan", "Vehicle_Coupe",
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Snow_Ranger_Stan"
            };
            foreach (var n in req)
                Assert.IsNotNull(GameObject.Find(n), $"Missing SnowPeak object: {n}");

            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 10);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);
            Assert.IsNotNull(GameObject.Find("Snow_SmartTV").GetComponent<InteractiveTV>());
            Assert.IsNotNull(GameObject.Find("Snow_Lodge_Enter").GetComponent<BuildingDoorPortal>());
            Assert.AreEqual(WeatherState.Snowfall, Object.FindFirstObjectByType<DecemberAtmosphere>().InitialWeather);
        }

        [Test]
        public void ThunderCollidesSolidlyWithSnowLodge()
        {
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var lodge = GameObject.Find("Snow_CozyCabin").GetComponent<BoxCollider>();
            var savedPos = thunder.transform.position;
            var savedRot = thunder.transform.rotation;
            try
            {
                thunder.transform.position = new Vector3(lodge.bounds.center.x, 0f, lodge.bounds.max.z + 6.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                for (int i = 0; i < 40; i++) thunder.TryMoveWithCollision(thunder.transform.forward * 0.4f);
                Assert.IsTrue(thunder.LastMoveWasBlocked, $"Thunder must stop solidly at Snow_CozyCabin! hit={thunder.LastBlockingObject}");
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
