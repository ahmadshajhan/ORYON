#nullable enable
using UnityEngine;

namespace Oryon.AI
{
    public enum WildlifeMotion { ProwlPatrol, HopMeadow, PeckGround, FlutterAir }

    /// <summary>
    /// Smooth procedural motion for static high-detail realistic D:\3d wildlife (Lioness, Rabbit, Kiwi, Butterfly)
    /// so every creature patrols, hops, grazes, or flutters naturally around camp, forest, meadow & pond.
    /// Must live in WildlifeMotionAI.cs for clean Unity serialization.
    /// </summary>
    public class WildlifeMotionAI : MonoBehaviour
    {
        public WildlifeMotion Mode = WildlifeMotion.ProwlPatrol;
        public Vector3[] Waypoints = new Vector3[0];
        public float MoveSpeed = 1.4f;
        public float PauseSeconds = 2.0f;
        public float BobHeight = 0.22f;
        public float BobFrequency = 4.5f;
        public float FlutterRadius = 3.2f;

        private int _wp;
        private float _pauseTimer;
        private float _phase;
        private Vector3 _origin;
        private float _baseY;

        private void Awake()
        {
            _origin = transform.position;
            _baseY = transform.position.y;
            _phase = Random.Range(0f, 10f);
            if (Waypoints.Length >= 2 && FlatDist(transform.position, Waypoints[0]) < 0.7f)
                _wp = 1;
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f) return;

            if (Mode == WildlifeMotion.FlutterAir)
            {
                _phase += dt * 1.15f;
                float x = _origin.x + Mathf.Cos(_phase) * FlutterRadius;
                float z = _origin.z + Mathf.Sin(_phase * 1.3f) * FlutterRadius * 0.75f;
                float y = _baseY + Mathf.Sin(_phase * 3.8f) * BobHeight;
                Vector3 next = new Vector3(x, y, z);
                Vector3 dir = next - transform.position;
                if (dir.sqrMagnitude > 0.0001f)
                    transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir.normalized, Vector3.up), dt * 6f);
                transform.position = next;
                return;
            }

            if (_pauseTimer > 0f)
            {
                _pauseTimer -= dt;
                // Gentle breathing / head-bob pause
                float breathe = Mathf.Sin((Time.time + _phase) * 2.1f) * 0.015f;
                Vector3 p = transform.position; p.y = _baseY + Mathf.Abs(breathe);
                transform.position = p;
                return;
            }

            if (Waypoints.Length < 2) return;
            Vector3 target = Waypoints[_wp];
            Vector3 delta = new Vector3(target.x - transform.position.x, 0f, target.z - transform.position.z);
            if (delta.magnitude < 0.65f)
            {
                _wp = (_wp + 1) % Waypoints.Length;
                _pauseTimer = Random.Range(PauseSeconds * 0.6f, PauseSeconds * 1.35f);
                return;
            }

            Vector3 fwd = delta.normalized;
            Vector3 np = transform.position + fwd * (MoveSpeed * dt);
            _phase += dt * BobFrequency;
            float lift = Mode switch
            {
                WildlifeMotion.HopMeadow => Mathf.Abs(Mathf.Sin(_phase)) * BobHeight,
                WildlifeMotion.PeckGround => Mathf.Abs(Mathf.Sin(_phase * 1.2f)) * 0.05f,
                _ => Mathf.Abs(Mathf.Sin(_phase * 0.7f)) * 0.04f,
            };
            np.y = _baseY + lift;
            transform.position = np;

            // Subtle natural pitch tilt when hopping or prowling
            float pitch = Mode == WildlifeMotion.HopMeadow
                ? Mathf.Cos(_phase) * -8f
                : (Mode == WildlifeMotion.PeckGround ? Mathf.Sin(_phase * 2f) * 6f : 0f);
            float roll = Mode == WildlifeMotion.ProwlPatrol ? Mathf.Sin(_phase * 0.7f) * 2.8f : 0f;
            Quaternion look = Quaternion.LookRotation(fwd, Vector3.up) * Quaternion.Euler(pitch, 0f, roll);
            transform.rotation = Quaternion.Slerp(transform.rotation, look, dt * 6.5f);
        }

        private static float FlatDist(Vector3 a, Vector3 b)
        {
            float dx = a.x - b.x, dz = a.z - b.z;
            return Mathf.Sqrt(dx * dx + dz * dz);
        }
    }
}
