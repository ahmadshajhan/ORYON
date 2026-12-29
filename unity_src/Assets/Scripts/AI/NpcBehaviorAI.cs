#nullable enable
using Oryon.Vehicles;
using UnityEngine;

namespace Oryon.AI
{
    public enum NpcArchetype { Commuter, Stroller, FriendlyNeighbor, Jogger, PlayfulDog }
    public enum NpcGoal { StrollRoute, JogExercise, PauseAndObserve, SocialGreet, FleeFastCar, PlayFollowHero }

    /// <summary>
    /// Open-world Utility AI + FSM + Steering brain for pedestrians & yard dog.
    /// Every character scores competing goals continuously (Threat Avoidance > Player Social Greet >
    /// Personality Pause/Jog/Play > Route Stroll) with stride-synced Legacy animations, peer spacing,
    /// and solid SphereCast obstacle avoidance. Must live in NpcBehaviorAI.cs for clean serialization.
    /// </summary>
    public class NpcBehaviorAI : MonoBehaviour
    {
        [Header("Identity & Personality")]
        public string NpcName = "Citizen";
        public NpcArchetype Archetype = NpcArchetype.Stroller;
        public Transform? PlayerHero;

        [Header("Route & Movement")]
        public Vector3[] Waypoints = new Vector3[0];
        public float WalkSpeed = 1.25f;
        public float JogSpeed = 2.85f;
        public float NaturalWalkStride = 1.30f;
        public float NaturalRunStride = 3.00f;
        public float MinPauseSeconds = 1.6f;
        public float MaxPauseSeconds = 4.0f;
        public float GreetRadius = 4.2f;
        public float CarThreatRadius = 8.5f;

        public static event System.Action<string, string>? OnCharacterSpeak;

        public NpcGoal ActiveGoal { get; private set; } = NpcGoal.StrollRoute;
        public string ActiveClipName => _activeClip;
        private bool _spokeThisGreet;

        private Animation? _anim;
        private string _activeClip = "";
        private int _wpIndex;
        private float _decisionTimer;
        private float _goalTimer;
        private float _greetCooldown;
        private Vector3 _threatDir = Vector3.zero;
        private readonly System.Collections.Generic.List<Vector3> _astarPath = new();
        private int _astarIdx;
        private int _plannedForWp = -1;
        private ThunderVehicleController[] _cars = new ThunderVehicleController[0];

        private void Awake()
        {
            _anim = GetComponentInChildren<Animation>();
            if (_anim != null) _anim.enabled = true;
            _cars = FindObjectsByType<ThunderVehicleController>();
            _decisionTimer = Random.Range(0.05f, 0.25f);
            // If spawned directly on Waypoints[0], advance immediately so NPC walks on frame 1 instead of pausing!
            if (Waypoints.Length >= 2 && FlatDistance(transform.position, Waypoints[0]) < 0.65f)
                _wpIndex = 1;
            PlayBest(new[] { "idle", "standing" }, 1.0f, true, immediate: true);
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f) return;
            if (_greetCooldown > 0f) _greetCooldown -= dt;
            if (_goalTimer > 0f) _goalTimer -= dt;

            _decisionTimer -= dt;
            if (_decisionTimer <= 0f)
            {
                _decisionTimer = 0.25f;
                ActiveGoal = SelectHighestUtilityGoal();
            }

            switch (ActiveGoal)
            {
                case NpcGoal.FleeFastCar:
                    ExecuteFleeCar(dt);
                    break;
                case NpcGoal.SocialGreet:
                    ExecuteGreetPlayer(dt);
                    break;
                case NpcGoal.PlayFollowHero:
                    ExecutePlayFollowHero(dt);
                    break;
                case NpcGoal.PauseAndObserve:
                    ExecutePauseAndObserve(dt);
                    break;
                case NpcGoal.JogExercise:
                    ExecuteRoute(JogSpeed, run: true, dt);
                    break;
                default:
                    ExecuteRoute(WalkSpeed, run: false, dt);
                    break;
            }
        }

