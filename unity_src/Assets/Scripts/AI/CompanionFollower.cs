#nullable enable
using System;
using UnityEngine;

namespace Oryon.AI
{
    public enum CompanionState { Idle, Follow, Run, Seated }

    /// <summary>
    /// Stride-synced, collision-aware FSM companion follower (Robot, George, Leela).
    /// - Exact token clip matching (never selects Jump_ToIdle / WalkJump / Walk_Holding).
    /// - Walk speed matched to natural leg stride; switches to Run when far (> 4.2m).
    /// - Animation speed scaled directly to actual horizontal travel speed (zero moonwalking/gliding!).
    /// - Grounded to actual surface height (snow lawn, driveway, or raised concrete sidewalk).
    /// - Tucks cleanly inside closed vehicle cabins (zero heads sticking through roofs).
    /// </summary>
    public class CompanionFollower : MonoBehaviour
    {
        public Transform? Leader;
        public Vector3 FollowOffset = new Vector3(-2.6f, 0f, -0.8f);
        public float WalkSpeed = 2.05f;
        public float RunSpeed = 5.4f;
        public float RunThreshold = 4.2f;
        public float StopDistance = 0.72f;
        public CompanionState State { get; private set; } = CompanionState.Idle;

        private Transform? _seat;
        private Animation? _legacy;
        private string _activeClip = "";
        private float _waveTimer;
        private Vector3 _originalScale = Vector3.one;
        private bool _hiddenForCabin;

        private static readonly string[] DefaultExcludes =
            { "jump", "death", "attack", "hit", "holding", "tall", "kick", "punch", "slash", "shoot", "clap" };

        private void Awake()
        {
            _originalScale = transform.localScale;
            _legacy = GetComponentInChildren<Animation>();
            if (_legacy != null) _legacy.enabled = true;
            PlayMatching(new[] { "idle", "standing" }, speed: 1.0f, loop: true, immediate: true);
        }

        public void BoardSeat(Transform? seat, bool hideInsideCabin = true, float seatScale = 0.45f)
        {
            if (seat == null) return;
            _seat = seat;
            State = CompanionState.Seated;
            transform.SetParent(seat, false);
            transform.localPosition = Vector3.zero;
            transform.localRotation = Quaternion.identity;
            transform.localScale = _originalScale * seatScale;
            _hiddenForCabin = hideInsideCabin;
            SetRenderersVisible(!hideInsideCabin);
            PlayMatching(new[] { "sitting", "idle", "standing" }, speed: 1.0f, loop: true, immediate: true);
        }

        public void ExitSeat(Vector3 dropWorldPos)
        {
            transform.SetParent(null, true);
            _seat = null;
            transform.localScale = _originalScale;
            if (_hiddenForCabin)
            {
                SetRenderersVisible(true);
                _hiddenForCabin = false;
            }
            transform.position = new Vector3(dropWorldPos.x, SampleSurfaceY(dropWorldPos, transform), dropWorldPos.z);
            State = CompanionState.Idle;
            PlayMatching(new[] { "idle", "standing" }, speed: 1.0f, loop: true, immediate: true);
        }

        public void PlayWave(float seconds = 2.0f)
        {
            _waveTimer = seconds;
            PlayMatching(new[] { "wave", "hello", "yes", "idle" }, speed: 1.0f, loop: false, immediate: false);
        }

        private void SetRenderersVisible(bool visible)
        {
            foreach (var r in GetComponentsInChildren<Renderer>(true))
                r.enabled = visible;
        }

