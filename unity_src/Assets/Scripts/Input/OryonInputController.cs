#nullable enable
using Oryon.AI;
using Oryon.Core;
using Oryon.Vehicles;
using Oryon.World;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace Oryon.Input
{
    public enum OryonInputMode { Walk, Drive, Fly, Map, Menu }

    /// <summary>
    /// Unified Input System controller for Walk (CharacterController collision), Drive/Fly (ANY vehicle!),
    /// Day/Dusk/Night (T), Headlights (L), Camera (V), World Map (M), Pause Menu (Esc), sleek HUD & radar minimap.
    /// Keys run ONLY when Unity window is focused (§11 Safety).
    /// </summary>
    public class OryonInputController : MonoBehaviour
    {
        public Transform? Hero;
        public ThunderVehicleController? Thunder; // Primary vehicle ref
        public ThunderVehicleController[] Vehicles = new ThunderVehicleController[0];
        public CompanionFollower[] Companions = new CompanionFollower[0];
        public DayNightAtmosphere? Atmosphere;
        public DecemberAtmosphere? Weather;
        public LaptopBatteryMonitor? Battery;
        public Camera? MainCam;
        public OryonBackendBridge? Bridge;

        public OryonInputMode Mode { get; private set; } = OryonInputMode.Walk;
        public ThunderVehicleController? ActiveVehicle { get; private set; }
        public float WalkSpeed = 2.75f;
        public float RunSpeed = 6.2f;
        public float WalkAccel = 14.0f;
        public float WalkDecel = 18.0f;
        public float JumpVelocity = 6.2f;
        public float Gravity = -18.0f;

        private Vector3 _walkVel;
        private float _vy;
        private float _stepAudioTimer;
        private float _voiceWalkTimer;
        private bool _voiceRun;
        private bool _voiceJumpPending;
        private float _camYaw = 180f;
        private float _camPitch = 15f;
        private float _mouseOrbitIdleTimer = 99f;
        private bool _mouseSteerAssist = true;
        private bool _cursorFreeForUi;
        private int _camPreset;
        public float CameraYaw => _camYaw;
        public Vector3 WalkVelocity => _walkVel;
        private float _hiTimer = 14f;
        private string _heroToast = "";
        private float _toastTimer;
        private string _chatInput = "";
        private string _mapFilter = "";
        private Animation? _heroAnim;
        private CharacterController? _heroCC;
        private string _heroClip = "";
        private Vector3 _heroBaseScale = Vector3.one;
        private bool _heroHiddenForCabin;
        private OryonAutopilotController? _autopilot;
        public OryonAutopilotController? Autopilot => _autopilot;
        private float _baseDriveSpeed = 32f;
        private Texture2D? _solidTex;
        private GUIStyle? _panelStyle;
        private GUIStyle? _labelStyle;
        private GUIStyle? _titleStyle;
        private GUIStyle? _toastStyle;

        private void Start()
        {
            if (Hero != null)
            {
                _heroBaseScale = Hero.localScale;
                _heroAnim = Hero.GetComponentInChildren<Animation>();
                _heroCC = Hero.GetComponent<CharacterController>();
                PlayHeroClip(new[] { "idle" });
            }
            if (Bridge != null)
            {
                Bridge.OnWorldCommand += HandleVoiceCommand;
                Bridge.OnAgentSpoken += HandleNpcSpeak;
            }
            if (Battery != null) Battery.OnBatteryAlert += HandleBatteryAlert;
            NpcBehaviorAI.OnCharacterSpeak += HandleNpcSpeak;
            CampfireFlicker.OnFireBurn += HandleFireBurn;
            BoidsFlockAI.OnCrowPeck += HandleCrowPeck;
            AnimalBrainAI.OnAnimalAlert += HandleAnimalAlert;
            // Auto-discover ALL drivable vehicles in scene (including upgraded Beetle/Herbie & ShowCars!)
            var foundCars = FindObjectsByType<ThunderVehicleController>();
            if (foundCars.Length > 0) Vehicles = foundCars;
            else if (Vehicles.Length == 0 && Thunder != null) Vehicles = new[] { Thunder };

            if (UnityEngine.SceneManagement.SceneManager.GetActiveScene().name == "Space_Moon")
                Gravity = -5.8f;

            _autopilot = GetComponent<OryonAutopilotController>();
            if (_autopilot == null) _autopilot = gameObject.AddComponent<OryonAutopilotController>();
            _autopilot.Bind(this);

            _solidTex = new Texture2D(1, 1);
            _solidTex.SetPixel(0, 0, Color.white);
            _solidTex.Apply();
        }

        private void OnDestroy()
        {
            if (Bridge != null)
            {
                Bridge.OnWorldCommand -= HandleVoiceCommand;
                Bridge.OnAgentSpoken -= HandleNpcSpeak;
            }
            if (Battery != null) Battery.OnBatteryAlert -= HandleBatteryAlert;
            NpcBehaviorAI.OnCharacterSpeak -= HandleNpcSpeak;
            CampfireFlicker.OnFireBurn -= HandleFireBurn;
            BoidsFlockAI.OnCrowPeck -= HandleCrowPeck;
            AnimalBrainAI.OnAnimalAlert -= HandleAnimalAlert;
            if (_solidTex != null) Destroy(_solidTex);
        }

        private void HandleFireBurn(string msg)
        {
            ShowToast(msg, 3.0f);
            foreach (var c in Companions) if (c != null) c.PlayWave(1.6f);
        }

        private void HandleCrowPeck(string msg) => ShowToast(msg, 3.2f);
        private void HandleAnimalAlert(string msg) => ShowToast(msg, 3.2f);

        private void HandleNpcSpeak(string speaker, string line)
        {
            ShowToast($"{speaker}: {line}", 4.2f);
        }

        private void HandleBatteryAlert(string msg)
        {
            ShowToast(msg, 5.0f);
        }

        private void HandleVoiceCommand(string action, string rawJson)
        {
            if (action == "wave")
            {
                ShowToast("Raccoon: Hi Ahmad!");
                foreach (var c in Companions) if (c != null) c.PlayWave(2.2f);
            }
            else if (action == "drive_car" && Hero != null && Mode == OryonInputMode.Walk)
            {
                var nearest = FindNearestVehicle(35f) ?? Thunder;
                if (nearest != null) BoardVehicle(nearest);
            }
            else if (action == "drive_vehicle" && Hero != null)
            {
                string targetKey = OryonBackendBridge.ExtractJsonString(rawJson, "target").ToLowerInvariant();
                ThunderVehicleController? pick = null;
                foreach (var v in Vehicles)
                {
                    if (v == null) continue;
                    string vn = (v.DisplayName + " " + v.gameObject.name).ToLowerInvariant();
                    if (!string.IsNullOrEmpty(targetKey) && vn.Contains(targetKey)) { pick = v; break; }
                    if (targetKey == "beetle" && vn.Contains("herbie")) { pick = v; break; }
                }
                pick = pick ?? FindNearestVehicle(40f) ?? Thunder;
                if (pick != null)
                {
                    if (Mode == OryonInputMode.Drive || Mode == OryonInputMode.Fly) ExitVehicle();
                    BoardVehicle(pick);
                    ShowToast($"Now driving {pick.DisplayName}!");
                }
            }
            else if (action == "exit_car" && (Mode == OryonInputMode.Drive || Mode == OryonInputMode.Fly))
            {
                ExitVehicle();
            }
            else if (action == "enter_building" && Hero != null && Mode == OryonInputMode.Walk)
            {
                var portal = FindNearestDoorPortal(20f);
                if (portal != null) UseDoorPortal(portal);
                else ShowToast("Move closer to a building door first!");
            }
            else if (action == "board_cobalt")
            {
                string cur = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
                if (cur != "Earth_CobaltCity")
                {
                    SceneTravelManager.TryTravel("Earth_CobaltCity", out string msg);
                    ShowToast(msg);
                }
                else
                {
                    var cp = GameObject.Find("Cobalt_Citadel_Enter")?.GetComponent<BuildingDoorPortal>() ?? FindNearestDoorPortal(120f);
                    if (cp != null) UseDoorPortal(cp);
                    else ShowToast("Head down the north sky-bridge pier to board Cobalt Citadel!");
                }
            }
            else if (action == "goto_scene")
            {
                string sc = OryonBackendBridge.ExtractJsonString(rawJson, "scene");
                if (SceneTravelManager.TryTravel(sc, out string msg)) ShowToast(msg);
                else ShowToast(msg);
            }
            else if (action == "next_world")
            {
                TravelNextConnectedWorld();
            }
            else if (action == "turn_left")
            {
                _camYaw -= 45f;
                if (Hero != null && Mode == OryonInputMode.Walk) Hero.Rotate(0f, -45f, 0f);
                ShowToast("Turned left.");
            }
            else if (action == "turn_right")
            {
                _camYaw += 45f;
                if (Hero != null && Mode == OryonInputMode.Walk) Hero.Rotate(0f, 45f, 0f);
                ShowToast("Turned right.");
            }
            else if (action == "goto_place")
            {
                string pid = OryonBackendBridge.ExtractJsonString(rawJson, "place");
                if (OryonWorldCatalog.TryFind(pid, out var info))
                {
                    if (SceneTravelManager.TryTravel(info.SceneName, out string msg))
                        ShowToast(msg);
                    else
                        ShowToast(msg);
                }
                else
                {
                    ShowToast($"Destination queued: {pid}");
                }
            }
            else if (action == "climb_palm" && Hero != null && Mode == OryonInputMode.Walk)
            {
                var p = FindNearestPalm(16f);
                if (p != null) { p.ToggleClimb(Hero); ShowToast($"Climbing {p.Label}! (C to descend)"); }
                else ShowToast("No coconut tree nearby — head to Puranadu!");
            }
            else if (action == "shake_palm" && Hero != null)
            {
                var p = FindNearestPalm(16f);
                if (p != null) { p.ShakeAndDropCoconut(); ShowToast("Shook coconut tree! Coconut dropped!"); }
            }
            else if (action == "weather" && Weather != null)
            {
                Weather.CycleWeather();
                ShowToast($"Weather: {FormatEnumName(Weather.CurrentWeather.ToString())}");
            }
            else if (action == "stop_and_return")
            {
                _voiceWalkTimer = 0f;
                if (Mode == OryonInputMode.Drive || Mode == OryonInputMode.Fly) ExitVehicle();
                if (Hero != null) TeleportHero(new Vector3(0f, 0f, 13.5f));
            }
            else if (action == "walk")
            {
                _voiceWalkTimer = 3.5f; _voiceRun = false;
                ShowToast("Walking forward... (say stop or press W/S/A/D)");
            }
            else if (action == "run")
            {
                _voiceWalkTimer = 3.5f; _voiceRun = true;
                ShowToast("Running forward! (say stop or press W/S/A/D)");
            }
            else if (action == "jump")
            {
                _voiceJumpPending = true;
                ShowToast("Jumping!");
            }
            else if (action == "stop")
            {
                _voiceWalkTimer = 0f; _walkVel = Vector3.zero;
                _autopilot?.CancelAutopilot();
                ShowToast("Stopped.");
            }
            else if (action == "manual_control")
            {
                _autopilot?.CancelAutopilot();
                ShowToast("Manual control restored!");
            }
            else if (action == "autopilot_drive")
            {
                StartAutopilotDrive();
            }
            else if (action == "set_speed")
            {
                string modeLbl = OryonBackendBridge.ExtractJsonString(rawJson, "mode");
                float mult = 1.35f;
                if (float.TryParse(OryonBackendBridge.ExtractJsonNumber(rawJson, "delta"), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float parsedD) && parsedD > 0.1f)
                    mult = parsedD;
                string spMsg = _autopilot != null ? _autopilot.AdjustSpeed(mult, modeLbl) : $"Speed: {mult:0.0}x";
                float sc = _autopilot != null ? _autopilot.SpeedScale : mult;
                foreach (var v in Vehicles)
                    if (v != null) v.DriveSpeed = Mathf.Clamp(_baseDriveSpeed * sc, 14f, 70f);
                ShowToast(spMsg);
            }
            else if (action == "fly_to_space")
            {
                string sc = OryonBackendBridge.ExtractJsonString(rawJson, "scene");
                StartSpaceLaunch(string.IsNullOrEmpty(sc) ? "Space_SolarSystem" : sc);
            }
            else if (action == "return_to_earth")
            {
                _autopilot?.CancelAutopilot();
                SceneTravelManager.TryTravel("Earth_Home", out string msg);
                ShowToast(msg);
            }
        }

        public void StartAutopilotDrive()
        {
            if (ActiveVehicle == null && Hero != null)
            {
                var pick = FindNearestVehicle(60f) ?? Thunder;
                if (pick != null) BoardVehicle(pick);
            }
            if (ActiveVehicle != null && _autopilot != null)
            {
                _autopilot.StartHighwayAutopilot(ActiveVehicle);
                ShowToast("AI Autopilot ON — driving to next world! (WASD for manual)");
            }
            else
            {
                TravelNextConnectedWorld();
            }
        }

        public void StartSpaceLaunch(string targetSpaceScene = "Space_SolarSystem")
        {
            if (ActiveVehicle == null && Hero != null)
            {
                ThunderVehicleController? craft = null;
                foreach (var v in Vehicles)
                {
                    if (v == null) continue;
                    string n = (v.DisplayName + " " + v.gameObject.name).ToLowerInvariant();
                    if (n.Contains("rocket") || n.Contains("plane") || n.Contains("e45") || n.Contains("falcon")) { craft = v; break; }
                }
                craft = craft ?? FindNearestVehicle(80f) ?? Thunder;
                if (craft != null) BoardVehicle(craft);
            }
            if (ActiveVehicle != null && _autopilot != null)
            {
                _autopilot.StartSpaceAscent(ActiveVehicle, targetSpaceScene);
                Mode = OryonInputMode.Fly;
                ShowToast($"Launching to {targetSpaceScene.Replace("Space_", "")}!");
            }
            else
            {
                SceneTravelManager.TryTravel(targetSpaceScene, out string msg);
                ShowToast(msg);
            }
        }

        private void ShowToast(string msg, float secs = 3.2f)
        {
            _heroToast = msg;
            _toastTimer = secs;
        }

        private void TeleportHero(Vector3 pos)
        {
            if (Hero == null) return;
            if (_heroCC != null) _heroCC.enabled = false;
            Hero.position = pos;
            if (_heroCC != null) _heroCC.enabled = true;
        }

        private void Update()
        {
            if (_toastTimer > 0f) _toastTimer -= Time.deltaTime;
            _hiTimer -= Time.deltaTime;
            if (_hiTimer <= 0f)
            {
                _hiTimer = Random.Range(22f, 36f);
                string[] chatter = {
                    "Raccoon: Hey Ahmad! Lovely view today!",
                    "Robot: Breeze is calm — all village systems green.",
                    "George: Want to take Thunder for a drive?",
                    "Leela: Press E near the porch to step inside!",
                    "Raccoon: Click Puranadu anytime for palms & lake!"
                };
                ShowToast(chatter[Random.Range(0, chatter.Length)], 3.8f);
            }

            if (!Application.isFocused || (Bridge != null && Bridge.IsDesktopControlActive))
                return;

            ReadDiscreteToggles();

            if (Mode == OryonInputMode.Map || Mode == OryonInputMode.Menu)
            {
                OryonBackendBridge.ReleaseCursor();
                return;
            }

            Vector2 move = ReadMove();
            bool boost = IsShiftDown();
            bool jump = IsSpacePressed();
            bool jumpHold = IsSpaceHeld();
            bool downHold = IsCtrlHeld();

            // Cancel voice auto-move cleanly if user touches keyboard; otherwise drive Hero by voice!
            if (move.sqrMagnitude > 0.01f)
            {
                _voiceWalkTimer = 0f;
                if (_autopilot != null && _autopilot.CurrentMode != AutopilotMode.Off)
                {
                    _autopilot.CancelAutopilot();
                    ShowToast("Manual control active.");
                }
            }
            else if (_voiceWalkTimer > 0f)
            {
                _voiceWalkTimer -= Time.deltaTime;
                move = new Vector2(0f, 1f);
                boost = _voiceRun;
            }
            if (_voiceJumpPending) { jump = true; _voiceJumpPending = false; }

            if (_autopilot != null && _autopilot.CurrentMode != AutopilotMode.Off)
            {
                _autopilot.Step(Time.deltaTime);
                Mode = _autopilot.CurrentMode == AutopilotMode.AscendingToSpace ? OryonInputMode.Fly : OryonInputMode.Drive;
                UpdateCamera();
                return;
            }

            if (Mode == OryonInputMode.Walk && Hero != null && !PalmClimber.IsAnyClimbing)
            {
                StepWalk(move, boost, jump);
            }
            else if ((Mode == OryonInputMode.Drive || Mode == OryonInputMode.Fly) && ActiveVehicle != null)
            {
                float vertical = (jumpHold ? 1f : 0f) - (downHold ? 1f : 0f);
                // GTA San Andreas feel: mouse orbits freely, AND gentle mouse-look steer assist when holding W without A/D!
                float effectiveSteer = move.x;
                if (_mouseSteerAssist && Mathf.Abs(move.x) < 0.05f && move.y > 0.1f && !ActiveVehicle.IsFlying)
                {
                    float yawDiff = Mathf.DeltaAngle(ActiveVehicle.transform.eulerAngles.y, _camYaw);
                    if (Mathf.Abs(yawDiff) > 4f && Mathf.Abs(yawDiff) < 95f)
                        effectiveSteer = Mathf.Clamp(yawDiff / 36f, -0.75f, 0.75f);
                }

                ActiveVehicle.StepControl(move.y, effectiveSteer, vertical, boost, Time.deltaTime);
                Mode = ActiveVehicle.IsFlying ? OryonInputMode.Fly : OryonInputMode.Drive;
                if (ActiveVehicle.LastMoveWasBlocked && ActiveVehicle.CurrentSpeedKmh > 3f && !string.IsNullOrEmpty(ActiveVehicle.LastBlockingObject))
                    ShowToast($"{ActiveVehicle.DisplayName}: Hit {ActiveVehicle.LastBlockingObject}", 1.1f);
            }

            UpdateCamera();
        }

        private void StepWalk(Vector2 move, bool run, bool jump)
        {
            if (Hero == null) return;
            Vector3 camF = MainCam != null ? MainCam.transform.forward : Vector3.forward;
            Vector3 camR = MainCam != null ? MainCam.transform.right : Vector3.right;
            camF.y = 0f; camR.y = 0f;
            camF.Normalize(); camR.Normalize();

            Vector3 inputDir = camF * move.y + camR * move.x;
            float maxSpd = run ? RunSpeed : WalkSpeed;
            Vector3 targetVel = inputDir.sqrMagnitude > 0.001f ? inputDir.normalized * maxSpd : Vector3.zero;
            float rate = targetVel.sqrMagnitude > 0.01f ? WalkAccel : WalkDecel;
            _walkVel = Vector3.MoveTowards(_walkVel, targetVel, rate * Time.deltaTime);

            float curSpd = _walkVel.magnitude;
            if (curSpd > 0.14f)
            {
                Vector3 facing = _walkVel / curSpd;
                Hero.rotation = Quaternion.Slerp(Hero.rotation, Quaternion.LookRotation(facing, Vector3.up), Time.deltaTime * 11f);
                bool isFast = curSpd > WalkSpeed + 0.85f;
                if (isFast)
                    PlayHeroClip(new[] { "run", "walk" }, speed: Mathf.Clamp(curSpd / 5.2f, 0.85f, 1.35f));
                else
                    PlayHeroClip(new[] { "walk" }, speed: Mathf.Clamp(curSpd / 2.25f, 0.72f, 1.35f));
                if (Hero.position.y <= 0.12f)
                {
                    _stepAudioTimer -= Time.deltaTime;
                    if (_stepAudioTimer <= 0f)
                    {
                        _stepAudioTimer = isFast ? 0.24f : 0.39f;
                        NatureAudioEngine.Current?.PlayFootstep(isFast);
                    }
                }
            }
            else if (Hero.position.y <= 0.08f)
            {
                _stepAudioTimer = 0.08f;
                PlayHeroClip(new[] { "idle" }, speed: 1.0f);
            }

            bool grounded = _heroCC != null ? (_heroCC.isGrounded || Hero.position.y <= 0.08f) : Hero.position.y <= 0.04f;
            if (grounded && jump)
            {
                _vy = JumpVelocity;
                PlayHeroClip(new[] { "jump_start", "jump" }, speed: 1.0f, allowJump: true);
            }
            _vy += Gravity * Time.deltaTime;
            if (grounded && _vy < 0f) _vy = -0.5f;

            Vector3 motion = (_walkVel + Vector3.up * _vy) * Time.deltaTime;
            Vector3 nextCand = Hero.position + new Vector3(motion.x, 0f, motion.z);
            // Universal water/tree-top boundary guard: Hero cannot wade into deep ocean/pond or climb onto canopies!
            if (OryonWorldBounds.IsOverWater(nextCand, Hero))
            {
                _walkVel = Vector3.zero;
                motion.x = 0f; motion.z = 0f;
            }
            if (_heroCC != null && _heroCC.enabled)
            {
                _heroCC.Move(motion);
                if (OryonWorldBounds.TrySampleSafeGround(Hero.position, Hero, out float surfY, out bool inWater) && !inWater)
                    if (Hero.position.y < surfY) TeleportHero(new Vector3(Hero.position.x, surfY, Hero.position.z));
            }
            else
            {
                var p = Hero.position + motion;
                if (OryonWorldBounds.TrySampleSafeGround(p, Hero, out float surfY, out bool inWater) && !inWater)
                    if (p.y < surfY) { p.y = surfY; _vy = 0f; }
                Hero.position = p;
            }
        }

        private void PlayHeroClip(string[] keywords, float speed = 1.0f, bool allowJump = false)
        {
            if (_heroAnim == null) return;
            string[] excludes = allowJump
                ? new[] { "death", "attack", "hit", "holding" }
                : new[] { "jump", "death", "attack", "hit", "holding", "tall" };
            string? picked = CompanionFollower.FindClip(_heroAnim, keywords, excludes);
            if (string.IsNullOrEmpty(picked)) return;
            var st = _heroAnim[picked];
            if (st == null) return;
            st.wrapMode = allowJump ? WrapMode.Once : WrapMode.Loop;
            st.speed = speed;
            st.weight = 1f;
            if (picked == _heroClip && _heroAnim.IsPlaying(picked)) return;
            _heroAnim.enabled = true;
            if (string.IsNullOrEmpty(_heroClip)) _heroAnim.Play(picked);
            else _heroAnim.CrossFade(picked, 0.14f);
            _heroClip = picked;
        }

        /// <summary>
        /// GTA San Andreas chase camera:
        /// - While driving/flying: moving the mouse orbits freely (no right-click required!).
        /// - After 0.55s of mouse idle (or while turning on A/D), smoothly swings behind the car's bumper
        ///   so the road ahead stays centered instead of looking crooked/sideways.
        /// - Dynamic FOV rush (52 -> 64 deg) sells real speed & Shift boost!
        /// </summary>
        public void StepChaseCamera(float dt)
        {
            if (MainCam == null) return;
            bool inCar = (Mode == OryonInputMode.Drive || Mode == OryonInputMode.Fly) && ActiveVehicle != null;
            Transform? target = inCar ? ActiveVehicle!.transform : Hero;
            if (target == null) return;

            Vector2 md = ReadMouseDelta();
            bool mouseMoved = md.sqrMagnitude > 0.25f;
            if (inCar)
            {
                if (mouseMoved)
                {
                    _camYaw += md.x * 0.24f;
                    _camPitch = Mathf.Clamp(_camPitch - md.y * 0.16f, 2f, 52f);
                    _mouseOrbitIdleTimer = 0f;
                }
                else
                {
                    _mouseOrbitIdleTimer += dt;
                    // Smooth GTA auto-alignment behind the car's nose whenever mouse stops moving (faster while moving!)
                    if (_mouseOrbitIdleTimer > 0.55f)
                    {
                        float speedFactor = ActiveVehicle != null ? Mathf.Clamp01(ActiveVehicle.CurrentSpeedKmh / 20f) : 0f;
                        float alignRate = Mathf.Lerp(2.2f, 6.0f, speedFactor);
                        _camYaw = Mathf.LerpAngle(_camYaw, target.eulerAngles.y, Mathf.Clamp01(dt * alignRate));
                        _camPitch = Mathf.Lerp(_camPitch, ActiveVehicle != null && ActiveVehicle.IsFlying ? 18f : 13f, Mathf.Clamp01(dt * 3.5f));
                    }
                }
                // Exciting GTA speed FOV rush
                float targetFov = 52f + (ActiveVehicle != null ? Mathf.Clamp(ActiveVehicle.CurrentSpeedKmh * 0.11f, 0f, 13f) : 0f);
                MainCam.fieldOfView = Mathf.Lerp(MainCam.fieldOfView, targetFov, Mathf.Clamp01(dt * 6f));
            }
            else
            {
                // GTA on-foot free mouse orbit (hold Alt or press Esc/M to click HUD buttons cleanly!)
                bool altFree = IsAltHeld() || _cursorFreeForUi;
                if (!altFree && mouseMoved)
                {
                    _camYaw += md.x * 0.22f;
                    _camPitch = Mathf.Clamp(_camPitch - md.y * 0.16f, -4f, 68f);
                }
                MainCam.fieldOfView = Mathf.Lerp(MainCam.fieldOfView, 52f + (_walkVel.magnitude > 4f ? 4f : 0f), Mathf.Clamp01(dt * 6f));
            }

            float speedPull = inCar && ActiveVehicle != null ? Mathf.Clamp(ActiveVehicle.CurrentSpeedKmh * 0.025f, 0f, 2.2f) : 0f;
            float dist = _camPreset == 1 ? 4.4f : (_camPreset == 2 ? 28f : (Mode == OryonInputMode.Fly ? 20f : (inCar ? 10.5f + speedPull : 6.4f)));
            float pitch = _camPreset == 2 ? 48f : _camPitch;
            Quaternion rot = Quaternion.Euler(pitch, _camYaw, 0f);
            Vector3 focus = target.position + Vector3.up * (inCar ? 1.85f : 1.15f);
            Vector3 rayDir = -(rot * Vector3.forward);
            float safeDist = dist;
            // Camera wall-collision pullback (never clips inside house walls, fences, or interior ceiling!)
            if (Physics.SphereCast(focus, 0.28f, rayDir, out var camHit, dist, ~0, QueryTriggerInteraction.Ignore))
            {
                if (!camHit.collider.transform.IsChildOf(target) && camHit.collider.transform != target && !camHit.collider.isTrigger)
                    safeDist = Mathf.Max(1.6f, camHit.distance - 0.22f);
            }
            Vector3 desired = focus + rayDir * safeDist;
            desired.y = Mathf.Max(0.85f, desired.y);
            float followSharpness = inCar ? 11f : 10f;
            MainCam.transform.position = Vector3.Lerp(MainCam.transform.position, desired, Mathf.Clamp01(dt * followSharpness));
            MainCam.transform.LookAt(focus);
        }

        private void UpdateCamera() => StepChaseCamera(Time.deltaTime);

        private ThunderVehicleController? FindNearestVehicle(float maxDist)
        {
            if (Hero == null) return null;
            ThunderVehicleController? best = null;
            float bestD = maxDist;
            foreach (var v in Vehicles)
            {
                if (v == null) continue;
                float d = Vector3.Distance(Hero.position, v.transform.position);
                if (d < bestD) { bestD = d; best = v; }
            }
            return best;
        }

        private void BoardVehicle(ThunderVehicleController v)
        {
            if (Hero == null) return;
            ActiveVehicle = v;
            v.SetOccupied(true);
            v.SetLights(v.LightsOn || (Atmosphere != null && Atmosphere.Current != TimePreset.Day));

            if (_heroCC != null) _heroCC.enabled = false;
            var seat0 = v.SeatAnchors.Length > 0 && v.SeatAnchors[0] != null ? v.SeatAnchors[0] : v.transform;
            Hero.SetParent(seat0, false);
            Hero.localPosition = Vector3.zero;
            Hero.localRotation = Quaternion.identity;
            Hero.localScale = _heroBaseScale * v.RiderSeatScale;
            _heroHiddenForCabin = v.HideRidersInsideCabin;
            if (_heroHiddenForCabin) SetHeroRenderers(false);

            for (int i = 0; i < Companions.Length; i++)
            {
                if (Companions[i] == null) continue;
                var seat = (i + 1 < v.SeatAnchors.Length && v.SeatAnchors[i + 1] != null) ? v.SeatAnchors[i + 1] : seat0;
                Companions[i].BoardSeat(seat, v.HideRidersInsideCabin, v.RiderSeatScale);
            }
            Mode = OryonInputMode.Drive;
            _camYaw = v.transform.eulerAngles.y;
            ShowToast(v.CanFly ? $"Driving {v.DisplayName} — F/Space: Fly | L: Lights" : $"Driving {v.DisplayName} — L: Lights | Shift: Boost");
        }

        private void ExitVehicle()
        {
            if (ActiveVehicle == null || Hero == null) return;
            var v = ActiveVehicle;
            v.SetOccupied(false);
            Vector3 exitPos = FindSafeExitPosition(v);

            Hero.SetParent(null, true);
            Hero.localScale = _heroBaseScale;
            if (_heroHiddenForCabin) { SetHeroRenderers(true); _heroHiddenForCabin = false; }
            TeleportHero(exitPos);

            for (int i = 0; i < Companions.Length; i++)
            {
                if (Companions[i] == null) continue;
                Companions[i].ExitSeat(exitPos + v.transform.right * -1.4f + v.transform.forward * ((i - 1) * 1.4f));
            }
            ActiveVehicle = null;
            Mode = OryonInputMode.Walk;
            ShowToast($"Exited {v.DisplayName}.");
        }

        private Vector3 FindSafeExitPosition(ThunderVehicleController v)
        {
            Vector3[] candidates = {
                v.transform.position - v.transform.right * 2.8f,
                v.transform.position + v.transform.right * 2.8f,
                v.transform.position - v.transform.forward * 4.2f,
                v.transform.position + v.transform.forward * 4.2f
            };
            foreach (var c in candidates)
            {
                Vector3 test = new Vector3(c.x, 0.9f, c.z);
                if (!Physics.CheckSphere(test, 0.45f, ~0, QueryTriggerInteraction.Ignore))
                    return new Vector3(c.x, 0f, c.z);
            }
            return new Vector3(v.transform.position.x - 3f, 0f, v.transform.position.z);
        }

        private void SetHeroRenderers(bool visible)
        {
            if (Hero == null) return;
            foreach (var r in Hero.GetComponentsInChildren<Renderer>(true))
                r.enabled = visible;
        }

        private void ReadDiscreteToggles()
        {
            if (WasKeyPressed("escape"))
            {
                Mode = Mode == OryonInputMode.Menu ? OryonInputMode.Walk : OryonInputMode.Menu;
                OryonBackendBridge.ReleaseCursor();
                return;
            }
            if (WasKeyPressed("m"))
            {
                Mode = Mode == OryonInputMode.Map ? OryonInputMode.Walk : OryonInputMode.Map;
                return;
            }
            if (WasKeyPressed("v")) _camPreset = (_camPreset + 1) % 3;
            if (WasKeyPressed("t") && Atmosphere != null)
            {
                Atmosphere.CyclePreset();
                ShowToast($"Time of Day: {Atmosphere.Current}");
            }
            if (WasKeyPressed("r") && Weather != null)
            {
                Weather.CycleWeather();
                ShowToast($"Weather: {FormatEnumName(Weather.CurrentWeather.ToString())} (trees & roads react!)");
            }
            if (WasKeyPressed("k") && Hero != null && Mode == OryonInputMode.Walk)
            {
                var palm = FindNearestPalm(5.5f);
                if (palm != null)
                {
                    palm.ShakeAndDropCoconut();
                    ShowToast($"Shook {palm.Label}! Coconuts: {PalmClimber.TotalCoconutsCollected}");
                }
            }
            if (WasKeyPressed("l"))
            {
                if (ActiveVehicle != null)
                {
                    ActiveVehicle.ToggleLights();
                    ShowToast($"{ActiveVehicle.DisplayName} Headlights: {(ActiveVehicle.LightsOn ? "ON" : "OFF")}");
                }
                else
                {
                    bool next = Vehicles.Length > 0 && Vehicles[0] != null ? !Vehicles[0].LightsOn : true;
                    foreach (var v in Vehicles) if (v != null) v.SetLights(next);
                    ShowToast($"Headlights: {(next ? "ON" : "OFF")}");
                }
            }
            if (WasKeyPressed("h") && ActiveVehicle != null)
            {
                ActiveVehicle.PlayHorn();
                ShowToast($"*HONK HONK!* ({ActiveVehicle.DisplayName})", 1.3f);
            }
            if (WasKeyPressed("n") && NatureAudioEngine.Current != null)
            {
                NatureAudioEngine.Current.ToggleMute();
                ShowToast(NatureAudioEngine.Current.Muted ? "Sound: MUTED (N to unmute)" : "Sound: ON (soft ambient + car audio)");
            }
            if (WasKeyPressed("tab"))
            {
                _mouseSteerAssist = !_mouseSteerAssist;
                ShowToast($"Mouse-Look Steer Assist: {(_mouseSteerAssist ? "ON" : "OFF")}");
            }
            if (WasKeyPressed("g") && Hero != null)
            {
                var ag = FindNearestAgent(14f);
                if (ag != null && Bridge != null)
                {
                    string wx = Weather != null ? Weather.CurrentWeather.ToString() : "clear";
                    ShowToast($"Asking {ag.DisplayName} (Gemma 4 + Sarvam AI)...", 2.8f);
                    Bridge.AskAgentToSpeak(ag, $"Hey {ag.DisplayName}, how is your work going here?", wx);
                }
                else
                {
                    ShowToast("Walk near any citizen, companion, or animal and press G to talk!");
                }
            }
            if (WasKeyPressed("e") && Hero != null && Mode == OryonInputMode.Walk)
            {
                var tv = FindNearestTV();
                var portal = FindNearestDoorPortal();
                if (tv != null)
                {
                    string ch = tv.CycleChannel();
                    ShowToast($"TV: {ch}");
                }
                else if (portal != null) UseDoorPortal(portal);
            }
            if (WasKeyPressed("c") && Hero != null && Mode == OryonInputMode.Walk)
            {
                var palm = FindNearestPalm(4.6f);
                if (palm != null)
                {
                    palm.ToggleClimb(Hero);
                    ShowToast(palm.IsClimbing ? $"Climbing {palm.Label}! (C to descend)" : "Climbing down...");
                }
            }
            if (WasKeyPressed("enter") && Hero != null)
            {
                if (Mode == OryonInputMode.Walk)
                {
                    var near = FindNearestVehicle(7.0f);
                    if (near != null) BoardVehicle(near);
                }
                else if (Mode == OryonInputMode.Drive || Mode == OryonInputMode.Fly)
                {
                    ExitVehicle();
                }
            }
            if (WasKeyPressed("f") && ActiveVehicle != null && ActiveVehicle.CanFly)
            {
                ActiveVehicle.ToggleFlightMode();
                Mode = ActiveVehicle.IsFlying ? OryonInputMode.Fly : OryonInputMode.Drive;
                ShowToast(ActiveVehicle.IsFlying ? "Flight Mode ENGAGED!" : "Flight Mode OFF");
            }
        }

        private PalmClimber? FindNearestPalm(float overrideRadius = -1f)
        {
            if (Hero == null) return null;
            PalmClimber? best = null;
            float bestD = float.MaxValue;
            foreach (var p in FindObjectsByType<PalmClimber>())
            {
                if (p.IsClimbing) return p;
                Vector3 basePos = p.GetWorldBasePosition();
                float dx = Hero.position.x - basePos.x;
                float dz = Hero.position.z - basePos.z;
                float d = Mathf.Sqrt(dx * dx + dz * dz);
                float maxR = overrideRadius > 0f ? overrideRadius : p.InteractRadius;
                if (d <= maxR && d < bestD) { bestD = d; best = p; }
            }
            return best;
        }

        private BuildingDoorPortal? FindNearestDoorPortal(float overrideRadius = -1f)
        {
            if (Hero == null) return null;
            BuildingDoorPortal? best = null;
            float bestD = float.MaxValue;
            foreach (var p in FindObjectsByType<BuildingDoorPortal>())
            {
                float d = Vector3.Distance(Hero.position, p.transform.position);
                float maxR = overrideRadius > 0f ? overrideRadius : p.InteractRadius;
                if (d <= maxR && d < bestD) { bestD = d; best = p; }
            }
            return best;
        }

        private JepaAgentVisual? FindNearestAgent(float maxDist)
        {
            if (Hero == null) return null;
            JepaAgentVisual? best = null;
            float bestD = maxDist;
            foreach (var a in FindObjectsByType<JepaAgentVisual>())
            {
                if (a == null || a.transform == Hero) continue;
                float d = Vector3.Distance(Hero.position, a.transform.position);
                if (d < bestD) { bestD = d; best = a; }
            }
            return best;
        }

        public void ArriveDrivingSeamless(Vector3 pos, float yaw, string vehicleName, float speedMps)
        {
            var foundCars = FindObjectsByType<ThunderVehicleController>();
            if (foundCars.Length > 0) Vehicles = foundCars;
            ThunderVehicleController? pick = null;
            foreach (var v in Vehicles)
            {
                if (v != null && string.Equals(v.DisplayName, vehicleName, System.StringComparison.OrdinalIgnoreCase)) { pick = v; break; }
            }
            pick = pick ?? (Vehicles.Length > 0 ? Vehicles[0] : Thunder);
            if (pick == null) return;
            pick.transform.position = pos;
            pick.transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            BoardVehicle(pick);
            pick.SetInitialSpeed(Mathf.Max(6f, speedMps));
            _camYaw = yaw;
            if (OryonAutopilotController.PendingHighwayAutopilot && _autopilot != null)
            {
                _autopilot.StartHighwayAutopilot(pick);
                ShowToast("AI Autopilot continuing through next world!");
            }
        }

        private static readonly string[] ConnectedLoop = {
            "Earth_Home", "Earth_Puranadu", "Earth_Camping", "Earth_Meadow",
            "Earth_MotelRoad", "Earth_SnowPeak", "Earth_CobaltCity", "Earth_LastTide",
            "Earth_BridgeBay", "Earth_FantasticCity", "Earth_AbandonedCity", "Earth_FantasyVillage"
        };

        private void TravelNextConnectedWorld()
        {
            string cur = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            int idx = System.Array.IndexOf(ConnectedLoop, cur);
            string next = ConnectedLoop[(idx + 1) % ConnectedLoop.Length];
            SceneTravelManager.TryTravel(next, out string msg);
            ShowToast(msg);
        }

        private InteractiveTV? FindNearestTV()
        {
            if (Hero == null) return null;
            InteractiveTV? best = null; float bestD = float.MaxValue;
            foreach (var tv in FindObjectsByType<InteractiveTV>())
            {
                float d = Vector3.Distance(Hero.position, tv.transform.position);
                if (d <= tv.InteractRadius && d < bestD) { bestD = d; best = tv; }
            }
            return best;
        }

        private void UseDoorPortal(BuildingDoorPortal portal)
        {
            if (Hero == null) return;
            portal.DoorHinge?.Open();
            TeleportHero(portal.DestinationPosition);
            Hero.rotation = Quaternion.Euler(0f, portal.DestinationYaw, 0f);
            _camYaw = portal.DestinationYaw;
            for (int i = 0; i < Companions.Length; i++)
            {
                if (Companions[i] == null || Companions[i].State == CompanionState.Seated) continue;
                Vector3 off = new Vector3((i - 1) * 1.4f, 0f, portal.IsExitDoor ? 1.5f : -1.5f);
                Companions[i].transform.position = portal.DestinationPosition + off;
            }
            ShowToast(portal.IsExitDoor ? $"Exited {portal.Label}" : $"Entered {portal.Label} — press E at door to exit");
        }

        private void EnsureStyles()
        {
            if (_panelStyle != null) return;
            _panelStyle = new GUIStyle(GUI.skin.box) { padding = new RectOffset(10, 10, 6, 6) };
            _labelStyle = new GUIStyle(GUI.skin.label) { fontSize = 11, normal = { textColor = new Color(0.90f, 0.94f, 0.98f) } };
            _titleStyle = new GUIStyle(GUI.skin.label) { fontSize = 13, fontStyle = FontStyle.Bold, normal = { textColor = Color.white } };
            _toastStyle = new GUIStyle(GUI.skin.box) { fontSize = 13, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter, normal = { textColor = new Color(1f, 0.95f, 0.72f) } };
        }

        private void DrawRect(Rect r, Color col)
        {
            if (_solidTex == null) return;
            var prev = GUI.color;
            GUI.color = col;
            GUI.DrawTexture(r, _solidTex);
            GUI.color = prev;
        }

        private static string FormatEnumName(string raw)
        {
            if (string.IsNullOrEmpty(raw)) return raw;
            var sb = new System.Text.StringBuilder(raw.Length + 4);
            for (int i = 0; i < raw.Length; i++)
            {
                if (i > 0 && char.IsUpper(raw[i]) && !char.IsUpper(raw[i - 1])) sb.Append(' ');
                sb.Append(raw[i]);
            }
            return sb.ToString();
        }

        private void OnGUI()
        {
            EnsureStyles();
            // Sleek compact top-left status pill (zero overlap with center toast or right battery pill!)
            DrawRect(new Rect(14, 14, 434, 74), new Color(0.05f, 0.08f, 0.14f, 0.84f));
            DrawRect(new Rect(14, 14, 4, 74), new Color(0.95f, 0.65f, 0.20f, 0.98f));
            string tod = Atmosphere != null ? Atmosphere.Current.ToString() : "Dusk";
            string wName = Weather != null ? FormatEnumName(Weather.CurrentWeather.ToString()) : "Clear";
            string stateTxt = Bridge != null ? Bridge.AssistantState : "OFFLINE";
            GUI.Label(new Rect(26, 17, 414, 20), $"ORYON  ·  {Mode}  ·  {tod}  ·  {stateTxt}", _titleStyle);
            float windKmh = WindAndNatureSystem.Current != null ? WindAndNatureSystem.Current.WindSpeedKmh : 0f;
            int wetPct = Weather != null ? Mathf.RoundToInt(Weather.Wetness * 100f) : 0;
            bool muted = NatureAudioEngine.Current != null && NatureAudioEngine.Current.Muted;
            GUI.Label(new Rect(26, 36, 414, 16), $"Weather: {wName} | Wind {windKmh:0} | Wet {wetPct}% | Sound: {(muted ? "MUTE" : "ON")} (N)", _labelStyle);
            GUI.Label(new Rect(26, 52, 414, 16), "WASD Move | E Enter | G Talk AI | C Climb | R Weather | M Map", _labelStyle);
            if (Bridge != null && Bridge.JepaStepCount > 0)
            {
                GUI.Label(new Rect(26, 68, 414, 16), $"JEPA Step #{Bridge.JepaStepCount} · Loss {Bridge.LastAvgJepaLoss:F3} · Live Sarvam Voice", _labelStyle);
            }
            else if (Bridge != null && !string.IsNullOrEmpty(Bridge.LastHeard))
            {
                string heard = Bridge.LastHeard.Length > 52 ? Bridge.LastHeard.Substring(0, 52) + "..." : Bridge.LastHeard;
                GUI.Label(new Rect(26, 68, 414, 16), $"Heard: {heard}", _labelStyle);
            }

            // Sleek compact top-right Battery, Coconut Counter & 3x2 Travel Grid (fits cleanly even at narrow Game Views!)
            float rw = 186f;
            float bx = Screen.width - 196f;
            DrawRect(new Rect(bx, 14, rw, 56), new Color(0.05f, 0.08f, 0.14f, 0.84f));
            Color batCol = Battery != null && Battery.IsLow
                ? new Color(0.96f, 0.28f, 0.24f, 0.98f)
                : (Battery != null && Battery.IsCharging ? new Color(0.28f, 0.90f, 0.48f, 0.98f) : new Color(0.32f, 0.78f, 1.0f, 0.98f));
            DrawRect(new Rect(bx, 14, rw, 3), batCol);
            string batTxt = Battery != null ? Battery.DisplayText : "AC Power";
            GUI.Label(new Rect(bx + 10, 20, rw - 16, 20), $"Power: {batTxt}", _titleStyle);
            GUI.Label(new Rect(bx + 10, 42, rw - 16, 18), $"Coconuts: {PalmClimber.TotalCoconutsCollected} | R Weather", _labelStyle);

            // 1-click quick jump across ALL 6 built Earth worlds (Home, Puran., Camp, Meadow, Motel, Snow) + Map!
            float hw = 91f;
            if (GUI.Button(new Rect(bx, 74, hw, 22), "Home"))
            {
                SceneTravelManager.TryTravel("Earth_Home", out string m1);
                ShowToast(m1);
            }
            if (GUI.Button(new Rect(bx + hw + 4, 74, hw, 22), "Puran."))
            {
                SceneTravelManager.TryTravel("Earth_Puranadu", out string m2);
                ShowToast(m2);
            }
            if (GUI.Button(new Rect(bx, 100, hw, 22), "Camp"))
            {
                SceneTravelManager.TryTravel("Earth_Camping", out string m3);
                ShowToast(m3);
            }
            if (GUI.Button(new Rect(bx + hw + 4, 100, hw, 22), "Meadow"))
            {
                SceneTravelManager.TryTravel("Earth_Meadow", out string m4);
                ShowToast(m4);
            }
            if (GUI.Button(new Rect(bx, 126, hw, 22), "Motel"))
            {
                SceneTravelManager.TryTravel("Earth_MotelRoad", out string m5);
                ShowToast(m5);
            }
            if (GUI.Button(new Rect(bx + hw + 4, 126, hw, 22), "Snow"))
            {
                SceneTravelManager.TryTravel("Earth_SnowPeak", out string m6);
                ShowToast(m6);
            }
            if (GUI.Button(new Rect(bx, 152, hw, 22), "Cobalt"))
            {
                SceneTravelManager.TryTravel("Earth_CobaltCity", out string m7);
                ShowToast(m7);
            }
            if (GUI.Button(new Rect(bx + hw + 4, 152, hw, 22), "LastTide"))
            {
                SceneTravelManager.TryTravel("Earth_LastTide", out string m8);
                ShowToast(m8);
            }
            if (GUI.Button(new Rect(bx, 178, hw, 22), "BridgeBay"))
            {
                SceneTravelManager.TryTravel("Earth_BridgeBay", out string m9);
                ShowToast(m9);
            }
            if (GUI.Button(new Rect(bx + hw + 4, 178, hw, 22), "Map (M)"))
            {
                Mode = OryonInputMode.Map;
            }
            if (GUI.Button(new Rect(bx, 204, hw, 22), "Space"))
            {
                StartSpaceLaunch("Space_SolarSystem");
            }
            if (GUI.Button(new Rect(bx + hw + 4, 204, hw, 22), _autopilot != null && _autopilot.CurrentMode != AutopilotMode.Off ? "Manual" : "Auto"))
            {
                if (_autopilot != null && _autopilot.CurrentMode != AutopilotMode.Off)
                {
                    _autopilot.CancelAutopilot();
                    ShowToast("Manual control restored!");
                }
                else
                {
                    StartAutopilotDrive();
                }
            }
            DrawRect(new Rect(bx, 229, rw, 18), new Color(0.05f, 0.08f, 0.14f, 0.72f));
            GUI.Label(new Rect(bx + 8, 229, rw - 12, 16), "Alt/Esc: Mouse | G: Talk", _labelStyle);

            // Context hint near palm, enterable door, or car
            if (Mode == OryonInputMode.Walk && Hero != null)
            {
                var tv = FindNearestTV();
                var portal = FindNearestDoorPortal();
                var palm = FindNearestPalm(4.6f);
                var near = FindNearestVehicle(7.0f);
                if (tv != null)
                {
                    DrawRect(new Rect(Screen.width * 0.5f - 175, Screen.height - 96, 350, 30), new Color(0.05f, 0.08f, 0.14f, 0.88f));
                    GUI.Label(new Rect(Screen.width * 0.5f - 168, Screen.height - 91, 336, 22), $"Press E for TV ({tv.CurrentChannelName})", _toastStyle);
                }
                else if (palm != null)
                {
                    DrawRect(new Rect(Screen.width * 0.5f - 190, Screen.height - 96, 380, 30), new Color(0.05f, 0.08f, 0.14f, 0.88f));
                    GUI.Label(new Rect(Screen.width * 0.5f - 184, Screen.height - 91, 368, 22), palm.IsClimbing ? "Press C to descend Coconut Tree" : "Press C to climb  |  K to shake Coconut Tree", _toastStyle);
                }
                else if (portal != null)
                {
                    DrawRect(new Rect(Screen.width * 0.5f - 155, Screen.height - 96, 310, 30), new Color(0.05f, 0.08f, 0.14f, 0.86f));
                    GUI.Label(new Rect(Screen.width * 0.5f - 150, Screen.height - 91, 300, 22), $"Press E to {portal.PromptAction} {portal.Label}", _toastStyle);
                }
                else if (near != null)
                {
                    DrawRect(new Rect(Screen.width * 0.5f - 140, Screen.height - 96, 280, 30), new Color(0.05f, 0.08f, 0.14f, 0.84f));
                    GUI.Label(new Rect(Screen.width * 0.5f - 134, Screen.height - 91, 268, 22), $"Press Enter to drive {near.DisplayName}", _toastStyle);
                }
            }

            // Centered toast strictly BELOW top header bar (zero overlap with left OR right pills!)
            if (_toastTimer > 0f && !string.IsNullOrEmpty(_heroToast))
            {
                float tw = Mathf.Min(500f, Mathf.Max(260f, _heroToast.Length * 8.2f + 36f));
                DrawRect(new Rect(Screen.width * 0.5f - tw * 0.5f, 98, tw, 30), new Color(0.06f, 0.10f, 0.18f, 0.90f));
                GUI.Label(new Rect(Screen.width * 0.5f - tw * 0.5f + 8f, 99, tw - 16f, 28), _heroToast, _toastStyle);
            }

            // Bottom-left GTA-style compact Minimap Radar
            DrawMinimap(new Rect(14, Screen.height - 192, 132, 132));

            // Bottom-right Speedometer when driving
            if ((Mode == OryonInputMode.Drive || Mode == OryonInputMode.Fly) && ActiveVehicle != null)
            {
                Rect sr = new Rect(Screen.width - 196, Screen.height - 102, 182, 86);
                DrawRect(sr, new Color(0.05f, 0.08f, 0.14f, 0.80f));
                DrawRect(new Rect(sr.x, sr.y, sr.width, 3), new Color(0.25f, 0.78f, 1.0f, 0.95f));
                GUI.Label(new Rect(sr.x + 12, sr.y + 8, 160, 22), $"{ActiveVehicle.DisplayName}  {(ActiveVehicle.IsFlying ? "[AIR]" : "[ROAD]")}", _titleStyle);
                GUI.Label(new Rect(sr.x + 12, sr.y + 32, 160, 24), $"{ActiveVehicle.CurrentSpeedKmh:0} km/h", _titleStyle);
                GUI.Label(new Rect(sr.x + 12, sr.y + 58, 160, 18), $"Lights: {(ActiveVehicle.LightsOn ? "ON" : "OFF")}  |  Tab MouseSteer", _labelStyle);
            }

            // Bottom command input bar (compact)
            Rect bar = new Rect(158, Screen.height - 50, 440, 36);
            DrawRect(bar, new Color(0.05f, 0.08f, 0.14f, 0.76f));
            _chatInput = GUI.TextField(new Rect(bar.x + 8, bar.y + 7, 340, 22), _chatInput);
            if (GUI.Button(new Rect(bar.x + 354, bar.y + 7, 78, 22), "Send") && !string.IsNullOrWhiteSpace(_chatInput))
            {
                Bridge?.SendChatText(_chatInput);
                _chatInput = "";
            }

            if (Mode == OryonInputMode.Map)
            {
                float mw = 680f, mh = 460f;
                float mx = (Screen.width - mw) * 0.5f, my = (Screen.height - mh) * 0.5f;
                DrawRect(new Rect(mx, my, mw, mh), new Color(0.04f, 0.06f, 0.11f, 0.94f));
                GUI.Label(new Rect(mx + 16, my + 10, 620, 22), "ORYON WORLD MAP  (22 Named Earth & Space Places — press M to close)", _titleStyle);
                _mapFilter = GUI.TextField(new Rect(mx + 16, my + 38, 260, 24), _mapFilter);
                int col = 0, row = 0;
                foreach (var p in OryonWorldCatalog.Places)
                {
                    if (!string.IsNullOrEmpty(_mapFilter) && !p.Name.ToLowerInvariant().Contains(_mapFilter.ToLowerInvariant()))
                        continue;
                    var r = new Rect(mx + 16 + col * 218, my + 74 + row * 40, 206, 32);
                    if (GUI.Button(r, $"[{p.Region}] {p.Name}"))
                    {
                        Bridge?.SendChatText($"go to {p.Name}");
                        SceneTravelManager.TryTravel(p.SceneName, out string travelMsg);
                        ShowToast(travelMsg);
                        Mode = OryonInputMode.Walk;
                    }
                    col++;
                    if (col >= 3) { col = 0; row++; }
                }
            }
            else if (Mode == OryonInputMode.Menu)
            {
                float mw = 280f, mh = 180f;
                float mx = (Screen.width - mw) * 0.5f, my = (Screen.height - mh) * 0.5f;
                DrawRect(new Rect(mx, my, mw, mh), new Color(0.04f, 0.06f, 0.11f, 0.94f));
                GUI.Label(new Rect(mx + 105, my + 14, 120, 22), "PAUSED", _titleStyle);
                if (GUI.Button(new Rect(mx + 40, my + 48, 200, 32), "Resume")) Mode = OryonInputMode.Walk;
                if (GUI.Button(new Rect(mx + 40, my + 90, 200, 32), "Emergency Stop (ORYON)")) Bridge?.TriggerEmergencyStop();
                if (GUI.Button(new Rect(mx + 40, my + 132, 200, 32), "Open World Map (M)")) Mode = OryonInputMode.Map;
            }
        }

        private void DrawMinimap(Rect box)
        {
            DrawRect(box, new Color(0.05f, 0.09f, 0.14f, 0.80f));
            Transform? centerT = ActiveVehicle != null ? ActiveVehicle.transform : Hero;
            Vector3 cPos = centerT != null ? centerT.position : Vector3.zero;
            float range = 45f;
            Vector2 ToMap(Vector3 wp)
            {
                float u = (wp.x - cPos.x) / range * 0.5f + 0.5f;
                float v = 0.5f - (wp.z - cPos.z) / range * 0.5f;
                return new Vector2(box.x + Mathf.Clamp01(u) * box.width, box.y + Mathf.Clamp01(v) * box.height);
            }

            // Scene-aware Road & Landmark indicators (Puranadu, Camping, Meadow, MotelRoad, or Home)
            string activeScene = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            bool isPuranadu = activeScene == "Earth_Puranadu";
            bool isCamping = activeScene == "Earth_Camping";
            bool isMeadow = activeScene == "Earth_Meadow";
            bool isMotel = activeScene == "Earth_MotelRoad";
            bool isSnow = activeScene == "Earth_SnowPeak";
            bool isCobalt = activeScene == "Earth_CobaltCity";
            bool isLastTide = activeScene == "Earth_LastTide";
            if (!isCamping)
            {
                float roadZ = isPuranadu ? 18f : (isSnow ? 17.0f : (isMeadow || isMotel || isCobalt || isLastTide ? 16.5f : 27f));
                Vector2 r0 = ToMap(new Vector3(-90f, 0f, roadZ));
                Vector2 r1 = ToMap(new Vector3(90f, 0f, roadZ));
                DrawRect(new Rect(r0.x, r0.y - 5f, Mathf.Max(2f, r1.x - r0.x), 10f), new Color(0.32f, 0.30f, 0.30f, 0.92f));
            }

            if (isPuranadu)
            {
                Vector2 lk = ToMap(new Vector3(15.6f, 0f, 7.2f));
                DrawRect(new Rect(lk.x - 9, lk.y - 9, 18, 18), new Color(0.14f, 0.56f, 0.88f, 0.92f));
                Vector2 rk = ToMap(new Vector3(26.5f, 0f, -2.5f));
                DrawRect(new Rect(rk.x - 5, rk.y - 5, 10, 10), new Color(0.95f, 0.34f, 0.24f, 0.96f));
                Vector2 ht = ToMap(new Vector3(0f, 0f, -12.0f));
                DrawRect(new Rect(ht.x - 7, ht.y - 6, 14, 12), new Color(0.86f, 0.56f, 0.26f, 0.95f));
            }
            else if (isCamping)
            {
                Vector2 cf = ToMap(new Vector3(0f, 0f, 1.5f));
                DrawRect(new Rect(cf.x - 6, cf.y - 6, 12, 12), new Color(1.0f, 0.56f, 0.14f, 0.98f));
                Vector2 tn = ToMap(new Vector3(-1.2f, 0f, -3.5f));
                DrawRect(new Rect(tn.x - 7, tn.y - 6, 14, 12), new Color(0.88f, 0.80f, 0.62f, 0.95f));
            }
            else if (isMeadow)
            {
                Vector2 cb = ToMap(new Vector3(4.5f, 0f, -8.5f));
                DrawRect(new Rect(cb.x - 8, cb.y - 6, 16, 12), new Color(0.76f, 0.52f, 0.30f, 0.95f));
                Vector2 pd = ToMap(new Vector3(-14.5f, 0f, 2.0f));
                DrawRect(new Rect(pd.x - 9, pd.y - 9, 18, 18), new Color(0.14f, 0.56f, 0.88f, 0.92f));
            }
            else if (isMotel)
            {
                Vector2 lt0 = ToMap(new Vector3(-27f, 0f, 10.5f));
                Vector2 lt1 = ToMap(new Vector3(27f, 0f, -6.5f));
                DrawRect(new Rect(lt0.x, lt0.y, Mathf.Max(2f, lt1.x - lt0.x), Mathf.Max(2f, lt1.y - lt0.y)), new Color(0.22f, 0.22f, 0.25f, 0.72f));
                Vector2 mb = ToMap(new Vector3(0f, 0f, -10.5f));
                DrawRect(new Rect(mb.x - 20, mb.y - 5, 40, 10), new Color(0.92f, 0.36f, 0.28f, 0.95f));
                Vector2 dn = ToMap(new Vector3(-30.5f, 0f, -10.5f));
                DrawRect(new Rect(dn.x - 6, dn.y - 5, 12, 10), new Color(0.86f, 0.62f, 0.30f, 0.95f));
                Vector2 rm = ToMap(new Vector3(31.0f, 0f, -10.5f));
                DrawRect(new Rect(rm.x - 6, rm.y - 5, 12, 10), new Color(0.32f, 0.70f, 0.68f, 0.95f));
            }
            else if (isCobalt)
            {
                DrawRect(new Rect(box.x, box.y, box.width, 34f), new Color(0.08f, 0.30f, 0.46f, 0.88f));
                Vector2 ct = ToMap(new Vector3(0f, 0f, -60f));
                DrawRect(new Rect(ct.x - 16, ct.y - 10, 32, 20), new Color(0.76f, 0.82f, 0.88f, 0.94f));
                Vector2 tr = ToMap(new Vector3(-25f, 0f, -4f));
                DrawRect(new Rect(tr.x - 7, tr.y - 5, 14, 10), new Color(0.88f, 0.62f, 0.28f, 0.95f));
                Vector2 cf = ToMap(new Vector3(25f, 0f, -4f));
                DrawRect(new Rect(cf.x - 7, cf.y - 5, 14, 10), new Color(0.32f, 0.72f, 0.76f, 0.95f));
            }
            else if (isLastTide)
            {
                DrawRect(new Rect(box.x, box.y, box.width, 38f), new Color(0.08f, 0.32f, 0.44f, 0.88f));
                Vector2 bt = ToMap(new Vector3(-12f, 0f, -12f));
                DrawRect(new Rect(bt.x - 10, bt.y - 6, 20, 12), new Color(0.62f, 0.44f, 0.28f, 0.96f));
                Vector2 sh = ToMap(new Vector3(16f, 0f, -8f));
                DrawRect(new Rect(sh.x - 7, sh.y - 5, 14, 10), new Color(0.76f, 0.56f, 0.36f, 0.95f));
            }
            else if (isSnow)
            {
                DrawRect(new Rect(box.x, box.y, box.width, 12f), new Color(0.76f, 0.84f, 0.94f, 0.78f));
                Vector2 pd = ToMap(new Vector3(-16.0f, 0f, 2.0f));
                DrawRect(new Rect(pd.x - 9, pd.y - 9, 18, 18), new Color(0.56f, 0.82f, 0.98f, 0.94f));
                Vector2 lg = ToMap(new Vector3(4.5f, 0f, -10.5f));
                DrawRect(new Rect(lg.x - 9, lg.y - 6, 18, 12), new Color(0.72f, 0.46f, 0.26f, 0.95f));
                Vector2 cf = ToMap(new Vector3(-4.5f, 0f, -3.5f));
                DrawRect(new Rect(cf.x - 5, cf.y - 5, 10, 10), new Color(1.0f, 0.56f, 0.14f, 0.98f));
            }
            else
            {
                Vector2 hp = ToMap(new Vector3(-2.5f, 0f, -4.5f));
                DrawRect(new Rect(hp.x - 8, hp.y - 6, 16, 12), new Color(0.85f, 0.55f, 0.25f, 0.95f));
            }

            // Cars
            foreach (var v in Vehicles)
            {
                if (v == null) continue;
                Vector2 vp = ToMap(v.transform.position);
                DrawRect(new Rect(vp.x - 4, vp.y - 4, 8, 8), new Color(0.30f, 0.85f, 1f, 0.95f));
            }
            // Companions
            foreach (var c in Companions)
            {
                if (c == null || c.State == CompanionState.Seated) continue;
                Vector2 cp = ToMap(c.transform.position);
                DrawRect(new Rect(cp.x - 2.5f, cp.y - 2.5f, 5, 5), new Color(0.45f, 1f, 0.55f, 0.95f));
            }
            // Player dot (center)
            DrawRect(new Rect(box.center.x - 4, box.center.y - 4, 8, 8), new Color(1f, 0.92f, 0.22f, 1f));
        }

        private static Vector2 ReadMove()
        {
#if ENABLE_INPUT_SYSTEM
            var kb = Keyboard.current;
            if (kb == null) return Vector2.zero;
            float x = (kb.dKey.isPressed || kb.rightArrowKey.isPressed ? 1f : 0f) - (kb.aKey.isPressed || kb.leftArrowKey.isPressed ? 1f : 0f);
            float y = (kb.wKey.isPressed || kb.upArrowKey.isPressed ? 1f : 0f) - (kb.sKey.isPressed || kb.downArrowKey.isPressed ? 1f : 0f);
            return new Vector2(x, y);
#else
            return Vector2.zero;
#endif
        }

        private static bool IsShiftDown() {
#if ENABLE_INPUT_SYSTEM
            return Keyboard.current != null && Keyboard.current.leftShiftKey.isPressed;
#else
            return false;
#endif
        }
        private static bool IsSpacePressed() {
#if ENABLE_INPUT_SYSTEM
            return Keyboard.current != null && Keyboard.current.spaceKey.wasPressedThisFrame;
#else
            return false;
#endif
        }
        private static bool IsSpaceHeld() {
#if ENABLE_INPUT_SYSTEM
            return Keyboard.current != null && Keyboard.current.spaceKey.isPressed;
#else
            return false;
#endif
        }
        private static bool IsCtrlHeld() {
#if ENABLE_INPUT_SYSTEM
            return Keyboard.current != null && Keyboard.current.leftCtrlKey.isPressed;
#else
            return false;
#endif
        }
        private static bool IsAltHeld() {
#if ENABLE_INPUT_SYSTEM
            return Keyboard.current != null && (Keyboard.current.leftAltKey.isPressed || Keyboard.current.rightAltKey.isPressed);
#else
            return false;
#endif
        }
        private static bool IsRightMouseHeld() {
#if ENABLE_INPUT_SYSTEM
            return Mouse.current != null && Mouse.current.rightButton.isPressed;
#else
            return false;
#endif
        }
        private static Vector2 ReadMouseDelta() {
#if ENABLE_INPUT_SYSTEM
            return Mouse.current != null ? Mouse.current.delta.ReadValue() : Vector2.zero;
#else
            return Vector2.zero;
#endif
        }
        private static bool WasKeyPressed(string k)
        {
#if ENABLE_INPUT_SYSTEM
            var kb = Keyboard.current;
            if (kb == null) return false;
            return k switch
            {
                "escape" => kb.escapeKey.wasPressedThisFrame,
                "m" => kb.mKey.wasPressedThisFrame,
                "v" => kb.vKey.wasPressedThisFrame,
                "t" => kb.tKey.wasPressedThisFrame,
                "l" => kb.lKey.wasPressedThisFrame,
                "h" => kb.hKey.wasPressedThisFrame,
                "enter" => kb.enterKey.wasPressedThisFrame || kb.numpadEnterKey.wasPressedThisFrame,
                "f" => kb.fKey.wasPressedThisFrame,
                "e" => kb.eKey.wasPressedThisFrame,
                "c" => kb.cKey.wasPressedThisFrame,
                "k" => kb.kKey.wasPressedThisFrame,
                "r" => kb.rKey.wasPressedThisFrame,
                "n" => kb.nKey.wasPressedThisFrame,
                "g" => kb.gKey.wasPressedThisFrame,
                "tab" => kb.tabKey.wasPressedThisFrame,
                _ => false
            };
#else
            return false;
#endif
        }
    }
}
