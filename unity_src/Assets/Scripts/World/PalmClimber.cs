#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Interactive climbable curved coconut palm controller (ALL 10 Puranadu palms!).
    /// Hugs the REAL curved trunk centerline sampled from Cube.001 mesh vertices (zero floating/clipping!),
    /// drops physical bouncing FallingCoconut spheres at canopy peak or via K shake, and plays wind/thud audio.
    /// Must live in PalmClimber.cs for clean Unity serialization.
    /// </summary>
    public class PalmClimber : MonoBehaviour
    {
        public static bool IsAnyClimbing { get; private set; }
        public static int TotalCoconutsCollected { get; set; }

        public string Label = "Coconut Tree";
        public float ClimbHeight = 7.4f;
        public float TrunkOffsetRadius = 0.52f;
        public float InteractRadius = 3.6f;
        /// <summary>Local-space centerline waypoints sampled bottom-to-top from the actual curved trunk mesh.</summary>
        public Vector3[] LocalTrunkPoints = new Vector3[0];

        public bool IsClimbing { get; private set; }
        public float ClimbProgress { get; private set; } // 0=ground, 1=canopy
        public int CoconutsDropped => _coconutsDropped;

        private Transform? _climber;
        private CharacterController? _climberCc;
        private Animation? _climberAnim;
        private bool _ascending = true;
        private float _pauseTopTimer;
        private int _coconutsDropped;

        private void OnDisable()
        {
            if (IsClimbing)
            {
                IsClimbing = false;
                IsAnyClimbing = false;
            }
        }

        /// <summary>Returns the exact world-space position of the bottom of the curved trunk.</summary>
        public Vector3 GetWorldBasePosition()
        {
            if (LocalTrunkPoints != null && LocalTrunkPoints.Length > 0)
                return transform.TransformPoint(LocalTrunkPoints[0]);
            return transform.position;
        }

        /// <summary>Returns a world-space point right along the curved trunk centerline at t in [0..1].</summary>
        public Vector3 SampleTrunkCenterWorld(float t)
        {
            t = Mathf.Clamp01(t);
            if (LocalTrunkPoints == null || LocalTrunkPoints.Length == 0)
                return transform.position + Vector3.up * (t * ClimbHeight);
            if (LocalTrunkPoints.Length == 1)
                return transform.TransformPoint(LocalTrunkPoints[0]);

            float f = t * (LocalTrunkPoints.Length - 1);
            int i0 = Mathf.Clamp(Mathf.FloorToInt(f), 0, LocalTrunkPoints.Length - 2);
            float frac = f - i0;
            Vector3 local = Vector3.Lerp(LocalTrunkPoints[i0], LocalTrunkPoints[i0 + 1], frac);
            return transform.TransformPoint(local);
        }

        public Vector3 GetClimbSurfacePoint(float t, out Vector3 faceTrunkDir)
        {
            Vector3 center = SampleTrunkCenterWorld(t);
            Vector3 basePt = SampleTrunkCenterWorld(0f);
            Vector3 topPt = SampleTrunkCenterWorld(1f);
            // Approach from outside the bend so climber hugs the convex trunk surface cleanly!
            Vector3 lean = new Vector3(topPt.x - basePt.x, 0f, topPt.z - basePt.z);
            Vector3 outDir = lean.sqrMagnitude > 0.04f ? -lean.normalized : transform.forward;
            faceTrunkDir = -outDir;
            return center + outDir * TrunkOffsetRadius;
        }

        public void ToggleClimb(Transform hero)
        {
            if (IsClimbing)
            {
                _ascending = !_ascending;
                _pauseTopTimer = 0f;
                return;
            }
            _climber = hero;
            _climberCc = hero.GetComponent<CharacterController>();
            _climberAnim = hero.GetComponentInChildren<Animation>();
            if (_climberCc != null) _climberCc.enabled = false;
            IsClimbing = true;
            IsAnyClimbing = true;
            _ascending = true;
            _pauseTopTimer = 0f;
            ClimbProgress = 0.02f;
            Vector3 startPos = GetClimbSurfacePoint(ClimbProgress, out Vector3 faceDir);
            _climber.position = startPos;
            if (faceDir.sqrMagnitude > 0.01f) _climber.rotation = Quaternion.LookRotation(faceDir, Vector3.up);
        }

        /// <summary>Shakes the coconut crown (K key or strong storm) and drops a physical bouncing coconut!</summary>
        public void ShakeAndDropCoconut()
        {
            Vector3 crown = SampleTrunkCenterWorld(0.92f);
            Vector3 randSide = Quaternion.Euler(0f, Random.Range(0f, 360f), 0f) * Vector3.forward;
            Vector3 spawnPos = crown + randSide * 0.72f + Vector3.down * 0.45f;
            Vector3 impulse = randSide * Random.Range(1.2f, 2.4f) + Vector3.up * 0.6f;
            FallingCoconut.Spawn(spawnPos, impulse);
            _coconutsDropped++;
            TotalCoconutsCollected++;
            WindAndNatureSystem.Current?.TriggerGustPulse(0.45f);
        }

        private void Update()
        {
            if (!IsClimbing || _climber == null) return;

            if (_pauseTopTimer > 0f)
            {
                _pauseTopTimer -= Time.deltaTime;
                Vector3 holdPos = GetClimbSurfacePoint(1.0f, out Vector3 holdFace);
                _climber.position = holdPos;
                if (holdFace.sqrMagnitude > 0.01f) _climber.rotation = Quaternion.LookRotation(holdFace, Vector3.up);
                return;
            }

            float speed = 0.48f;
            ClimbProgress += (_ascending ? speed : -speed) * Time.deltaTime;
            if (ClimbProgress >= 1.0f)
            {
                ClimbProgress = 1.0f;
                ShakeAndDropCoconut();
                _pauseTopTimer = 0.35f;
                _ascending = false;
            }
            else if (ClimbProgress <= 0.0f)
            {
                ClimbProgress = 0.0f;
                Vector3 groundPos = GetClimbSurfacePoint(0.0f, out _);
                Vector3 away = groundPos - GetWorldBasePosition();
                away.y = 0f;
                Vector3 drop = GetWorldBasePosition() + (away.sqrMagnitude > 0.01f ? away.normalized : Vector3.forward) * (TrunkOffsetRadius + 0.85f);
                drop.y = 0f;
                _climber.position = drop;
                if (_climberCc != null) _climberCc.enabled = true;
                IsClimbing = false;
                IsAnyClimbing = false;
                _climber = null;
                return;
            }

            Vector3 p = GetClimbSurfacePoint(ClimbProgress, out Vector3 faceDir);
            _climber.position = p;
            if (faceDir.sqrMagnitude > 0.01f)
                _climber.rotation = Quaternion.LookRotation(faceDir, Vector3.up);

            if (_climberAnim != null && _climberAnim.isPlaying == false)
                _climberAnim.Play();
        }
    }
}
