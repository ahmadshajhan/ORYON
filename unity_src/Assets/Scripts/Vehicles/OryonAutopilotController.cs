#nullable enable
using Oryon.Input;
using Oryon.Vehicles;
using Oryon.World;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Oryon.Vehicles
{
    public enum AutopilotMode { Off, HighwayToGate, AscendingToSpace }

    /// <summary>
    /// AI Autopilot & Smooth Plane/Rocket Ascent controller:
    /// - Drives active vehicle autonomously along the highway toward the nearest HighwayPortalGate
    ///   and persists smoothly into the next Earth world until manual takeover (WASD / "manual control").
    /// - Launches smoothly in a rocket/plane from Earth all the way up through darkening atmosphere
    ///   into Space_SolarSystem / Space_OrbitStation / Space_Moon!
    /// - Live voice-adjustable speed multiplier (faster / slower / turbo / boost).
    /// </summary>
    public class OryonAutopilotController : MonoBehaviour
    {
        public AutopilotMode CurrentMode { get; private set; } = AutopilotMode.Off;
        public float SpeedScale { get; private set; } = 1.0f;
        public string TargetSpaceScene { get; private set; } = "Space_SolarSystem";
        public float AscentAltitude => _ascentAlt;
        public float AscentProgress => Mathf.Clamp01(_ascentTimer / Mathf.Max(0.1f, AscentDurationSec));
        public float AscentDurationSec = 4.2f;
        public float AscentTargetAltitude = 165f;
        public bool AutoLoadSpaceOnComplete = true;

        public static bool PendingHighwayAutopilot;

        private ThunderVehicleController? _activeVehicle;
        private OryonInputController? _input;
        private HighwayPortalGate? _targetGate;
        private float _ascentTimer;
        private float _ascentStartY;
        private float _ascentAlt;
        private Color _origFogColor;
        private float _origFogDensity;
        private bool _origFogEnabled;
        private bool _spaceLoadFired;
        private Camera? _mainCam;

        public void Bind(OryonInputController input)
        {
            _input = input;
            _mainCam = input.MainCam != null ? input.MainCam : Camera.main;
        }

        public string AdjustSpeed(float multiplier, string modeLabel)
        {
            if (modeLabel == "turbo") SpeedScale = 2.0f;
            else SpeedScale = Mathf.Clamp(SpeedScale * multiplier, 0.4f, 2.2f);
            return $"Speed scale: {SpeedScale:0.0}x";
        }

        public bool StartHighwayAutopilot(ThunderVehicleController? vehicle, HighwayPortalGate? overrideGate = null)
        {
            if (vehicle == null) return false;
            _activeVehicle = vehicle;
            _targetGate = overrideGate ?? FindBestGate(vehicle.transform.position);
            if (_targetGate == null)
            {
                // Still cruise forward cleanly even in a scene without gates
                CurrentMode = AutopilotMode.HighwayToGate;
                PendingHighwayAutopilot = false;
                return true;
            }
            CurrentMode = AutopilotMode.HighwayToGate;
            PendingHighwayAutopilot = true;
            _activeVehicle.SetOccupied(true);
            return true;
        }

        public bool StartSpaceAscent(ThunderVehicleController? vehicle, string targetScene = "Space_SolarSystem")
        {
            if (vehicle == null) return false;
            _activeVehicle = vehicle;
            TargetSpaceScene = string.IsNullOrEmpty(targetScene) ? "Space_SolarSystem" : targetScene;
            CurrentMode = AutopilotMode.AscendingToSpace;
            PendingHighwayAutopilot = false;
            _ascentTimer = 0f;
            _ascentStartY = vehicle.transform.position.y;
            _ascentAlt = 0f;
            _spaceLoadFired = false;
            vehicle.CanFly = true;
            vehicle.SetOccupied(true);
            if (!vehicle.IsFlying) vehicle.ToggleFlightMode();
            _origFogEnabled = RenderSettings.fog;
            _origFogColor = RenderSettings.fogColor;
            _origFogDensity = RenderSettings.fogDensity;
            if (_mainCam == null) _mainCam = Camera.main;
            return true;
        }

        public void CancelAutopilot()
        {
            if (CurrentMode == AutopilotMode.AscendingToSpace)
            {
                RenderSettings.fog = _origFogEnabled;
                RenderSettings.fogColor = _origFogColor;
                RenderSettings.fogDensity = _origFogDensity;
            }
            CurrentMode = AutopilotMode.Off;
            PendingHighwayAutopilot = false;
            _targetGate = null;
        }

        public void Step(float dt)
        {
            if (CurrentMode == AutopilotMode.Off || _activeVehicle == null || dt <= 0f) return;

            if (CurrentMode == AutopilotMode.HighwayToGate)
            {
                if (_targetGate == null)
                    _targetGate = FindBestGate(_activeVehicle.transform.position);

                float throttle = Mathf.Clamp(0.82f * SpeedScale, 0.35f, 1.0f);
                bool boost = SpeedScale >= 1.45f;
                float steer = 0f;

                if (_targetGate != null)
                {
                    Vector3 toGate = _targetGate.transform.position - _activeVehicle.transform.position;
                    toGate.y = 0f;
                    if (toGate.sqrMagnitude > 0.25f)
                    {
                        float desiredYaw = Mathf.Atan2(toGate.x, toGate.z) * Mathf.Rad2Deg;
                        float deltaYaw = Mathf.DeltaAngle(_activeVehicle.transform.eulerAngles.y, desiredYaw);
                        steer = Mathf.Clamp(deltaYaw / 26f, -1f, 1f);
                    }
                }
                _activeVehicle.StepControl(throttle, steer, 0f, boost, dt);
            }
            else if (CurrentMode == AutopilotMode.AscendingToSpace)
            {
                _ascentTimer += dt;
                float p = Mathf.Clamp01(_ascentTimer / Mathf.Max(0.1f, AscentDurationSec));
                // Smooth ease-in-out climb from launch pad straight into dark cosmos!
                float ease = p * p * (3f - 2f * p);
                float nextY = _ascentStartY + ease * AscentTargetAltitude;
                _ascentAlt = nextY - _ascentStartY;

                float fwd = Mathf.Lerp(10f, 36f, p) * Mathf.Clamp(SpeedScale, 0.7f, 1.8f);
                var t = _activeVehicle.transform;
                t.position += t.forward * (fwd * dt);
                Vector3 pos = t.position;
                pos.y = nextY;
                t.position = pos;

                float pitch = Mathf.Lerp(0f, -52f, Mathf.Clamp01(p * 1.4f));
                t.rotation = Quaternion.Euler(pitch, t.eulerAngles.y, Mathf.Sin(_ascentTimer * 3f) * 2.5f);

                // Sky fades into dark cosmos atmosphere while climbing!
                RenderSettings.fog = true;
                RenderSettings.fogColor = Color.Lerp(_origFogColor, new Color(0.02f, 0.03f, 0.09f), p);
                RenderSettings.fogDensity = Mathf.Lerp(_origFogDensity, 0.0005f, p);
                if (_mainCam != null)
                {
                    _mainCam.fieldOfView = Mathf.Lerp(54f, 74f, ease);
                }

                if (p >= 1f && !_spaceLoadFired)
                {
                    _spaceLoadFired = true;
                    CurrentMode = AutopilotMode.Off;
                    if (AutoLoadSpaceOnComplete && SceneTravelManager.CanLoadScene(TargetSpaceScene))
                    {
                        SceneTravelManager.TryTravel(TargetSpaceScene, out _);
                    }
                }
            }
        }

        private static HighwayPortalGate? FindBestGate(Vector3 pos)
        {
            var gates = FindObjectsByType<HighwayPortalGate>();
            if (gates == null || gates.Length == 0) return null;
            HighwayPortalGate? best = null;
            float bestD = float.MaxValue;
            foreach (var g in gates)
            {
                if (g == null) continue;
                float d = Vector3.Distance(pos, g.transform.position);
                if (d < bestD) { bestD = d; best = g; }
            }
            return best;
        }
    }
}
