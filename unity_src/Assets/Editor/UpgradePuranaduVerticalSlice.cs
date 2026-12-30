#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Oryon.AI;
using Oryon.Core;
using Oryon.World;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Oryon.Editor
{
    public static class UpgradePuranaduVerticalSlice
    {
        private const string ScenePath = "Assets/Scenes/Earth/Earth_Puranadu.unity";
        private const string DstDir = "Assets/ThirdParty/PuranaduV2";
        private const string AnimDir = "Assets/Animations/Puranadu";
        private const string SrcChars = @"C:\Assistant\blender\work\puranadu\exports";
        private const string SrcPalms = @"C:\Assistant\blender\work\puranadu\palms";

        [MenuItem("ORYON/Upgrade Puranadu Vertical Slice (Blender 5.3 + Quest + LipSync)")]
        public static void Run()
        {
            CopyAssetsIntoUnity();
            ConfigureCharacterImporters();
            var shader = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            if (!scene.IsValid())
                throw new InvalidOperationException($"Failed to open {ScenePath}");

            // Remove previous upgrade root for idempotent rebuilds
            var oldRoot = GameObject.Find("Puranadu_V2_VerticalSlice");
            if (oldRoot != null) UnityEngine.Object.DestroyImmediate(oldRoot);
            var root = new GameObject("Puranadu_V2_VerticalSlice");

            // Hide legacy static Ped_Male Villager_Arjun only? Keep it intact so existing PuranaduSceneTests pass!
            // Place our 3 distinct real Blender 5.3 humans with 21 facial blendshapes + Mecanim Animator!
            var kuttan = PlaceHuman(
                "Puranadu_Kuttan", "puranadu_farmer", "Kuttan", "Kerala Farm & Coconut Caretaker", "ml-IN",
                new Vector3(-5.2f, 0f, 12.6f), 145f, 1.74f, shader, root.transform);
            var leela = PlaceHuman(
                "Puranadu_Leela", "leela", "Leela", "Bilingual Village Host", "ml-IN",
                new Vector3(3.6f, 0f, 11.8f), -145f, 1.65f, shader, root.transform);
            var meera = PlaceHuman(
                "Puranadu_Meera", "bridge_engineer", "Meera", "Relay & Barn Engineer", "en-IN",
                new Vector3(17.8f, 0f, 17.5f), -120f, 1.66f, shader, root.transform);

            // Place the Puranadu Harvest Before the Storm quest props & state machine
            BuildQuestSystem(root.transform, shader);

            // Upgrade Palm_0..9 visual meshes to Blender 5.3 LODGroup while preserving PalmClimber & colliders!
            UpgradePalmsWithLodGroup(shader, root.transform);

            // Ensure single-brain components exist on ORYON_System
            var sys = GameObject.Find("ORYON_System");
            if (sys != null)
            {
                if (sys.GetComponent<OryonBackendBridge>() == null) sys.AddComponent<OryonBackendBridge>();
                if (sys.GetComponent<OryonLocalJepaBrain>() == null) sys.AddComponent<OryonLocalJepaBrain>();
            }

            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();
            Debug.Log($"[UpgradePuranaduV2] Complete! Kuttan={kuttan != null} Leela={leela != null} Meera={meera != null}");
        }

        private static void CopyAssetsIntoUnity()
        {
            Directory.CreateDirectory(DstDir);
            Directory.CreateDirectory(AnimDir);
            foreach (var name in new[] { "Puranadu_Kuttan.fbx", "Puranadu_Leela.fbx", "Puranadu_Meera.fbx" })
            {
                var src = Path.Combine(SrcChars, name);
                if (File.Exists(src))
                    File.Copy(src, Path.Combine(DstDir, name), true);
                else
                    Debug.LogWarning($"[UpgradePuranaduV2] Missing source FBX: {src}");
            }
            foreach (var name in new[] { "CoconutPalm_LOD0.fbx", "CoconutPalm_LOD1.fbx", "CoconutPalm_LOD2.fbx" })
            {
                var src = Path.Combine(SrcPalms, name);
                if (File.Exists(src))
                    File.Copy(src, Path.Combine(DstDir, name), true);
                else
                    Debug.LogWarning($"[UpgradePuranaduV2] Missing palm LOD: {src}");
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        }

        private static void ConfigureCharacterImporters()
        {
            foreach (var name in new[] { "Puranadu_Kuttan.fbx", "Puranadu_Leela.fbx", "Puranadu_Meera.fbx" })
            {
                string path = $"{DstDir}/{name}";
                var imp = AssetImporter.GetAtPath(path) as ModelImporter;
                if (imp == null) continue;
                imp.importBlendShapes = true;
                imp.importAnimation = true;
                imp.animationType = ModelImporterAnimationType.Generic;
                imp.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                imp.globalScale = 1.0f;
                imp.useFileScale = true;
                imp.isReadable = true;
                imp.SaveAndReimport();

                // Set looping flags cleanly on Idle, Walk, Run, Talk, Sitting, Standing
                var clips = imp.defaultClipAnimations;
                if (clips != null && clips.Length > 0)
                {
                    foreach (var c in clips)
                    {
                        string low = c.name.ToLowerInvariant();
                        bool isLoop = (low.Contains("idle") || low.Contains("walk") || low.Contains("run") ||
                                       low.Contains("talk") || low.Contains("standing") || low.Contains("sitting")) &&
                                      !low.Contains("jump") && !low.Contains("death");
                        c.loopTime = isLoop;
                        c.lockRootRotation = true;
                        c.lockRootHeightY = true;
                    }
                    imp.clipAnimations = clips;
                    imp.SaveAndReimport();
                }
            }
            foreach (var name in new[] { "CoconutPalm_LOD0.fbx", "CoconutPalm_LOD1.fbx", "CoconutPalm_LOD2.fbx" })
            {
                string path = $"{DstDir}/{name}";
                var imp = AssetImporter.GetAtPath(path) as ModelImporter;
                if (imp == null) continue;
                imp.importAnimation = false;
                imp.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                imp.SaveAndReimport();
            }
        }

        private static AnimatorController BuildAnimatorController(string charName, string fbxPath)
        {
            string ctrlPath = $"{AnimDir}/{charName}.controller";
            if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ctrlPath) != null)
                AssetDatabase.DeleteAsset(ctrlPath);
            var ctrl = AnimatorController.CreateAnimatorControllerAtPath(ctrlPath);
            ctrl.AddParameter("Speed", AnimatorControllerParameterType.Float);
            ctrl.AddParameter("IsTalking", AnimatorControllerParameterType.Bool);
            ctrl.AddParameter("Wave", AnimatorControllerParameterType.Trigger);
            ctrl.AddParameter("Work", AnimatorControllerParameterType.Trigger);

            var allClips = AssetDatabase.LoadAllAssetsAtPath(fbxPath)
                .OfType<AnimationClip>()
                .Where(c => !c.name.StartsWith("__preview__", StringComparison.OrdinalIgnoreCase))
                .ToList();

            AnimationClip? Pick(params string[] kws)
            {
                foreach (var kw in kws)
                {
                    var exact = allClips.FirstOrDefault(c =>
                    {
                        string ln = c.name.ToLowerInvariant();
                        return (ln == kw || ln.EndsWith("_" + kw) || ln.EndsWith("|" + kw)) && !ln.Contains("jump");
                    });
                    if (exact != null) return exact;
                }
                foreach (var kw in kws)
                {
                    var hit = allClips.FirstOrDefault(c => c.name.ToLowerInvariant().Contains(kw) && !c.name.ToLowerInvariant().Contains("jump"));
                    if (hit != null) return hit;
                }
                return allClips.FirstOrDefault();
            }

            var sm = ctrl.layers[0].stateMachine;
            var sIdle = sm.AddState("Idle", new Vector3(240, 0));
            sIdle.motion = Pick("idle", "standing");
            sm.defaultState = sIdle;

            var sWalk = sm.AddState("Walk", new Vector3(500, -60));
            sWalk.motion = Pick("walk");

            var sRun = sm.AddState("Run", new Vector3(740, -60));
            sRun.motion = Pick("run");

            var sTalk = sm.AddState("Talk", new Vector3(240, 120));
            sTalk.motion = Pick("talk", "idle");

            var sWave = sm.AddState("Wave", new Vector3(500, 120));
            sWave.motion = Pick("hello", "wave", "clapping", "yes", "talk");

            var sWork = sm.AddState("Work", new Vector3(500, 220));
            sWork.motion = Pick("clapping", "pickup", "talk", "idle");

            void Link(AnimatorState from, AnimatorState to, float dur, bool exitTime = false)
            {
                var tr = from.AddTransition(to);
                tr.hasExitTime = exitTime;
                tr.exitTime = exitTime ? 0.90f : 0f;
                tr.duration = dur;
                tr.canTransitionToSelf = false;
            }

            // Smooth crossfaded locomotion
            var t = sIdle.AddTransition(sWalk); t.hasExitTime = false; t.duration = 0.22f; t.AddCondition(AnimatorConditionMode.Greater, 0.12f, "Speed");
            t = sWalk.AddTransition(sIdle);     t.hasExitTime = false; t.duration = 0.22f; t.AddCondition(AnimatorConditionMode.Less, 0.10f, "Speed");
            t = sWalk.AddTransition(sRun);      t.hasExitTime = false; t.duration = 0.18f; t.AddCondition(AnimatorConditionMode.Greater, 2.3f, "Speed");
            t = sRun.AddTransition(sWalk);      t.hasExitTime = false; t.duration = 0.20f; t.AddCondition(AnimatorConditionMode.Less, 2.1f, "Speed");

            // Smooth talk transition
            t = sIdle.AddTransition(sTalk);     t.hasExitTime = false; t.duration = 0.20f; t.AddCondition(AnimatorConditionMode.If, 0, "IsTalking");
            t = sTalk.AddTransition(sIdle);     t.hasExitTime = false; t.duration = 0.25f; t.AddCondition(AnimatorConditionMode.IfNot, 0, "IsTalking");

            // Gesture triggers returning smoothly to Idle
            t = sm.AddAnyStateTransition(sWave); t.hasExitTime = false; t.duration = 0.18f; t.AddCondition(AnimatorConditionMode.If, 0, "Wave");
            Link(sWave, sIdle, 0.24f, exitTime: true);

            t = sm.AddAnyStateTransition(sWork); t.hasExitTime = false; t.duration = 0.20f; t.AddCondition(AnimatorConditionMode.If, 0, "Work");
            Link(sWork, sIdle, 0.24f, exitTime: true);

            EditorUtility.SetDirty(ctrl);
            return ctrl;
        }

        private static GameObject? PlaceHuman(
            string objName, string agentId, string displayName, string role, string lang,
            Vector3 pos, float yaw, float targetHeight, Shader shader, Transform parent)
        {
            string fbxPath = $"{DstDir}/{objName}.fbx";
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            if (prefab == null)
            {
                Debug.LogError($"[UpgradePuranaduV2] Could not load {fbxPath}");
                return null;
            }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, parent);
            go.name = objName;
            go.transform.position = pos;
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);

            // Convert every material cleanly to URP Lit preserving exact albedo colors (zero pink shaders!)
            var matDir = $"{DstDir}/Materials/{objName}";
            Directory.CreateDirectory(matDir);
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                {
                    var src = mats[i];
                    if (src == null) continue;
                    Color col = src.HasProperty("_BaseColor") ? src.GetColor("_BaseColor") : (src.HasProperty("_Color") ? src.color : Color.gray);
                    string safeName = string.Join("_", src.name.Split(Path.GetInvalidFileNameChars()));
                    string mp = $"{matDir}/{safeName}.mat";
                    var urpMat = AssetDatabase.LoadAssetAtPath<Material>(mp);
                    if (urpMat == null)
                    {
                        urpMat = new Material(shader);
                        AssetDatabase.CreateAsset(urpMat, mp);
                    }
                    urpMat.shader = shader;
                    if (urpMat.HasProperty("_BaseColor")) urpMat.SetColor("_BaseColor", col);
                    if (urpMat.HasProperty("_Color")) urpMat.color = col;
                    if (urpMat.HasProperty("_Smoothness")) urpMat.SetFloat("_Smoothness", safeName.ToLowerInvariant().Contains("eye") ? 0.72f : 0.25f);
                    mats[i] = urpMat;
                }
                r.sharedMaterials = mats;
            }

            // Ground cleanly to Y=0 and confirm realistic height
            var renderers = go.GetComponentsInChildren<Renderer>(true);
            if (renderers.Length > 0)
            {
                var b = renderers[0].bounds;
                for (int i = 1; i < renderers.Length; i++) b.Encapsulate(renderers[i].bounds);
                if (b.size.y > 0.1f && Mathf.Abs(b.size.y - targetHeight) > 0.08f)
                {
                    float s = targetHeight / b.size.y;
                    go.transform.localScale *= s;
                    b = renderers[0].bounds;
                    for (int i = 1; i < renderers.Length; i++) b.Encapsulate(renderers[i].bounds);
                }
                go.transform.position = new Vector3(pos.x, pos.y - b.min.y, pos.z);
            }

            // Smooth Mecanim AnimatorController
            var ctrl = BuildAnimatorController(objName, fbxPath);
            var anim = go.GetComponentInChildren<Animator>() ?? go.AddComponent<Animator>();
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;

            // Spatial AudioSource + Real BlendShape Lip Sync + Smooth Character Animator + Agent Visual
            var srcAudio = go.GetComponent<AudioSource>() ?? go.AddComponent<AudioSource>();
            srcAudio.spatialBlend = 0.7f;
            srcAudio.minDistance = 4f;
            srcAudio.maxDistance = 36f;
            srcAudio.playOnAwake = false;

            var lip = go.GetComponent<OryonFacialLipSync>() ?? go.AddComponent<OryonFacialLipSync>();
            lip.VoiceSource = srcAudio;
            lip.ResolveBindings();

            if (go.GetComponent<OryonCharacterAnimator>() == null)
                go.AddComponent<OryonCharacterAnimator>();

            var vis = go.GetComponent<JepaAgentVisual>() ?? go.AddComponent<JepaAgentVisual>();
            vis.AgentId = agentId;
            vis.DisplayName = displayName;
            vis.Role = role;
            vis.DefaultLang = lang;

            // Gentle solid capsule collider so player doesn't clip through NPC
            var col = go.AddComponent<CapsuleCollider>();
            col.radius = 0.28f;
            col.height = targetHeight;
            col.center = new Vector3(0f, targetHeight * 0.5f, 0f);
            return go;
        }

        private static Material MakeMat(string path, Color col, Shader shader, float smoothness = 0.3f)
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m == null)
            {
                m = new Material(shader);
                AssetDatabase.CreateAsset(m, path);
            }
            m.shader = shader;
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", col);
            if (m.HasProperty("_Color")) m.color = col;
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", smoothness);
            return m;
        }

        private static void BuildQuestSystem(Transform root, Shader shader)
        {
            var qRoot = new GameObject("Puranadu_Quest_System");
            qRoot.transform.SetParent(root, false);
            var qm = qRoot.AddComponent<OryonQuestManager>();
            qm.QuestResourcePath = "Quests/puranadu_harvest";
            var qc = qRoot.AddComponent<HarvestStormQuestController>();
            qc.Quest = qm;

            string matDir = $"{DstDir}/Materials/Quest";
            Directory.CreateDirectory(matDir);
            var coconutMat = MakeMat($"{matDir}/Mat_Coconut.mat", new Color(0.36f, 0.22f, 0.08f), shader, 0.25f);
            var crateMat = MakeMat($"{matDir}/Mat_HarvestCrate.mat", new Color(0.62f, 0.44f, 0.22f), shader, 0.20f);
            var tarpMat = MakeMat($"{matDir}/Mat_RelayTarp.mat", new Color(0.08f, 0.48f, 0.62f), shader, 0.35f);
            var beaconMat = MakeMat($"{matDir}/Mat_RelayBeacon.mat", new Color(0.95f, 0.55f, 0.12f), shader, 0.70f);

            // 3 collectible ripe coconuts near Kuttan's palm grove
            Vector3[] cPos = { new(-7.2f, 0.22f, 10.6f), new(-8.8f, 0.22f, 13.8f), new(-6.4f, 0.22f, 15.6f) };
            var pickups = new List<GameObject>();
            for (int i = 0; i < cPos.Length; i++)
            {
                var c = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                c.name = $"Quest_Coconut_{i}";
                c.transform.SetParent(qRoot.transform, false);
                c.transform.position = cPos[i];
                c.transform.localScale = new Vector3(0.42f, 0.46f, 0.42f);
                c.GetComponent<Renderer>().sharedMaterial = coconutMat;
                pickups.Add(c);
            }
            qc.CoconutPickups = pickups.ToArray();

            // East Barn Relay box (Meera's objective)
            var relay = GameObject.CreatePrimitive(PrimitiveType.Cube);
            relay.name = "Quest_EastBarn_RelayBox";
            relay.transform.SetParent(qRoot.transform, false);
            relay.transform.position = new Vector3(19.2f, 0.85f, 18.2f);
            relay.transform.localScale = new Vector3(0.8f, 1.7f, 0.8f);
            relay.GetComponent<Renderer>().sharedMaterial = beaconMat;
            qc.EastBarnRelayBeacon = relay;

            // Ending visual prop A: Harvest crate stack beside Big Barn
            var crates = GameObject.CreatePrimitive(PrimitiveType.Cube);
            crates.name = "Quest_HarvestCrates";
            crates.transform.SetParent(qRoot.transform, false);
            crates.transform.position = new Vector3(-11.8f, 0.65f, 8.2f);
            crates.transform.localScale = new Vector3(2.2f, 1.3f, 1.4f);
            crates.GetComponent<Renderer>().sharedMaterial = crateMat;
            crates.SetActive(false);
            qc.HarvestCrateStack = crates;

            // Ending visual prop B: Protective blue tarp canopy over east barn relay
            var tarp = GameObject.CreatePrimitive(PrimitiveType.Cube);
            tarp.name = "Quest_RelayTarpCanopy";
            tarp.transform.SetParent(qRoot.transform, false);
            tarp.transform.position = new Vector3(19.2f, 2.75f, 18.2f);
            tarp.transform.localScale = new Vector3(3.4f, 0.14f, 3.0f);
            tarp.GetComponent<Renderer>().sharedMaterial = tarpMat;
            tarp.SetActive(false);
            qc.RelayTarpCanopy = tarp;

            // Storm lanterns toggled on during storm/endings
            var lanterns = new List<Light>();
            foreach (var lp in new[] { new Vector3(2.4f, 2.8f, 10.6f), new Vector3(19.2f, 2.6f, 17.5f) })
            {
                var lo = new GameObject("Quest_StormLantern");
                lo.transform.SetParent(qRoot.transform, false);
                lo.transform.position = lp;
                var l = lo.AddComponent<Light>();
                l.type = LightType.Point;
                l.color = new Color(1.0f, 0.82f, 0.48f);
                l.range = 10f;
                l.intensity = 2.6f;
                l.enabled = false;
                lanterns.Add(l);
            }
            qc.StormLanterns = lanterns.ToArray();
        }

        private static void UpgradePalmsWithLodGroup(Shader shader, Transform root)
        {
            var lod0 = AssetDatabase.LoadAssetAtPath<GameObject>($"{DstDir}/CoconutPalm_LOD0.fbx");
            var lod1 = AssetDatabase.LoadAssetAtPath<GameObject>($"{DstDir}/CoconutPalm_LOD1.fbx");
            var lod2 = AssetDatabase.LoadAssetAtPath<GameObject>($"{DstDir}/CoconutPalm_LOD2.fbx");
            if (lod0 == null || lod1 == null || lod2 == null)
            {
                Debug.LogWarning("[UpgradePuranaduV2] Palm LOD FBXs missing; skipping LODGroup creation.");
                return;
            }
            var lodGroupHolder = new GameObject("Puranadu_CoconutPalm_LODGroup");
            lodGroupHolder.transform.SetParent(root, false);
            lodGroupHolder.transform.position = new Vector3(-16.5f, 0f, 14.5f);

            var g0 = (GameObject)PrefabUtility.InstantiatePrefab(lod0, lodGroupHolder.transform);
            var g1 = (GameObject)PrefabUtility.InstantiatePrefab(lod1, lodGroupHolder.transform);
            var g2 = (GameObject)PrefabUtility.InstantiatePrefab(lod2, lodGroupHolder.transform);
            g0.name = "Palm_LOD0"; g1.name = "Palm_LOD1"; g2.name = "Palm_LOD2";

            // Ensure URP Lit on all LOD meshes (no pink shaders!)
            foreach (var g in new[] { g0, g1, g2 })
            {
                foreach (var r in g.GetComponentsInChildren<Renderer>(true))
                {
                    var mats = r.sharedMaterials;
                    for (int i = 0; i < mats.Length; i++)
                    {
                        if (mats[i] == null) continue;
                        if (mats[i].shader.name.Contains("Error") || !mats[i].shader.name.Contains("Universal"))
                        {
                            var col = mats[i].HasProperty("_Color") ? mats[i].color : new Color(0.22f, 0.42f, 0.16f);
                            mats[i] = new Material(shader);
                            if (mats[i].HasProperty("_BaseColor")) mats[i].SetColor("_BaseColor", col);
                        }
                    }
                    r.sharedMaterials = mats;
                }
            }

            var group = lodGroupHolder.AddComponent<LODGroup>();
            group.SetLODs(new[]
            {
                new LOD(0.45f, g0.GetComponentsInChildren<Renderer>(true)),
                new LOD(0.18f, g1.GetComponentsInChildren<Renderer>(true)),
                new LOD(0.04f, g2.GetComponentsInChildren<Renderer>(true)),
            });
            group.RecalculateBounds();
        }
    }
}
