#nullable enable
using Oryon.AI;
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Stride-synced animated sidewalk pedestrian / roaming wildlife using bone-bound Legacy Animation clips.
    /// Must live in AmbientWalker.cs so Unity serializes the MonoBehaviour cleanly on scene save/reload.
    /// </summary>
    public class AmbientWalker : MonoBehaviour
    {
        public Vector3[] Waypoints = new Vector3[0];
        public float MoveSpeed = 1.25f;
        public float PauseSeconds = 1.8f;
        public float NaturalStrideSpeed = 1.30f;
        public bool YieldForObstacles = true;
        public string[] WalkKeywords = new[] { "walk", "walking" };
        public string[] IdleKeywords = new[] { "idle", "eating", "standing" };

        private int _wpIndex;
        private float _pauseTimer;
        private Animation? _anim;
        private string _activeClip = "";

        private void Awake()
        {
            _anim = GetComponentInChildren<Animation>();
            if (_anim != null) _anim.enabled = true;
            Play(WalkKeywords, MoveSpeed / Mathf.Max(0.4f, NaturalStrideSpeed), immediate: true);
        }

        private void Update()
        {
            if (Waypoints.Length < 2) return;
            if (_pauseTimer > 0f)
            {
                _pauseTimer -= Time.deltaTime;
                Play(IdleKeywords, 1.0f);
                return;
            }

            Vector3 wp = Waypoints[_wpIndex];
            Vector3 cur = transform.position;
            Vector3 delta = new Vector3(wp.x - cur.x, 0f, wp.z - cur.z);
            float dist = delta.magnitude;

            if (dist < 0.45f)
            {
                _wpIndex = (_wpIndex + 1) % Waypoints.Length;
                _pauseTimer = PauseSeconds;
                Play(IdleKeywords, 1.0f);
                return;
            }

            Vector3 dir = delta / dist;
            if (YieldForObstacles && Physics.SphereCast(new Vector3(cur.x, cur.y + 0.85f, cur.z), 0.35f, dir, out var hit, 1.1f, ~0, QueryTriggerInteraction.Ignore))
            {
                if (hit.normal.y <= 0.7f && !hit.collider.transform.IsChildOf(transform) && hit.collider.transform != transform)
                {
                    Play(IdleKeywords, 1.0f);
                    return;
                }
            }

            float step = Mathf.Min(dist, MoveSpeed * Time.deltaTime);
            Vector3 next = cur + dir * step;
            next.y = CompanionFollower.SampleSurfaceY(next, transform);
            transform.position = next;
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir, Vector3.up), Time.deltaTime * 7f);

            float spdScale = Mathf.Clamp(MoveSpeed / Mathf.Max(0.4f, NaturalStrideSpeed), 0.75f, 1.4f);
            Play(WalkKeywords, spdScale);
        }

        private void Play(string[] kws, float speed = 1.0f, bool immediate = false)
        {
            if (_anim == null) return;
            string? clip = CompanionFollower.FindClip(_anim, kws);
            if (string.IsNullOrEmpty(clip)) return;
            var st = _anim[clip];
            if (st == null) return;

            st.wrapMode = WrapMode.Loop;
            st.speed = speed;
            st.weight = 1f;
            if (clip == _activeClip && _anim.IsPlaying(clip)) return;

            _anim.enabled = true;
            if (immediate || string.IsNullOrEmpty(_activeClip))
                _anim.Play(clip);
            else
                _anim.CrossFade(clip, 0.18f);
            _activeClip = clip;
        }
    }
}