        private void Update()
        {
            if (State == CompanionState.Seated || Leader == null) return;
            if (_waveTimer > 0f)
            {
                _waveTimer -= Time.deltaTime;
                return;
            }

            Vector3 desired = Leader.position + Leader.TransformDirection(FollowOffset);
            Vector3 cur = transform.position;
            Vector3 delta = new Vector3(desired.x - cur.x, 0f, desired.z - cur.z);
            float dist = delta.magnitude;

            if (dist > StopDistance)
            {
                bool shouldRun = dist > RunThreshold;
                float targetSpeed = shouldRun ? RunSpeed : WalkSpeed;
                Vector3 dir = delta / dist;
                float stepDist = Mathf.Min(dist, targetSpeed * Time.deltaTime);

                // Wall & curved palm trunk check + tangent slide (never clip inside trunks or walls!)
                Vector3 castOrigin = new Vector3(cur.x, cur.y + 0.65f, cur.z);
                Vector3 moveDir = dir;
                bool blocked = false;
                if (Physics.SphereCast(castOrigin, 0.36f, moveDir, out var hit, stepDist + 0.28f, ~0, QueryTriggerInteraction.Ignore))
                {
                    if (hit.normal.y <= 0.7f && !hit.collider.transform.IsChildOf(Leader) && hit.collider.transform != Leader && !hit.collider.transform.IsChildOf(transform))
                    {
                        Vector3 slide = Vector3.ProjectOnPlane(moveDir, new Vector3(hit.normal.x, 0f, hit.normal.z).normalized);
                        if (slide.sqrMagnitude > 0.08f && !Physics.SphereCast(castOrigin, 0.36f, slide.normalized, out _, stepDist + 0.22f, ~0, QueryTriggerInteraction.Ignore))
                            moveDir = slide.normalized;
                        else
                            blocked = true;
                    }
                }

                float actualSpeed = 0f;
                if (!blocked)
                {
                    Vector3 next = cur + moveDir * stepDist;
                    // Soft separation from sibling companions so crew never overlap
                    next = SeparateFromPeers(next, 1.65f, Time.deltaTime * 3.5f);
                    // Hard depenetration against any solid palm trunk, vehicle or building collider!
                    next = PushOutOfSolids(next, 0.38f, 1.35f);
                    // Never walk into ocean/pond or climb onto tree crowns!
                    if (!Oryon.World.OryonWorldBounds.TrySampleSafeGround(next, transform, out float gy, out bool overWater) || overWater)
                    {
                        next = cur;
                        blocked = true;
                    }
                    else
                    {
                        next.y = gy;
                    }
                    actualSpeed = new Vector3(next.x - cur.x, 0f, next.z - cur.z).magnitude / Mathf.Max(0.0001f, Time.deltaTime);
                    transform.position = next;
                }

                Quaternion targetRot = Quaternion.LookRotation(moveDir, Vector3.up);
                transform.rotation = Quaternion.Slerp(transform.rotation, targetRot, Time.deltaTime * 9f);

                if (actualSpeed > 0.12f)
                {
                    if (shouldRun && HasClip(new[] { "run", "running" }))
                    {
                        State = CompanionState.Run;
                        float spdScale = Mathf.Clamp(actualSpeed / 4.2f, 0.85f, 1.45f);
                        PlayMatching(new[] { "running", "run" }, speed: spdScale, loop: true);
                    }
                    else
                    {
                        State = CompanionState.Follow;
                        float spdScale = Mathf.Clamp(actualSpeed / 1.85f, 0.75f, 1.55f);
                        PlayMatching(new[] { "walking", "walk" }, speed: spdScale, loop: true);
                    }
                }
                else
                {
                    State = CompanionState.Idle;
                    PlayMatching(new[] { "idle", "standing" }, speed: 1.0f, loop: true);
                }
            }
            else
            {
                Vector3 grounded = SeparateFromPeers(cur, 1.65f, Time.deltaTime * 4.5f);
                grounded = PushOutOfSolids(grounded, 0.38f, 1.35f);
                grounded.y = SampleSurfaceY(grounded, transform);
                transform.position = grounded;
                State = CompanionState.Idle;
                PlayMatching(new[] { "idle", "standing" }, speed: 1.0f, loop: true);
            }
        }

        private Vector3 SeparateFromPeers(Vector3 pos, float minDist, float factor)
        {
            var peers = FindObjectsByType<CompanionFollower>();
            foreach (var p in peers)
            {
                if (p == null || p == this || p.State == CompanionState.Seated) continue;
                Vector3 away = new Vector3(pos.x - p.transform.position.x, 0f, pos.z - p.transform.position.z);
                float d = away.magnitude;
                if (d >= minDist) continue;
                if (d < 0.01f)
                {
                    float ang = (Mathf.Abs(name.GetHashCode()) % 6) * (Mathf.PI / 3f);
                    away = new Vector3(Mathf.Cos(ang), 0f, Mathf.Sin(ang));
                    d = 1f;
                }
                pos += away.normalized * ((minDist - d) * Mathf.Clamp01(factor));
            }
            return pos;
        }

