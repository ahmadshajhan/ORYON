#nullable enable
using System;
using UnityEngine;

namespace Oryon.AI
{
    /// <summary>
    /// Audio-driven facial lip sync, blinking, and gaze controller for ORYON characters.
    /// - Lives on the same GameObject as the character's AudioSource (also compatible with uLipSync profiles).
    /// - Uses real-time FFT spectral band energy (F1/F2 vowel heuristics) to drive viseme_aa, viseme_E,
    ///   viseme_I, viseme_O, viseme_U, viseme_PP and jawOpen blendshapes smoothly on SkinnedMeshRenderer.
    /// - Automatically closes the mouth cleanly to zero on silence or immediate interruption (no bounce!).
    /// - Drives natural random blinking (eyeBlinkLeft / eyeBlinkRight) and damped head gaze toward speaker.
    /// </summary>
    public class OryonFacialLipSync : MonoBehaviour
    {
        [Header("Bindings (auto-discovered if empty)")]
        public SkinnedMeshRenderer? FaceRenderer;
        public AudioSource? VoiceSource;
        public Transform? HeadBone;
        public Transform? GazeTarget;

        [Header("Tuning")]
        [Range(1f, 30f)] public float SmoothSpeed = 16f;
        [Range(0.5f, 8f)] public float Gain = 4.5f;
        [Range(0.001f, 0.05f)] public float SilenceThreshold = 0.008f;
        public float MaxHeadTurnDeg = 28f;
        public bool EnableBlink = true;
        public bool EnableGaze = true;

        public float CurrentJawOpen { get; private set; }
        public float CurrentRms { get; private set; }
        public bool IsMouthActive => CurrentJawOpen > 2.5f;
        public int MappedBlendShapeCount { get; private set; }

        private int _idxJaw = -1, _idxAA = -1, _idxE = -1, _idxI = -1, _idxO = -1, _idxU = -1, _idxPP = -1;
        private int _idxBlinkL = -1, _idxBlinkR = -1, _idxSmileL = -1, _idxSmileR = -1, _idxBrowUp = -1;

        private float _wJaw, _wAA, _wE, _wI, _wO, _wU, _wPP;
        private float _blinkTimer = 2.6f;
        private float _blinkWeight;
        private float _smileWeight = 12f;
        private float _browWeight;
        private float _forcedSilenceTimer;

        private readonly float[] _spectrum = new float[256];
        private readonly float[] _samples = new float[256];

        private void Awake()
        {
            ResolveBindings();
            _blinkTimer = UnityEngine.Random.Range(1.8f, 4.5f);
        }

        public void ResolveBindings()
        {
            if (VoiceSource == null)
                VoiceSource = GetComponent<AudioSource>();
            if (FaceRenderer == null)
            {
                foreach (var smr in GetComponentsInChildren<SkinnedMeshRenderer>(true))
                {
                    if (smr != null && smr.sharedMesh != null && smr.sharedMesh.blendShapeCount > 0)
                    {
                        FaceRenderer = smr;
                        break;
                    }
                }
            }
            if (HeadBone == null)
            {
                foreach (var t in GetComponentsInChildren<Transform>(true))
                {
                    if (t != null && (string.Equals(t.name, "Head", StringComparison.OrdinalIgnoreCase) ||
                                      string.Equals(t.name, "J_Bip_C_Head", StringComparison.OrdinalIgnoreCase)))
                    {
                        HeadBone = t;
                        break;
                    }
                }
            }
            MapBlendShapes();
        }

        private void MapBlendShapes()
        {
            MappedBlendShapeCount = 0;
            if (FaceRenderer == null || FaceRenderer.sharedMesh == null) return;
            var mesh = FaceRenderer.sharedMesh;
            int Lookup(params string[] names)
            {
                foreach (var n in names)
                {
                    int i = mesh.GetBlendShapeIndex(n);
                    if (i >= 0) { MappedBlendShapeCount++; return i; }
                }
                return -1;
            }
            _idxJaw = Lookup("jawOpen", "JawOpen", "mouthOpen");
            _idxAA = Lookup("viseme_aa", "A", "aa");
            _idxE = Lookup("viseme_E", "E", "ee");
            _idxI = Lookup("viseme_I", "I", "ih");
            _idxO = Lookup("viseme_O", "O", "oh");
            _idxU = Lookup("viseme_U", "U", "ou");
            _idxPP = Lookup("viseme_PP", "PP");
            _idxBlinkL = Lookup("eyeBlinkLeft", "blink_L", "Blink");
            _idxBlinkR = Lookup("eyeBlinkRight", "blink_R");
            _idxSmileL = Lookup("mouthSmileLeft", "smile_L", "Smile");
            _idxSmileR = Lookup("mouthSmileRight", "smile_R");
            _idxBrowUp = Lookup("browInnerUp", "browUp");
        }

        public void SetMoodExpression(string mood)
        {
            string m = (mood ?? "").ToLowerInvariant();
            if (m.Contains("happy") || m.Contains("joy") || m.Contains("cozy") || m.Contains("inspired"))
            {
                _smileWeight = 45f;
                _browWeight = 20f;
            }
            else if (m.Contains("curious") || m.Contains("alert"))
            {
                _smileWeight = 10f;
                _browWeight = 42f;
            }
            else
            {
                _smileWeight = 12f;
                _browWeight = 0f;
            }
        }

        public void StopAndCloseImmediately()
        {
            _forcedSilenceTimer = 0.08f;
            _wJaw = _wAA = _wE = _wI = _wO = _wU = _wPP = 0f;
            CurrentJawOpen = 0f;
            CurrentRms = 0f;
            ApplyWeights();
        }

