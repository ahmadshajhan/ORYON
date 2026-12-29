#nullable enable
using System;
using System.Collections.Generic;
using UnityEngine;

namespace Oryon.AI
{
    public enum CrowState { Perched, TakingOff, BoidsSoar, SwoopPeck }

    /// <summary>
    /// True Craig Reynolds Boids Flocking + Perch/Takeoff + Swoop-Peck Crow AI!
    /// Uses individual rigged bird_01.fbx agents (Separation + Alignment + Cohesion + Bounds + Real Wing-Flap).
    /// Perched crows scatter into flight when Hero walks close, and bold crows occasionally swoop down to peck near Hero!
    /// Must live in BoidsFlockAI.cs for clean Unity serialization.
    /// </summary>
    public class BoidsFlockAI : MonoBehaviour
    {
        public static event Action<string>? OnCrowPeck;

        private static readonly List<BoidsFlockAI> AllBirds = new();
        private static float _nextGlobalPeckTime;

        public Transform? PlayerHero;
        public Vector3 FlockCenter = new(0f, 13.5f, -4f);
        public float FlockRadius = 24f;
        public float MinAltitude = 6.5f;
        public float MaxAltitude = 21.0f;
        public float CruiseSpeed = 8.5f;
        public float SwoopSpeed = 13.5f;
        public bool StartsPerched;
        public bool CanSwoopPeck = true;

        public CrowState State { get; private set; } = CrowState.BoidsSoar;
        public int PeckCount { get; private set; }

        private Vector3 _vel;
        private Vector3 _perchPos;
        private float _stateTimer;
        private float _peckCooldown;
        private float _wingPhase;
        private static float _nextGlobalCawTime;
        private float _glideTimer;
        private bool _isGliding;
        private Animation? _anim;
        private Animator? _animator;

        private void OnEnable() => AllBirds.Add(this);
        private void OnDisable() => AllBirds.Remove(this);

        private void Awake()
        {
            _perchPos = transform.position;
            _wingPhase = UnityEngine.Random.Range(0f, 6.28f);
            _anim = GetComponentInChildren<Animation>();
            _animator = GetComponentInChildren<Animator>();
            if (StartsPerched)
            {
                State = CrowState.Perched;
                _vel = Vector3.zero;
            }
            else
            {
                State = CrowState.BoidsSoar;
                float a = UnityEngine.Random.Range(0f, 6.28f);
                _vel = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * CruiseSpeed;
            }
            _peckCooldown = UnityEngine.Random.Range(8f, 18f);
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f) return;
            if (_peckCooldown > 0f) _peckCooldown -= dt;
            if (_stateTimer > 0f) _stateTimer -= dt;

            // Natural soar-and-glide cadence (real crows flap briskly, then glide gracefully on thermals!)
            if (State == CrowState.BoidsSoar)
            {
                _glideTimer -= dt;
                if (_glideTimer <= 0f)
                {
                    _isGliding = !_isGliding;
                    _glideTimer = _isGliding ? UnityEngine.Random.Range(1.2f, 2.8f) : UnityEngine.Random.Range(2.2f, 4.5f);
                }
            }
            else _isGliding = false;

            float flapTempo = State switch
            {
                CrowState.Perched => 0.05f,
                CrowState.TakingOff => 2.55f,
                CrowState.SwoopPeck => 2.15f,
                _ => _isGliding ? 0.14f : (1.35f + Mathf.Sin(Time.time * 0.9f + _wingPhase) * 0.25f)
            };
            if (_animator != null) _animator.speed = flapTempo;
            if (_anim != null && _anim.clip != null)
            {
                var st = _anim[_anim.clip.name];
                if (st != null) st.speed = flapTempo;
            }

            switch (State)
            {
                case CrowState.Perched:
                    UpdatePerched(dt);
                    break;
                case CrowState.TakingOff:
                    UpdateTakeOff(dt);
                    break;
                case CrowState.SwoopPeck:
                    UpdateSwoopPeck(dt);
                    break;
                default:
                    UpdateBoidsSoar(dt);
                    break;
            }
        }

        private void UpdatePerched(float dt)
        {
            // Peck on ground gently while perched!
            _wingPhase += dt * 3.8f;
            float headDip = Mathf.Abs(Mathf.Sin(_wingPhase)) > 0.72f ? 18f : 0f;
            transform.eulerAngles = new Vector3(headDip, transform.eulerAngles.y, 0f);

            if (PlayerHero != null && Vector3.Distance(transform.position, PlayerHero.position) < 8.5f)
            {
                TriggerTakeOff();
                // Alert nearby perched crows to scatter together!
                foreach (var b in AllBirds)
                    if (b != null && b != this && b.State == CrowState.Perched && Vector3.Distance(b.transform.position, transform.position) < 9.5f)
                        b.TriggerTakeOff();
            }
        }

