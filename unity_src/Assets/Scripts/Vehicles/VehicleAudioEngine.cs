#nullable enable
using UnityEngine;

namespace Oryon.Vehicles
{
    /// <summary>
    /// Subtle, realistic procedural C# vehicle audio synthesizer:
    /// - Starter crank + warm engine catch when entering a car.
    /// - Smooth RPM-mapped low harmonic engine hum while driving (quiet & pleasant!).
    /// - Friendly dual-tone car horn (H key).
    /// - Soft fade-out shutoff when exiting.
    /// </summary>
    public class VehicleAudioEngine : MonoBehaviour
    {
        public float MasterVolume = 0.28f;
        public bool IsMuted => Oryon.World.NatureAudioEngine.Current != null && Oryon.World.NatureAudioEngine.Current.Muted;

        private AudioSource? _engineSrc;
        private AudioSource? _sfxSrc;
        private AudioClip? _startClip;
        private AudioClip? _hornClip;
        private AudioClip? _stopClip;
        private bool _active;
        private float _targetVol;

        private const int SampleRate = 22050;

        private void Awake()
        {
            _engineSrc = gameObject.AddComponent<AudioSource>();
            _engineSrc.clip = BuildEngineLoopClip();
            _engineSrc.loop = true;
            _engineSrc.playOnAwake = false;
            _engineSrc.spatialBlend = 0f;
            _engineSrc.volume = 0f;

            _sfxSrc = gameObject.AddComponent<AudioSource>();
            _sfxSrc.playOnAwake = false;
            _sfxSrc.loop = false;
            _sfxSrc.spatialBlend = 0f;

            _startClip = BuildIgnitionStartClip();
            _hornClip = BuildHornClip();
            _stopClip = BuildEngineStopClip();
        }

        public void OnEnterCar()
        {
            _active = true;
            if (!IsMuted && _sfxSrc != null && _startClip != null)
                _sfxSrc.PlayOneShot(_startClip, MasterVolume * 0.95f);
            if (_engineSrc != null && !_engineSrc.isPlaying)
                _engineSrc.Play();
        }

        public void OnExitCar()
        {
            _active = false;
            _targetVol = 0f;
            if (!IsMuted && _sfxSrc != null && _stopClip != null)
                _sfxSrc.PlayOneShot(_stopClip, MasterVolume * 0.55f);
        }

        public void PlayHorn()
        {
            if (!IsMuted && _sfxSrc != null && _hornClip != null)
                _sfxSrc.PlayOneShot(_hornClip, MasterVolume * 0.90f);
        }

        public void UpdateRpm(float speedKmh, bool boosting, bool flying, float dt)
        {
            if (_engineSrc == null) return;
            float muteMult = IsMuted ? 0f : 1f;
            float norm = Mathf.Clamp01(speedKmh / 120f);
            if (_active)
            {
                _targetVol = (0.14f + norm * 0.24f + (boosting ? 0.06f : 0f)) * MasterVolume * muteMult;
                float targetPitch = flying ? (0.95f + norm * 0.55f) : (0.68f + norm * 0.92f + (boosting ? 0.14f : 0f));
                _engineSrc.pitch = Mathf.Lerp(_engineSrc.pitch, targetPitch, Mathf.Clamp01(dt * 5.0f));
            }
            else
            {
                _targetVol = 0f;
            }
            _engineSrc.volume = Mathf.Lerp(_engineSrc.volume, _targetVol, Mathf.Clamp01(dt * 4.5f));
            if (!_active && _engineSrc.volume < 0.004f && _engineSrc.isPlaying)
                _engineSrc.Stop();
        }

        private static AudioClip BuildEngineLoopClip()
        {
            float secs = 1.0f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                // Warm purring 4-cyl fundamental + subtle 2nd/3rd harmonics (zero harsh buzz!)
                float wave = Mathf.Sin(2f * Mathf.PI * 58f * t) * 0.55f
                           + Mathf.Sin(2f * Mathf.PI * 116f * t) * 0.28f
                           + Mathf.Sin(2f * Mathf.PI * 174f * t) * 0.10f;
                float pulse = 0.86f + 0.14f * Mathf.Sin(2f * Mathf.PI * 14f * t);
                data[i] = Mathf.Clamp(wave * pulse * 0.65f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcCarEngine", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildIgnitionStartClip()
        {
            float secs = 0.72f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float crankEnv = t < 0.36f ? (0.45f + 0.55f * Mathf.Abs(Mathf.Sin(t * 28f))) : Mathf.Exp(-(t - 0.36f) * 3.8f);
                float freq = t < 0.34f ? Mathf.Lerp(42f, 70f, t / 0.34f) : Mathf.Lerp(145f, 66f, (t - 0.34f) / 0.38f);
                float tone = Mathf.Sin(2f * Mathf.PI * freq * t) * 0.65f + Mathf.Sin(2f * Mathf.PI * freq * 2f * t) * 0.25f;
                data[i] = Mathf.Clamp(tone * crankEnv * 0.82f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcCarStart", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildEngineStopClip()
        {
            float secs = 0.32f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float freq = Mathf.Lerp(64f, 28f, t / secs);
                data[i] = Mathf.Sin(2f * Mathf.PI * freq * t) * Mathf.Exp(-t * 8f) * 0.55f;
            }
            var c = AudioClip.Create("ProcCarStop", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildHornClip()
        {
            float secs = 0.30f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float env = Mathf.Clamp01(t * 40f) * Mathf.Clamp01((secs - t) * 35f);
                float tone = Mathf.Sin(2f * Mathf.PI * 392f * t) * 0.45f + Mathf.Sin(2f * Mathf.PI * 494f * t) * 0.40f;
                data[i] = Mathf.Clamp(tone * env * 0.65f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcCarHorn", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }
    }
}
