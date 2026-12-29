#nullable enable
using Oryon.Vehicles;
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Drivable Interstate Highway Portal Gate connecting EVERY ORYON Earth world in a seamless road loop!
    /// Drive straight through (in any car) or walk through to enter the next world automatically,
    /// preserving your active vehicle and momentum across worlds.
    /// </summary>
    public class HighwayPortalGate : MonoBehaviour
    {
        public string TargetSceneName = "Earth_Puranadu";
        public string TargetLabel = "PURANADU";
        public Vector3 ArrivalPosition = new Vector3(-36f, 0.05f, 18f);
        public float ArrivalYaw = 90f;
        public float TriggerRadius = 6.5f;

        private static float _cooldownUntil;
        private Transform? _hero;
        private GUIStyle? _signStyle;

        private void Start()
        {
            // Prevent infinite ping-pong right after spawning on a road end
            if (_cooldownUntil < Time.unscaledTime + 0.1f)
                _cooldownUntil = Time.unscaledTime + 2.8f;
            var h = GameObject.Find("Hero_Raccoon");
            if (h != null) _hero = h.transform;
        }

        private void Update()
        {
            if (Time.unscaledTime < _cooldownUntil) return;
            if (string.IsNullOrEmpty(TargetSceneName)) return;

            // Check active driven vehicle first (so fast highway cars never tunnel past triggers!)
            foreach (var v in FindObjectsByType<ThunderVehicleController>())
            {
                if (v == null || !v.IsOccupied) continue;
                float d = FlatDist(v.transform.position, transform.position);
                if (d <= TriggerRadius)
                {
                    _cooldownUntil = Time.unscaledTime + 3.5f;
                    SceneTravelManager.TryTravelSeamless(
                        TargetSceneName,
                        TargetLabel,
                        ArrivalPosition,
                        ArrivalYaw,
                        v.DisplayName,
                        v.CurrentSpeedMps,
                        out _);
                    return;
                }
            }

            // Also support walking through on foot
            if (_hero == null)
            {
                var h = GameObject.Find("Hero_Raccoon");
                if (h != null) _hero = h.transform;
            }
            if (_hero != null && _hero.parent == null && FlatDist(_hero.position, transform.position) <= TriggerRadius * 0.65f)
            {
                _cooldownUntil = Time.unscaledTime + 3.5f;
                SceneTravelManager.TryTravelSeamless(
                    TargetSceneName,
                    TargetLabel,
                    ArrivalPosition,
                    ArrivalYaw,
                    "",
                    0f,
                    out _);
            }
        }

        private void OnGUI()
        {
            var cam = Camera.main;
            if (cam == null) return;
            Vector3 anchor = transform.position + Vector3.up * 5.8f;
            float dist = Vector3.Distance(cam.transform.position, anchor);
            if (dist > 85f) return;
            Vector3 sp = cam.WorldToScreenPoint(anchor);
            if (sp.z <= 0f) return;
            if (_signStyle == null)
            {
                _signStyle = new GUIStyle(GUI.skin.box)
                {
                    fontSize = 13,
                    fontStyle = FontStyle.Bold,
                    alignment = TextAnchor.MiddleCenter,
                    normal = { textColor = new Color(0.95f, 0.98f, 1f) }
                };
            }
            float w = Mathf.Clamp(TargetLabel.Length * 9f + 90f, 150f, 260f);
            GUI.Box(new Rect(sp.x - w * 0.5f, Screen.height - sp.y - 16f, w, 28f), $"HIGHWAY  →  {TargetLabel}", _signStyle);
        }

        private static float FlatDist(Vector3 a, Vector3 b)
        {
            float dx = a.x - b.x, dz = a.z - b.z;
            return Mathf.Sqrt(dx * dx + dz * dz);
        }
    }
}
