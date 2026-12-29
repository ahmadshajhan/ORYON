#nullable enable
using System.Collections;
using NUnit.Framework;
using Oryon.Vehicles;
using Oryon.World;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Oryon.Tests.PlayMode
{
    public class SpaceAndAutopilotPlayModeTests
    {
        [UnityTest]
        public IEnumerator SpaceScenes_LoadWithZeroErrors_AndSolarPlanetsOrbit()
        {
            string[] spaceScenes = { "Space_SolarSystem", "Space_OrbitStation", "Space_Moon", "Space_Taris" };
            foreach (var s in spaceScenes)
            {
                SceneManager.LoadScene(s, LoadSceneMode.Single);
                yield return null;
                yield return null;
                Assert.AreEqual(s, SceneManager.GetActiveScene().name, $"Failed to load {s}");
                Assert.IsNotNull(GameObject.Find("Hero_Raccoon"), $"{s} missing Hero_Raccoon");
                Assert.IsNotNull(Camera.main, $"{s} missing Main Camera");
            }

            SceneManager.LoadScene("Space_SolarSystem", LoadSceneMode.Single);
            yield return null;
            var earth = GameObject.Find("Planet_Earth");
            Assert.IsNotNull(earth, "Space_SolarSystem missing Planet_Earth");
            Vector3 p0 = earth!.transform.position;
            yield return new WaitForSeconds(0.45f);
            float moved = Vector3.Distance(p0, earth.transform.position);
            Assert.Greater(moved, 0.05f, $"Planet_Earth should orbit smoothly (moved={moved})");
        }

        [UnityTest]
        public IEnumerator Autopilot_DrivesVehicleForward_AndSpaceAscentClimbsAbove80m()
        {
            SceneManager.LoadScene("Earth_Home", LoadSceneMode.Single);
            yield return null;
            yield return null;

            var car = Object.FindFirstObjectByType<ThunderVehicleController>();
            Assert.IsNotNull(car, "Earth_Home missing drivable vehicle");

            var apGo = new GameObject("TestAutopilot");
            var ap = apGo.AddComponent<OryonAutopilotController>();
            ap.AutoLoadSpaceOnComplete = false;
            ap.AscentDurationSec = 1.0f;

            // 1) Test highway autopilot drives car forward & speed adjustment works
            Vector3 startPos = car!.transform.position;
            Assert.IsTrue(ap.StartHighwayAutopilot(car));
            ap.AdjustSpeed(1.8f, "turbo");
            for (int i = 0; i < 30; i++) ap.Step(0.04f);
            float distDriven = Vector3.Distance(startPos, car.transform.position);
            Assert.Greater(distDriven, 6.0f, $"Autopilot should drive forward smoothly (moved={distDriven:F2}m)");

            // 2) Test smooth rocket/plane ascent to Space climbs above 80m!
            Assert.IsTrue(ap.StartSpaceAscent(car, "Space_SolarSystem"));
            for (int i = 0; i < 32; i++) ap.Step(0.04f);
            Assert.Greater(ap.AscentAltitude, 80f, $"Space ascent should exceed 80m (got {ap.AscentAltitude:F1}m)");
            Object.Destroy(apGo);
        }
    }
}
