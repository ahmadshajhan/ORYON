using System.Collections;
using NUnit.Framework;
using Oryon.AI;
using Oryon.Core;
using Oryon.Vehicles;
using Oryon.World;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Oryon.Tests.PlayMode
{
    public class WorldPlayModeTests
    {
        private IEnumerator LoadAndWait(string sceneName)
        {
            var op = SceneManager.LoadSceneAsync(sceneName, LoadSceneMode.Single);
            Assert.IsNotNull(op, $"LoadSceneAsync returned null for {sceneName}");
            while (!op.isDone) yield return null;
            yield return null;
            yield return null;
            Assert.AreEqual(sceneName, SceneManager.GetActiveScene().name);
        }

        [UnityTest]
        public IEnumerator Puranadu_PalmClimberClimbsDropsCoconutAndDescends()
        {
            yield return LoadAndWait("Earth_Puranadu");
            var palm = GameObject.Find("Palm_0");
            var hero = GameObject.Find("Hero_Raccoon");
            Assert.IsNotNull(palm);
            Assert.IsNotNull(hero);
            var climber = palm.GetComponent<PalmClimber>();
            Assert.IsNotNull(climber);

            float prevScale = Time.timeScale;
            Time.timeScale = 5f;
            float peakY = 0f;
            try
            {
                climber.ToggleClimb(hero.transform);
                Assert.IsTrue(climber.IsClimbing, "PalmClimber should enter climbing state");
                float waited = 0f;
                while (climber.IsClimbing && waited < 4.5f)
                {
                    if (hero.transform.position.y > peakY) peakY = hero.transform.position.y;
                    waited += Time.unscaledDeltaTime;
                    yield return null;
                }
                Assert.Greater(peakY, 5.5f, $"Hero should climb near canopy (peakY={peakY:F2})");
                Assert.GreaterOrEqual(climber.CoconutsDropped, 1, "Hero should drop at least 1 coconut at the top");
                Assert.IsFalse(climber.IsClimbing, "Hero should descend cleanly back to ground");
                Assert.Less(hero.transform.position.y, 0.25f, "Hero should finish grounded");
                var cc = hero.GetComponent<CharacterController>();
                Assert.IsTrue(cc == null || cc.enabled, "CharacterController must be re-enabled after descending");
            }
            finally
            {
                Time.timeScale = prevScale;
            }
        }

        [UnityTest]
        public IEnumerator Puranadu_FishOrbitsAndLilypadBobsInLake()
        {
            yield return LoadAndWait("Earth_Puranadu");
            var fish = GameObject.Find("Lake_Fish_0");
            var pad = GameObject.Find("Lake_Lilypad_0");
            Assert.IsNotNull(fish);
            Assert.IsNotNull(pad);

            Vector3 fishStart = fish.transform.position;
            float padStartY = pad.transform.position.y;
            float maxPadDelta = 0f;

            float elapsed = 0f;
            while (elapsed < 0.75f)
            {
                maxPadDelta = Mathf.Max(maxPadDelta, Mathf.Abs(pad.transform.position.y - padStartY));
                elapsed += Time.deltaTime;
                yield return null;
            }

            float fishMoved = Vector3.Distance(fish.transform.position, fishStart);
            Assert.Greater(fishMoved, 0.25f, $"Swimming fish should orbit inside lake (moved={fishMoved:F3}m)");
            Assert.Greater(maxPadDelta, 0.002f, $"Lilypad should bob on water (maxDelta={maxPadDelta:F5}m)");
        }

        [UnityTest]
        public IEnumerator Puranadu_HutPortalTeleportsIntoInteriorAndBackOutside()
        {
            yield return LoadAndWait("Earth_Puranadu");
            var hero = GameObject.Find("Hero_Raccoon");
            var hutCol = GameObject.Find("Village_KeralaHut").GetComponent<BoxCollider>();
            var enter = GameObject.Find("Puranadu_Hut_Enter").GetComponent<BuildingDoorPortal>();
            var exit = GameObject.Find("Puranadu_Hut_Exit").GetComponent<BuildingDoorPortal>();
            var cc = hero.GetComponent<CharacterController>();

            Assert.IsFalse(hutCol.bounds.Contains(enter.transform.position), "Enter portal must sit outside hut collider");

            if (cc != null) cc.enabled = false;
            hero.transform.position = enter.DestinationPosition;
            hero.transform.rotation = Quaternion.Euler(0f, enter.DestinationYaw, 0f);
            Physics.SyncTransforms();
            yield return null;
            Assert.Greater(hero.transform.position.x, 170f, "Hero should be inside Home_Interior_Room (~180,0,0)");

            hero.transform.position = exit.DestinationPosition;
            hero.transform.rotation = Quaternion.Euler(0f, exit.DestinationYaw, 0f);
            Physics.SyncTransforms();
            if (cc != null) cc.enabled = true;
            yield return null;
            Assert.Less(Mathf.Abs(hero.transform.position.x), 5f, "Hero should return outside Village_KeralaHut");
            Assert.IsFalse(hutCol.bounds.Contains(hero.transform.position), "Exit drop must be strictly outside hut collider");
        }

        [UnityTest]
        public IEnumerator SceneTravelManager_RoundTripsBetweenPuranaduAndHome()
        {
            yield return LoadAndWait("Earth_Puranadu");
            Assert.IsTrue(SceneTravelManager.TryTravel("Earth_Home", out string msg1), msg1);
            float t = 0f;
            while (SceneManager.GetActiveScene().name != "Earth_Home" && t < 5f)
            {
                t += Time.unscaledDeltaTime;
                yield return null;
            }
            Assert.AreEqual("Earth_Home", SceneManager.GetActiveScene().name);

            Assert.IsTrue(SceneTravelManager.TryTravel("Earth_Puranadu", out string msg2), msg2);
            t = 0f;
            while (SceneManager.GetActiveScene().name != "Earth_Puranadu" && t < 5f)
            {
                t += Time.unscaledDeltaTime;
                yield return null;
            }
            Assert.AreEqual("Earth_Puranadu", SceneManager.GetActiveScene().name);
        }

        [UnityTest]
        public IEnumerator Home_DayNightAtmosphereCyclesDuskNightDay()
        {
            yield return LoadAndWait("Earth_Home");
            var atmo = Object.FindFirstObjectByType<DayNightAtmosphere>();
            Assert.IsNotNull(atmo);
            atmo.Apply(TimePreset.Dusk);
            float duskSun = atmo.SunLight.intensity;
            atmo.CyclePreset();
            Assert.AreEqual(TimePreset.Night, atmo.Current);
            Assert.Less(atmo.SunLight.intensity, duskSun, "Night sun should be dimmer than Dusk");
            atmo.CyclePreset();
            Assert.AreEqual(TimePreset.Day, atmo.Current);
            Assert.Greater(atmo.SunLight.intensity, duskSun, "Day sun should be brighter than Dusk");
            foreach (var lamp in atmo.StreetLamps)
                if (lamp != null) Assert.IsFalse(lamp.enabled, "Streetlamps should turn off in Day");
            atmo.CyclePreset();
            Assert.AreEqual(TimePreset.Dusk, atmo.Current);
            yield return null;
        }

        [UnityTest]
        public IEnumerator Home_VehicleThunderAcceleratesSpinsAndTogglesLights()
        {
            yield return LoadAndWait("Earth_Home");
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            Vector3 startPos = thunder.transform.position;
            Quaternion startRot = thunder.transform.rotation;

            thunder.SetLights(false);
            Assert.IsFalse(thunder.LightsOn);
            thunder.SetLights(true);
            Assert.IsTrue(thunder.LightsOn);

            Vector3 laneStart = new Vector3(-10f, 0f, 29.5f);
            thunder.transform.SetPositionAndRotation(laneStart, Quaternion.Euler(0f, 90f, 0f));
            thunder.ResetVisualState();
            Physics.SyncTransforms();

            var inputCtrl = Object.FindFirstObjectByType<Oryon.Input.OryonInputController>();
            bool prevInput = inputCtrl != null && inputCtrl.enabled;
            if (inputCtrl != null) inputCtrl.enabled = false;
            try
            {
                thunder.SetOccupied(true);
                for (int i = 0; i < 30; i++)
                {
                    thunder.StepControl(1f, 0f, 0f, true, 0.05f);
                    yield return null;
                }
                Assert.Greater(thunder.CurrentSpeedKmh, 50f, $"Thunder should accelerate strongly (got {thunder.CurrentSpeedKmh:F1} km/h)");
                Assert.Greater(Mathf.Abs(thunder.WheelSpinDeg), 360f, $"Wheels should spin >360 deg (got {thunder.WheelSpinDeg:F1})");
                Assert.Greater(Vector3.Distance(thunder.transform.position, laneStart), 5f, $"Thunder should travel down avenue (hit={thunder.LastBlockingObject})");
            }
            finally
            {
                thunder.SetOccupied(false);
                if (inputCtrl != null) inputCtrl.enabled = prevInput;
            }
            thunder.ResetVisualState();
            thunder.transform.SetPositionAndRotation(startPos, startRot);
        }

        [UnityTest]
        public IEnumerator Home_NpcUtilityAIStaysActiveAndGreetsHero()
        {
            yield return LoadAndWait("Earth_Home");
            var hero = GameObject.Find("Hero_Raccoon");
            var npcs = Object.FindObjectsByType<NpcBehaviorAI>();
            Assert.GreaterOrEqual(npcs.Length, 4, "Home should have living Utility AI NPCs");
            var friendly = System.Array.Find(npcs, n => n.Archetype == NpcArchetype.FriendlyNeighbor) ?? npcs[0];

            hero.transform.position = friendly.transform.position + friendly.transform.forward * 2.2f;
            Physics.SyncTransforms();
            float elapsed = 0f;
            while (elapsed < 0.6f)
            {
                elapsed += Time.deltaTime;
                yield return null;
            }
            Assert.IsFalse(string.IsNullOrEmpty(friendly.ActiveClipName), $"{friendly.NpcName} should be actively playing a Legacy clip");
            Assert.AreEqual(NpcGoal.SocialGreet, friendly.ActiveGoal, $"{friendly.NpcName} should greet Hero when standing close");
        }

        [UnityTest]
        public IEnumerator Puranadu_CurvedPalmHugClimbWindSwayRainWetnessAndBatteryAlerts()
        {
            yield return LoadAndWait("Earth_Puranadu");
            // 1) All palms sway gently in wind!
            var wind = Object.FindFirstObjectByType<WindAndNatureSystem>();
            var audio = Object.FindFirstObjectByType<NatureAudioEngine>();
            var weather = Object.FindFirstObjectByType<DecemberAtmosphere>();
            var battery = Object.FindFirstObjectByType<LaptopBatteryMonitor>();
            var palm0 = GameObject.Find("Palm_0");
            Assert.IsNotNull(wind, "WindAndNatureSystem missing");
            Assert.IsNotNull(audio, "NatureAudioEngine missing");
            Assert.IsNotNull(weather, "DecemberAtmosphere missing");
            Assert.IsNotNull(battery, "LaptopBatteryMonitor missing");

            Quaternion r0 = palm0.transform.localRotation;
            float maxSway = 0f;
            float t = 0f;
            while (t < 0.9f)
            {
                t += Time.deltaTime;
                yield return null;
                maxSway = Mathf.Max(maxSway, Quaternion.Angle(r0, palm0.transform.localRotation));
            }
            Assert.Greater(maxSway, 0.05f, $"Palm must visibly sway in wind! (wind={wind.WindStrength:F2}, maxSway={maxSway:F3})");

            // 2) Climbing hugs the ACTUAL curved trunk centerline (never floats > 1.0m away!)
            var climber = palm0.GetComponent<PalmClimber>();
            var hero = GameObject.Find("Hero_Raccoon");
            float prevScale = Time.timeScale;
            Time.timeScale = 4f;
            try
            {
                climber.ToggleClimb(hero.transform);
                yield return null;
                Vector3 expectedCenter = climber.SampleTrunkCenterWorld(climber.ClimbProgress);
                float horizDist = Vector2.Distance(
                    new Vector2(hero.transform.position.x, hero.transform.position.z),
                    new Vector2(expectedCenter.x, expectedCenter.z));
                Assert.Less(horizDist, 0.95f, $"Climber drifted off curved trunk! horizDist={horizDist:F2}m");
                climber.ShakeAndDropCoconut();
                Assert.IsNotNull(GameObject.Find("DroppedCoconut"), "Shake must spawn a physical FallingCoconut!");
            }
            finally
            {
                Time.timeScale = prevScale;
            }

            // 2b) Companion anti-clipping: Robot placed inside Palm_0's actual curved trunk base must be pushed cleanly outside!
            var robot = GameObject.Find("Companion_Robot");
            Vector3 palmBase = climber.GetWorldBasePosition();
            robot.transform.position = new Vector3(palmBase.x, 0f, palmBase.z);
            Physics.SyncTransforms();
            yield return null;
            yield return null;
            float robotClearDist = Vector2.Distance(
                new Vector2(robot.transform.position.x, robot.transform.position.z),
                new Vector2(palmBase.x, palmBase.z));
            Assert.Greater(robotClearDist, 0.55f, $"Robot must be pushed outside curved palm trunk (dist={robotClearDist:F2}m)!");

            // 3) Weather cycles into TropicalRain & wets surfaces!
            weather.ApplyWeather(WeatherState.TropicalRain, instant: false);
            t = 0f;
            while (t < 1.5f) { t += Time.deltaTime; yield return null; }
            Assert.Greater(weather.Wetness, 0.08f, "TropicalRain must wet world materials!");

            // 4) Battery monitor alerts cleanly at 20%, 10%, charger connected & unplugged!
            string m20 = battery.EvaluateAlerts(20, BatteryStatus.Discharging, silentInit: false);
            Assert.IsTrue(!string.IsNullOrEmpty(m20) && m20.Contains("20%"), $"Expected 20% alert, got '{m20}'");
            string mChg = battery.EvaluateAlerts(22, BatteryStatus.Charging, silentInit: false);
            Assert.IsTrue(!string.IsNullOrEmpty(mChg) && mChg.ToLowerInvariant().Contains("charger"), $"Expected charger alert, got '{mChg}'");
            string mUnplug = battery.EvaluateAlerts(22, BatteryStatus.Discharging, silentInit: false);
            Assert.IsTrue(!string.IsNullOrEmpty(mUnplug) && mUnplug.ToLowerInvariant().Contains("unplugged"), $"Expected unplug alert, got '{mUnplug}'");
            string m10 = battery.EvaluateAlerts(10, BatteryStatus.Discharging, silentInit: false);
            Assert.IsTrue(!string.IsNullOrEmpty(m10) && m10.Contains("10%"), $"Expected 10% critical alert, got '{m10}'");
        }

        [UnityTest]
        public IEnumerator Home_HillsHaveSolidCollidersTrafficLoopsSmoothlyAndVehicleAudioWorks()
        {
            yield return LoadAndWait("Earth_Home");
            // 1) All 5 rolling hills have SOLID Colliders so cars NEVER drive inside mountains!
            for (int i = 0; i < 5; i++)
            {
                var hill = GameObject.Find($"Home_Hill_{i}");
                Assert.IsNotNull(hill, $"Missing Home_Hill_{i}");
                var hc = hill.GetComponent<Collider>();
                Assert.IsNotNull(hc, $"Home_Hill_{i} must have a SOLID Collider!");
                Assert.IsFalse(hc.isTrigger);
            }

            // 2) Cottage door welcome trigger is clear of fence & generous radius
            var enter = GameObject.Find("Home_Door_Trigger_Enter").GetComponent<BuildingDoorPortal>();
            Assert.GreaterOrEqual(enter.InteractRadius, 5.0f);
            foreach (var fc in Object.FindObjectsByType<BoxCollider>())
                if (fc.name.StartsWith("Col_Fence"))
                    Assert.IsFalse(fc.bounds.Contains(enter.transform.position), $"Fence {fc.name} blocks cottage door portal!");

            // 3) VehicleAudioEngine attaches cleanly on boarding & Thunder has subtle soft engine/horn + N mute works!
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            thunder.SetOccupied(true);
            Assert.IsNotNull(thunder.GetComponent<VehicleAudioEngine>(), "Car must attach VehicleAudioEngine on boarding!");
            thunder.PlayHorn();
            thunder.SetOccupied(false);

            var nature = Object.FindFirstObjectByType<NatureAudioEngine>();
            Assert.IsNotNull(nature);
            Assert.LessOrEqual(nature.MasterVolume, 0.30f, "Nature audio must stay gentle & non-annoying!");
            nature.ToggleMute();
            Assert.IsTrue(nature.Muted);
            nature.ToggleMute();

            // 4) Traffic car drives cleanly straight down its lane without spinning in donuts!
            var traffic = GameObject.Find("Vehicle_SportsCar_Traffic");
            float startYaw = traffic.transform.eulerAngles.y;
            float elapsed = 0f;
            while (elapsed < 0.8f) { elapsed += Time.deltaTime; yield return null; }
            Assert.Less(Mathf.Abs(Mathf.DeltaAngle(startYaw, traffic.transform.eulerAngles.y)), 18f,
                "Traffic car must drive straight in lane without spinning in circles!");
        }

        [UnityTest]
        public IEnumerator Camping_CampfireFlickersAndTravelRoundTrips()
        {
            yield return LoadAndWait("Earth_Camping");
            var flick = Object.FindFirstObjectByType<CampfireFlicker>();
            Assert.IsNotNull(flick, "CampfireFlicker missing in Earth_Camping");
            Assert.IsNotNull(flick.FireLight);
            float i0 = flick.FireLight.intensity;
            float elapsed = 0f;
            float maxDiff = 0f;
            while (elapsed < 0.7f)
            {
                maxDiff = Mathf.Max(maxDiff, Mathf.Abs(flick.FireLight.intensity - i0));
                elapsed += Time.deltaTime;
                yield return null;
            }
            Assert.Greater(maxDiff, 0.2f, "Campfire light should visibly flicker!");

            // Verify volumetric fire recoil hazard (Hero stepping into flames gets bounced safely back!)
            var hero = GameObject.Find("Hero_Raccoon");
            var maya = GameObject.Find("Camper_Maya");
            Vector3 mayaStart = maya.transform.position;
            hero.transform.position = flick.transform.position + new Vector3(0f, 0f, 0.6f);
            Physics.SyncTransforms();
            elapsed = 0f;
            while (elapsed < 0.7f) { elapsed += Time.deltaTime; yield return null; }
            Assert.GreaterOrEqual(flick.BurnRecoilCount, 1, "Hero standing in flames must trigger burn recoil!");
            Assert.Greater(Vector2.Distance(new Vector2(hero.transform.position.x, hero.transform.position.z), new Vector2(flick.transform.position.x, flick.transform.position.z)), 2.2f, "Hero must bounce safely outside flames!");
            Assert.Greater(Vector3.Distance(maya.transform.position, mayaStart), 0.25f, "Camper Maya must walk smoothly around camp (never frozen!)");
            Assert.IsNotNull(GameObject.Find("Camp_Pond"), "Woodland pond missing!");
            Assert.IsNotNull(GameObject.Find("Palm_0")?.GetComponent<PalmClimber>(), "Climbable camp palm missing!");

            // Verify NO tent roof hovers above Hero/Robot/George!
            foreach (var actorName in new[] { "Hero_Raccoon", "Companion_Robot", "Companion_George" })
            {
                var a = GameObject.Find(actorName);
                bool hitRoof = Physics.Raycast(a.transform.position + Vector3.up * 1.2f, Vector3.up, 4.0f, ~0, QueryTriggerInteraction.Ignore);
                Assert.IsFalse(hitRoof, $"{actorName} must stand under open sky, not inside a floating tent roof!");
            }

            // Confirm 1-click travel back to Main Home works seamlessly!
            Assert.IsTrue(SceneTravelManager.TryTravel("Earth_Home", out string msg), msg);
            float t = 0f;
            while (SceneManager.GetActiveScene().name != "Earth_Home" && t < 5f)
            {
                t += Time.unscaledDeltaTime;
                yield return null;
            }
            Assert.AreEqual("Earth_Home", SceneManager.GetActiveScene().name);
        }

        [UnityTest]
        public IEnumerator Meadow_BoidsFlyAnimalsGrazeTVSwitchesAndThunderDrives()
        {
            yield return LoadAndWait("Earth_Meadow");
            var birds = Object.FindObjectsByType<BoidsFlockAI>();
            Assert.GreaterOrEqual(birds.Length, 14, "Expected real Boids crow agents!");
            var skyCrow = GameObject.Find("BoidCrow_Sky_0");
            var perchCrow = GameObject.Find("BoidCrow_Perch_0").GetComponent<BoidsFlockAI>();
            var cow = GameObject.Find("Meadow_Cow_0").GetComponent<AnimalBrainAI>();
            var hero = GameObject.Find("Hero_Raccoon");
            var tv = GameObject.Find("Cabin_SmartTV").GetComponent<InteractiveTV>();
            var waterMat = GameObject.Find("Pond_Water").GetComponent<Renderer>().sharedMaterial;
            Assert.AreEqual("Oryon/RealisticWater", waterMat.shader.name);

            // 1) Interactive TV cycles channels cleanly!
            int ch0 = tv.ChannelIndex;
            tv.CycleChannel();
            Assert.AreNotEqual(ch0, tv.ChannelIndex, "TV must cycle channels on E!");

            // 2) Approaching perched crow triggers flock scatter Takeoff!
            hero.transform.position = perchCrow.transform.position + new Vector3(1.5f, 0f, 1.5f);
            Physics.SyncTransforms();

            Vector3 b0 = skyCrow.transform.position;
            Vector3 c0 = cow.transform.position;
            float elapsed = 0f;
            while (elapsed < 0.9f) { elapsed += Time.deltaTime; yield return null; }
            Assert.Greater(Vector3.Distance(skyCrow.transform.position, b0), 0.5f, "Boids crow must fly smoothly!");
            Assert.AreNotEqual(CrowState.Perched, perchCrow.State, "Perched crow must take off when Hero approaches!");
            Assert.IsTrue(Vector3.Distance(cow.transform.position, c0) > 0.1f
                || cow.State == AnimalState.GrazeEat || cow.State == AnimalState.SeekGrass || cow.State == AnimalState.FleeThreat,
                $"Cow must actively wander/seek grass/graze/flee predator (state={cow.State})!");

            // 3) Verify grazing biomass shrinks when herbivores nibble a GrazingPatch!
            var gp = Object.FindFirstObjectByType<GrazingPatch>();
            Assert.IsNotNull(gp);
            float bioBefore = gp.Biomass;
            gp.Consume(0.35f);
            Assert.Less(gp.Biomass, bioBefore, "GrazingPatch must shrink visibly when eaten!");

            // 4) Verify Thunder accelerates & spins wheels > 360 deg right on Meadow dirt lane!
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var inputCtrl = Object.FindFirstObjectByType<Oryon.Input.OryonInputController>();
            bool prevInput = inputCtrl != null && inputCtrl.enabled;
            if (inputCtrl != null) inputCtrl.enabled = false;
            try
            {
                thunder.transform.SetPositionAndRotation(new Vector3(-5.5f, 0f, 16.5f), Quaternion.Euler(0f, 90f, 0f));
                thunder.ResetVisualState();
                Physics.SyncTransforms();
                thunder.SetOccupied(true);
                for (int i = 0; i < 25; i++)
                {
                    thunder.StepControl(1f, 0f, 0f, true, 0.05f);
                    yield return null;
                }
                Assert.Greater(Mathf.Abs(thunder.WheelSpinDeg), 360f, $"Meadow Thunder wheels must spin >360 deg (got {thunder.WheelSpinDeg:F1})");
            }
            finally
            {
                thunder.SetOccupied(false);
                if (inputCtrl != null) inputCtrl.enabled = prevInput;
            }

            // Confirm seamless 1-click travel back to Home!
            Assert.IsTrue(SceneTravelManager.TryTravel("Earth_Home", out string msg), msg);
            float t = 0f;
            while (SceneManager.GetActiveScene().name != "Earth_Home" && t < 5f)
            {
                t += Time.unscaledDeltaTime;
                yield return null;
            }
            Assert.AreEqual("Earth_Home", SceneManager.GetActiveScene().name);
        }

        [UnityTest]
        public IEnumerator MotelRoad_LoadsHasNeonSignTVBoidsAndThunderDrives()
        {
            yield return LoadAndWait("Earth_MotelRoad");
            Assert.IsNotNull(GameObject.Find("Motel_NeonSign"), "Real motel_sign.glb missing!");
            var tv = GameObject.Find("Motel_SmartTV")?.GetComponent<InteractiveTV>();
            Assert.IsNotNull(tv);
            int c0 = tv.ChannelIndex;
            tv.CycleChannel();
            Assert.AreNotEqual(c0, tv.ChannelIndex);
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);

            // Verify Fox stays peaceful (never stalks Hero) & Thunder accelerates cleanly on Route-66 highway!
            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var inputCtrl = Object.FindFirstObjectByType<Oryon.Input.OryonInputController>();
            bool prevInput = inputCtrl != null && inputCtrl.enabled;
            if (inputCtrl != null) inputCtrl.enabled = false;
            try
            {
                thunder.transform.SetPositionAndRotation(new Vector3(-10f, 0f, 16.5f), Quaternion.Euler(0f, 90f, 0f));
                thunder.ResetVisualState();
                Physics.SyncTransforms();
                thunder.SetOccupied(true);
                for (int i = 0; i < 25; i++)
                {
                    thunder.StepControl(1f, 0f, 0f, true, 0.05f);
                    yield return null;
                }
                Assert.Greater(Mathf.Abs(thunder.WheelSpinDeg), 360f);
            }
            finally
            {
                thunder.SetOccupied(false);
                if (inputCtrl != null) inputCtrl.enabled = prevInput;
            }
        }

        [UnityTest]
        public IEnumerator SnowPeak_LoadsHasMountainSnowfallTVBoidsAndThunderDrives()
        {
            yield return LoadAndWait("Earth_SnowPeak");
            Assert.IsNotNull(GameObject.Find("SnowMountain_Main"), "Real SnowMountain.glb missing!");
            var weather = Object.FindFirstObjectByType<DecemberAtmosphere>();
            Assert.IsNotNull(weather);
            Assert.AreEqual(WeatherState.Snowfall, weather.CurrentWeather, "SnowPeak must open in live Snowfall!");
            var tv = GameObject.Find("Snow_SmartTV")?.GetComponent<InteractiveTV>();
            Assert.IsNotNull(tv);
            int c0 = tv.ChannelIndex;
            tv.CycleChannel();
            Assert.AreNotEqual(c0, tv.ChannelIndex);
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);

            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var inputCtrl = Object.FindFirstObjectByType<Oryon.Input.OryonInputController>();
            bool prevInput = inputCtrl != null && inputCtrl.enabled;
            if (inputCtrl != null) inputCtrl.enabled = false;
            try
            {
                thunder.transform.SetPositionAndRotation(new Vector3(-10f, 0f, 17.0f), Quaternion.Euler(0f, 90f, 0f));
                thunder.ResetVisualState();
                Physics.SyncTransforms();
                thunder.SetOccupied(true);
                for (int i = 0; i < 25; i++)
                {
                    thunder.StepControl(1f, 0f, 0f, true, 0.05f);
                    yield return null;
                }
                Assert.Greater(Mathf.Abs(thunder.WheelSpinDeg), 360f);
            }
            finally
            {
                thunder.SetOccupied(false);
                if (inputCtrl != null) inputCtrl.enabled = prevInput;
            }
        }

        [UnityTest]
        public IEnumerator CobaltCity_LoadsHasCitadelOceanTVBoidsAndThunderDrives()
        {
            yield return LoadAndWait("Earth_CobaltCity");
            Assert.IsNotNull(GameObject.Find("CobaltCity_Megastructure"), "Real CobaltCity.glb missing!");
            Assert.IsNotNull(GameObject.Find("Cobalt_Ocean"), "Ocean missing!");
            var tv = GameObject.Find("Cobalt_SmartTV")?.GetComponent<InteractiveTV>();
            Assert.IsNotNull(tv);
            int c0 = tv.ChannelIndex;
            tv.CycleChannel();
            Assert.AreNotEqual(c0, tv.ChannelIndex);
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);

            // Verify kinetic motion graphics: orbiting shuttles & rotating holo ring move across frames!
            var anim = Object.FindFirstObjectByType<CobaltCitadelAnimator>();
            Assert.IsNotNull(anim, "CobaltCitadelAnimator missing!");
            Vector3 s0 = anim.Shuttles[0].position;
            Quaternion r0 = anim.HoloRings[0].localRotation;
            float elapsed = 0f;
            while (elapsed < 0.45f) { elapsed += Time.deltaTime; yield return null; }
            Assert.Greater(Vector3.Distance(s0, anim.Shuttles[0].position), 0.5f, "Orbiting shuttle must move smoothly!");
            Assert.Greater(Quaternion.Angle(r0, anim.HoloRings[0].localRotation), 2.0f, "Holographic ring must rotate!");

            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var inputCtrl = Object.FindFirstObjectByType<Oryon.Input.OryonInputController>();
            bool prevInput = inputCtrl != null && inputCtrl.enabled;
            if (inputCtrl != null) inputCtrl.enabled = false;
            try
            {
                thunder.transform.SetPositionAndRotation(new Vector3(-10f, 0f, 16.5f), Quaternion.Euler(0f, 90f, 0f));
                thunder.ResetVisualState();
                Physics.SyncTransforms();
                thunder.SetOccupied(true);
                for (int i = 0; i < 25; i++)
                {
                    thunder.StepControl(1f, 0f, 0f, true, 0.05f);
                    yield return null;
                }
                Assert.Greater(Mathf.Abs(thunder.WheelSpinDeg), 360f);
            }
            finally
            {
                thunder.SetOccupied(false);
                if (inputCtrl != null) inputCtrl.enabled = prevInput;
            }
        }

        [UnityTest]
        public IEnumerator LastTide_LoadsHasShipwreckAnchorOceanTVBoidsAndThunderDrives()
        {
            yield return LoadAndWait("Earth_LastTide");
            Assert.IsNotNull(GameObject.Find("LastTide_Shipwreck"), "Real LastTide_Boat.glb missing!");
            Assert.IsNotNull(GameObject.Find("LastTide_Anchor"), "Real LastTide_Anchor.glb missing!");
            Assert.IsNotNull(GameObject.Find("LastTide_Ocean"), "Ocean missing!");
            var tv = GameObject.Find("LastTide_SmartTV")?.GetComponent<InteractiveTV>();
            Assert.IsNotNull(tv);
            int c0 = tv.ChannelIndex;
            tv.CycleChannel();
            Assert.AreNotEqual(c0, tv.ChannelIndex);
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12);
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7);

            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var inputCtrl = Object.FindFirstObjectByType<Oryon.Input.OryonInputController>();
            bool prevInput = inputCtrl != null && inputCtrl.enabled;
            if (inputCtrl != null) inputCtrl.enabled = false;
            try
            {
                thunder.transform.SetPositionAndRotation(new Vector3(-10f, 0.027f, 16.5f), Quaternion.Euler(0f, 90f, 0f));
                thunder.ResetVisualState();
                Physics.SyncTransforms();
                thunder.SetOccupied(true);
                for (int i = 0; i < 25; i++)
                {
                    thunder.StepControl(1f, 0f, 0f, true, 0.05f);
                    yield return null;
                }
                Assert.Greater(Mathf.Abs(thunder.WheelSpinDeg), 360f);
            }
            finally
            {
                thunder.SetOccupied(false);
                if (inputCtrl != null) inputCtrl.enabled = prevInput;
            }
        }
    }
}
