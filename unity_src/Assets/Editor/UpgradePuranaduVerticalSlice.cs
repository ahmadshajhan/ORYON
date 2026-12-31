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
        private const string CastDir = "Assets/ThirdParty/OryonCast";
        private const string PrefabDir = "Assets/Prefabs/OryonCast";
        private const string AnimDir = "Assets/Animations/OryonCast";
        private const string SrcCast = @"C:\Assistant\blender\work\oryon_vroid_cast\exports";
        private const string SrcPalms = @"C:\Assistant\blender\work\puranadu\palms";
        private const string ShotDir = @"C:\OryonScratch\oryon_qa";

        private static readonly (string fbxStem, string displayName, float height, string role, string lang)[] CastSpec =
        {
            ("Oryon_Hero",     "ORYON Hero",  1.76f, "Lead Explorer",                "en-IN"),
            ("Oryon_TechLead", "Leela",       1.66f, "Bilingual Village Host",       "ml-IN"),
            ("Oryon_Bot",      "ORYON Robot", 0.80f, "Autonomous Companion Bot",     "en-IN"),
            ("Oryon_Kai",      "Kai",         1.44f, "Scout Apprentice",             "en-IN"),
            ("Oryon_Maya",     "Maya",        1.38f, "Botany & Village Runner",      "ml-IN"),
            ("Oryon_Nyx",      "Nyx",         1.62f, "Comms & Audio Hacker",         "en-IN"),
            ("Oryon_Titan",    "Titan",       1.94f, "Heavy Guard & Mechanic",       "en-IN"),
            ("Oryon_Shadow",   "Shadow",      1.90f, "Night Watch Warden",           "en-IN"),
            ("Oryon_Sage",     "Kuttan",      1.84f, "Kerala Farm & Storm Elder",    "ml-IN"),
            ("Oryon_Nova",     "Meera",       1.72f, "Relay & Coastal Engineer",     "en-IN"),
        };

        [MenuItem("ORYON/Upgrade Puranadu Vertical Slice (ORYON 10-Char Cast + Quest + LipSync)")]
        public static void Run()
        {
            CopyAssetsIntoUnity();
            ConfigureImporters();
            var shader = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");

            // Build reusable URP prefabs for ALL 10 original concept characters!
            BuildAllCastPrefabs(shader);

            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            if (!scene.IsValid())
                throw new InvalidOperationException($"Failed to open {ScenePath}");

            // Remove previous upgrade root for idempotent rebuilds
            var oldRoot = GameObject.Find("Puranadu_V2_VerticalSlice");
            if (oldRoot != null) UnityEngine.Object.DestroyImmediate(oldRoot);
            var root = new GameObject("Puranadu_V2_VerticalSlice");

            // VRoid models face -Z at yaw=0 in Unity (matches Blender +Y forward!), so small yaw faces courtyard camera!
            var kuttan = InstantiateCastMember(
                "Oryon_Sage", "Puranadu_Kuttan", "puranadu_farmer", "Kuttan",
                "Kerala Farm & Coconut Caretaker", "ml-IN",
                new Vector3(-5.2f, 0f, 12.6f), -35f, 1.80f, root.transform);
            var leela = InstantiateCastMember(
                "Oryon_TechLead", "Puranadu_Leela", "leela", "Leela",
                "Bilingual Village Host", "ml-IN",
                new Vector3(3.6f, 0f, 11.8f), 35f, 1.66f, root.transform);
            var meera = InstantiateCastMember(
                "Oryon_Nova", "Puranadu_Meera", "bridge_engineer", "Meera",
                "Relay & Barn Engineer", "en-IN",
                new Vector3(17.8f, 0f, 17.5f), 60f, 1.70f, root.transform);
            var hero = InstantiateCastMember(
                "Oryon_Hero", "ORYON_Hero_V2", "hero", "ORYON Hero",
                "Lead Explorer", "en-IN",
                new Vector3(-0.6f, 0f, 10.6f), 0f, 1.76f, root.transform);
            var bot = InstantiateCastMember(
                "Oryon_Bot", "ORYON_Bot_V2", "robot", "ORYON Robot",
                "Autonomous Companion Bot", "en-IN",
                new Vector3(0.95f, 0f, 10.3f), -165f, 0.80f, root.transform);

            BuildQuestSystem(root.transform, shader);
            UpgradePalmsWithLodGroup(shader, root.transform);

            var sys = GameObject.Find("ORYON_System");
            if (sys != null)
            {
                if (sys.GetComponent<OryonBackendBridge>() == null) sys.AddComponent<OryonBackendBridge>();
                if (sys.GetComponent<OryonLocalJepaBrain>() == null) sys.AddComponent<OryonLocalJepaBrain>();
            }

            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            AssetDatabase.SaveAssets();
            Debug.Log($"[UpgradePuranaduV2] Complete! Kuttan={kuttan != null} Leela={leela != null} Meera={meera != null} Hero={hero != null} Bot={bot != null}");
        }

        [MenuItem("ORYON/Capture Puranadu Cast Screenshots")]
        public static void CaptureScreenshots()
        {
            Directory.CreateDirectory(ShotDir);
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            if (!scene.IsValid()) throw new InvalidOperationException($"Failed to open {ScenePath}");

            void Snap(string fileName, Vector3 camPos, Vector3 lookAt, float fov = 38f, int w = 1024, int h = 768, string? openJawTarget = null)
            {
                SkinnedMeshRenderer? jawSmr = null;
                Mesh? bakedTmp = null;
                GameObject? bakedPreview = null;
                int jawIdx = -1, aaIdx = -1;
                if (!string.IsNullOrEmpty(openJawTarget))
                {
                    var tgt = GameObject.Find(openJawTarget);
                    if (tgt != null)
                    {
                        jawSmr = tgt.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                            .FirstOrDefault(s => s.sharedMesh != null && s.sharedMesh.blendShapeCount > 0);
                        if (jawSmr != null && jawSmr.sharedMesh != null)
                        {
                            var sm = jawSmr.sharedMesh;
                            aaIdx = sm.GetBlendShapeIndex("viseme_aa");
                            jawIdx = sm.GetBlendShapeIndex("jawOpen");
                            float maxAA = 0f;
                            if (aaIdx >= 0)
                            {
                                var dv = new Vector3[sm.vertexCount];
                                sm.GetBlendShapeFrameVertices(aaIdx, 0, dv, null, null);
                                for (int i = 0; i < dv.Length; i++) maxAA = Mathf.Max(maxAA, dv[i].magnitude);
                                jawSmr.SetBlendShapeWeight(aaIdx, 100f);
                            }
                            if (jawIdx >= 0) jawSmr.SetBlendShapeWeight(jawIdx, 0f);
                            // BakeMesh evaluates the exact runtime blendshape deformation for static EditMode batchmode capture
                            bakedTmp = new Mesh();
                            jawSmr.BakeMesh(bakedTmp);
                            bakedPreview = new GameObject("_BakedMouthPreview");
                            bakedPreview.transform.SetPositionAndRotation(jawSmr.transform.position, jawSmr.transform.rotation);
                            bakedPreview.transform.localScale = Vector3.one;
                            bakedPreview.AddComponent<MeshFilter>().sharedMesh = bakedTmp;
                            bakedPreview.AddComponent<MeshRenderer>().sharedMaterials = jawSmr.sharedMaterials;
                            jawSmr.enabled = false;
                            Debug.Log($"[SHOT_CHECK] {openJawTarget} bs={sm.blendShapeCount} jawIdx={jawIdx} aaIdx={aaIdx} aaMaxDelta={maxAA:F4} weight={jawSmr.GetBlendShapeWeight(aaIdx):F1}");
                        }
                    }
                }

                var camGo = new GameObject("_TempShotCam");
                var cam = camGo.AddComponent<Camera>();
                cam.transform.position = camPos;
                cam.transform.LookAt(lookAt);
                cam.fieldOfView = fov;
                cam.nearClipPlane = 0.05f;
                cam.farClipPlane = 200f;
                cam.clearFlags = CameraClearFlags.Skybox;

                var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32);
                cam.targetTexture = rt;
                cam.Render();
                RenderTexture.active = rt;
                var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                tex.Apply();
                RenderTexture.active = null;
                cam.targetTexture = null;
                File.WriteAllBytes(Path.Combine(ShotDir, fileName), tex.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(tex);
                UnityEngine.Object.DestroyImmediate(rt);
                UnityEngine.Object.DestroyImmediate(camGo);

                if (jawSmr != null)
                {
                    jawSmr.enabled = true;
                    if (jawIdx >= 0) jawSmr.SetBlendShapeWeight(jawIdx, 0f);
                    if (aaIdx >= 0) jawSmr.SetBlendShapeWeight(aaIdx, 0f);
                }
                if (bakedPreview != null) UnityEngine.Object.DestroyImmediate(bakedPreview);
                if (bakedTmp != null) UnityEngine.Object.DestroyImmediate(bakedTmp);
            }

            // Overview of courtyard with Hero, Bot, Kuttan (Sage), Leela (TechLead)
            Snap("unity_cast_overview.png", new Vector3(-1.2f, 2.5f, 3.8f), new Vector3(-0.2f, 1.05f, 11.2f), 44f, 1280, 720);
            // VRoid characters face -transform.forward at yaw=0 -> place camera on -transform.forward!
            var hero = GameObject.Find("ORYON_Hero_V2");
            if (hero != null)
            {
                Vector3 fwd = -hero.transform.forward;
                Vector3 face = hero.transform.position + Vector3.up * 1.54f;
                Snap("unity_hero_speaking.png", face + fwd * 0.72f, face, 32f, 640, 640, "ORYON_Hero_V2");
                Snap("unity_hero_relaxed.png", hero.transform.position + Vector3.up * 0.96f + fwd * 2.2f, hero.transform.position + Vector3.up * 0.92f, 40f, 640, 800);
            }
            var leela = GameObject.Find("Puranadu_Leela");
            if (leela != null)
            {
                Vector3 fwd = -leela.transform.forward;
                Vector3 face = leela.transform.position + Vector3.up * 1.44f;
                Snap("unity_leela_speaking.png", face + fwd * 0.72f, face, 32f, 640, 640, "Puranadu_Leela");
            }
            Snap("unity_bot_closeup.png", new Vector3(0.85f, 0.72f, 9.35f), new Vector3(0.95f, 0.56f, 10.3f), 34f, 640, 640);
            var kuttan = GameObject.Find("Puranadu_Kuttan");
            if (kuttan != null)
            {
                Vector3 fwd = -kuttan.transform.forward;
                Vector3 face = kuttan.transform.position + Vector3.up * 1.52f;
                Snap("unity_sage_speaking.png", face + fwd * 0.78f, face, 32f, 640, 640, "Puranadu_Kuttan");
            }
            Debug.Log($"[UpgradePuranaduV2] Captured Unity screenshots to {ShotDir}");
        }

        [MenuItem("ORYON/Capture Real WAV-Driven LipSync Video Frames")]
        public static void CaptureLipSyncDemoFrames()
        {
            Directory.CreateDirectory(ShotDir);
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            if (!scene.IsValid()) throw new InvalidOperationException($"Failed to open {ScenePath}");

            var targets = new (string tag, string goName, float faceY, float camDist)[]
            {
                ("leela",  "Puranadu_Leela",  1.44f, 0.72f),
                ("hero",   "ORYON_Hero_V2",   1.54f, 0.72f),
                ("kuttan", "Puranadu_Kuttan", 1.52f, 0.78f),
            };

            const float dt = 1f / 24f;
            foreach (var (tag, goName, faceY, camDist) in targets)
            {
                string csvPath = Path.Combine(ShotDir, $"_viseme_{tag}.csv");
                if (!File.Exists(csvPath))
                {
                    Debug.LogWarning($"[LipSyncDemo] Missing {csvPath}, skipping {tag}");
                    continue;
                }
                var go = GameObject.Find(goName);
                if (go == null) { Debug.LogWarning($"[LipSyncDemo] Missing {goName}"); continue; }
                var lip = go.GetComponent<OryonFacialLipSync>();
                if (lip == null) lip = go.AddComponent<OryonFacialLipSync>();
                lip.ResolveBindings();
                var smr = lip.FaceRenderer;
                if (smr == null || smr.sharedMesh == null) { Debug.LogWarning($"[LipSyncDemo] Missing FaceRenderer on {goName}"); continue; }

                string frameDir = Path.Combine(ShotDir, $"frames_{tag}");
                if (Directory.Exists(frameDir)) Directory.Delete(frameDir, true);
                Directory.CreateDirectory(frameDir);

                Vector3 fwd = -go.transform.forward;
                Vector3 face = go.transform.position + Vector3.up * faceY;
                var camGo = new GameObject("_LipSyncCam");
                var cam = camGo.AddComponent<Camera>();
                cam.transform.position = face + fwd * camDist;
                cam.transform.LookAt(face);
                cam.fieldOfView = 32f;
                cam.nearClipPlane = 0.05f;
                cam.farClipPlane = 200f;
                cam.clearFlags = CameraClearFlags.Skybox;

                var rt = new RenderTexture(512, 512, 24, RenderTextureFormat.ARGB32);
                cam.targetTexture = rt;
                var tex = new Texture2D(512, 512, TextureFormat.RGB24, false);

                var lines = File.ReadAllLines(csvPath);
                float maxJaw = 0f, endJaw = 0f;
                int rendered = 0;
                for (int li = 1; li < lines.Length; li++)
                {
                    var parts = lines[li].Split(',');
                    if (parts.Length < 5) continue;
                    float rms = float.Parse(parts[1], System.Globalization.CultureInfo.InvariantCulture);
                    float fLow = float.Parse(parts[2], System.Globalization.CultureInfo.InvariantCulture);
                    float fMid = float.Parse(parts[3], System.Globalization.CultureInfo.InvariantCulture);
                    float fHigh = float.Parse(parts[4], System.Globalization.CultureInfo.InvariantCulture);

                    lip.ApplyVowelSample(rms, fLow, fMid, fHigh, dt);
                    maxJaw = Mathf.Max(maxJaw, lip.CurrentJawOpen);
                    endJaw = lip.CurrentJawOpen;

                    // Bake deformed morph vertices for exact static EditMode batch rendering
                    var baked = new Mesh();
                    smr.BakeMesh(baked);
                    var preview = new GameObject("_LipBakedFrame");
                    preview.transform.SetPositionAndRotation(smr.transform.position, smr.transform.rotation);
                    preview.transform.localScale = Vector3.one;
                    preview.AddComponent<MeshFilter>().sharedMesh = baked;
                    preview.AddComponent<MeshRenderer>().sharedMaterials = smr.sharedMaterials;
                    smr.enabled = false;

                    cam.Render();
                    RenderTexture.active = rt;
                    tex.ReadPixels(new Rect(0, 0, 512, 512), 0, 0);
                    tex.Apply();
                    RenderTexture.active = null;
                    File.WriteAllBytes(Path.Combine(frameDir, $"f_{rendered:D4}.png"), tex.EncodeToPNG());
                    rendered++;

                    smr.enabled = true;
                    UnityEngine.Object.DestroyImmediate(preview);
                    UnityEngine.Object.DestroyImmediate(baked);
                }

                lip.StopAndCloseImmediately();
                cam.targetTexture = null;
                UnityEngine.Object.DestroyImmediate(tex);
                UnityEngine.Object.DestroyImmediate(rt);
                UnityEngine.Object.DestroyImmediate(camGo);
                Debug.Log($"[LipSyncDemo] {tag} ({goName}): frames={rendered} maxJaw={maxJaw:F1} endSilenceJaw={endJaw:F2}");
            }
        }

        private static void CopyAssetsIntoUnity()
        {
            Directory.CreateDirectory(DstDir);
            Directory.CreateDirectory(CastDir);
            Directory.CreateDirectory(PrefabDir);
            Directory.CreateDirectory(AnimDir);
            foreach (var c in CastSpec)
            {
                var src = Path.Combine(SrcCast, $"{c.fbxStem}.fbx");
                if (File.Exists(src))
                    File.Copy(src, Path.Combine(CastDir, $"{c.fbxStem}.fbx"), true);
                else
                    Debug.LogWarning($"[UpgradePuranaduV2] Missing cast FBX: {src}");

                // Copy ALL customized VRoid PNG textures explicitly for guaranteed URP _BaseMap binding!
                var srcTexDir = Path.Combine(SrcCast, "textures", c.fbxStem);
                if (Directory.Exists(srcTexDir))
                {
                    var dstTexDir = Path.Combine(CastDir, "Textures", c.fbxStem);
                    Directory.CreateDirectory(dstTexDir);
                    foreach (var png in Directory.GetFiles(srcTexDir, "*.png"))
                        File.Copy(png, Path.Combine(dstTexDir, Path.GetFileName(png)), true);
                }
            }
            foreach (var name in new[] { "CoconutPalm_LOD0.fbx", "CoconutPalm_LOD1.fbx", "CoconutPalm_LOD2.fbx" })
            {
                var src = Path.Combine(SrcPalms, name);
                if (File.Exists(src))
                    File.Copy(src, Path.Combine(DstDir, name), true);
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        }

        private static void ConfigureImporters()
        {
            foreach (var c in CastSpec)
            {
                string path = $"{CastDir}/{c.fbxStem}.fbx";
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

                string texOut = $"{CastDir}/Textures/{c.fbxStem}";
                Directory.CreateDirectory(texOut);
                try { imp.ExtractTextures(texOut); }
                catch (Exception ex) { Debug.Log($"[UpgradePuranaduV2] No embedded textures extracted for {c.fbxStem}: {ex.Message}"); }

                var clips = imp.defaultClipAnimations;
                if (clips != null && clips.Length > 0)
                {
                    foreach (var clip in clips)
                    {
                        string low = clip.name.ToLowerInvariant();
                        clip.loopTime = (low.Contains("idle") || low.Contains("walk") || low.Contains("run") ||
                                         low.Contains("talk") || low.Contains("work")) && !low.Contains("wave");
                        clip.lockRootRotation = true;
                        clip.lockRootHeightY = true;
                    }
                    imp.clipAnimations = clips;
                    imp.SaveAndReimport();
                }
            }
            foreach (var name in new[] { "CoconutPalm_LOD0.fbx", "CoconutPalm_LOD1.fbx", "CoconutPalm_LOD2.fbx" })
            {
                var imp = AssetImporter.GetAtPath($"{DstDir}/{name}") as ModelImporter;
                if (imp == null) continue;
                imp.importAnimation = false;
                imp.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                imp.SaveAndReimport();
            }
            AssetDatabase.Refresh(ImportAssetOptions.ForceUpdate);
        }

        private static AnimatorController BuildAnimatorController(string charStem, string fbxPath)
        {
            string ctrlPath = $"{AnimDir}/{charStem}.controller";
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
                        return ln == kw || ln.EndsWith("_" + kw) || ln.EndsWith("|" + kw);
                    });
                    if (exact != null) return exact;
                }
                foreach (var kw in kws)
                {
                    var hit = allClips.FirstOrDefault(c => c.name.ToLowerInvariant().Contains(kw));
                    if (hit != null) return hit;
                }
                return allClips.FirstOrDefault();
            }

            var sm = ctrl.layers[0].stateMachine;
            var sIdle = sm.AddState("Idle", new Vector3(240, 0)); sIdle.motion = Pick("idle");
            sm.defaultState = sIdle;
            var sWalk = sm.AddState("Walk", new Vector3(500, -60)); sWalk.motion = Pick("walk");
            var sRun = sm.AddState("Run", new Vector3(740, -60));   sRun.motion = Pick("run");
            var sTalk = sm.AddState("Talk", new Vector3(240, 120)); sTalk.motion = Pick("talk", "idle");
            var sWave = sm.AddState("Wave", new Vector3(500, 120)); sWave.motion = Pick("wave", "talk", "idle");
            var sWork = sm.AddState("Work", new Vector3(500, 220)); sWork.motion = Pick("work", "talk", "idle");

            var t = sIdle.AddTransition(sWalk); t.hasExitTime = false; t.duration = 0.22f; t.AddCondition(AnimatorConditionMode.Greater, 0.12f, "Speed");
            t = sWalk.AddTransition(sIdle);     t.hasExitTime = false; t.duration = 0.22f; t.AddCondition(AnimatorConditionMode.Less, 0.10f, "Speed");
            t = sWalk.AddTransition(sRun);      t.hasExitTime = false; t.duration = 0.18f; t.AddCondition(AnimatorConditionMode.Greater, 2.3f, "Speed");
            t = sRun.AddTransition(sWalk);      t.hasExitTime = false; t.duration = 0.20f; t.AddCondition(AnimatorConditionMode.Less, 2.1f, "Speed");
            t = sIdle.AddTransition(sTalk);     t.hasExitTime = false; t.duration = 0.20f; t.AddCondition(AnimatorConditionMode.If, 0, "IsTalking");
            t = sTalk.AddTransition(sIdle);     t.hasExitTime = false; t.duration = 0.25f; t.AddCondition(AnimatorConditionMode.IfNot, 0, "IsTalking");

            t = sm.AddAnyStateTransition(sWave); t.hasExitTime = false; t.duration = 0.18f; t.AddCondition(AnimatorConditionMode.If, 0, "Wave");
            t = sWave.AddTransition(sIdle);      t.hasExitTime = true; t.exitTime = 0.90f; t.duration = 0.24f;
            t = sm.AddAnyStateTransition(sWork); t.hasExitTime = false; t.duration = 0.20f; t.AddCondition(AnimatorConditionMode.If, 0, "Work");
            t = sWork.AddTransition(sIdle);      t.hasExitTime = true; t.exitTime = 0.90f; t.duration = 0.24f;

            EditorUtility.SetDirty(ctrl);
            return ctrl;
        }

        private static void ConvertMaterialsToUrp(GameObject go, string fbxStem, Shader shader)
        {
            var matDir = $"{CastDir}/Materials/{fbxStem}";
            Directory.CreateDirectory(matDir);

            // Load every exported custom PNG texture for this character keyed by normalized stem!
            var texMap = new Dictionary<string, Texture2D>(StringComparer.OrdinalIgnoreCase);
            string texDir = $"{CastDir}/Textures/{fbxStem}";
            if (Directory.Exists(texDir))
            {
                foreach (var p in Directory.GetFiles(texDir, "*.png", SearchOption.AllDirectories))
                {
                    var norm = p.Replace('\\', '/');
                    var t = AssetDatabase.LoadAssetAtPath<Texture2D>(norm);
                    if (t != null)
                        texMap[Path.GetFileNameWithoutExtension(norm)] = t;
                }
            }

            Texture2D? MatchTex(string matName)
            {
                if (texMap.TryGetValue(matName, out var exact)) return exact;
                // Match VRoid convention: F00_000_00_EyeIris_00_EYE -> F00_000_00_EyeIris_00
                string low = matName.ToLowerInvariant();
                Texture2D? best = null;
                int bestLen = 0;
                foreach (var kv in texMap)
                {
                    string kl = kv.Key.ToLowerInvariant();
                    if ((low.Contains(kl) || kl.Contains(low)) && kl.Length > bestLen)
                    {
                        best = kv.Value;
                        bestLen = kl.Length;
                    }
                }
                if (best != null) return best;
                // Fallback semantic slot match
                foreach (var slot in new[] { "eyeiris", "eyehighlight", "eyeextra", "eyewhite", "facebrow", "faceeyelash", "faceeyeline", "facemouth", "face_00", "hairback", "hair_00_01", "hair_00_02", "hair_00_03", "hair_00", "tops", "bottoms", "shoes", "body_00" })
                {
                    if (low.Contains(slot))
                    {
                        var hit = texMap.FirstOrDefault(kv => kv.Key.ToLowerInvariant().Contains(slot));
                        if (hit.Value != null) return hit.Value;
                    }
                }
                return null;
            }

            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                {
                    var src = mats[i];
                    if (src == null) continue;
                    Color matCol = src.HasProperty("_BaseColor") ? src.GetColor("_BaseColor") : (src.HasProperty("_Color") ? src.color : Color.gray);
                    Texture? srcTex = src.HasProperty("_BaseMap") ? src.GetTexture("_BaseMap") : (src.HasProperty("_MainTex") ? src.GetTexture("_MainTex") : null);
                    string safeName = string.Join("_", src.name.Split(Path.GetInvalidFileNameChars()));
                    string low = safeName.ToLowerInvariant();
                    string mp = $"{matDir}/{safeName}.mat";
                    var urpMat = AssetDatabase.LoadAssetAtPath<Material>(mp);
                    if (urpMat == null)
                    {
                        urpMat = new Material(shader);
                        AssetDatabase.CreateAsset(urpMat, mp);
                    }
                    urpMat.shader = shader;

                    var matched = MatchTex(safeName) ?? (srcTex as Texture2D);
                    bool isEyeIris = low.Contains("eyeiris") || low.Contains("_eyes") || low.EndsWith("eyes");
                    bool isCutout = low.Contains("facebrow") || low.Contains("faceeyelash") || low.Contains("faceeyeline") ||
                                    low.Contains("eyehighlight") || low.Contains("eyeextra") || low.Contains("hair");

                    if (matched != null)
                    {
                        if (urpMat.HasProperty("_BaseMap")) urpMat.SetTexture("_BaseMap", matched);
                        if (urpMat.HasProperty("_MainTex")) urpMat.SetTexture("_MainTex", matched);
                        if (urpMat.HasProperty("_BaseColor")) urpMat.SetColor("_BaseColor", Color.white);
                        if (urpMat.HasProperty("_Color")) urpMat.color = Color.white;
                    }
                    else
                    {
                        if (urpMat.HasProperty("_BaseColor")) urpMat.SetColor("_BaseColor", matCol);
                        if (urpMat.HasProperty("_Color")) urpMat.color = matCol;
                    }

                    // Razor-sharp alpha cutout for VRoid eyebrows, eyelashes, catchlights & hair strands (no black quads!)
                    if (isCutout && matched != null)
                    {
                        urpMat.SetFloat("_AlphaClip", 1f);
                        urpMat.SetFloat("_Cutoff", low.Contains("hair") ? 0.28f : 0.36f);
                        urpMat.EnableKeyword("_ALPHATEST_ON");
                        urpMat.renderQueue = (int)UnityEngine.Rendering.RenderQueue.AlphaTest;
                        if (low.Contains("hair") && urpMat.HasProperty("_Cull"))
                            urpMat.SetFloat("_Cull", 0f); // Double-sided lush anime hair!
                    }
                    else
                    {
                        urpMat.SetFloat("_AlphaClip", 0f);
                        urpMat.DisableKeyword("_ALPHATEST_ON");
                    }

                    float smooth = isEyeIris ? 0.85f :
                        low.Contains("visor") ? 0.94f :
                        low.Contains("bot_white") ? 0.80f :
                        low.Contains("staffgold") || low.Contains("armorsteel") ? 0.82f :
                        low.Contains("hair") ? 0.38f :
                        low.Contains("skin") || low.Contains("face") ? 0.16f : 0.22f;
                    if (urpMat.HasProperty("_Smoothness")) urpMat.SetFloat("_Smoothness", smooth);
                    if (urpMat.HasProperty("_Metallic"))
                        urpMat.SetFloat("_Metallic", (low.Contains("staffgold") || low.Contains("armorsteel")) ? 0.88f : (low.Contains("bot_dark") ? 0.42f : 0.0f));

                    if (isEyeIris && matched != null && urpMat.HasProperty("_EmissionColor"))
                    {
                        urpMat.SetTexture("_EmissionMap", matched);
                        urpMat.SetColor("_EmissionColor", Color.white * 0.22f);
                        urpMat.EnableKeyword("_EMISSION");
                        urpMat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                    }
                    else if ((low.Contains("bot_cyan") || low.Contains("stafforb") || low.Contains("hpglow") ||
                              low.Contains("hoodtrim") || low.Contains("earring") || low.Contains("armorred")) &&
                             urpMat.HasProperty("_EmissionColor"))
                    {
                        urpMat.SetColor("_EmissionColor", matCol * 2.5f);
                        urpMat.EnableKeyword("_EMISSION");
                        urpMat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
                    }
                    mats[i] = urpMat;
                    EditorUtility.SetDirty(urpMat);
                }
                r.sharedMaterials = mats;
            }
        }

        private static void BuildAllCastPrefabs(Shader shader)
        {
            foreach (var c in CastSpec)
            {
                string fbxPath = $"{CastDir}/{c.fbxStem}.fbx";
                var model = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
                if (model == null)
                {
                    Debug.LogError($"[UpgradePuranaduV2] Could not load {fbxPath}");
                    continue;
                }
                var go = (GameObject)PrefabUtility.InstantiatePrefab(model);
                go.name = c.fbxStem;
                ConvertMaterialsToUrp(go, c.fbxStem, shader);

                // Normalize height & ground cleanly at Y=0 inside prefab!
                var renderers = go.GetComponentsInChildren<Renderer>(true);
                if (renderers.Length > 0)
                {
                    var b = renderers[0].bounds;
                    for (int i = 1; i < renderers.Length; i++) b.Encapsulate(renderers[i].bounds);
                    if (b.size.y > 0.1f && Mathf.Abs(b.size.y - c.height) > 0.04f)
                    {
                        go.transform.localScale *= c.height / b.size.y;
                        b = renderers[0].bounds;
                        for (int i = 1; i < renderers.Length; i++) b.Encapsulate(renderers[i].bounds);
                    }
                    go.transform.position = new Vector3(0f, -b.min.y, 0f);
                }

                var ctrl = BuildAnimatorController(c.fbxStem, fbxPath);
                var anim = go.GetComponentInChildren<Animator>();
                if (anim == null) anim = go.AddComponent<Animator>();
                anim.runtimeAnimatorController = ctrl;
                anim.applyRootMotion = false;

                var srcAudio = go.GetComponent<AudioSource>();
                if (srcAudio == null) srcAudio = go.AddComponent<AudioSource>();
                srcAudio.spatialBlend = 0.7f;
                srcAudio.minDistance = 4f;
                srcAudio.maxDistance = 36f;
                srcAudio.playOnAwake = false;

                var lip = go.GetComponent<OryonFacialLipSync>();
                if (lip == null) lip = go.AddComponent<OryonFacialLipSync>();
                lip.VoiceSource = srcAudio;
                lip.ResolveBindings();

                if (go.GetComponent<OryonCharacterAnimator>() == null)
                    go.AddComponent<OryonCharacterAnimator>();

                var capsule = go.GetComponent<CapsuleCollider>();
                if (capsule == null) capsule = go.AddComponent<CapsuleCollider>();
                capsule.radius = c.fbxStem == "Oryon_Bot" ? 0.22f : 0.28f;
                capsule.height = c.height;
                capsule.center = new Vector3(0f, c.height * 0.5f, 0f);

                PrefabUtility.SaveAsPrefabAsset(go, $"{PrefabDir}/{c.fbxStem}.prefab");
                UnityEngine.Object.DestroyImmediate(go);
            }
        }

        private static GameObject? InstantiateCastMember(
            string fbxStem, string sceneObjName, string agentId, string displayName, string role, string lang,
            Vector3 pos, float yaw, float targetHeight, Transform parent)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{PrefabDir}/{fbxStem}.prefab");
            if (prefab == null)
            {
                Debug.LogError($"[UpgradePuranaduV2] Missing prefab for {fbxStem}");
                return null;
            }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, parent);
            go.name = sceneObjName;
            go.transform.position = pos;
            go.transform.rotation = Quaternion.Euler(0f, yaw, 0f);

            var renderers = go.GetComponentsInChildren<Renderer>(true);
            if (renderers.Length > 0)
            {
                var b = renderers[0].bounds;
                for (int i = 1; i < renderers.Length; i++) b.Encapsulate(renderers[i].bounds);
                if (b.size.y > 0.1f && Mathf.Abs(b.size.y - targetHeight) > 0.04f)
                {
                    go.transform.localScale *= targetHeight / b.size.y;
                    b = renderers[0].bounds;
                    for (int i = 1; i < renderers.Length; i++) b.Encapsulate(renderers[i].bounds);
                }
                go.transform.position = new Vector3(pos.x, pos.y - b.min.y, pos.z);
            }

            var vis = go.GetComponent<JepaAgentVisual>();
            if (vis == null) vis = go.AddComponent<JepaAgentVisual>();
            vis.AgentId = agentId;
            vis.DisplayName = displayName;
            vis.Role = role;
            vis.DefaultLang = lang;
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

            var relay = GameObject.CreatePrimitive(PrimitiveType.Cube);
            relay.name = "Quest_EastBarn_RelayBox";
            relay.transform.SetParent(qRoot.transform, false);
            relay.transform.position = new Vector3(19.2f, 0.85f, 18.2f);
            relay.transform.localScale = new Vector3(0.8f, 1.7f, 0.8f);
            relay.GetComponent<Renderer>().sharedMaterial = beaconMat;
            qc.EastBarnRelayBeacon = relay;

            var crates = GameObject.CreatePrimitive(PrimitiveType.Cube);
            crates.name = "Quest_HarvestCrates";
            crates.transform.SetParent(qRoot.transform, false);
            crates.transform.position = new Vector3(-11.8f, 0.65f, 8.2f);
            crates.transform.localScale = new Vector3(2.2f, 1.3f, 1.4f);
            crates.GetComponent<Renderer>().sharedMaterial = crateMat;
            crates.SetActive(false);
            qc.HarvestCrateStack = crates;

            var tarp = GameObject.CreatePrimitive(PrimitiveType.Cube);
            tarp.name = "Quest_RelayTarpCanopy";
            tarp.transform.SetParent(qRoot.transform, false);
            tarp.transform.position = new Vector3(19.2f, 2.75f, 18.2f);
            tarp.transform.localScale = new Vector3(3.4f, 0.14f, 3.0f);
            tarp.GetComponent<Renderer>().sharedMaterial = tarpMat;
            tarp.SetActive(false);
            qc.RelayTarpCanopy = tarp;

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