        /// <summary>
        /// Utility AI scorer: picks the highest-priority realistic behavior for this NPC archetype.
        /// </summary>
        public NpcGoal SelectHighestUtilityGoal()
        {
            float uThreat = ScoreCarThreat(out _threatDir);
            float uGreet = ScorePlayerGreet();
            float uPlay = ScoreDogPlay();
            float uPause = ScorePause();
            float uJog = ScoreJog();
            float uStroll = 0.45f;

            NpcGoal best = NpcGoal.StrollRoute;
            float bestScore = uStroll;
            void Consider(NpcGoal g, float s) { if (s > bestScore) { bestScore = s; best = g; } }
            Consider(NpcGoal.JogExercise, uJog);
            Consider(NpcGoal.PauseAndObserve, uPause);
            Consider(NpcGoal.PlayFollowHero, uPlay);
            Consider(NpcGoal.SocialGreet, uGreet);
            Consider(NpcGoal.FleeFastCar, uThreat);
            return best;
        }

        private float ScoreCarThreat(out Vector3 escapeDir)
        {
            escapeDir = Vector3.zero;
            if (Archetype == NpcArchetype.PlayfulDog) return 0f;
            float best = 0f;
            foreach (var car in _cars)
            {
                if (car == null || car.CurrentSpeedKmh < 18f) continue;
                Vector3 toNpc = transform.position - car.transform.position;
                toNpc.y = 0f;
                float d = toNpc.magnitude;
                if (d > CarThreatRadius || d < 0.05f) continue;
                float closing = Vector3.Dot(car.transform.forward, toNpc / d);
                if (closing < 0.35f) continue;
                float score = Mathf.Clamp01(1.0f - d / CarThreatRadius) * 1.4f;
                if (score > best)
                {
                    best = score;
                    // Step sideways perpendicular to approaching car lane!
                    Vector3 side = Vector3.Cross(Vector3.up, car.transform.forward);
                    if (Vector3.Dot(side, toNpc) < 0f) side = -side;
                    escapeDir = side.normalized;
                }
            }
            return best;
        }

        private float ScorePlayerGreet()
        {
            if (Archetype == NpcArchetype.PlayfulDog || PlayerHero == null) return 0f;
            float baseAffinity = Archetype switch
            {
                NpcArchetype.FriendlyNeighbor => 0.88f,
                NpcArchetype.Stroller => 0.78f,
                NpcArchetype.Commuter => 0.60f,
                _ => 0.50f
            };
            // Keep greeting active for full duration before applying cooldown!
            if (ActiveGoal == NpcGoal.SocialGreet && _goalTimer > 0f) return baseAffinity;
            if (_greetCooldown > 0f) return 0f;
            float d = FlatDistance(transform.position, PlayerHero.position);
            if (d > GreetRadius) return 0f;
            _goalTimer = Random.Range(2.0f, 3.2f);
            return baseAffinity;
        }

        private float ScoreDogPlay()
        {
            if (Archetype != NpcArchetype.PlayfulDog || PlayerHero == null) return 0f;
            float d = FlatDistance(transform.position, PlayerHero.position);
            // Only chase hero on open lawn (Z=6..18, X=-4..10) so Bruno stays clear of road/tree/fence!
            bool heroOnLawn = PlayerHero.position.x > -4.5f && PlayerHero.position.x < 9.5f
                && PlayerHero.position.z > 6.5f && PlayerHero.position.z < 18.2f;
            if (heroOnLawn && d < 8.0f && d > 1.7f) return 0.82f;
            return 0f;
        }

        private float ScorePause()
        {
            if (ActiveGoal == NpcGoal.PauseAndObserve && _goalTimer > 0f) return 0.68f;
            return 0f;
        }

