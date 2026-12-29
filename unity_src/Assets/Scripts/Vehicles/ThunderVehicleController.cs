#nullable enable
using System;
using UnityEngine;

namespace Oryon.Vehicles
{
    /// <summary>
    /// GTA-feel physically solid vehicle controller:
    /// - Fast acceleration, strong braking, crisp boost, speed-sensitive steering, fast auto-center return.
    /// - Subtle chassis squat/dive & corner body-roll on Model child (keeps BoxCollider & wheel pivots upright).
    /// - Non-sticky swept BoxCastAll + ComputePenetration overlap escape + tangent wall-slide.
    /// - Wrapped Quaternion.AngleAxis wheel rotation (Y steer, X axle spin) scaled directly from ground travel.
    /// - Visible SpotLight headlights, emissive lenses, red brake/taillights, enclosed cabin seats, optional flight.
    /// </summary>
    [RequireComponent(typeof(BoxCollider))]
    [RequireComponent(typeof(Rigidbody))]
    public class ThunderVehicleController : MonoBehaviour
    {
        [Header("Identity & Capabilities")]
        public string DisplayName = "Thunder";
        public bool CanFly = true;
        public bool HideRidersInsideCabin = true;
        public float RiderSeatScale = 0.45f;

        [Header("GTA Driving & Flight Tuning")]
        public float DriveSpeed = 32f;
        public float ReverseSpeed = 12f;
        public float BoostMultiplier = 1.65f;
        public float AccelerationRate = 12.5f;
        public float BrakeDecelRate = 17.5f;
        public float CoastDecelRate = 5.5f;
        public float TurnSpeed = 115f;
        public float FlySpeed = 34f;
        public float FlyLiftSpeed = 14f;
        public float CruiseAltitude = 65f;
        public LayerMask CollisionMask = ~0;

        [Header("Runtime State")]
        public bool IsOccupied { get; private set; }
        public bool IsFlying { get; private set; }
        public bool LightsOn { get; private set; } = true;
        public bool IsBraking { get; private set; }
        public bool LastMoveWasBlocked { get; private set; }
        public string LastBlockingObject { get; private set; } = "";
        public float CurrentSpeedMps => _forwardSpeed;
        public float CurrentSpeedKmh => Mathf.Abs(_forwardSpeed) * 3.6f;
        public float SteerAngleDeg => _steerAngle;
        public float WheelSpinDeg => _totalWheelSpinDeg;
        public float BodyRollDeg => _bodyRoll;
        public float BodyPitchDeg => _bodyPitch;

        [Header("Anchors & Aligned Wheel Pivots")]
        public Transform[] SeatAnchors = new Transform[4];
        public Transform[] FrontSteerPivots = new Transform[0];
        public Transform[] FrontSpinPivots = new Transform[0];
        public Transform[] RearSpinPivots = new Transform[0];
        public float[] FrontWheelRadii = new float[0];
        public float[] RearWheelRadii = new float[0];
        public Transform[] FrontWheels = new Transform[0];
        public Transform[] RearWheels = new Transform[0];

        [Header("Lights")]
        public Light[] Headlights = new Light[0];
        public Light[] TaillightGlows = new Light[0];
        public Renderer[] HeadlightLenses = new Renderer[0];
        public Renderer[] TaillightLenses = new Renderer[0];

        private float _wheelSpinWrapped;
        private float _totalWheelSpinDeg;
        private float _steerAngle;
        private float _forwardSpeed;
        private float _bodyRoll;
        private float _bodyPitch;
        private Vector3 _vel;
        private BoxCollider? _box;
        private Rigidbody? _rb;
        private Transform? _modelChild;
        private VehicleAudioEngine? _audio;
        private readonly System.Collections.Generic.List<Bounds> _overlaySurfaces = new();
        private ParticleSystem? _tireSprayL;
        private ParticleSystem? _tireSprayR;
        private float _lastGroundY;

        private VehicleAudioEngine EnsureAudio()
        {
            if (_audio == null)
            {
                _audio = GetComponent<VehicleAudioEngine>();
                if (_audio == null) _audio = gameObject.AddComponent<VehicleAudioEngine>();
            }
            return _audio;
        }