        private Vector3 PushOutOfSolids(Vector3 pos, float radius, float height)
        {
            Vector3 p1 = pos + Vector3.up * (radius + 0.08f);
            Vector3 p2 = pos + Vector3.up * Mathf.Max(radius + 0.12f, height - radius);
            var cols = Physics.OverlapCapsule(p1, p2, radius, ~0, QueryTriggerInteraction.Ignore);
            foreach (var c in cols)
            {
                if (c == null || c.transform.IsChildOf(transform) || c.transform == transform) continue;
                if (Leader != null && (c.transform.IsChildOf(Leader) || c.transform == Leader)) continue;
                if (c.name.Contains("Ground") || c.name.Contains("Floor") || c.name.Contains("Road")) continue;
                // Only push out horizontally using collider closest point (never launch upward!)
                if (c.bounds.min.y > pos.y + height) continue;
                Vector3 closest = c.ClosestPoint(new Vector3(pos.x, pos.y + 0.7f, pos.z));
                Vector3 away = new Vector3(pos.x - closest.x, 0f, pos.z - closest.z);
                float d = away.magnitude;
                if (d < 0.001f)
                {
                    away = new Vector3(pos.x - c.bounds.center.x, 0f, pos.z - c.bounds.center.z);
                    d = away.magnitude;
                    if (d < 0.001f) away = Vector3.forward;
                }
                if (d < radius + 0.18f)
                    pos += away.normalized * (radius + 0.22f - d);
            }
            return pos;
        }

        private bool HasClip(string[] keywords)
        {
            return _legacy != null && !string.IsNullOrEmpty(FindClip(_legacy, keywords));
        }

        private void PlayMatching(string[] keywords, float speed = 1.0f, bool loop = true, bool immediate = false)
        {
            if (_legacy == null) return;
            string? picked = FindClip(_legacy, keywords);
            if (string.IsNullOrEmpty(picked)) return;
            var st = _legacy[picked];
            if (st == null) return;

            st.wrapMode = loop ? WrapMode.Loop : WrapMode.Once;
            st.speed = Mathf.Lerp(st.speed, speed, Time.deltaTime * 10f + 0.12f);
            st.weight = 1f;
            if (picked == _activeClip && _legacy.IsPlaying(picked)) return;

            _legacy.enabled = true;
            if (immediate || string.IsNullOrEmpty(_activeClip))
                _legacy.Play(picked);
            else
                _legacy.CrossFade(picked, 0.24f);
            _activeClip = picked;
        }

        public static float SampleSurfaceY(Vector3 worldPos, Transform? ignoreSelf = null)
        {
            Oryon.World.OryonWorldBounds.TrySampleSafeGround(worldPos, ignoreSelf, out float safeY, out _);
            return safeY;
        }

        /// <summary>
        /// Strict token-first animation clip matcher (prevents Jump_ToIdle matching "idle",
        /// WalkJump or Walk_Holding matching "walk", etc.).
        /// </summary>
        public static string? FindClip(Animation anim, string[] keywords, string[]? excludes = null)
        {
            string[] ex = excludes ?? DefaultExcludes;

            bool IsExcluded(string lower)
            {
                foreach (var kw in keywords)
                    if (lower.Contains(kw) && Array.IndexOf(ex, kw) >= 0) return false;
                foreach (var e in ex)
                    if (lower.Contains(e)) return true;
                return false;
            }

            // Pass 1: exact match on full name OR token after last '|' or '_'
            foreach (var kw in keywords)
            {
                string lk = kw.ToLowerInvariant();
                foreach (AnimationState st in anim)
                {
                    if (st == null) continue;
                    string ln = st.name.ToLowerInvariant();
                    if (IsExcluded(ln)) continue;
                    string tail = ln;
                    int bar = tail.LastIndexOf('|');
                    if (bar >= 0) tail = tail.Substring(bar + 1);
                    int us = tail.LastIndexOf('_');
                    if (us >= 0 && tail != lk) tail = tail.Substring(us + 1);
                    if (ln == lk || tail == lk) return st.name;
                }
            }

            // Pass 2: EndsWith match (e.g. Robot_Walking, Man_Walk, Female_Idle)
            foreach (var kw in keywords)
            {
                string lk = kw.ToLowerInvariant();
                foreach (AnimationState st in anim)
                {
                    if (st == null) continue;
                    string ln = st.name.ToLowerInvariant();
                    if (IsExcluded(ln)) continue;
                    if (ln.EndsWith(lk) || ln.EndsWith("_" + lk) || ln.EndsWith("|" + lk)) return st.name;
                }
            }

            // Pass 3: Safe Contains fallback (still rejecting excludes)
            foreach (var kw in keywords)
            {
                string lk = kw.ToLowerInvariant();
                foreach (AnimationState st in anim)
                {
                    if (st == null) continue;
                    string ln = st.name.ToLowerInvariant();
                    if (IsExcluded(ln)) continue;
                    if (ln.Contains(lk)) return st.name;
                }
            }
            return null;
        }
    }
}
