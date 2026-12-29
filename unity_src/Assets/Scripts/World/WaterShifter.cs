#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Gentle lake shimmer bobbing (for lilypads) or circular swimming motion (for fish inside Puranadu lake).
    /// Must live in WaterShifter.cs for clean Unity serialization.
    /// </summary>
    public class WaterShifter : MonoBehaviour
    {
        public bool OrbitSwim;
        public Vector3 OrbitCenter;
        public float OrbitRadius = 2.4f;
        public float SwimSpeed = 0.75f;
        public float PhaseOffset;
        public float BobHeight = 0.04f;

        private float _baseY;
        private float _angle;

        private void Awake()
        {
            _baseY = transform.position.y;
            _angle = PhaseOffset;
        }

        private void Update()
        {
            float t = Time.time + PhaseOffset;
            if (OrbitSwim)
            {
                _angle += SwimSpeed * Time.deltaTime;
                Vector3 next = new Vector3(
                    OrbitCenter.x + Mathf.Cos(_angle) * OrbitRadius,
                    _baseY + Mathf.Sin(t * 2.1f) * BobHeight,
                    OrbitCenter.z + Mathf.Sin(_angle) * OrbitRadius);
                Vector3 dir = next - transform.position;
                dir.y = 0f;
                transform.position = next;
                if (dir.sqrMagnitude > 0.0001f)
                    transform.rotation = Quaternion.LookRotation(dir.normalized, Vector3.up);
            }
            else
            {
                var p = transform.position;
                p.y = _baseY + Mathf.Sin(t * 1.6f) * BobHeight;
                transform.position = p;
            }
        }
    }
}