        private float ScoreJog()
        {
            if (Archetype == NpcArchetype.Jogger) return 0.62f;
            return 0f;
        }

        private void ExecuteFleeCar(float dt)
        {
            Vector3 dir = _threatDir.sqrMagnitude > 0.01f ? _threatDir : transform.forward;
            MoveWithAvoidance(dir, JogSpeed * 1.15f, run: true, dt);
        }

        private void ExecuteGreetPlayer(float dt)
        {
            if (PlayerHero != null)
            {
                Vector3 toHero = PlayerHero.position - transform.position;
                toHero.y = 0f;
                if (toHero.sqrMagnitude > 0.05f)
                    transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(toHero.normalized, Vector3.up), dt * 7f);
            }
            string[] social = Archetype == NpcArchetype.Stroller
                ? new[] { "clapping", "hello", "wave", "idle" }
                : new[] { "hello", "wave", "yes", "clapping", "idle" };
            PlayBest(social, 1.0f, loop: false);
            if (!_spokeThisGreet)
            {
                _spokeThisGreet = true;
                string line = Archetype switch
                {
                    NpcArchetype.FriendlyNeighbor => $"Hey Ahmad! Lovely breeze today — press E at the cottage porch anytime!",
                    NpcArchetype.Stroller => $"Good day! The flower garden looks so fresh!",
                    NpcArchetype.Commuter => $"Heading down the avenue — watch out for traffic!",
                    NpcArchetype.Jogger => $"Keeping up the morning jog! Nice ride!",
                    _ => "Hi Ahmad!"
                };
                OnCharacterSpeak?.Invoke(NpcName, line);
            }
            if (_goalTimer <= 0f)
            {
                _spokeThisGreet = false;
                _greetCooldown = 14f;
                ActiveGoal = NpcGoal.StrollRoute;
            }
        }

        private void ExecutePlayFollowHero(float dt)
        {
            if (PlayerHero == null) { ExecuteRoute(WalkSpeed, false, dt); return; }
            Vector3 toHero = PlayerHero.position - transform.position;
            toHero.y = 0f;
            if (toHero.magnitude < 1.8f)
            {
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(toHero.normalized, Vector3.up), dt * 8f);
                PlayBest(new[] { "idle", "eating" }, 1.0f, true);
                return;
            }
            MoveWithAvoidance(toHero.normalized, WalkSpeed * 1.15f, run: false, dt);
        }

        private void ExecutePauseAndObserve(float dt)
        {
            if (Archetype == NpcArchetype.FriendlyNeighbor)
                PlayBest(new[] { "dance", "idle", "standing" }, 0.9f, true);
            else if (Archetype == NpcArchetype.PlayfulDog)
                PlayBest(new[] { "eating", "idle" }, 1.0f, true);
            else
                PlayBest(new[] { "idle", "standing" }, 1.0f, true);

            if (_goalTimer <= 0f) ActiveGoal = Archetype == NpcArchetype.Jogger ? NpcGoal.JogExercise : NpcGoal.StrollRoute;
        }

        private void ExecuteRoute(float speed, bool run, float dt)
        {
            if (Waypoints.Length < 2)
            {
                PlayBest(new[] { "idle", "standing" }, 1.0f, true);
                return;
            }
            Vector3 wp = Waypoints[_wpIndex];
            Vector3 steerTarget = wp;
            if (OryonAStarGrid.Current != null && _plannedForWp != _wpIndex)
            {
                _plannedForWp = _wpIndex;
                _astarIdx = 0;
                OryonAStarGrid.Current.FindPath(transform.position, wp, _astarPath);
            }
            if (_astarIdx < _astarPath.Count)
            {
                Vector3 node = _astarPath[_astarIdx];
                if (FlatDistance(transform.position, node) < 1.1f) _astarIdx++;
                else steerTarget = node;
            }
            Vector3 delta = new Vector3(steerTarget.x - transform.position.x, 0f, steerTarget.z - transform.position.z);
            if (FlatDistance(transform.position, wp) < 0.75f)
            {
                _wpIndex = (_wpIndex + 1) % Waypoints.Length;
                _plannedForWp = -1;
                _goalTimer = Random.Range(MinPauseSeconds, MaxPauseSeconds);
                ActiveGoal = NpcGoal.PauseAndObserve;
                PlayBest(new[] { "idle", "eating", "standing" }, 1.0f, true);
                return;
            }
            if (delta.sqrMagnitude < 0.01f) return;
            MoveWithAvoidance(delta.normalized, speed, run, dt);
        }

        private void MoveWithAvoidance(Vector3 dir, float speed, bool run, float dt)
        {
            Vector3 cur = transform.position;
            float step = speed * dt;
            float radius = Archetype == NpcArchetype.PlayfulDog ? 0.28f : 0.34f;
            float probeY = Archetype == NpcArchetype.PlayfulDog ? 0.38f : 0.85f;

            bool blocked = false;
            if (Physics.SphereCast(new Vector3(cur.x, cur.y + probeY, cur.z), radius, dir, out var hit, step + 0.55f, ~0, QueryTriggerInteraction.Ignore))
            {
                if (hit.normal.y <= 0.7f && !hit.collider.transform.IsChildOf(transform) && hit.collider.transform != transform && !hit.collider.isTrigger)
                    blocked = true;
            }

            if (blocked)
            {
                // Steer politely sideways instead of freezing on spot
                Vector3 side = Vector3.Cross(Vector3.up, dir);
                if (!Physics.SphereCast(new Vector3(cur.x, cur.y + probeY, cur.z), radius, side, out _, step + 0.6f, ~0, QueryTriggerInteraction.Ignore))
                    dir = (dir * 0.4f + side * 0.8f).normalized;
                else
                {
                    PlayBest(new[] { "idle", "standing" }, 1.0f, true);
                    return;
                }
            }

            Vector3 next = cur + dir * step;
            // Keep NPCs strictly on dry walkable ground (never walk into ocean/pond or onto tree crowns!)
            if (!Oryon.World.OryonWorldBounds.TrySampleSafeGround(next, transform, out float safeY, out bool overWater) || overWater)
            {
                _wpIndex = (_wpIndex + 1) % Mathf.Max(1, Waypoints.Length);
                PlayBest(new[] { "idle", "standing" }, 1.0f, true);
                return;
            }
            next.y = safeY;
            transform.position = next;
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir, Vector3.up), dt * 7.5f);

            if (run)
                PlayBest(new[] { "run", "running", "gallop", "walk" }, Mathf.Clamp(speed / NaturalRunStride, 0.85f, 1.35f), true);
            else
                PlayBest(new[] { "walk", "walking" }, Mathf.Clamp(speed / NaturalWalkStride, 0.75f, 1.40f), true);
        }

        private void PlayBest(string[] kws, float speed, bool loop, bool immediate = false)
        {
            if (_anim == null) return;
            string? clip = CompanionFollower.FindClip(_anim, kws);
            if (string.IsNullOrEmpty(clip)) return;
            var st = _anim[clip];
            if (st == null) return;
            st.wrapMode = loop ? WrapMode.Loop : WrapMode.Once;
            st.speed = Mathf.Lerp(st.speed, speed, Time.deltaTime * 10f + 0.12f);
            st.weight = 1f;
            if (clip == _activeClip && _anim.IsPlaying(clip)) return;
            _anim.enabled = true;
            if (immediate || string.IsNullOrEmpty(_activeClip)) _anim.Play(clip);
            else _anim.CrossFade(clip, 0.24f);
            _activeClip = clip;
        }

        private static float FlatDistance(Vector3 a, Vector3 b)
        {
            float dx = a.x - b.x, dz = a.z - b.z;
            return Mathf.Sqrt(dx * dx + dz * dz);
        }
    }
}