        public void PlayHorn() => EnsureAudio().PlayHorn();

        private void Awake()
        {
            _box = GetComponent<BoxCollider>();
            _rb = GetComponent<Rigidbody>();
            _modelChild = transform.Find("Model");
            if (_rb != null)
            {
                _rb.useGravity = false;
                _rb.isKinematic = true;
                _rb.interpolation = RigidbodyInterpolation.Interpolate;
                _rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
                _rb.constraints = RigidbodyConstraints.FreezeRotationX | RigidbodyConstraints.FreezeRotationZ;
            }
            AutoComputeWheelRadii();
            CacheOverlayRoadSurfaces();
            SnapToVisualSurfaceImmediate();
            SetLights(LightsOn);
        }

        private void AutoComputeWheelRadii()
        {
            if (FrontWheelRadii.Length == 0 && FrontSpinPivots.Length > 0)
            {
                FrontWheelRadii = new float[FrontSpinPivots.Length];
                for (int i = 0; i < FrontSpinPivots.Length; i++)
                    FrontWheelRadii[i] = MeasureWheelRadius(FrontSpinPivots[i]);
            }
            if (RearWheelRadii.Length == 0 && RearSpinPivots.Length > 0)
            {
                RearWheelRadii = new float[RearSpinPivots.Length];
                for (int i = 0; i < RearSpinPivots.Length; i++)
                    RearWheelRadii[i] = MeasureWheelRadius(RearSpinPivots[i]);
            }
        }

        private static float MeasureWheelRadius(Transform? pivot)
        {
            if (pivot == null) return 0.36f;
            var rs = pivot.GetComponentsInChildren<Renderer>(true);
            if (rs.Length == 0) return 0.36f;
            Bounds b = rs[0].bounds;
            for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
            return Mathf.Clamp(b.extents.y, 0.22f, 0.65f);
        }

        private void CacheOverlayRoadSurfaces()
        {
            _overlaySurfaces.Clear();
            foreach (var r in FindObjectsByType<Renderer>())
            {
                if (r == null || r.transform.IsChildOf(transform) || r is ParticleSystemRenderer) continue;
                string n = r.gameObject.name.ToLowerInvariant();
                if (!(n.Contains("road") || n.Contains("highway") || n.Contains("driveway") || n.Contains("parkinglot")
                    || n.Contains("boulevard") || n.Contains("track") || n.Contains("lane") || n.Contains("crosswalk")
                    || n.Contains("snow_pass") || n.Contains("frozenpond")))
                    continue;
                Bounds b = r.bounds;
                if (b.size.y <= 0.55f && Mathf.Max(b.size.x, b.size.z) >= 3.5f && b.max.y >= -0.15f && b.max.y <= 4.5f)
                    _overlaySurfaces.Add(b);
            }
        }

        public float SampleVisualGroundY(Vector3 worldPos)
        {
            float best = -999f;
            var hits = Physics.RaycastAll(new Vector3(worldPos.x, worldPos.y + 3.2f, worldPos.z), Vector3.down, 7.5f, CollisionMask, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < hits.Length; i++)
            {
                var h = hits[i];
                if (h.collider == null || h.collider.transform.IsChildOf(transform) || h.collider.transform == transform) continue;
                if (Oryon.World.OryonWorldBounds.IsWaterCollider(h.collider) || Oryon.World.OryonWorldBounds.IsTreeOrRoofCollider(h.collider)) continue;
                if (h.normal.y < 0.55f) continue;
                if (h.point.y <= worldPos.y + 2.2f && h.point.y >= -0.5f && h.point.y > best)
                    best = h.point.y;
            }
            for (int i = 0; i < _overlaySurfaces.Count; i++)
            {
                var b = _overlaySurfaces[i];
                if (worldPos.x >= b.min.x && worldPos.x <= b.max.x && worldPos.z >= b.min.z && worldPos.z <= b.max.z)
                    if (b.max.y > best && b.max.y <= 4.5f && b.max.y <= worldPos.y + 2.2f) best = b.max.y;
            }
            return best > -100f ? best : 0f;
        }

