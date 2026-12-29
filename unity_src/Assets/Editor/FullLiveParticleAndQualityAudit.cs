#nullable enable
using System.IO;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Oryon.AI;
using Oryon.Vehicles;
using Oryon.World;

namespace Oryon.Editor
{
    /// <summary>
    /// Exhaustive White-Box Particle, Character Movement, Vehicle, Grounding & Shader QA Audit
    /// across ALL 16 compiled ORYON worlds (12 Earth + 4 Space).
    /// Also diagnoses Space_SolarSystem deck glare and Puranadu Palm_0 parent/rotation.
    /// </summary>
    public static class FullLiveParticleAndQualityAudit
    {
        public static void RunFull16WorldAudit()
        {
            string outPath = @"C:\OryonScratch\oryon_qa\full_16world_audit.txt";
            Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
            var sb = new StringBuilder();
            int totalPink = 0, totalNullMat = 0, totalMissingScripts = 0, totalMCol = 0;
            int totalParticles = 0, totalParticleIssues = 0;
            int totalCharacters = 0, totalCharIssues = 0;
            int totalVehicles = 0, totalVehicleIssues = 0;
            int totalTrisAll = 0;

            foreach (var s in EditorBuildSettings.scenes)
            {
                if (!s.enabled || !File.Exists(s.path)) continue;
                var sc = EditorSceneManager.OpenScene(s.path, OpenSceneMode.Single);
                string nm = sc.name;
                int pink = 0, nullMat = 0, miss = 0, mCol = 0, tris = 0;
                int psCount = 0, psIssue = 0;
                int charCount = 0, charIssue = 0;
                int carCount = 0, carIssue = 0;

                foreach (var go in Object.FindObjectsByType<GameObject>())
                    miss += GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go);

                foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Exclude))
                {
                    if (r is ParticleSystemRenderer) continue;
                    var mf = r.GetComponent<MeshFilter>();
                    if (mf != null && mf.sharedMesh != null) tris += mf.sharedMesh.triangles.Length / 3;
                    var mats = r.sharedMaterials;
                    if (mats == null || mats.Length == 0) { nullMat++; continue; }
                    foreach (var m in mats)
                    {
                        if (m == null) { nullMat++; continue; }
                        if (m.shader == null || m.shader.name.Contains("Error") || m.shader.name == "Hidden/InternalErrorShader")
                            pink++;
                    }
                }

                foreach (var mc in Object.FindObjectsByType<MeshCollider>())
                    if (mc.sharedMesh == null) mCol++;

                // Particle Systems Quality Check
                foreach (var ps in Object.FindObjectsByType<ParticleSystem>(FindObjectsInactive.Include))
                {
                    psCount++;
                    var pr = ps.GetComponent<ParticleSystemRenderer>();
                    var main = ps.main;
                    bool badMat = pr == null || pr.sharedMaterial == null || pr.sharedMaterial.shader == null || pr.sharedMaterial.shader.name.Contains("Error");
                    bool badLife = main.startLifetime.constantMax <= 0.01f || main.maxParticles <= 0;
                    if (badMat || badLife)
                    {
                        psIssue++;
                        sb.AppendLine($"  [PS_ISSUE] {nm}/{ps.gameObject.name}: badMat={badMat} maxP={main.maxParticles} lifeMax={main.startLifetime.constantMax:F2}");
                    }
                    else
                    {
                        sb.AppendLine($"  [PS_OK] {nm}/{ps.gameObject.name}: maxP={main.maxParticles} life={main.startLifetime.constantMax:F2}s size={main.startSize.constantMax:F2} rate={ps.emission.rateOverTime.constant:F1} sh={pr!.sharedMaterial.shader.name}");
                    }
                }

