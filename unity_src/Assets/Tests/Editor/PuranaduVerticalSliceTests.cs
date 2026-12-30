#nullable enable
using System.IO;
using NUnit.Framework;
using Oryon.AI;
using Oryon.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Tests.Editor
{
    public class PuranaduVerticalSliceTests
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Puranadu.unity";

        [OneTimeSetUp]
        public void OpenScene()
        {
            Assert.IsTrue(File.Exists(ScenePath));
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
        }

        [Test]
        public void ThreeDistinctHumansHaveHeightBlendShapesAndAnimator()
        {
            var expected = new (string name, float minH, float maxH)[]
            {
                ("Puranadu_Kuttan", 1.60f, 1.85f),
                ("Puranadu_Leela",  1.58f, 1.80f),
                ("Puranadu_Meera",  1.58f, 1.80f),
            };
            Mesh? prevMesh = null;
            foreach (var (name, minH, maxH) in expected)
            {
                var go = GameObject.Find(name);
                Assert.IsNotNull(go, $"Missing {name}");

                SkinnedMeshRenderer? smr = null;
                foreach (var s in go.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    if (s.sharedMesh != null && s.sharedMesh.blendShapeCount > 0) { smr = s; break; }
                Assert.IsNotNull(smr, $"{name} missing Face SkinnedMeshRenderer with blendshapes");
                Assert.AreNotEqual(prevMesh, smr.sharedMesh, $"{name} must be a distinct mesh!");
                prevMesh = smr.sharedMesh;

                Assert.GreaterOrEqual(smr.sharedMesh.blendShapeCount, 20, $"{name} missing facial viseme blendshapes!");
                Assert.GreaterOrEqual(smr.sharedMesh.GetBlendShapeIndex("jawOpen"), 0);
                Assert.GreaterOrEqual(smr.sharedMesh.GetBlendShapeIndex("viseme_aa"), 0);
                Assert.GreaterOrEqual(smr.sharedMesh.GetBlendShapeIndex("viseme_O"), 0);
                Assert.GreaterOrEqual(smr.sharedMesh.GetBlendShapeIndex("eyeBlinkLeft"), 0);

                // Measure full-character grounded height across all renderers (Face SMR alone is only head!)
                var allR = go.GetComponentsInChildren<Renderer>(true);
                var b = allR[0].bounds;
                for (int i = 1; i < allR.Length; i++) b.Encapsulate(allR[i].bounds);
                Assert.GreaterOrEqual(b.size.y, minH, $"{name} too short: {b.size.y:F2}m");
                Assert.LessOrEqual(b.size.y, maxH, $"{name} too tall: {b.size.y:F2}m");
                Assert.LessOrEqual(Mathf.Abs(b.min.y), 0.12f, $"{name} not grounded: minY={b.min.y:F3}m");

                var anim = go.GetComponentInChildren<Animator>(true);
                Assert.IsNotNull(anim, $"{name} missing Mecanim Animator");
                Assert.IsNotNull(anim.runtimeAnimatorController, $"{name} missing AnimatorController");

                Assert.IsNotNull(go.GetComponent<AudioSource>(), $"{name} missing AudioSource");
                Assert.IsNotNull(go.GetComponent<OryonFacialLipSync>(), $"{name} missing OryonFacialLipSync");
                Assert.IsNotNull(go.GetComponent<OryonCharacterAnimator>(), $"{name} missing OryonCharacterAnimator");
            }
        }

        [Test]
        public void ZeroErrorShadersAndPalmLodGroupExists()
        {
            foreach (var r in Object.FindObjectsByType<Renderer>())
                foreach (var m in r.sharedMaterials)
                {
                    Assert.IsNotNull(m, $"Null mat on {r.name}");
                    Assert.IsFalse(m.shader.name.Contains("Error"), $"Error shader on {r.name}");
                }
            var lod = GameObject.Find("Puranadu_CoconutPalm_LODGroup")?.GetComponent<LODGroup>();
            Assert.IsNotNull(lod, "Missing CoconutPalm LODGroup");
            Assert.AreEqual(3, lod.lodCount);
        }

        [Test]
        public void QuestSystemDataAndTransitionsValid()
        {
            var qm = GameObject.Find("Puranadu_Quest_System")?.GetComponent<OryonQuestManager>();
            Assert.IsNotNull(qm, "Missing OryonQuestManager in Puranadu");
            qm.LoadDefinition();
            Assert.IsNotNull(qm.QuestDef);
            Assert.AreEqual("puranadu_harvest_storm", qm.QuestDef.quest_id);
            Assert.IsTrue(qm.CanTransitionTo("kuttan_first"));
            Assert.IsTrue(qm.CanTransitionTo("meera_first"));
            Assert.IsFalse(qm.CanTransitionTo("ending_kuttan_first"), "Cannot skip straight to ending!");
        }
    }
}
