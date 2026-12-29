#nullable enable
using System;
using Oryon.Vehicles;
using Oryon.World;
using UnityEngine;

namespace Oryon.AI
{
    public enum AnimalDiet { Herbivore, SmallForager, Predator }
    public enum AnimalState { Wander, SeekGrass, GrazeEat, RestIdle, FleeThreat, StalkPrey, AlertWatch }

    /// <summary>
    /// Algorithmic GTA-style Utility AI + FSM + Steering brain for EVERY animal in the ecosystem:
    /// - Utility scoring across Hunger (seeks real GrazingPatch nodes, plays Eating clip & shrinks grass!),
    ///   Fear (flees speeding cars, Lioness, or close Hero), Curiosity/Patrol, Rest, and Predator Stalk/Chase.
    /// - Works cleanly on BOTH Legacy-animated GLBs (Cow, Horse, Stag, Deer, Donkey, Fox, Frog, Cat)
    ///   AND high-detail static GLBs (Lioness, Rabbit, Kiwi) with natural procedural hop/prowl/peck motion!
    /// Must live in AnimalBrainAI.cs for clean Unity serialization.
    /// </summary>
    public class AnimalBrainAI : MonoBehaviour
    {
        public static event Action<string>? OnAnimalAlert;

        public string Species = "Cow";
        public AnimalDiet Diet = AnimalDiet.Herbivore;
        public Transform? PlayerHero;
        public Vector3[] PatrolPoints = new Vector3[0];
        public float WalkSpeed = 1.25f;
        public float RunSpeed = 3.2f;
        public float StrideSpeed = 1.3f;
        public float HopHeight = 0f; // >0 for Rabbit/Frog procedural hop!
        public float CarFearRadius = 9.0f;
        public float PredatorFearRadius = 14.0f;
        public float HeroShyRadius = 0f; // >0 for shy wild Rabbit/Deer/Kiwi

        [Header("Live Utility Needs")]
        [Range(0f, 1f)] public float Hunger = 0.55f;
        [Range(0f, 1f)] public float Fatigue = 0.15f;

        public AnimalState State { get; private set; } = AnimalState.Wander;
        public int TimesGrazed { get; private set; }
        public int AlertCount { get; private set; }

        private Animation? _anim;
        private string _activeClip = "";
        private int _wp;
        private static float _nextGlobalAlertTime;

        private float _stateTimer;
        private float _decisionTimer;
        private float _alertCooldown;
        private float _hopPhase;
        private float _baseY;
        private GrazingPatch? _targetPatch;
        private Vector3 _threatPos;
        private Transform? _preyTarget;
        private ThunderVehicleController[] _cars = new ThunderVehicleController[0];
        private GrazingPatch[] _patches = new GrazingPatch[0];
        private AnimalBrainAI[] _peers = new AnimalBrainAI[0];

        private void Awake()
        {
            _baseY = transform.position.y;
            _anim = GetComponentInChildren<Animation>();
            if (_anim != null) _anim.enabled = true;
            _cars = FindObjectsByType<ThunderVehicleController>();
            _patches = FindObjectsByType<GrazingPatch>();
            _peers = FindObjectsByType<AnimalBrainAI>();
            _decisionTimer = UnityEngine.Random.Range(0.05f, 0.35f);
            Hunger = UnityEngine.Random.Range(0.45f, 0.85f);
            if (PatrolPoints.Length >= 2 && FlatDist(transform.position, PatrolPoints[0]) < 0.8f)
                _wp = 1;
            PlayClip(new[] { "idle", "eating", "standing" }, 1.0f, true);
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f) return;

            if (_alertCooldown > 0f) _alertCooldown -= dt;
            if (_stateTimer > 0f) _stateTimer -= dt;
            Hunger = Mathf.Clamp01(Hunger + (Diet == AnimalDiet.Predator ? 0.008f : 0.024f) * dt);
            Fatigue = Mathf.Clamp01(Fatigue + (State == AnimalState.RestIdle ? -0.06f : 0.012f) * dt);

            _decisionTimer -= dt;
            if (_decisionTimer <= 0f)
            {
                _decisionTimer = 0.30f;
                State = ScoreNextState();
            }