                // Character / Companion / Wildlife Movement Quality Check
                foreach (var cc in Object.FindObjectsByType<CharacterController>())
                {
                    charCount++;
                    if (cc.transform.position.y < -1.0f || cc.transform.position.y > 50f) charIssue++;
                    var anim = cc.GetComponentInChildren<Animation>(true);
                    int clips = anim != null ? anim.GetClipCount() : 0;
                    sb.AppendLine($"  [HERO] {nm}/{cc.name}: y={cc.transform.position.y:F2} h={cc.height:F2} clips={clips}");
                }
                foreach (var cf in Object.FindObjectsByType<CompanionFollower>())
                {
                    charCount++;
                    var anim = cf.GetComponentInChildren<Animation>(true);
                    int clips = anim != null ? anim.GetClipCount() : 0;
                    bool grounded = cf.transform.position.y >= -0.25f && cf.transform.position.y <= 30f;
                    if (!grounded) charIssue++;
                    sb.AppendLine($"  [COMP] {nm}/{cf.name}: y={cf.transform.position.y:F2} walk={cf.WalkSpeed:F2} run={cf.RunSpeed:F2} clips={clips} grounded={grounded}");
                }
                foreach (var ab in Object.FindObjectsByType<AnimalBrainAI>())
                {
                    charCount++;
                    var anim = ab.GetComponentInChildren<Animation>(true);
                    int clips = anim != null ? anim.GetClipCount() : 0;
                    bool grounded = ab.transform.position.y >= -0.35f && ab.transform.position.y <= 35f;
                    if (!grounded) charIssue++;
                }
                int boids = Object.FindObjectsByType<BoidsFlockAI>().Length;
                int jepaVis = Object.FindObjectsByType<JepaAgentVisual>().Length;
                int npcs = Object.FindObjectsByType<NpcBehaviorAI>().Length;
                int traffic = Object.FindObjectsByType<TrafficCarAI>().Length;

                // Vehicles Check
                foreach (var v in Object.FindObjectsByType<ThunderVehicleController>())
                {
                    carCount++;
                    if (v.GetComponent<BoxCollider>() == null || v.GetComponent<Rigidbody>() == null || v.DriveSpeed < 20f)
                        carIssue++;
                }

                // Special Diagnostics for Puranadu Palm_0 & Space_SolarSystem cyan deck glare!
                if (nm == "Earth_Puranadu")
                {
                    var p0 = GameObject.Find("Palm_0");
                    var wn = Object.FindFirstObjectByType<WindAndNatureSystem>();
                    sb.AppendLine($"  [DIAG_PALM0] exists={p0!=null} parent={(p0!=null && p0.transform.parent!=null ? p0.transform.parent.name : "ROOT")} isStatic={(p0!=null && p0.isStatic)} hasClimber={(p0!=null && p0.GetComponent<PalmClimber>()!=null)} windNull={wn==null}");
                }
                if (nm == "Space_SolarSystem")
                {
                    var dk = GameObject.Find("Ground_LaunchDeck");
                    if (dk != null)
                    {
                        var dr = dk.GetComponent<Renderer>();
                        var dm = dr.sharedMaterial;
                        sb.AppendLine($"  [DIAG_SOLAR_DECK] pos={dk.transform.position} scale={dk.transform.localScale} mat={dm.name} sh={dm.shader.name} col={dm.GetColor("_BaseColor")} met={dm.GetFloat("_Metallic"):F2} sm={dm.GetFloat("_Smoothness"):F2}");
                    }
                    foreach (var l in Object.FindObjectsByType<Light>())
                        sb.AppendLine($"  [DIAG_SOLAR_LIGHT] {l.name}: type={l.type} int={l.intensity:F2} col={l.color} range={l.range:F0} pos={l.transform.position}");
                    foreach (var r in Object.FindObjectsByType<Renderer>())
                    {
                        if (r.bounds.size.x > 25f && r.bounds.size.z > 20f && r.bounds.max.y > 0.45f && r.bounds.min.y < 1.5f)
                            sb.AppendLine($"  [DIAG_SOLAR_BIGPLANE] {r.gameObject.name}: bounds={r.bounds} mat={(r.sharedMaterial!=null?r.sharedMaterial.name:"null")}");
                    }
                }

                totalPink += pink; totalNullMat += nullMat; totalMissingScripts += miss; totalMCol += mCol;
                totalParticles += psCount; totalParticleIssues += psIssue;
                totalCharacters += charCount; totalCharIssues += charIssue;
                totalVehicles += carCount; totalVehicleIssues += carIssue;
                totalTrisAll += tris;

                sb.AppendLine($"SCENE={nm} tris={tris} pink={pink} nullMat={nullMat} miss={miss} mCol={mCol} ps={psCount}(err={psIssue}) chars={charCount}(err={charIssue}) boids={boids} npcs={npcs} jepa={jepaVis} traffic={traffic} cars={carCount}(err={carIssue})");
            }

            sb.AppendLine($"=== TOTALS: scenes=16 tris={totalTrisAll} pink={totalPink} nullMat={totalNullMat} miss={totalMissingScripts} mCol={totalMCol} particles={totalParticles}(err={totalParticleIssues}) chars={totalCharacters}(err={totalCharIssues}) cars={totalVehicles}(err={totalVehicleIssues}) ===");
            File.WriteAllText(outPath, sb.ToString());
            Debug.Log("[ORYON] Full 16-World Particle & Quality Audit COMPLETE!\n" + sb);
        }
    }
}
