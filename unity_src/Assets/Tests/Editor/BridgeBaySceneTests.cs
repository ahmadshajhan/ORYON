#nullable enable
using System.IO;
using NUnit.Framework;
using Oryon.AI;
using Oryon.Vehicles;
using Oryon.World;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Tests.Editor
{
    public class BridgeBaySceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_BridgeBay.unity";

        [Test]
        public void BridgeBay_SceneExists_AndHasDrivableHerbieAndHighwayGates()
        {
            Assert.IsTrue(File.Exists(ScenePath), "Earth_BridgeBay.unity must exist");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            var cars = Object.FindObjectsByType<ThunderVehicleController>();
            Assert.GreaterOrEqual(cars.Length, 2, "BridgeBay should have at least 2 drivable vehicles (incl. Herbie Beetle)");
            var gates = Object.FindObjectsByType<HighwayPortalGate>();
            Assert.GreaterOrEqual(gates.Length, 2, "BridgeBay must have West & East HighwayPortalGates");
            var agents = Object.FindObjectsByType<JepaAgentVisual>();
            Assert.GreaterOrEqual(agents.Length, 4, "BridgeBay must attach JepaAgentVisual to Hero, Companions & Engineer Meera");
        }

        [Test]
        public void CobaltCity_HasOceanCitadelSkyDeckAndBoardingPortal()
        {
            const string cobalt = "Assets/Scenes/Earth/Earth_CobaltCity.unity";
            Assert.IsTrue(File.Exists(cobalt));
            EditorSceneManager.OpenScene(cobalt, OpenSceneMode.Single);
            Assert.IsNotNull(GameObject.Find("Cobalt_SkyBridge_Deck"), "CobaltCity must have walkable SkyBridge deck");
            Assert.IsNotNull(GameObject.Find("Cobalt_Citadel_SkyDeck"), "CobaltCity must have enterable floating Citadel SkyDeck");
            Assert.IsNotNull(GameObject.Find("Cobalt_Citadel_Enter"), "CobaltCity must have seawall boarding portal");
            Assert.IsNotNull(GameObject.Find("Cobalt_Citadel_Exit"), "CobaltCity must have Citadel return portal");
            var gates = Object.FindObjectsByType<HighwayPortalGate>();
            Assert.GreaterOrEqual(gates.Length, 2, "CobaltCity must connect seamlessly via East/West highways");
        }

        [Test]
        public void AllNineEarthWorlds_HaveHighwayGatesAndZeroStaticShowCars()
        {
            string[] worlds = {
                "Earth_Home", "Earth_Puranadu", "Earth_Camping", "Earth_Meadow",
                "Earth_MotelRoad", "Earth_SnowPeak", "Earth_CobaltCity", "Earth_LastTide", "Earth_BridgeBay"
            };
            foreach (var w in worlds)
            {
                string p = $"Assets/Scenes/Earth/{w}.unity";
                Assert.IsTrue(File.Exists(p), $"Missing {p}");
                EditorSceneManager.OpenScene(p, OpenSceneMode.Single);
                var gates = Object.FindObjectsByType<HighwayPortalGate>();
                Assert.GreaterOrEqual(gates.Length, 2, $"{w} must have East & West highway portal gates");
                foreach (var go in Object.FindObjectsByType<GameObject>())
                {
                    if (go.name.StartsWith("ShowCar_"))
                        Assert.IsNotNull(go.GetComponent<ThunderVehicleController>(), $"{w}/{go.name} must be drivable!");
                }
            }
        }
    }
}
