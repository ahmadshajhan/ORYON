#nullable enable
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine.SceneManagement;

namespace Oryon.Editor
{
    /// <summary>
    /// Ensures Unity Editor automatically opens Earth_Home.unity (Ahmad's main Wooden Cottage world)
    /// when starting on an empty "Untitled" scene — never interrupts an already-opened scene.
    /// </summary>
    [InitializeOnLoad]
    public static class OpenMainSceneOnStartup
    {
        private const string MainScenePath = "Assets/Scenes/Earth/Earth_Home.unity";

        static OpenMainSceneOnStartup()
        {
            EditorApplication.delayCall += TryOpenMainScene;
        }

        private static void TryOpenMainScene()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (!File.Exists(MainScenePath)) return;
            var active = SceneManager.GetActiveScene();
            if (string.IsNullOrEmpty(active.path) && active.name == "" && !active.isDirty)
            {
                EditorSceneManager.OpenScene(MainScenePath, OpenSceneMode.Single);
            }
        }
    }
}