        public void SetInitialSpeed(float forwardSpeedMps)
        {
            _forwardSpeed = Mathf.Clamp(forwardSpeedMps, -ReverseSpeed, DriveSpeed * BoostMultiplier);
        }

        private void SnapToVisualSurfaceImmediate()
        {
            float gy = SampleVisualGroundY(transform.position);
            _lastGroundY = gy;
            if (transform.position.y < gy + 0.002f && !IsFlying)
            {
                var p = transform.position;
                p.y = gy;
                transform.position = p;
            }
        }

        private void EnsureTireSpray()
        {
            if (_tireSprayL != null && _tireSprayR != null) return;
            _tireSprayL = CreateTireSpray("TireSpray_L", new Vector3(-0.78f, 0.08f, -1.65f));
            _tireSprayR = CreateTireSpray("TireSpray_R", new Vector3( 0.78f, 0.08f, -1.65f));
        }

        private ParticleSystem CreateTireSpray(string name, Vector3 localPos)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.transform.localPosition = localPos;
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.startLifetime = 0.65f; main.startSpeed = 1.4f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.18f, 0.42f);
            main.maxParticles = 60; main.simulationSpace = ParticleSystemSimulationSpace.World;
            bool isSnow = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name.Contains("Snow");
            main.startColor = isSnow ? new Color(0.95f, 0.98f, 1f, 0.55f) : new Color(0.66f, 0.60f, 0.52f, 0.34f);
            var em = ps.emission; em.rateOverTime = 0f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Sphere; sh.radius = 0.20f;
            var r = go.GetComponent<ParticleSystemRenderer>();
            var shader = Shader.Find("Universal Render Pipeline/Particles/Unlit") ?? Shader.Find("Sprites/Default");
            var m = new Material(shader);
            m.SetInt("_SrcBlend", (int)UnityEngine.Rendering.BlendMode.SrcAlpha);
            m.SetInt("_DstBlend", (int)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            m.SetInt("_ZWrite", 0);
            m.color = main.startColor.color;
            r.material = m;
            return ps;
        }

        private void UpdateTireSpray()
        {
            if (_tireSprayL == null || _tireSprayR == null)
            {
                if (!IsOccupied || IsFlying || CurrentSpeedKmh < 18f) return;
                EnsureTireSpray();
            }
            float rate = (!IsFlying && CurrentSpeedKmh > 18f) ? Mathf.Clamp((CurrentSpeedKmh - 15f) * 0.7f, 0f, 38f) : 0f;
            var eL = _tireSprayL!.emission; eL.rateOverTime = rate;
            var eR = _tireSprayR!.emission; eR.rateOverTime = rate;
        }

        public void SetOccupied(bool occupied)
        {
            bool wasOccupied = IsOccupied;
            IsOccupied = occupied;
            if (occupied && !wasOccupied) EnsureAudio().OnEnterCar();
            if (!occupied)
            {
                if (wasOccupied) EnsureAudio().OnExitCar();
                _vel = Vector3.zero;
                _forwardSpeed = 0f;
                _bodyRoll = 0f;
                _bodyPitch = 0f;
                _steerAngle = 0f;
                IsBraking = false;
                LastMoveWasBlocked = false;
                LastBlockingObject = "";
                ApplyChassisSuspension();
                ApplyWheelTransforms();
                if (transform.position.y < 1.2f) IsFlying = false;
            }
        }

        public void ResetVisualState()
        {
            _forwardSpeed = 0f;
            _vel = Vector3.zero;
            _steerAngle = 0f;
            _wheelSpinWrapped = 0f;
            _totalWheelSpinDeg = 0f;
            _bodyRoll = 0f;
            _bodyPitch = 0f;
            ApplyChassisSuspension();
            ApplyWheelTransforms();
        }

        public void ToggleFlightMode()
        {
            if (!CanFly) return;
            IsFlying = !IsFlying;
            if (!IsFlying && transform.position.y <= 0.15f)
            {
                var p = transform.position;
                p.y = 0f;
                transform.position = p;
            }
        }

