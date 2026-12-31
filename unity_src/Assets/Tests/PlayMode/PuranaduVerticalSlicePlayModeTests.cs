using System.Collections;
using System.IO;
using NUnit.Framework;
using Oryon.AI;
using Oryon.World;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Oryon.Tests.PlayMode
{
    public class PuranaduVerticalSlicePlayModeTests
    {
        [UnityTest]
        public IEnumerator LipSyncMovesMouthAndReturnsToZeroWithNoBodyBounce()
        {
            yield return SceneManager.LoadSceneAsync("Earth_Puranadu", LoadSceneMode.Single);
            yield return null;

            var kuttan = GameObject.Find("Puranadu_Kuttan");
            Assert.IsNotNull(kuttan, "Missing Puranadu_Kuttan in PlayMode");
            var lip = kuttan.GetComponent<OryonFacialLipSync>();
            SkinnedMeshRenderer smr = null;
            foreach (var s in kuttan.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (s.sharedMesh != null && s.sharedMesh.blendShapeCount > 0) { smr = s; break; }
            Assert.IsNotNull(lip);
            Assert.IsNotNull(smr);

            float yStart = kuttan.transform.position.y;
            int jawIdx = smr.sharedMesh.GetBlendShapeIndex("jawOpen");
            Assert.GreaterOrEqual(jawIdx, 0);

            // Simulate loud vowel speech samples (English / Malayalam formant energy)
            for (int i = 0; i < 12; i++)
                lip.ApplyVowelSample(0.28f, 0.28f, 0.62f, 0.10f, 0.03f);
            Assert.Greater(smr.GetBlendShapeWeight(jawIdx), 20f, "Mouth blendshape did not open during speech!");

            int aaIdx = smr.sharedMesh.GetBlendShapeIndex("viseme_aa");
            int oIdx = smr.sharedMesh.GetBlendShapeIndex("viseme_O");
            int ssIdx = smr.sharedMesh.GetBlendShapeIndex("viseme_SS");
            int ffIdx = smr.sharedMesh.GetBlendShapeIndex("viseme_FF");
            if (aaIdx >= 0) Assert.Greater(smr.GetBlendShapeWeight(aaIdx), 20f, "viseme_aa did not fire on mid-band vowel!");

            // Low-band rounded vowel (O/U)
            for (int i = 0; i < 12; i++)
                lip.ApplyVowelSample(0.24f, 0.72f, 0.20f, 0.08f, 0.03f);
            if (oIdx >= 0) Assert.Greater(smr.GetBlendShapeWeight(oIdx), 15f, "viseme_O did not fire on low-band rounded vowel!");

            // High-band sibilant / fricative consonant (SS/FF)
            for (int i = 0; i < 14; i++)
                lip.ApplyVowelSample(0.03f, 0.08f, 0.18f, 0.74f, 0.03f);
            if (ssIdx >= 0) Assert.Greater(smr.GetBlendShapeWeight(ssIdx), 15f, "viseme_SS did not fire on sibilant band!");
            if (ffIdx >= 0) Assert.Greater(smr.GetBlendShapeWeight(ffIdx), 10f, "viseme_FF did not fire on fricative band!");

            // Confirm whole-body Y position did NOT bounce during speech!
            Assert.Less(Mathf.Abs(kuttan.transform.position.y - yStart), 0.01f, "Character body must NOT bounce when speaking!");

            // Simulate silence / interruption -> mouth must return cleanly near zero
            lip.StopAndCloseImmediately();
            Assert.Less(smr.GetBlendShapeWeight(jawIdx), 0.5f, "Mouth did not close immediately on stop/silence!");
            if (aaIdx >= 0) Assert.Less(smr.GetBlendShapeWeight(aaIdx), 0.5f, "viseme_aa did not reset on stop!");
            if (oIdx >= 0) Assert.Less(smr.GetBlendShapeWeight(oIdx), 0.5f, "viseme_O did not reset on stop!");
            if (ssIdx >= 0) Assert.Less(smr.GetBlendShapeWeight(ssIdx), 0.5f, "viseme_SS did not reset on stop!");
            if (ffIdx >= 0) Assert.Less(smr.GetBlendShapeWeight(ffIdx), 0.5f, "viseme_FF did not reset on stop!");
        }

        [UnityTest]
        public IEnumerator QuestBranchesAndPersistenceAcrossReload()
        {
            yield return SceneManager.LoadSceneAsync("Earth_Puranadu", LoadSceneMode.Single);
            yield return null;

            string tempSaveA = Path.Combine(Application.temporaryCachePath, "test_quest_a.json");
            string tempSaveB = Path.Combine(Application.temporaryCachePath, "test_quest_b.json");
            if (File.Exists(tempSaveA)) File.Delete(tempSaveA);
            if (File.Exists(tempSaveB)) File.Delete(tempSaveB);

            var qm = Object.FindFirstObjectByType<OryonQuestManager>();
            var qc = Object.FindFirstObjectByType<HarvestStormQuestController>();
            Assert.IsNotNull(qm);
            Assert.IsNotNull(qc);

            // Branch A: Kuttan first -> ending_kuttan_first
            qm.CustomSavePath = tempSaveA;
            qm.ResetQuest(true);
            Assert.IsTrue(qm.TryTransition("kuttan_first"));
            qm.RecordCoconutCollected();
            qm.RecordCoconutCollected();
            qm.RecordCoconutCollected();
            Assert.AreEqual("kuttan_done_check_meera", qm.CurrentStateId);
            Assert.IsTrue(qc.HarvestCrateStack == null || qc.HarvestCrateStack.activeSelf);
            qm.RecordRelaySecured();
            Assert.AreEqual("ending_kuttan_first", qm.CurrentStateId);
            Assert.AreEqual("kuttan_first", qm.RememberedChoice);

            // Verify reload persistence!
            qm.ResetQuest(deleteSave: false);
            qm.LoadProgress();
            Assert.AreEqual("ending_kuttan_first", qm.CurrentStateId);
            Assert.AreEqual("kuttan_first", qm.RememberedChoice);

            // Branch B: Meera first -> ending_meera_first
            qm.CustomSavePath = tempSaveB;
            qm.ResetQuest(true);
            Assert.IsTrue(qm.TryTransition("meera_first"));
            qm.RecordRelaySecured();
            Assert.AreEqual("meera_done_check_kuttan", qm.CurrentStateId);
            Assert.IsTrue(qc.RelayTarpCanopy == null || qc.RelayTarpCanopy.activeSelf);
            qm.RecordCoconutCollected();
            qm.RecordCoconutCollected();
            Assert.AreEqual("ending_meera_first", qm.CurrentStateId);
            Assert.AreEqual("meera_first", qm.RememberedChoice);
            StringAssert.Contains("relay", qm.GetDialogueContextForCharacter("Meera").ToLowerInvariant());

            if (File.Exists(tempSaveA)) File.Delete(tempSaveA);
            if (File.Exists(tempSaveB)) File.Delete(tempSaveB);
        }
    }
}