        /// <summary>
        /// Direct test/external vowel override (also lets uLipSync callbacks feed weights cleanly).
        /// </summary>
        public void ApplyVowelSample(float rms, float fLow, float fMid, float fHigh, float dt)
        {
            CurrentRms = rms;
            float tJaw = 0f, tAA = 0f, tE = 0f, tI = 0f, tO = 0f, tU = 0f, tPP = 0f;

            if (rms > SilenceThreshold && _forcedSilenceTimer <= 0f)
            {
                float env = Mathf.Clamp01((rms - SilenceThreshold) * Gain * 3.8f);
                float total = Mathf.Max(1e-5f, fLow + fMid + fHigh);
                float rLow = fLow / total;
                float rMid = fMid / total;
                float rHigh = fHigh / total;

                tJaw = env * 92f;
                // Formant-band vowel mapping (works for both English & Malayalam voiced speech)
                if (rLow > 0.52f && rHigh < 0.22f)
                {
                    tO = env * 72f;
                    tU = env * 45f;
                }
                else if (rMid > 0.40f && rLow > 0.25f)
                {
                    tAA = env * 85f;
                }
                else if (rHigh > 0.34f)
                {
                    tI = env * 65f;
                    tE = env * 52f;
                }
                else
                {
                    tE = env * 60f;
                    tAA = env * 42f;
                }
            }

            float k = 1f - Mathf.Exp(-SmoothSpeed * Mathf.Max(0.001f, dt));
            _wJaw = Mathf.Lerp(_wJaw, tJaw, k);
            _wAA = Mathf.Lerp(_wAA, tAA, k);
            _wE = Mathf.Lerp(_wE, tE, k);
            _wI = Mathf.Lerp(_wI, tI, k);
            _wO = Mathf.Lerp(_wO, tO, k);
            _wU = Mathf.Lerp(_wU, tU, k);
            _wPP = Mathf.Lerp(_wPP, tPP, k);

            if (_wJaw < 0.25f && tJaw == 0f) _wJaw = 0f;
            CurrentJawOpen = _wJaw;
            ApplyWeights();
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f) return;
            if (_forcedSilenceTimer > 0f) _forcedSilenceTimer -= dt;

            // 1) Analyze live AudioSource waveform + spectrum on this GameObject
            float rms = 0f, fLow = 0f, fMid = 0f, fHigh = 0f;
            if (VoiceSource != null && VoiceSource.isPlaying && VoiceSource.clip != null)
            {
                VoiceSource.GetOutputData(_samples, 0);
                double sumSq = 0.0;
                for (int i = 0; i < _samples.Length; i++)
                    sumSq += _samples[i] * _samples[i];
                rms = Mathf.Sqrt((float)(sumSq / _samples.Length));

                VoiceSource.GetSpectrumData(_spectrum, 0, FFTWindow.BlackmanHarris);
                for (int i = 1; i < 8; i++) fLow += _spectrum[i];        // ~80-680 Hz (O/U F1)
                for (int i = 8; i < 24; i++) fMid += _spectrum[i];       // ~680-2000 Hz (AA/E)
                for (int i = 24; i < 64; i++) fHigh += _spectrum[i];     // ~2000-5500 Hz (I/E/SS)
            }
            ApplyVowelSample(rms, fLow, fMid, fHigh, dt);

            // 2) Natural random blinking
            if (EnableBlink)
            {
                _blinkTimer -= dt;
                if (_blinkTimer <= 0f)
                {
                    _blinkWeight = 100f;
                    _blinkTimer = UnityEngine.Random.Range(2.4f, 5.2f);
                }
                else
                {
                    _blinkWeight = Mathf.MoveTowards(_blinkWeight, 0f, dt * 620f);
                }
            }
        }

        private void LateUpdate()
        {
            if (!EnableGaze || HeadBone == null || GazeTarget == null) return;
            Vector3 toTarget = GazeTarget.position - HeadBone.position;
            float dist = toTarget.magnitude;
            if (dist < 0.4f || dist > 11f) return;
            Vector3 localDir = transform.InverseTransformDirection(toTarget.normalized);
            float yaw = Mathf.Clamp(Mathf.Atan2(localDir.x, localDir.z) * Mathf.Rad2Deg, -MaxHeadTurnDeg, MaxHeadTurnDeg);
            float pitch = Mathf.Clamp(-Mathf.Asin(Mathf.Clamp(localDir.y, -0.7f, 0.7f)) * Mathf.Rad2Deg, -16f, 16f);
            Quaternion offset = Quaternion.Euler(pitch * 0.55f, yaw * 0.65f, 0f);
            HeadBone.localRotation = Quaternion.Slerp(HeadBone.localRotation, HeadBone.localRotation * offset, Time.deltaTime * 5.0f);
        }

        private void ApplyWeights()
        {
            if (FaceRenderer == null) return;
            void SetW(int idx, float val)
            {
                if (idx >= 0) FaceRenderer.SetBlendShapeWeight(idx, Mathf.Clamp(val, 0f, 100f));
            }
            SetW(_idxJaw, _wJaw);
            SetW(_idxAA, _wAA);
            SetW(_idxE, _wE);
            SetW(_idxI, _wI);
            SetW(_idxO, _wO);
            SetW(_idxU, _wU);
            SetW(_idxPP, _wPP);
            SetW(_idxBlinkL, _blinkWeight);
            SetW(_idxBlinkR, _blinkWeight);
            SetW(_idxSmileL, _smileWeight);
            SetW(_idxSmileR, _smileWeight);
            SetW(_idxBrowUp, _browWeight);
        }
    }
}
