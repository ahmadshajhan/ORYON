#nullable enable
using System.Collections.Generic;
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Living multi-octave wind system that gently sways every palm, tree, crop, and bush in the scene.
    /// Surges naturally during TropicalRain and RainStorm weather states.
    /// </summary>
    public class WindAndNatureSystem : MonoBehaviour
    {
        public static WindAndNatureSystem? Current { get; private set; }

        public Vector3 WindDirection { get; private set; } = new Vector3(0.86f, 0f, 0.51f).normalized;
        [Range(0.05f, 1.5f)] public float BaseWind = 0.28f;
        public float StormBoost; // driven by DecemberAtmosphere (0..0.72)
        public float WindStrength { get; private set; } = 0.28f;
        public float WindSpeedKmh => WindStrength * 48f;
        public float GustFactor { get; private set; }

        private struct SwayTarget
        {
            public Transform Tr;
            public Quaternion BaseRot;
            public float Phase;
            public float Amplitude;
            public float Speed;
            public bool IsPalm;
        }

        private readonly List<SwayTarget> _targets = new();
        private float _gustTimer;
        private bool _registered;

        private void Awake()
        {
            Current = this;
        }

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        private void Start()
        {
            DiscoverSwayTargets();
        }

        public void DiscoverSwayTargets()
        {
            _targets.Clear();
            foreach (var tr in FindObjectsByType<Transform>())
            {
                if (tr == null) continue;
                string n = tr.name;
                bool isPalm = (n.StartsWith("Palm_") && !n.Contains("Pivot")) || n.StartsWith("GrovePalm_");
                bool isTree = n.StartsWith("BgTree_") || n.StartsWith("Tree_");
                bool isCrop = n.Contains("_Wheat_") || n.StartsWith("Village_Bush_") || n.StartsWith("Bush_");
                if (!isPalm && !isTree && !isCrop) continue;
                // Only sway top-level asset roots, never nested child meshes (unless it's a climbable PalmClimber!)
                if (tr.GetComponent<PalmClimber>() == null && tr.parent != null && (tr.parent.name.StartsWith("Palm_") || tr.parent.name.StartsWith("GrovePalm_") || tr.parent.name.StartsWith("BgTree_")))
                    continue;
                _targets.Add(new SwayTarget
                {
                    Tr = tr,
                    BaseRot = tr.localRotation,
                    Phase = (tr.position.x * 0.37f + tr.position.z * 0.53f),
                    Amplitude = isPalm ? 3.2f : (isCrop ? 6.5f : 2.1f),
                    Speed = isPalm ? 1.15f : (isCrop ? 2.4f : 0.92f),
                    IsPalm = isPalm
                });
            }
            _registered = true;
        }

        public void TriggerGustPulse(float strength = 0.65f)
        {
            StormBoost = Mathf.Max(StormBoost, strength);
        }

        private void Update()
        {
            if (!_registered) DiscoverSwayTargets();
            float t = Time.time;
            _gustTimer += Time.deltaTime;

            float wave1 = Mathf.Sin(t * 0.31f) * 0.5f + 0.5f;
            float wave2 = Mathf.Sin(t * 0.79f + 1.4f) * 0.5f + 0.5f;
            float wave3 = Mathf.Sin(t * 1.93f + 0.7f) * 0.5f + 0.5f;
            GustFactor = wave1 * 0.55f + wave2 * 0.30f + wave3 * 0.15f;

            float target = Mathf.Clamp(BaseWind + StormBoost + GustFactor * (0.28f + StormBoost * 0.45f), 0.10f, 1.0f);
            WindStrength = Mathf.Lerp(WindStrength, target, Mathf.Clamp01(Time.deltaTime * 2.2f));
            StormBoost = Mathf.MoveTowards(StormBoost, 0f, Time.deltaTime * 0.18f);

            float angle = 0.55f + Mathf.Sin(t * 0.08f) * 0.42f;
            WindDirection = new Vector3(Mathf.Cos(angle), 0f, Mathf.Sin(angle));

            // Apply gentle base-pivot sway to every palm, tree, crop, and bush
            for (int i = 0; i < _targets.Count; i++)
            {
                var s = _targets[i];
                if (s.Tr == null) continue;
                float osc = Mathf.Sin(t * s.Speed + s.Phase) * 0.7f + Mathf.Sin(t * s.Speed * 2.1f + s.Phase * 1.3f) * 0.3f;
                float lean = s.Amplitude * WindStrength * (0.45f + osc * 0.75f);
                Vector3 axis = Vector3.Cross(Vector3.up, WindDirection).normalized;
                if (axis.sqrMagnitude < 0.01f) axis = Vector3.right;
                Quaternion sway = Quaternion.AngleAxis(lean, axis);
                s.Tr.localRotation = sway * s.BaseRot;
            }
        }
    }
}
