#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Adds living motion graphics & kinetic sci-fi animation to Earth_CobaltCity:
    /// - Sculpted orbiting shuttle drones banking smoothly around the floating citadel spires.
    /// - Counter-rotating holographic beacon rings hovering above the main citadel dome.
    /// - Sequential breathing glow on citadel beacons & harbor seawall navigation lights.
    /// - Continuous shimmering ocean surface normal-map wave drift.
    /// </summary>
    public class CobaltCitadelAnimator : MonoBehaviour
    {
        public Transform[] Shuttles = new Transform[0];
        public Vector3 OrbitCenter = new Vector3(0f, 22f, -132f);
        public float[] OrbitRadii = new float[0];
        public float[] OrbitHeights = new float[0];
        public float[] OrbitSpeeds = new float[0];
        public Transform[] HoloRings = new Transform[0];
        public float[] HoloRingSpeeds = new float[0];
        public Light[] PulseLights = new Light[0];
        public Renderer? OceanRenderer;
        public Vector2 WaveScrollSpeed = new Vector2(0.022f, 0.015f);

        private float[] _baseIntensities = new float[0];
        private float _t;
        private Vector2 _uvOff;
        private Material? _oceanMat;

        private void Awake()
        {
            _baseIntensities = new float[PulseLights.Length];
            for (int i = 0; i < PulseLights.Length; i++)
                _baseIntensities[i] = PulseLights[i] != null ? PulseLights[i].intensity : 0f;
            if (OceanRenderer != null)
                _oceanMat = OceanRenderer.material;
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            _t += dt;

            for (int i = 0; i < Shuttles.Length; i++)
            {
                var sh = Shuttles[i];
                if (sh == null) continue;
                float r = i < OrbitRadii.Length ? OrbitRadii[i] : 74f + i * 18f;
                float h = i < OrbitHeights.Length ? OrbitHeights[i] : 18f + i * 10f;
                float spd = i < OrbitSpeeds.Length ? OrbitSpeeds[i] : (i % 2 == 0 ? 0.24f : -0.17f);
                float ang = _t * spd + i * 2.094f;
                Vector3 pos = new Vector3(
                    OrbitCenter.x + Mathf.Cos(ang) * r,
                    h + Mathf.Sin(_t * 0.95f + i) * 1.6f,
                    OrbitCenter.z + Mathf.Sin(ang) * r * 0.72f);
                Vector3 nextPos = new Vector3(
                    OrbitCenter.x + Mathf.Cos(ang + spd * 0.08f) * r,
                    h + Mathf.Sin((_t + 0.08f) * 0.95f + i) * 1.6f,
                    OrbitCenter.z + Mathf.Sin(ang + spd * 0.08f) * r * 0.72f);
                sh.position = pos;
                Vector3 fwd = nextPos - pos;
                if (fwd.sqrMagnitude > 0.0001f)
                    sh.rotation = Quaternion.LookRotation(fwd.normalized, Vector3.up) * Quaternion.Euler(0f, 0f, spd > 0 ? -12f : 12f);
            }

            for (int i = 0; i < HoloRings.Length; i++)
            {
                var ring = HoloRings[i];
                if (ring == null) continue;
                float rsp = i < HoloRingSpeeds.Length ? HoloRingSpeeds[i] : (i % 2 == 0 ? 18f : -26f);
                ring.Rotate(0f, rsp * dt, 0f, Space.Self);
            }

            for (int i = 0; i < PulseLights.Length; i++)
            {
                var l = PulseLights[i];
                if (l == null) continue;
                float wave = 0.78f + 0.30f * Mathf.Sin(_t * (1.85f + i * 0.32f) + i * 0.7f);
                l.intensity = _baseIntensities[i] * wave;
            }

            if (_oceanMat != null && _oceanMat.HasProperty("_BumpMap"))
            {
                _uvOff += WaveScrollSpeed * dt;
                _oceanMat.SetTextureOffset("_BumpMap", _uvOff);
            }
        }
    }
}
