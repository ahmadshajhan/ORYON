using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.PackageManager;
using UnityEditor.PackageManager.Requests;
using UnityEngine;

namespace Oryon.Editor
{
    public static class InstallPackages
    {
        public static void Run()
        {
            string[] desired = {
                "com.unity.cloud.gltfast",
                "com.unity.ai.navigation",
                "com.unity.test-framework",
            };
            var listReq = Client.List(true, false);
            while (!listReq.IsCompleted) System.Threading.Thread.Sleep(50);
            var existing = new HashSet<string>();
            if (listReq.Status == StatusCode.Success)
            {
                foreach (var p in listReq.Result) existing.Add(p.name);
            }
            var missing = new List<string>();
            foreach (var id in desired)
            {
                if (!existing.Contains(id)) missing.Add(id);
            }
            if (missing.Count == 0)
            {
                Debug.Log("[ORYON] All required Unity packages already installed.");
                return;
            }
            Debug.Log("[ORYON] Adding packages: " + string.Join(", ", missing));
            AddAndRemoveRequest req = Client.AddAndRemove(missing.ToArray(), null);
            while (!req.IsCompleted) System.Threading.Thread.Sleep(100);
            if (req.Status == StatusCode.Success)
            {
                foreach (var p in req.Result)
                    Debug.Log($"[ORYON] Package ready: {p.name}@{p.version}");
            }
            else
            {
                Debug.LogError("[ORYON] Package install failed: " + req.Error?.message);
                EditorApplication.Exit(1);
            }
        }
    }
}