        public void TriggerTakeOff()
        {
            State = CrowState.TakingOff;
            _stateTimer = 1.6f;
            if (Time.time >= _nextGlobalCawTime)
            {
                _nextGlobalCawTime = Time.time + UnityEngine.Random.Range(6f, 12f);
                Oryon.World.NatureAudioEngine.Current?.PlayCrowCaw(0.32f);
            }
            Vector3 away = PlayerHero != null ? (transform.position - PlayerHero.position).normalized : Vector3.forward;
            away.y = 0f;
            _vel = (away.normalized * 5.2f) + Vector3.up * 6.2f;
        }

        private void UpdateTakeOff(float dt)
        {
            transform.position += _vel * dt;
            _vel = Vector3.Lerp(_vel, _vel.normalized * CruiseSpeed, dt * 1.5f);
            if (_vel.sqrMagnitude > 0.1f)
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(_vel.normalized, Vector3.up), dt * 6f);
            if (_stateTimer <= 0f || transform.position.y >= MinAltitude + 1.5f)
                State = CrowState.BoidsSoar;
        }

        private void UpdateBoidsSoar(float dt)
        {
            Vector3 sep = Vector3.zero, ali = Vector3.zero, coh = Vector3.zero;
            int nSep = 0, nNbr = 0;

            foreach (var other in AllBirds)
            {
                if (other == null || other == this || other.State == CrowState.Perched) continue;
                Vector3 diff = transform.position - other.transform.position;
                float d = diff.magnitude;
                if (d < 0.01f || d > 11.0f) continue;
                ali += other._vel;
                coh += other.transform.position;
                nNbr++;
                if (d < 3.6f) { sep += diff.normalized / d; nSep++; }
            }

            Vector3 steer = Vector3.zero;
            if (nSep > 0) steer += (sep / nSep) * 14.0f;
            if (nNbr > 0)
            {
                steer += ((ali / nNbr) - _vel) * 1.35f;
                steer += (((coh / nNbr) - transform.position).normalized * CruiseSpeed - _vel) * 0.85f;
            }

            // Soft cylindrical sky-bounds containment around FlockCenter
            Vector3 toCtr = FlockCenter - transform.position;
            float horiz = new Vector2(toCtr.x, toCtr.z).magnitude;
            if (horiz > FlockRadius)
                steer += new Vector3(toCtr.x, 0f, toCtr.z).normalized * ((horiz - FlockRadius) * 1.4f);
            if (transform.position.y < MinAltitude) steer += Vector3.up * 12f;
            if (transform.position.y > MaxAltitude) steer += Vector3.down * 10f;

            _vel += steer * dt;
            float spd = _vel.magnitude;
            if (spd < 4.5f) _vel = _vel.normalized * 4.5f;
            if (spd > CruiseSpeed * 1.25f) _vel = _vel.normalized * (CruiseSpeed * 1.25f);

            Vector3 prevFwd = transform.forward;
            transform.position += _vel * dt;
            if (_vel.sqrMagnitude > 0.1f)
            {
                Quaternion target = Quaternion.LookRotation(_vel.normalized, Vector3.up);
                // Natural banking roll into turns!
                float turnCross = Vector3.Cross(prevFwd, _vel.normalized).y;
                target *= Quaternion.Euler(0f, 0f, Mathf.Clamp(-turnCross * 95f, -38f, 38f));
                transform.rotation = Quaternion.Slerp(transform.rotation, target, dt * 5.2f);
            }

            // Occasional bold crow swoop-peck toward Hero (flock-wide 26s cooldown — ZERO spam!)
            if (CanSwoopPeck && _peckCooldown <= 0f && Time.time >= _nextGlobalPeckTime && PlayerHero != null)
            {
                float d = Vector3.Distance(transform.position, PlayerHero.position);
                if (d < 14f && d > 5.0f)
                {
                    _nextGlobalPeckTime = Time.time + 26f;
                    State = CrowState.SwoopPeck;
                    _stateTimer = 2.6f;
                    _peckCooldown = UnityEngine.Random.Range(32f, 48f);
                }
            }
        }

        private void UpdateSwoopPeck(float dt)
        {
            if (PlayerHero == null || _stateTimer <= 0f) { State = CrowState.BoidsSoar; return; }
            Vector3 target = PlayerHero.position + Vector3.up * 1.2f;
            Vector3 toT = target - transform.position;
            float dist = toT.magnitude;
            _vel = Vector3.Lerp(_vel, toT.normalized * SwoopSpeed, dt * 5.5f);
            transform.position += _vel * dt;
            if (_vel.sqrMagnitude > 0.1f)
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(_vel.normalized, Vector3.up), dt * 8f);

            if (dist < 1.9f)
            {
                PeckCount++;
                _nextGlobalPeckTime = Time.time + 28f;
                Oryon.World.NatureAudioEngine.Current?.PlayCrowCaw(0.42f);
                OnCrowPeck?.Invoke("CAW! Crow swooped nearby — keep moving!");
                State = CrowState.TakingOff;
                _stateTimer = 1.4f;
                _vel = ((transform.position - PlayerHero.position).normalized * 7.0f) + Vector3.up * 8.0f;
            }
        }
    }
}
