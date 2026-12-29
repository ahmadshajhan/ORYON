#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Smoothly animates orbiting Solar System planets, rotating cloud layers, and spinning
    /// Babbage Space Station gravity rings with zero per-frame allocations.
    /// </summary>
    public class SpaceOrbitAnimator : MonoBehaviour
    {
        public Transform? OrbitCenter;
        public float OrbitRadius = 0f;
        public float OrbitSpeedDegPerSec = 0f;
        public float OrbitPhaseDeg = 0f;
        public float VerticalBobAmp = 0f;
        public Vector3 SelfSpinDegPerSec = new Vector3(0f, 8f, 0f);

        private float _angle;
        private float _baseY;

        private void Start()
        {
            _angle = OrbitPhaseDeg;
            _baseY = transform.position.y;
            if (OrbitCenter != null && OrbitRadius > 0.1f)
            {
                UpdateOrbitPos(0f);
            }
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (SelfSpinDegPerSec.sqrMagnitude > 0.0001f)
            {
                transform.Rotate(SelfSpinDegPerSec * dt, Space.Self);
            }
            if (OrbitCenter != null && OrbitRadius > 0.1f)
            {
                UpdateOrbitPos(dt);
            }
        }

        private void UpdateOrbitPos(float dt)
        {
            _angle = Mathf.Repeat(_angle + OrbitSpeedDegPerSec * dt, 360f);
            float rad = _angle * Mathf.Deg2Rad;
            Vector3 c = OrbitCenter!.position;
            float bob = VerticalBobAmp > 0.001f ? Mathf.Sin(rad * 2f) * VerticalBobAmp : 0f;
            transform.position = new Vector3(c.x + Mathf.Cos(rad) * OrbitRadius, _baseY + bob, c.z + Mathf.Sin(rad) * OrbitRadius);
        }
    }
}