            switch (State)
            {
                case AnimalState.FleeThreat: ExecuteFlee(dt); break;
                case AnimalState.StalkPrey:  ExecuteStalk(dt); break;
                case AnimalState.SeekGrass:  ExecuteSeekGrass(dt); break;
                case AnimalState.GrazeEat:   ExecuteGraze(dt); break;
                case AnimalState.RestIdle:   ExecuteRest(dt); break;
                case AnimalState.AlertWatch: ExecuteAlertWatch(dt); break;
                default:                     ExecuteWander(dt); break;
            }
        }

        public AnimalState ScoreNextState()
        {
            // Refresh patches lazily if scene loaded dynamically
            if (_patches.Length == 0) _patches = FindObjectsByType<GrazingPatch>();

            // 1) Immediate Survival: Flee speeding car or close predator!
            if (Diet != AnimalDiet.Predator && HasDanger(out _threatPos))
                return AnimalState.FleeThreat;

            // 2) Keep active grazing bite going smoothly for full timer
            if (State == AnimalState.GrazeEat && _stateTimer > 0f && _targetPatch != null && _targetPatch.IsAvailable)
                return AnimalState.GrazeEat;

            // 3) Predator Utility: stalk prey / curious Hero outside safe camp ring
            if (Diet == AnimalDiet.Predator && FindPrey(out _preyTarget))
                return AnimalState.StalkPrey;

            // 4) Herbivore / SmallForager Utility: Hunger -> seek real GrazingPatch!
            if (Diet != AnimalDiet.Predator && Hunger > 0.42f && FindNearestPatch(out var p))
            {
                _targetPatch = p;
                float d = FlatDist(transform.position, p.transform.position);
                if (d <= p.EatRadius)
                {
                    _stateTimer = UnityEngine.Random.Range(3.2f, 5.5f);
                    return AnimalState.GrazeEat;
                }
                return AnimalState.SeekGrass;
            }

            // 5) Rest if fatigued
            if (Fatigue > 0.72f || (State == AnimalState.RestIdle && _stateTimer > 0f))
            {
                if (_stateTimer <= 0f) _stateTimer = UnityEngine.Random.Range(2.0f, 3.8f);
                return AnimalState.RestIdle;
            }

            return AnimalState.Wander;
        }

        private bool HasDanger(out Vector3 danger)
        {
            danger = Vector3.zero;
            foreach (var car in _cars)
            {
                if (car == null || car.CurrentSpeedKmh < 16f) continue;
                if (FlatDist(transform.position, car.transform.position) < CarFearRadius)
                {
                    danger = car.transform.position;
                    return true;
                }
            }
            foreach (var peer in _peers)
            {
                if (peer == null || peer == this || peer.Diet != AnimalDiet.Predator) continue;
                if (FlatDist(transform.position, peer.transform.position) < PredatorFearRadius)
                {
                    danger = peer.transform.position;
                    return true;
                }
            }
            if (HeroShyRadius > 0f && PlayerHero != null && FlatDist(transform.position, PlayerHero.position) < HeroShyRadius)
            {
                danger = PlayerHero.position;
                return true;
            }
            return false;
        }

        private bool FindPrey(out Transform? prey)
        {
            prey = null;
            float best = 18.0f;
            foreach (var peer in _peers)
            {
                if (peer == null || peer == this || peer.Diet == AnimalDiet.Predator) continue;
                float d = FlatDist(transform.position, peer.transform.position);
                if (d < best) { best = d; prey = peer.transform; }
            }
            // Only large predators (e.g. Lioness) watch Hero — small Foxes stay wary/peaceful!
            if (PlayerHero != null && Species != "Fox")
            {
                float d = FlatDist(transform.position, PlayerHero.position);
                if (d < 13.0f && d > 3.6f && d < best) { prey = PlayerHero; }
            }
            return prey != null;
        }

        private bool FindNearestPatch(out GrazingPatch? bestPatch)
        {
            bestPatch = null;
            float bestD = 32f;
            foreach (var gp in _patches)
            {
                if (gp == null || !gp.IsAvailable) continue;
                float d = FlatDist(transform.position, gp.transform.position);
                if (d < bestD) { bestD = d; bestPatch = gp; }
            }
            return bestPatch != null;
        }

