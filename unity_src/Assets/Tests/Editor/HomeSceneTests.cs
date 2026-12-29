using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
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
    public class HomeSceneTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Home.unity";

        [OneTimeSetUp]
        public void OpenHomeScene()
        {
            Assert.IsTrue(File.Exists(ScenePath), $"Scene missing: {ScenePath}");
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            Physics.SyncTransforms();
        }

        [Test]
        public void SceneIsRegisteredInBuildSettings()
        {
            Assert.IsTrue(EditorBuildSettings.scenes.Any(s => s.path == ScenePath && s.enabled));
        }

        [Test]
        public void RequiredObjectsExistAndAreGrounded()
        {
            string[] grounded = {
                "Home_WoodenCottage", "Vehicle_Thunder", "Vehicle_Crimson_GT", "Vehicle_SportsCar_Blue",
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela", "Prop_ChristmasTree"
            };
            foreach (var name in grounded)
            {
                var go = GameObject.Find(name);
                Assert.IsNotNull(go, $"Missing GameObject: {name}");
                var rs = go.GetComponentsInChildren<Renderer>(true);
                Assert.Greater(rs.Length, 0);
                var b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                Assert.That(Mathf.Abs(b.min.y), Is.LessThan(0.08f), $"{name} not grounded (minY={b.min.y:F3})");
            }
        }

        [Test]
        public void ZeroMissingOrErrorMaterialsAndZeroCottageMeshColliders()
        {
            var renderers = Object.FindObjectsByType<Renderer>();
            Assert.Greater(renderers.Length, 450);
            foreach (var r in renderers)
            {
                foreach (var m in r.sharedMaterials)
                {
                    Assert.IsNotNull(m, $"Null material on {r.name}");
                    Assert.IsNotNull(m.shader, $"Null shader on {r.name}/{m.name}");
                    Assert.IsFalse(m.shader.name.Contains("Error"), $"Error shader on {r.name}");
                    Assert.IsFalse(m.shader.name.Contains("InternalError"), $"InternalError shader on {r.name}");
                }
            }
            Assert.AreEqual(0, Object.FindObjectsByType<MeshCollider>().Length, "Expected 0 MeshColliders");
        }

        [Test]
        public void ThunderAndFleetHaveSolidPhysicsAlignedWheelPivotsTiresOnGroundAndLights()
        {
            string[] carNames = { "Vehicle_Thunder", "Vehicle_Crimson_GT", "Vehicle_SportsCar_Blue", "Vehicle_SUV_Traffic", "Vehicle_SportsCar_Traffic" };
            foreach (var cn in carNames)
            {
                var go = GameObject.Find(cn);
                Assert.IsNotNull(go, $"Missing vehicle: {cn}");
                var ctrl = go.GetComponent<ThunderVehicleController>();
                Assert.IsNotNull(ctrl);
                Assert.IsNotNull(go.GetComponent<BoxCollider>());
                Assert.IsNotNull(go.GetComponent<Rigidbody>());
                Assert.AreEqual(2, ctrl.FrontSteerPivots.Length);
                Assert.AreEqual(2, ctrl.FrontSpinPivots.Length);
                Assert.GreaterOrEqual(ctrl.RearSpinPivots.Length, 1);
                foreach (var st in ctrl.FrontSteerPivots)
                    Assert.That(Quaternion.Angle(st.localRotation, Quaternion.identity), Is.LessThan(1.0f), $"{cn} steer pivot misaligned");

                Assert.AreEqual(2, ctrl.Headlights.Length);
                Assert.IsTrue(ctrl.Headlights.All(l => l != null && l.type == LightType.Spot && l.enabled));
                if (cn == "Vehicle_Thunder")
                {
                    Assert.AreEqual(2, ctrl.HeadlightLenses.Length);
                    Assert.AreEqual(2, ctrl.TaillightLenses.Length);
                }
                else
                {
                    var mats = go.GetComponentsInChildren<Renderer>(true).SelectMany(r => r.sharedMaterials).Where(m => m != null).ToList();
                    Assert.IsTrue(mats.Any(m => m.name.Contains("_GLB_HL")) && mats.Any(m => m.name.Contains("_GLB_TL")));
                }

                var rs = go.GetComponentsInChildren<Renderer>(true);
                var b = rs[0].bounds;
                for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
                foreach (var seat in ctrl.SeatAnchors)
                    Assert.That(seat.position.y, Is.LessThan(b.max.y - 0.65f), $"{cn} seat too high");
                Assert.IsTrue(ctrl.HideRidersInsideCabin);

                var wheelRenderers = go.GetComponentsInChildren<Renderer>(true)
                    .Where(r => { var n = r.name.ToLowerInvariant(); return (n.Contains("wheel") || n.Contains("tire")) && !n.Contains("_whels"); }).ToList();
                if (wheelRenderers.Count > 0)
                    Assert.That(Mathf.Abs(wheelRenderers.Min(r => r.bounds.min.y)), Is.LessThan(0.08f));
            }
        }

        [Test]
        public void ThunderCollidesSolidlyWithHouseAndFenceInsteadOfPassingThrough()
        {
            var thunder = GameObject.Find("Vehicle_Thunder");
            var ctrl = thunder.GetComponent<ThunderVehicleController>();
            var startPos = thunder.transform.position;
            var startRot = thunder.transform.rotation;
            try
            {
                thunder.transform.position = new Vector3(-2.5f, 0f, 10.5f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();

                for (int i = 0; i < 60; i++)
                    ctrl.TryMoveWithCollision(thunder.transform.forward * 0.5f);

                Assert.IsTrue(ctrl.LastMoveWasBlocked, "Thunder MUST stop at solid fence/house collider!");
                Assert.IsNotEmpty(ctrl.LastBlockingObject);
                Assert.Greater(thunder.transform.position.z, 2.0f, $"Thunder passed through barrier (z={thunder.transform.position.z:F2})!");
            }
            finally
            {
                thunder.transform.position = startPos;
                thunder.transform.rotation = startRot;
                Physics.SyncTransforms();
            }
        }

        [Test]
        public void ThunderSlidesPastFenceSideAndReversesAwayWithoutFalseBarrier()
        {
            var thunder = GameObject.Find("Vehicle_Thunder");
            var ctrl = thunder.GetComponent<ThunderVehicleController>();
            var startPos = thunder.transform.position;
            var startRot = thunder.transform.rotation;
            try
            {
                // 1. Place Thunder parallel beside Col_Fence_Right (max.x = 9.90) with 0.35m side clearance & drive 10m!
                thunder.transform.position = new Vector3(11.65f, 0f, -6.0f);
                thunder.transform.rotation = Quaternion.Euler(0f, 0f, 0f); // heading +Z right past fence side
                Physics.SyncTransforms();
                float totalSideTravel = 0f;
                for (int i = 0; i < 20; i++)
                {
                    totalSideTravel += ctrl.TryMoveWithCollision(Vector3.forward * 0.5f);
                    Assert.IsFalse(ctrl.LastMoveWasBlocked, $"False barrier while driving parallel past fence side: '{ctrl.LastBlockingObject}'");
                }
                Assert.Greater(totalSideTravel, 9.5f, "Thunder must glide freely past the side of a barrier!");

                // 2. Touch Col_Fence_FrontLeft (max.z = 5.34) head-on in clear yard space (X=-1.5, well clear of Christmas tree at X=-7.6), then REVERSE away — MUST move freely!
                thunder.transform.position = new Vector3(-1.5f, 0f, 7.65f);
                thunder.transform.rotation = Quaternion.Euler(0f, 180f, 0f);
                Physics.SyncTransforms();
                float revDist = 0f;
                for (int i = 0; i < 10; i++)
                {
                    revDist += ctrl.TryMoveWithCollision(Vector3.forward * 0.5f); // away from fence (+Z)
                    Assert.IsFalse(ctrl.LastMoveWasBlocked, $"False barrier while backing away from fence: '{ctrl.LastBlockingObject}'");
                }
                Assert.Greater(revDist, 4.5f, "Thunder must reverse freely even when right next to a barrier!");
            }
            finally
            {
                thunder.transform.position = startPos;
                thunder.transform.rotation = startRot;
                Physics.SyncTransforms();
            }
        }

        [Test]
        public void AllDrivewaysAndRoadLanesAre100PercentObstacleFree()
        {
            var thunder = GameObject.Find("Vehicle_Thunder");
            var ctrl = thunder.GetComponent<ThunderVehicleController>();
            var startPos = thunder.transform.position;
            var startRot = thunder.transform.rotation;
            try
            {
                // Sweep Thunder down its own driveway (X=13.8, Z=12 -> 21) and main road lanes (Z=24.5, Z=29.5)
                var lanes = new[] {
                    ("Thunder_Driveway", new Vector3(13.8f, 0f, 11.8f), new Vector3(0f, 0f, 1f), 9.0f),
                    ("Road_Westbound", new Vector3(-20f, 0f, 24.5f), new Vector3(-1f, 0f, 0f), 40.0f),
                    ("Road_Eastbound", new Vector3(-20f, 0f, 29.5f), new Vector3(1f, 0f, 0f), 40.0f),
                    ("Cross_Street", new Vector3(38f, 0f, -25f), new Vector3(0f, 0f, 1f), 45.0f),
                };
                foreach (var (label, origin, dir, dist) in lanes)
                {
                    thunder.transform.position = origin;
                    thunder.transform.rotation = Quaternion.LookRotation(dir, Vector3.up);
                    Physics.SyncTransforms();
                    int steps = Mathf.CeilToInt(dist / 0.8f);
                    float moved = 0f;
                    for (int i = 0; i < steps; i++)
                    {
                        moved += ctrl.TryMoveWithCollision(dir * 0.8f);
                        Assert.IsFalse(ctrl.LastMoveWasBlocked, $"{label} unexpectedly blocked at step {i} by '{ctrl.LastBlockingObject}'!");
                    }
                    Assert.Greater(moved, dist * 0.98f, $"{label} did not drive cleanly!");
                }
            }
            finally
            {
                thunder.transform.position = startPos;
                thunder.transform.rotation = startRot;
                Physics.SyncTransforms();
            }
        }

        [Test]
        public void CottageAndBuildingsHaveEnterableDoorPortalsAndFurnishedInterior()
        {
            var enterHome = GameObject.Find("Home_Door_Trigger_Enter")?.GetComponent<BuildingDoorPortal>();
            var exitHome = GameObject.Find("Home_Door_Trigger_Exit")?.GetComponent<BuildingDoorPortal>();
            Assert.IsNotNull(enterHome, "Missing Home Cottage enter portal");
            Assert.IsNotNull(exitHome, "Missing Home Cottage exit portal");
            Assert.IsFalse(enterHome.IsExitDoor);
            Assert.IsTrue(exitHome.IsExitDoor);

            // Check furnished interior room & real CC0 furniture exist
            string[] interiorItems = {
                "Home_Interior_Room", "Interior_Floor", "Interior_Wall_North", "Interior_Wall_South",
                "Interior_Wall_West", "Interior_Wall_East", "Furn_Sofa", "Furn_DoubleBed",
                "Furn_Bookcase", "Furn_Desk", "Furn_CoffeeTable", "Furn_DeskChair", "Furn_Plant_1"
            };
            foreach (var nm in interiorItems)
                Assert.IsNotNull(GameObject.Find(nm), $"Missing interior object: {nm}");

            Assert.IsNotNull(GameObject.Find("Neighbor_Door_Trigger")?.GetComponent<BuildingDoorPortal>());
            Assert.IsNotNull(GameObject.Find("Shop_Door_Trigger")?.GetComponent<BuildingDoorPortal>());
            Assert.IsNotNull(GameObject.Find("Cafe_Door_Trigger")?.GetComponent<BuildingDoorPortal>());
            Assert.IsNotNull(GameObject.Find("Home_SmartTV")?.GetComponent<InteractiveTV>(), "Missing Home_SmartTV!");
        }

        [Test]
        public void HomeHasBoidsCrowsGrazingPatchesAndAnimalBrains()
        {
            Assert.GreaterOrEqual(Object.FindObjectsByType<BoidsFlockAI>().Length, 12, "Home needs Boids crow flock!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<GrazingPatch>().Length, 10, "Home needs renewable GrazingPatches!");
            Assert.GreaterOrEqual(Object.FindObjectsByType<AnimalBrainAI>().Length, 7, "Home needs AnimalBrainAI wildlife!");
            Assert.GreaterOrEqual(EditorBuildSettings.scenes.Length, 4, "All Earth scenes must stay registered!");
        }

        [Test]
        public void CharactersHaveLegacyIdleClipsCharacterControllerAndHeadlightsToggle()
        {
            Assert.IsNotNull(GameObject.Find("Hero_Raccoon").GetComponent<CharacterController>());
            foreach (var cName in new[] { "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela" })
            {
                var anim = GameObject.Find(cName).GetComponentInChildren<Animation>(true);
                Assert.IsNotNull(anim?.clip, $"{cName} missing Legacy Idle clip");
            }

            var thunder = GameObject.Find("Vehicle_Thunder").GetComponent<ThunderVehicleController>();
            var savedPos = thunder.transform.position;
            var savedRot = thunder.transform.rotation;
            try
            {
                thunder.SetLights(false);
                Assert.IsFalse(thunder.LightsOn);
                thunder.SetLights(true);
                Assert.IsTrue(thunder.LightsOn);

                float spinBefore = thunder.WheelSpinDeg;
                thunder.StepControl(1f, 0.5f, 0f, false, 0.25f);
                Assert.Greater(thunder.WheelSpinDeg, spinBefore);
                Assert.AreEqual(0f, thunder.FrontSteerPivots[0].localEulerAngles.x, 0.01f);
                Assert.AreEqual(0f, thunder.FrontSpinPivots[0].localEulerAngles.y, 0.01f);
            }
            finally
            {
                thunder.transform.position = savedPos;
                thunder.transform.rotation = savedRot;
                foreach (var st in thunder.FrontSteerPivots) if (st != null) st.localRotation = Quaternion.identity;
                foreach (var sp in thunder.FrontSpinPivots) if (sp != null) sp.localRotation = Quaternion.identity;
                foreach (var sp in thunder.RearSpinPivots) if (sp != null) sp.localRotation = Quaternion.identity;
                Physics.SyncTransforms();
            }
        }

        [Test]
        public void AllCharactersAndAnimalsHaveRealMovingWalkClipsAndExactIdleClips()
        {
            string[] actors = {
                "Hero_Raccoon", "Companion_Robot", "Companion_George", "Companion_Leela",
                "Ped_Male", "Ped_Female", "Ped_Mike", "Ped_Stan",
                "Animal_Husky", "Animal_Deer", "Animal_Fox"
            };
            foreach (var name in actors)
            {
                var anim = GameObject.Find(name).GetComponentInChildren<Animation>(true);
                Assert.IsNotNull(anim, $"{name} missing bone-bound Legacy Animation!");
                string idle = CompanionFollower.FindClip(anim, new[] { "idle", "standing" });
                Assert.IsFalse(string.IsNullOrEmpty(idle) || idle.ToLowerInvariant().Contains("jump"), $"{name} bad idle: {idle}");
                string walk = CompanionFollower.FindClip(anim, new[] { "walking", "walk" });
                Assert.IsFalse(string.IsNullOrEmpty(walk) || walk.ToLowerInvariant().Contains("jump"), $"{name} bad walk: {walk}");

                var bones = anim.GetComponentsInChildren<Transform>(true);
                anim[walk].clip.SampleAnimation(anim.gameObject, 0.0f);
                var p0 = bones.Select(b => b.position).ToArray();
                anim[walk].clip.SampleAnimation(anim.gameObject, Mathf.Min(0.32f, anim[walk].clip.length * 0.35f));
                float maxMove = 0f;
                for (int i = 0; i < bones.Length; i++) maxMove = Mathf.Max(maxMove, Vector3.Distance(p0[i], bones[i].position));
                anim[idle].clip.SampleAnimation(anim.gameObject, 0.25f);
                Assert.Greater(maxMove, 0.04f, $"{name} frozen walk clip ({maxMove:F3}m)");
            }
        }

        [Test]
        public void PedestrianSidewalkPathsClearAllStreetlightsAndParkedCars()
        {
            var npcs = new[] { "Ped_Male", "Ped_Female", "Ped_Mike", "Ped_Stan" }
                .Select(n => { var ai = GameObject.Find(n)?.GetComponent<NpcBehaviorAI>(); Assert.IsNotNull(ai, $"{n} missing NpcBehaviorAI"); return ai; }).ToList();
            var lamps = Object.FindObjectsByType<BoxCollider>().Where(c => c.name.StartsWith("Streetlight_")).ToList();
            Assert.AreEqual(7, lamps.Count);
            var parked = new[] { "Vehicle_Thunder", "Vehicle_Crimson_GT", "Vehicle_SportsCar_Blue" }
                .Select(n => GameObject.Find(n)?.GetComponent<BoxCollider>()).Where(c => c != null).ToList();

            foreach (var w in npcs)
            {
                for (int i = 0; i < w.Waypoints.Length - 1; i++)
                {
                    Vector3 a = w.Waypoints[i], b = w.Waypoints[i + 1];
                    Assert.That(a.y, Is.EqualTo(0.06f).Within(0.01f));
                    Vector3 dir = (b - a).normalized;
                    for (float d = 0f; d <= Vector3.Distance(a, b); d += 0.5f)
                    {
                        Vector3 pt = a + dir * d + Vector3.up * 0.9f;
                        foreach (var l in lamps) Assert.IsFalse(l.bounds.Contains(pt), $"{w.name} hits {l.name}");
                        foreach (var car in parked) Assert.IsFalse(car.bounds.Contains(pt), $"{w.name} hits {car.name}");
                    }
                }
            }

            foreach (var aiName in new[] { "Vehicle_SUV_Traffic", "Vehicle_SportsCar_Traffic" })
            {
                var ai = GameObject.Find(aiName)?.GetComponent<TrafficCarAI>();
                Assert.IsNotNull(ai, $"{aiName} missing TrafficCarAI!");
                Assert.GreaterOrEqual(ai.Waypoints.Length, 4);
            }
        }

        [Test]
        public void NpcsHaveDistinctUtilityPersonalitiesAndSafeReactionClips()
        {
            var male = GameObject.Find("Ped_Male").GetComponent<NpcBehaviorAI>();
            var female = GameObject.Find("Ped_Female").GetComponent<NpcBehaviorAI>();
            var mike = GameObject.Find("Ped_Mike").GetComponent<NpcBehaviorAI>();
            var stan = GameObject.Find("Ped_Stan").GetComponent<NpcBehaviorAI>();
            var dog = GameObject.Find("Animal_Husky").GetComponent<NpcBehaviorAI>();

            Assert.AreEqual(NpcArchetype.Commuter, male.Archetype);
            Assert.AreEqual(NpcArchetype.Stroller, female.Archetype);
            Assert.AreEqual(NpcArchetype.FriendlyNeighbor, mike.Archetype);
            Assert.AreEqual(NpcArchetype.Jogger, stan.Archetype);
            Assert.AreEqual(NpcArchetype.PlayfulDog, dog.Archetype);

            var uniqueNames = new[] { male.NpcName, female.NpcName, mike.NpcName, stan.NpcName, dog.NpcName }.Distinct().Count();
            Assert.AreEqual(5, uniqueNames, "Each AI character needs a distinct identity!");
            // Utility AI check: Jogger scores JogExercise by default when no threat/player greet!
            Assert.AreEqual(NpcGoal.JogExercise, stan.SelectHighestUtilityGoal());
        }

        [Test]
        public void HuskyPathClearsChristmasTreePresentsAndCottageFence()
        {
            var dog = GameObject.Find("Animal_Husky").GetComponent<NpcBehaviorAI>();
            Assert.GreaterOrEqual(dog.Waypoints.Length, 4);
            Vector3 treeCenter = new Vector3(-7.6f, 0f, 10.6f);
            const float treeSkirtRadius = 3.2f;
            var fenceCols = Object.FindObjectsByType<BoxCollider>().Where(c => c.name.StartsWith("Col_Fence")).ToList();

            for (int i = 0; i < dog.Waypoints.Length; i++)
            {
                Vector3 a = dog.Waypoints[i];
                Vector3 b = dog.Waypoints[(i + 1) % dog.Waypoints.Length];
                float len = Vector3.Distance(a, b);
                Vector3 dir = (b - a).normalized;
                for (float d = 0f; d <= len; d += 0.4f)
                {
                    Vector3 pt = a + dir * d;
                    float distTree = Vector2.Distance(new Vector2(pt.x, pt.z), new Vector2(treeCenter.x, treeCenter.z));
                    Assert.Greater(distTree, treeSkirtRadius, $"Husky path clips Christmas tree/presents skirt ({distTree:F2}m)!");
                    foreach (var fc in fenceCols)
                        Assert.IsFalse(fc.bounds.Contains(pt + Vector3.up * 0.5f), $"Husky path clips {fc.name}!");
                }
            }
        }

        [Test]
        public void GtaWalkModeHasSmoothInertiaAndCollisionFreeCamera()
        {
            var sys = GameObject.Find("ORYON_System").GetComponent<Oryon.Input.OryonInputController>();
            Assert.Greater(sys.WalkAccel, 8f, "Walk needs crisp GTA inertia acceleration");
            Assert.Greater(sys.WalkDecel, 10f, "Walk needs crisp stop deceleration");
            Assert.LessOrEqual(sys.WalkSpeed, 3.5f, "Walk speed must stay synced to Raccoon stride");
            Assert.Greater(sys.RunSpeed, sys.WalkSpeed * 1.8f, "Sprint should clearly feel faster than Walk");
            Assert.IsNotNull(sys.MainCam);
        }

        [Test]
        public void CodeQualityNoMultiClassFilenameMismatches()
        {
            var scripts = Directory.GetFiles("Assets/Scripts", "*.cs", SearchOption.AllDirectories);
            var rx = new Regex(@"public\s+class\s+(\w+)\s*:\s*MonoBehaviour");
            foreach (var file in scripts)
            {
                string fname = Path.GetFileNameWithoutExtension(file);
                string src = File.ReadAllText(file);
                var matches = rx.Matches(src);
                foreach (Match m in matches)
                    Assert.AreEqual(fname, m.Groups[1].Value, $"MonoBehaviour class '{m.Groups[1].Value}' must live in '{m.Groups[1].Value}.cs' (found in {file})!");
            }
        }

        [Test]
        public void WorldCatalogContainsAll22NamedPlaces()
        {
            Assert.GreaterOrEqual(OryonWorldCatalog.Places.Length, 22);
            Assert.IsTrue(OryonWorldCatalog.TryFind("Snow Peak", out var snow));
            Assert.AreEqual("Earth", snow.Region);
            Assert.IsTrue(OryonWorldCatalog.TryFind("Black Hole", out var bh));
            Assert.AreEqual("Space", bh.Region);
        }

        [Test]
        public void GtaSpeedWheelSpinAutoStraightenAndFastSteeringReturn()
        {
            var carGo = GameObject.Find("Vehicle_Thunder");
            var ctrl = carGo.GetComponent<ThunderVehicleController>();
            var savedPos = carGo.transform.position;
            var savedRot = carGo.transform.rotation;
            try
            {
                // Place on wide-open avenue eastbound (Z=29.5) heading +X
                carGo.transform.position = new Vector3(-30f, 0f, 29.5f);
                carGo.transform.rotation = Quaternion.Euler(0f, 90f, 0f);
                ctrl.ResetVisualState();
                Physics.SyncTransforms();

                // 1. Punchy acceleration + Boost -> must exceed 75 km/h & spin tires multiple full revolutions!
                for (int i = 0; i < 60; i++)
                    ctrl.StepControl(1f, 0f, 0f, boost: true, dt: 0.05f);
                Assert.Greater(ctrl.CurrentSpeedKmh, 75f, $"Car too slow ({ctrl.CurrentSpeedKmh:F1} km/h)");
                Assert.Greater(ctrl.WheelSpinDeg, 720f, $"Tires barely spinning ({ctrl.WheelSpinDeg:F1} deg)");

                // 2. Steer hard into a turn, then release A/D -> wheels & roll auto-straighten cleanly!
                for (int i = 0; i < 15; i++)
                    ctrl.StepControl(1f, 1f, 0f, boost: false, dt: 0.04f);
                Assert.Greater(Mathf.Abs(ctrl.SteerAngleDeg), 20f);
                for (int i = 0; i < 20; i++)
                    ctrl.StepControl(1f, 0f, 0f, boost: false, dt: 0.04f);
                Assert.Less(Mathf.Abs(ctrl.SteerAngleDeg), 1.5f, $"Wheels failed to straighten ({ctrl.SteerAngleDeg:F1} deg)");
                Assert.Less(Mathf.Abs(ctrl.BodyRollDeg), 0.5f, "Body roll failed to level out after turn");
                Assert.That(Mathf.Abs(Vector3.Dot(ctrl.FrontSteerPivots[0].localRotation * Vector3.up, Vector3.up)), Is.GreaterThan(0.9999f), "Steer pivot must stay strictly on Y axis");
                Assert.That(Mathf.Abs(Vector3.Dot(ctrl.FrontSpinPivots[0].localRotation * Vector3.right, Vector3.right)), Is.GreaterThan(0.9999f), "Spin pivot axle X must stay locked across full 360 deg spin");
            }
            finally
            {
                carGo.transform.position = savedPos;
                carGo.transform.rotation = savedRot;
                ctrl.ResetVisualState();
                Physics.SyncTransforms();
            }
        }
    }
}
