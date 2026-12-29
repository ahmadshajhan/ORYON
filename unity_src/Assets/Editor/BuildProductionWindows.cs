#nullable enable
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Oryon.Editor
{
    /// <summary>
    /// Compiles a standalone playable Windows 64-bit .exe combining all registered ORYON Earth worlds
    /// so the user can launch directly and record smooth showcase videos without opening Unity Editor.
    /// Output: C:\OryonUnity\Builds\ORYON_World\ORYON.exe
    /// </summary>
    public static class BuildProductionWindows
    {
        private const string OutExe = @"C:\OryonUnity\Builds\ORYON_World\ORYON.exe";

        public static void Run()
        {
            RealisticNatureHelper.EnsureAllFourBuildScenes();
            var scenes = EditorBuildSettings.scenes
                .Where(s => s.enabled && File.Exists(s.path))
                .Select(s => s.path)
                .ToArray();

            if (scenes.Length == 0)
            {
                Debug.LogError("[ORYON] No enabled build scenes found!");
                EditorApplication.Exit(2);
                return;
            }

            Directory.CreateDirectory(Path.GetDirectoryName(OutExe)!);
            Debug.Log($"[ORYON] Building Windows64 production player with {scenes.Length} scenes -> {OutExe}");

            var opts = new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = OutExe,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None
            };

            BuildReport report = BuildPipeline.BuildPlayer(opts);
            BuildSummary s = report.summary;
            Debug.Log($"[ORYON] BuildProductionWindows result={s.result} totalSizeMB={s.totalSize / 1048576f:F1} totalErrors={s.totalErrors} duration={s.totalTime.TotalSeconds:F1}s");
            if (s.result != BuildResult.Succeeded)
                EditorApplication.Exit(1);
        }
    }
}
