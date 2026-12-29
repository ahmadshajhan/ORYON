#nullable enable
using Oryon.Vehicles;
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Smooth avenue traffic AI — drives cleanly along its assigned lane & respawns smoothly
    /// at the opposite end off-screen instead of spinning in endless U-turn donuts!
    /// Must live in TrafficCarAI.cs so Unity serializes the MonoBehaviour cleanly on scene save/reload.
    /// </summary>
    public class TrafficCarAI : MonoBehaviour
    {
        public Vector3[] Waypoints = new Vector3[0];
        public float CruiseSpeed = 9.5f;
        public float StopDistance = 7.5f;
        public Transform? YieldTarget;

        private ThunderVehicleController? _car;
        private float _laneDirX; // +1 eastbound, -1 westbound
        private float _laneZ;
        private bool _laneInit;

        private void Awake()
        {
            _car = GetComponent<ThunderVehicleController>();
        }

        private void Start()
        {
            if (!_laneInit)
            {
                _laneDirX = Vector3.Dot(transform.forward, Vector3.right) >= 0f ? 1f : -1f;
                _laneZ = transform.position.z;
                _laneInit = true;
            }
        }

        private void Update()
        {
            if (_car == null || _car.IsOccupied) return;
            if (!_laneInit) Start();

            bool yieldNow = false;
            if (YieldTarget != null)
            {
                Vector3 toTarget = YieldTarget.position - transform.position;
                toTarget.y = 0f;
                if (toTarget.magnitude < StopDistance && Vector3.Dot(transform.forward, toTarget.normalized) > 0.50f)
                    yieldNow = true;
            }

            // Classic smooth GTA lane recycle off-screen (eliminates 100% of spinning donuts on narrow avenues!)
            if ((_laneDirX > 0f && transform.position.x > 78f) || (_laneDirX < 0f && transform.position.x < -78f))
            {
                float resetX = _laneDirX > 0f ? -76f : 76f;
                float gy = _car.SampleVisualGroundY(new Vector3(resetX, 0.2f, _laneZ));
                transform.position = new Vector3(resetX, gy, _laneZ);
                transform.rotation = Quaternion.Euler(0f, _laneDirX > 0f ? 90f : -90f, 0f);
                _car.ResetVisualState();
                return;
            }

            // Aim steadily straight down own lane (gentle lateral correction, zero sharp spin!)
            float targetX = transform.position.x + _laneDirX * 14f;
            Vector3 target = new Vector3(targetX, transform.position.y, _laneZ);
            Vector3 delta = target - transform.position;
            delta.y = 0f;
            float angle = Vector3.SignedAngle(transform.forward, delta.normalized, Vector3.up);
            float steer = Mathf.Clamp(angle / 40f, -0.55f, 0.55f);
            float speedScale = Mathf.Abs(angle) > 30f ? 0.35f : 1.0f;
            float throttle = yieldNow ? 0f : Mathf.Clamp(CruiseSpeed / Mathf.Max(1f, _car.DriveSpeed), 0.25f, 0.65f) * speedScale;
            _car.StepControl(throttle, steer, 0f, false, Time.deltaTime);
        }
    }
}