        private void ExecuteSeekGrass(float dt)
        {
            if (_targetPatch == null || !_targetPatch.IsAvailable) { State = AnimalState.Wander; return; }
            Vector3 d = _targetPatch.transform.position - transform.position; d.y = 0f;
            if (d.magnitude <= _targetPatch.EatRadius)
            {
                State = AnimalState.GrazeEat;
                _stateTimer = UnityEngine.Random.Range(3.5f, 5.8f);
                return;
            }
            MoveWithSteer(d.normalized, WalkSpeed, run: false, dt);
        }

        private void ExecuteGraze(float dt)
        {
            if (_targetPatch == null) { State = AnimalState.Wander; return; }
            Vector3 toP = _targetPatch.transform.position - transform.position; toP.y = 0f;
            if (toP.sqrMagnitude > 0.05f)
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(toP.normalized, Vector3.up), dt * 5f);

            // Real biomass consumption + hunger reduction!
            _targetPatch.Consume(0.14f * dt);
            Hunger = Mathf.Max(0f, Hunger - 0.16f * dt);
            if (_anim != null)
                PlayClip(new[] { "eating", "eat", "idle" }, 1.0f, true);
            else
            {
                // Procedural head-dip pecking/nibbling for static GLBs (Rabbit, Kiwi)
                _hopPhase += dt * 4.2f;
                Vector3 e = transform.eulerAngles;
                transform.eulerAngles = new Vector3(12f + Mathf.Sin(_hopPhase) * 9f, e.y, 0f);
            }