        public void ToggleLights() => SetLights(!LightsOn);

        public void SetLights(bool on)
        {
            LightsOn = on;
            foreach (var l in Headlights) if (l != null) l.enabled = on;
            foreach (var l in TaillightGlows) if (l != null) { l.enabled = on || IsBraking; l.intensity = IsBraking ? 2.8f : 1.0f; }

            foreach (var r in HeadlightLenses)
            {
                if (r == null || r.sharedMaterial == null) continue;
                var m = Application.isPlaying ? r.material : r.sharedMaterial;
                if (on) { m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", new Color(3.2f, 3.0f, 2.3f)); }
                else m.SetColor("_EmissionColor", Color.black);
            }
            UpdateTaillightEmission();
        }

        private void UpdateTaillightEmission()
        {
            bool glow = LightsOn || IsBraking;
            float power = IsBraking ? 4.2f : (LightsOn ? 1.5f : 0f);
            foreach (var r in TaillightLenses)
            {
                if (r == null || r.sharedMaterial == null) continue;
                var m = Application.isPlaying ? r.material : r.sharedMaterial;
                if (glow) { m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", new Color(power, 0.08f, 0.05f)); }
                else m.SetColor("_EmissionColor", Color.black);
            }
            foreach (var l in TaillightGlows)
            {
                if (l != null) { l.enabled = glow; l.intensity = IsBraking ? 3.5f : 1.0f; }
            }
        }

        public void StepControl(float throttle, float steer, float vertical, bool boost, float dt)
        {
            if (dt <= 0f) return;
            float mult = boost ? BoostMultiplier : 1.0f;
            float prevSpd = _forwardSpeed;
            IsBraking = (throttle < -0.05f && _forwardSpeed > 0.6f) || (throttle > 0.05f && _forwardSpeed < -0.6f);

            if (CanFly && (IsFlying || vertical > 0.1f))
            {
                IsFlying = true;
                float targetFwd = FlySpeed * mult * throttle;
                _forwardSpeed = Mathf.Lerp(_forwardSpeed, targetFwd, dt * 4.5f);
                Vector3 desiredVel = transform.forward * _forwardSpeed + Vector3.up * (vertical * FlyLiftSpeed * mult);
                _vel = Vector3.Lerp(_vel, desiredVel, dt * 4.5f);
                TryMoveWithCollision(_vel * dt);
                transform.Rotate(0f, steer * TurnSpeed * 0.85f * dt, 0f, Space.World);

                Vector3 e = transform.eulerAngles;
                float zBank = Mathf.LerpAngle(e.z, -steer * 18f, dt * 5f);
                float xPitch = Mathf.LerpAngle(e.x, -throttle * 6f, dt * 5f);
                transform.eulerAngles = new Vector3(xPitch, e.y, zBank);

                if (transform.position.y < 0.03f && vertical <= 0f)
                {
                    var p = transform.position;
                    p.y = 0f;
                    transform.position = p;
                    transform.eulerAngles = new Vector3(0f, transform.eulerAngles.y, 0f);
                    IsFlying = false;
                }
                _bodyRoll = 0f;
                _bodyPitch = 0f;
            }
            else
            {
                float maxFwd = DriveSpeed * mult;
                float targetSpd = (throttle >= 0f ? maxFwd : ReverseSpeed * mult) * throttle;
                float rate = IsBraking ? BrakeDecelRate : (Mathf.Abs(throttle) > 0.05f ? AccelerationRate * (boost ? 1.25f : 1.0f) : CoastDecelRate);
                _forwardSpeed = Mathf.MoveTowards(_forwardSpeed, targetSpd, rate * dt);
                if (Mathf.Abs(throttle) < 0.02f && Mathf.Abs(_forwardSpeed) < 0.10f) _forwardSpeed = 0f;

                float distMoved = TryMoveWithCollision(transform.forward * (_forwardSpeed * dt));

                // Speed-sensitive steering: nimble low-speed turns, stable straight sweeps at high speed
                if (Mathf.Abs(_forwardSpeed) > 0.15f)
                {
                    float dirSign = _forwardSpeed >= 0f ? 1f : -1f;
                    float lowRamp = Mathf.Clamp01(Mathf.Abs(_forwardSpeed) / 3.5f);
                    float highDamp = Mathf.Lerp(1.0f, 0.70f, Mathf.Clamp01(Mathf.Abs(_forwardSpeed) / (DriveSpeed * 1.4f)));
                    transform.Rotate(0f, steer * TurnSpeed * dirSign * lowRamp * highDamp * dt, 0f, Space.World);
                    DepenetrateIfTurnedIntoWall();
                }

                var p = transform.position;
                float gCenter = SampleVisualGroundY(p);
                float gFront = SampleVisualGroundY(p + transform.forward * 1.6f);
                float gRear = SampleVisualGroundY(p - transform.forward * 1.6f);
                float targetY = Mathf.Max(gCenter, (gFront + gRear) * 0.5f);
                _lastGroundY = Mathf.Lerp(_lastGroundY, targetY, Mathf.Clamp01(dt * 18f));
                p.y = Mathf.Max(_lastGroundY, targetY);
                transform.position = p;
                float slopePitch = Mathf.Clamp(-Mathf.Atan2(gFront - gRear, 3.2f) * Mathf.Rad2Deg, -16f, 16f);
                transform.eulerAngles = new Vector3(Mathf.LerpAngle(transform.eulerAngles.x, slopePitch, Mathf.Clamp01(dt * 10f)), transform.eulerAngles.y, 0f);

                // Crisp wrapped wheel spin from real forward distance (positive X rolls top of wheel toward +Z forward)
                float avgRadius = GetAverageWheelRadius();
                float sign = _forwardSpeed >= 0f ? 1f : -1f;
                float deltaDeg = (distMoved * sign / Mathf.Max(0.18f, avgRadius)) * Mathf.Rad2Deg;
                _totalWheelSpinDeg += deltaDeg;
                _wheelSpinWrapped = Mathf.Repeat(_wheelSpinWrapped + deltaDeg, 360f);

                // Subtle GTA suspension body-roll & squat/dive on Model child only
                float accelVal = (_forwardSpeed - prevSpd) / dt;
                float speedFrac = Mathf.Clamp01(Mathf.Abs(_forwardSpeed) / Mathf.Max(1f, DriveSpeed));
                float targetRoll = Mathf.Clamp(-steer * 4.5f * speedFrac, -5.5f, 5.5f);
                float targetPitch = Mathf.Clamp(-accelVal * 0.25f, -3.5f, 3.5f);
                _bodyRoll = Mathf.Lerp(_bodyRoll, targetRoll, Mathf.Clamp01(dt * 8f));
                _bodyPitch = Mathf.Lerp(_bodyPitch, targetPitch, Mathf.Clamp01(dt * 8f));
            }

            // Crisp steering wheel auto-return to center when A/D released (no crooked sideways drift!)
            float steerTarget = Mathf.Abs(steer) > 0.05f ? steer * 32f : 0f;
            float steerRate = Mathf.Abs(steer) > 0.05f ? 11f : 14f;
            _steerAngle = Mathf.Lerp(_steerAngle, steerTarget, Mathf.Clamp01(dt * steerRate));

            ApplyChassisSuspension();
            ApplyWheelTransforms();
            UpdateTaillightEmission();
            UpdateTireSpray();
            if (_audio != null || IsOccupied)
                EnsureAudio().UpdateRpm(CurrentSpeedKmh, boost, IsFlying, dt);
        }

        private void ApplyChassisSuspension()
        {
            if (_modelChild == null) _modelChild = transform.Find("Model");
            if (_modelChild != null && !IsFlying)
            {
                // Tilt Model slightly for body-roll/squat around base center without disturbing BoxCollider or wheel pivots
                _modelChild.localRotation = Quaternion.Euler(_bodyPitch, 0f, _bodyRoll);
            }
        }

        public void ApplyWheelTransforms()
        {
            Quaternion steerQ = Quaternion.AngleAxis(_steerAngle, Vector3.up);
            Quaternion spinQ = Quaternion.AngleAxis(_wheelSpinWrapped, Vector3.right);
            for (int i = 0; i < FrontSteerPivots.Length; i++)
                if (FrontSteerPivots[i] != null) FrontSteerPivots[i].localRotation = steerQ;
            for (int i = 0; i < FrontSpinPivots.Length; i++)
                if (FrontSpinPivots[i] != null) FrontSpinPivots[i].localRotation = spinQ;
            for (int i = 0; i < RearSpinPivots.Length; i++)
                if (RearSpinPivots[i] != null) RearSpinPivots[i].localRotation = spinQ;
        }

        private static bool IsFlatGroundOrIgnorable(Collider col)
        {
            if (col == null || col.isTrigger) return true;
            string n = col.gameObject.name.ToLowerInvariant();
            if (Oryon.World.OryonWorldBounds.IsWaterCollider(col)) return false;
            return n.Contains("ground") || n.Contains("road") || n.Contains("driveway")
                || n.Contains("sidewalk") || n.Contains("lane") || n.Contains("crosswalk")
                || n.Contains("boulevard") || n.Contains("highway") || n.Contains("track")
                || n.Contains("lot") || n.Contains("bridge") || n.Contains("ramp")
                || n.Contains("snow_pass") || n.Contains("frozenpond") || n.Contains("terrain")
                || n.Contains("door_trigger") || n.Contains("curb") || n.Contains("base");
        }

        private (Vector3 center, Vector3 halfExtents) GetTightSweepBox()
        {
            if (_box == null) _box = GetComponent<BoxCollider>();
            if (_box == null) return (transform.position + Vector3.up * 1.0f, new Vector3(0.9f, 0.7f, 2.0f));
            Vector3 worldCenter = transform.TransformPoint(_box.center);
            Vector3 halfExtents = Vector3.Scale(_box.size * 0.5f, new Vector3(
                Mathf.Abs(transform.lossyScale.x),
                Mathf.Abs(transform.lossyScale.y),
                Mathf.Abs(transform.lossyScale.z)
            ));
            halfExtents.x = Mathf.Max(0.25f, halfExtents.x * 0.82f);
            halfExtents.z = Mathf.Max(0.30f, halfExtents.z * 0.90f);
            halfExtents.y = Mathf.Clamp(halfExtents.y * 0.55f, 0.35f, 0.85f);
            worldCenter.y = transform.position.y + halfExtents.y + 0.55f;
            return (worldCenter, halfExtents);
        }

        private void DepenetrateIfTurnedIntoWall()
        {
            if (_box == null) _box = GetComponent<BoxCollider>();
            if (_box == null) return;
            var (wc, he) = GetTightSweepBox();
            var cols = Physics.OverlapBox(wc, he, transform.rotation, CollisionMask, QueryTriggerInteraction.Ignore);
            foreach (var col in cols)
            {
                if (col == null || col.transform.IsChildOf(transform) || col.transform == transform || IsFlatGroundOrIgnorable(col))
                    continue;
                if (Physics.ComputePenetration(_box, transform.position, transform.rotation, col, col.transform.position, col.transform.rotation, out Vector3 sepDir, out float sepDist))
                {
                    if (sepDir.y < 0.7f && sepDist > 0.002f && sepDist < 1.2f)
                    {
                        sepDir.y = 0f;
                        if (sepDir.sqrMagnitude > 0.001f)
                            transform.position += sepDir.normalized * (sepDist + 0.01f);
                    }
                }
            }
        }

        public float TryMoveWithCollision(Vector3 displacement)
        {
            LastMoveWasBlocked = false;
            LastBlockingObject = "";
            float dispMag = displacement.magnitude;
            if (dispMag < 0.0001f) return 0f;

            if (_box == null) _box = GetComponent<BoxCollider>();
            Vector3 dir = displacement / dispMag;

            if (_box == null)
            {
                transform.position += displacement;
                return dispMag;
            }

            var (worldCenter, halfExtents) = GetTightSweepBox();
            const float skin = 0.03f;
            float allowedDist = dispMag;
            Vector3 blockNormal = Vector3.zero;
            string hitName = "";

            var overlaps = Physics.OverlapBox(worldCenter, halfExtents, transform.rotation, CollisionMask, QueryTriggerInteraction.Ignore);
            foreach (var col in overlaps)
            {
                if (col == null || col.transform.IsChildOf(transform) || col.transform == transform || IsFlatGroundOrIgnorable(col))
                    continue;
                if (Physics.ComputePenetration(_box, transform.position, transform.rotation, col, col.transform.position, col.transform.rotation, out Vector3 sepDir, out float sepDist))
                {
                    if (sepDir.y > 0.72f) continue;
                    Vector3 flatSep = new Vector3(sepDir.x, 0f, sepDir.z).normalized;
                    if (Vector3.Dot(dir, flatSep) >= -0.05f) continue;
                    allowedDist = 0f;
                    blockNormal = flatSep;
                    hitName = col.gameObject.name;
                    LastMoveWasBlocked = true;
                }
            }

            if (allowedDist > 0f)
            {
                var hits = Physics.BoxCastAll(worldCenter, halfExtents, dir, transform.rotation, dispMag + skin, CollisionMask, QueryTriggerInteraction.Ignore);
                foreach (var h in hits)
                {
                    if (h.collider == null || h.collider.transform.IsChildOf(transform) || h.collider.transform == transform || IsFlatGroundOrIgnorable(h.collider))
                        continue;
                    if (h.normal.y > 0.72f || h.distance <= 0.001f) continue;
                    Vector3 flatN = new Vector3(h.normal.x, 0f, h.normal.z);
                    if (flatN.sqrMagnitude < 0.001f) continue;
                    flatN.Normalize();
                    if (Vector3.Dot(dir, flatN) >= -0.05f) continue;
                    float candidate = Mathf.Max(0f, h.distance - skin);
                    if (candidate < allowedDist)
                    {
                        allowedDist = candidate;
                        blockNormal = flatN;
                        hitName = h.collider.gameObject.name;
                        LastMoveWasBlocked = true;
                    }
                }
            }

            Vector3 move = dir * allowedDist;
            transform.position += move;
            LastBlockingObject = hitName;

            if (LastMoveWasBlocked && allowedDist < dispMag)
            {
                float rem = dispMag - allowedDist;
                Vector3 slideDir = Vector3.ProjectOnPlane(dir, blockNormal);
                if (slideDir.sqrMagnitude > 0.04f && Mathf.Abs(Vector3.Dot(dir, blockNormal)) < 0.94f)
                {
                    slideDir.Normalize();
                    var (swCenter, swHalf) = GetTightSweepBox();
                    var sHits = Physics.BoxCastAll(swCenter, swHalf, slideDir, transform.rotation, rem * 0.75f + skin, CollisionMask, QueryTriggerInteraction.Ignore);
                    bool slideBlocked = false;
                    foreach (var sh in sHits)
                    {
                        if (sh.collider == null || sh.collider.transform.IsChildOf(transform) || IsFlatGroundOrIgnorable(sh.collider)) continue;
                        if (sh.normal.y > 0.72f || sh.distance <= 0.001f) continue;
                        Vector3 sn = new Vector3(sh.normal.x, 0f, sh.normal.z).normalized;
                        if (Vector3.Dot(slideDir, sn) < -0.10f) { slideBlocked = true; break; }
                    }
                    if (!slideBlocked)
                    {
                        transform.position += slideDir * (rem * 0.75f);
                        allowedDist += rem * 0.75f;
                    }
                }
                if (Mathf.Abs(Vector3.Dot(dir, blockNormal)) >= 0.75f)
                    _forwardSpeed *= 0.20f;
            }

            return new Vector3(move.x, 0f, move.z).magnitude;
        }

        private float GetAverageWheelRadius()
        {
            float sum = 0f; int cnt = 0;
            foreach (var r in FrontWheelRadii) if (r > 0.05f) { sum += r; cnt++; }
            foreach (var r in RearWheelRadii) if (r > 0.05f) { sum += r; cnt++; }
            return cnt > 0 ? sum / cnt : 0.42f;
        }
    }
}
