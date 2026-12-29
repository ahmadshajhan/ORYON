#nullable enable
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Oryon.World
{
    /// <summary>
    /// Seamless scene switcher connecting all 8+ Earth & Space worlds with a sleek cinematic
    /// fade-in transition curtain & world title banner on every scene arrival!
    /// Must live in SceneTravelManager.cs for clean Unity serialization.
    /// </summary>
    public class SceneTravelManager : MonoBehaviour
    {
        public string ActiveSceneLabel = "Home";

        // Seamless highway vehicle carryover state across Earth world scenes!
        public static bool HasPendingArrival;
        public static Vector3 PendingArrivalPos;
        public static float PendingArrivalYaw;
        public static string PendingVehicleName = "";
        public static float PendingVehicleSpeed;

        private static float _fadeAlpha;
        private static float _titleTimer;
        private static string _titleText = "";
        private static Texture2D? _blackTex;
        private static GUIStyle? _bannerStyle;
        private static GUIStyle? _subStyle;
        private static bool _hooked;

        private void Awake()
        {
            if (!_hooked)
            {
                _hooked = true;
                SceneManager.sceneLoaded += OnSceneLoaded;
            }
            TriggerReveal(ActiveSceneLabel);
        }

        private void Start()
        {
            if (HasPendingArrival)
            {
                StartCoroutine(ApplyPendingArrivalNextFrame());
            }
        }

        private System.Collections.IEnumerator ApplyPendingArrivalNextFrame()
        {
            yield return null;
            if (!HasPendingArrival) yield break;
            Vector3 pos = PendingArrivalPos;
            float yaw = PendingArrivalYaw;
            string vName = PendingVehicleName;
            float spd = PendingVehicleSpeed;
            HasPendingArrival = false;
            PendingVehicleName = "";
            PendingVehicleSpeed = 0f;

            var ctrl = FindFirstObjectByType<Oryon.Input.OryonInputController>();
            if (ctrl != null && !string.IsNullOrEmpty(vName))
            {
                ctrl.ArriveDrivingSeamless(pos, yaw, vName, spd);
            }
            else
            {
                var hero = GameObject.Find("Hero_Raccoon");
                if (hero != null)
                {
                    var cc = hero.GetComponent<CharacterController>();
                    if (cc != null) cc.enabled = false;
                    hero.transform.position = pos;
                    hero.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                    if (cc != null) cc.enabled = true;
                }
            }
        }

        private static void OnSceneLoaded(Scene s, LoadSceneMode m)
        {
            string pretty = s.name.Replace("Earth_", "").Replace("Space_", "");
            pretty = pretty switch
            {
                "MotelRoad" => "MOTEL ROAD",
                "SnowPeak" => "SNOW PEAK",
                "CobaltCity" => "COBALT CITY",
                "LastTide" => "LAST TIDE",
                "BridgeBay" => "BRIDGE BAY",
                _ => pretty.ToUpperInvariant()
            };
            TriggerReveal(pretty);
        }

        public static bool TryTravelSeamless(
            string sceneName,
            string label,
            Vector3 arrivalPos,
            float arrivalYaw,
            string carryVehicleName,
            float carrySpeed,
            out string statusMessage)
        {
            if (!CanLoadScene(sceneName))
            {
                statusMessage = $"{sceneName} is not registered in build settings yet.";
                return false;
            }
            HasPendingArrival = true;
            PendingArrivalPos = arrivalPos;
            PendingArrivalYaw = arrivalYaw;
            PendingVehicleName = carryVehicleName ?? "";
            PendingVehicleSpeed = carrySpeed;
            _fadeAlpha = 1.0f;
            statusMessage = string.IsNullOrEmpty(carryVehicleName)
                ? $"Entering {label}..."
                : $"Driving {carryVehicleName} into {label}...";
            SceneManager.LoadScene(sceneName, LoadSceneMode.Single);
            return true;
        }

        private static void TriggerReveal(string title)
        {
            _fadeAlpha = 0.92f;
            _titleTimer = 2.4f;
            _titleText = string.IsNullOrWhiteSpace(title) ? "ORYON" : title.ToUpperInvariant();
        }

        private void Update()
        {
            float dt = Time.unscaledDeltaTime;
            if (_fadeAlpha > 0f) _fadeAlpha = Mathf.MoveTowards(_fadeAlpha, 0f, dt * 1.45f);
            if (_titleTimer > 0f) _titleTimer = Mathf.MoveTowards(_titleTimer, 0f, dt);
        }

        private void OnGUI()
        {
            if (_fadeAlpha <= 0.005f && _titleTimer <= 0.005f) return;
            if (_blackTex == null) _blackTex = Texture2D.whiteTexture;

            if (_fadeAlpha > 0.005f)
            {
                var prev = GUI.color;
                GUI.color = new Color(0.02f, 0.04f, 0.08f, _fadeAlpha);
                GUI.DrawTexture(new Rect(0, 0, Screen.width, Screen.height), _blackTex);
                GUI.color = prev;
            }

            if (_titleTimer > 0.05f && !string.IsNullOrEmpty(_titleText))
            {
                if (_bannerStyle == null)
                {
                    _bannerStyle = new GUIStyle(GUI.skin.label)
                    {
                        fontSize = 30, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter,
                        normal = { textColor = new Color(1f, 0.92f, 0.72f) }
                    };
                    _subStyle = new GUIStyle(GUI.skin.label)
                    {
                        fontSize = 12, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter,
                        normal = { textColor = new Color(0.68f, 0.86f, 1f) }
                    };
                }
                float a = Mathf.Clamp01(_titleTimer < 0.7f ? _titleTimer / 0.7f : 1f);
                var prev = GUI.color;
                GUI.color = new Color(1f, 1f, 1f, a);
                GUI.Label(new Rect(Screen.width * 0.5f - 220f, Screen.height * 0.16f, 440f, 38f), _titleText, _bannerStyle);
                GUI.Label(new Rect(Screen.width * 0.5f - 180f, Screen.height * 0.16f + 34f, 360f, 18f), "ORYON OPEN WORLD", _subStyle);
                GUI.color = prev;
            }
        }

        public static bool CanLoadScene(string sceneName)
        {
            if (string.IsNullOrEmpty(sceneName)) return false;
            return Application.CanStreamedLevelBeLoaded(sceneName);
        }

        public static bool TryTravel(string sceneName, out string statusMessage)
        {
            if (!CanLoadScene(sceneName))
            {
                statusMessage = $"{sceneName} is queued for the next build phase.";
                return false;
            }
            if (SceneManager.GetActiveScene().name == sceneName)
            {
                statusMessage = $"Already in {sceneName}.";
                return true;
            }
            statusMessage = $"Traveling to {sceneName}...";
            _fadeAlpha = 1.0f;
            SceneManager.LoadScene(sceneName, LoadSceneMode.Single);
            return true;
        }
    }
}