            if (_stateTimer <= 0f || !_targetPatch.IsAvailable || Hunger < 0.08f)
            {
                TimesGrazed++;
                Vector3 e = transform.eulerAngles;
                transform.eulerAngles = new Vector3(0f, e.y, 0f);
                State = AnimalState.Wander;
            }
        }

        private void ExecuteFlee(float dt)
        {
            Vector3 away = transform.position - _threatPos; away.y = 0f;
            away = away.sqrMagnitude > 0.01f ? away.normalized : transform.forward;
            MoveWithSteer(away, RunSpeed, run: true, dt);
        }

        private void ExecuteStalk(float dt)
        {
            if (_preyTarget == null) { State = AnimalState.Wander; return; }
            Vector3 toP = _preyTarget.position - transform.position; toP.y = 0f;
            float dist = toP.magnitude;
            if (dist < 4.0f)
            {
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(toP.normalized, Vector3.up), dt * 6f);
                if (_alertCooldown <= 0f && Time.time >= _nextGlobalAlertTime && Species != "Fox")
                {
                    _alertCooldown = 30f;
                    _nextGlobalAlertTime = Time.time + 26f;
                    AlertCount++;
                    OnAnimalAlert?.Invoke($"{Species} is watching closely nearby — keep distance!");
                }
                PlayClip(new[] { "idle", "roar" }, 1.0f, true);
                return;
            }
            MoveWithSteer(toP.normalized, WalkSpeed * 1.15f, run: dist > 8.5f, dt);
        }

        private void ExecuteRest(float dt)
        {
            PlayClip(new[] { "idle", "standing" }, 1.0f, true);
            if (_stateTimer <= 0f) State = AnimalState.Wander;
        }

        private void ExecuteAlertWatch(float dt)
        {
            if (PlayerHero != null)
            {
                Vector3 toH = PlayerHero.position - transform.position; toH.y = 0f;
                if (toH.sqrMagnitude > 0.05f)
                    transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(toH.normalized, Vector3.up), dt * 5f);
            }
            PlayClip(new[] { "idle" }, 1.0f, true);
        }

        private void ExecuteWander(float dt)
        {
            if (PatrolPoints.Length < 2) { PlayClip(new[] { "idle", "eating" }, 1.0f, true); return; }
            Vector3 wp = PatrolPoints[_wp];
            Vector3 delta = wp - transform.position; delta.y = 0f;
            if (delta.magnitude < 0.85f)
            {
                _wp = (_wp + 1) % PatrolPoints.Length;
                _stateTimer = UnityEngine.Random.Range(1.4f, 3.0f);
                State = AnimalState.RestIdle;
                return;
            }
            MoveWithSteer(delta.normalized, WalkSpeed, run: false, dt);
        }

        private void MoveWithSteer(Vector3 dir, float speed, bool run, float dt)
        {
            // Keep animals politely out of cabin walls, boulders & pond via SphereCast avoidance!
            float probeY = Mathf.Max(0.45f, transform.localScale.y * 0.5f);
            if (Physics.SphereCast(new Vector3(transform.position.x, probeY, transform.position.z), 0.42f, dir, out var hit, speed * dt + 0.85f, ~0, QueryTriggerInteraction.Ignore))
            {
                if (hit.normal.y < 0.65f && !hit.collider.transform.IsChildOf(transform) && hit.collider.transform != transform)
                {
                    Vector3 side = Vector3.Cross(Vector3.up, dir);
                    dir = (dir * 0.25f + side * 0.95f).normalized;
                }
            }

            Vector3 next = transform.position + dir * (speed * dt);
            // Reject water bodies & tree crowns — turn around smoothly onto dry terrain!
            if (!OryonWorldBounds.TrySampleSafeGround(next, transform, out float groundY, out bool overWater) || overWater)
            {
                Vector3 back = -dir;
                Vector3 alt = transform.position + back * (speed * dt);
                if (OryonWorldBounds.TrySampleSafeGround(alt, transform, out float g2, out bool w2) && !w2)
                {
                    next = alt;
                    groundY = g2;
                    dir = back;
                    if (PatrolPoints.Length > 1) _wp = (_wp + 1) % PatrolPoints.Length;
                }
                else
                {
                    PlayClip(new[] { "idle", "eating" }, 1.0f, true);
                    return;
                }
            }
            _baseY = Mathf.Lerp(_baseY, groundY, Mathf.Clamp01(dt * 12f));
            _hopPhase += dt * (run ? 8.2f : 5.6f);
            // Crisp grounded hopping for rabbits/frogs (clamped low & realistic, zero floating!)
            float lift = HopHeight > 0.01f ? Mathf.Abs(Mathf.Sin(_hopPhase)) * Mathf.Min(HopHeight, 0.24f) : 0f;
            next.y = _baseY + lift;
            transform.position = next;

            float pitch = HopHeight > 0.01f ? Mathf.Cos(_hopPhase) * -6f : 0f;
            float roll = _anim == null ? Mathf.Sin(_hopPhase * 0.8f) * 2.0f : 0f;
            transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(dir, Vector3.up) * Quaternion.Euler(pitch, 0f, roll), dt * 6.5f);

            if (run) PlayClip(new[] { "gallop", "run", "running", "walk" }, Mathf.Clamp(speed / Mathf.Max(0.5f, StrideSpeed * 1.8f), 0.8f, 1.4f), true);
            else PlayClip(new[] { "walk", "walking", "trot" }, Mathf.Clamp(speed / Mathf.Max(0.4f, StrideSpeed), 0.75f, 1.35f), true);
        }

        private void PlayClip(string[] kws, float speed, bool loop)
        {
            if (_anim == null) return;
            string? clip = CompanionFollower.FindClip(_anim, kws);
            if (string.IsNullOrEmpty(clip)) return;
            var st = _anim[clip];
            if (st == null) return;
            st.wrapMode = loop ? WrapMode.Loop : WrapMode.Once;
            st.speed = speed; st.weight = 1f;
            if (clip == _activeClip && _anim.IsPlaying(clip)) return;
            _anim.enabled = true;
            if (string.IsNullOrEmpty(_activeClip)) _anim.Play(clip);
            else _anim.CrossFade(clip, 0.16f);
            _activeClip = clip;
        }

        private static float FlatDist(Vector3 a, Vector3 b)
        {
            float dx = a.x - b.x, dz = a.z - b.z;
            return Mathf.Sqrt(dx * dx + dz * dz);
        }
    }
}
