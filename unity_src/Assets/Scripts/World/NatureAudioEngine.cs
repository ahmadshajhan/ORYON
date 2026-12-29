#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// 100% procedural C# DSP nature audio synthesizer (zero external audio files needed).
    /// Produces wind ambience, palm-frond rustle, rain patter (muffled indoors!), thunder rumbles,
    /// coconut thuds, and gentle battery alert chimes synced dynamically to live weather & wind gusts.
    /// </summary>
    public class NatureAudioEngine : MonoBehaviour
    {
        public static NatureAudioEngine? Current { get; private set; }

        public Transform? ListenerTarget;
        public float RainLevel { get; set; } // 0..1 driven by DecemberAtmosphere
        public float MasterVolume = 0.22f;
        public bool Muted { get; set; }

        private AudioSource? _windSrc;
        private AudioSource? _rustleSrc;
        private AudioSource? _rainSrc;
        private AudioSource? _surfSrc;
        private AudioSource? _sfxSrc;
        private AudioClip? _thunderClip;
        private AudioClip? _thudClip;
        private AudioClip? _chimeClip;
        private AudioClip? _crowCawClip;
        private AudioClip? _birdChirpClip;
        private AudioClip? _footstepClip;
        private float _nextBirdCallTime = 4f;
        private bool _isCoastalScene;

        private const int SampleRate = 22050;

        private void Awake()
        {
            Current = this;
            string sName = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            _isCoastalScene = sName == "Earth_CobaltCity" || sName == "Earth_LastTide";
            _windSrc = MakeLoopSource("WindAmbience", BuildFilteredNoiseClip("ProcWind", 3.0f, lowpass: 0.045f, highpass: 0.002f, seed: 11));
            _rustleSrc = MakeLoopSource("PalmRustle", BuildRustleClip("ProcRustle", 2.5f, seed: 29));
            _rainSrc = MakeLoopSource("RainPatter", BuildRainClip("ProcRain", 3.0f, seed: 47));
            _surfSrc = MakeLoopSource("OceanSurf", BuildOceanSurfClip("ProcOceanSurf", 6.5f, seed: 83));
            _sfxSrc = gameObject.AddComponent<AudioSource>();
            _sfxSrc.playOnAwake = false;
            _sfxSrc.loop = false;
            _sfxSrc.spatialBlend = 0f;

            _thunderClip = BuildThunderClip();
            _thudClip = BuildCoconutThudClip();
            _chimeClip = BuildBatteryChimeClip();
            _crowCawClip = BuildCrowCawClip();
            _birdChirpClip = BuildBirdChirpClip();
            _footstepClip = BuildFootstepClip();
            _nextBirdCallTime = Time.time + Random.Range(2.5f, 5.5f);
        }

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        private AudioSource MakeLoopSource(string name, AudioClip clip)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            var src = go.AddComponent<AudioSource>();
            src.clip = clip;
            src.loop = true;
            src.playOnAwake = false;
            src.spatialBlend = 0f;
            src.volume = 0f;
            src.Play();
            return src;
        }

        private void Update()
        {
            float wind = WindAndNatureSystem.Current != null ? WindAndNatureSystem.Current.WindStrength : 0.25f;
            float gust = WindAndNatureSystem.Current != null ? WindAndNatureSystem.Current.GustFactor : 0.3f;
            bool indoors = ListenerTarget != null && (ListenerTarget.position.x > 160f || ListenerTarget.position.x > 340f);
            float muffle = Muted ? 0f : (indoors ? 0.25f : 1.0f);

            if (_windSrc != null)
            {
                _windSrc.volume = Mathf.Lerp(_windSrc.volume, Mathf.Clamp01(wind * 0.08f) * MasterVolume * muffle, Time.deltaTime * 2.5f);
                _windSrc.pitch = 0.72f + wind * 0.24f;
            }
            if (_rustleSrc != null)
            {
                float rVol = Mathf.Clamp01((wind * 0.35f + gust * 0.20f) * 0.06f) * MasterVolume * muffle;
                _rustleSrc.volume = Mathf.Lerp(_rustleSrc.volume, rVol, Time.deltaTime * 3.0f);
                _rustleSrc.pitch = 0.80f + gust * 0.20f;
            }
            if (_rainSrc != null)
            {
                _rainSrc.volume = Mathf.Lerp(_rainSrc.volume, Mathf.Clamp01(RainLevel * 0.16f) * MasterVolume * muffle, Time.deltaTime * 2.0f);
                _rainSrc.pitch = 0.88f + RainLevel * 0.10f;
            }
            if (_surfSrc != null)
            {
                float targetSurf = _isCoastalScene ? (0.48f * MasterVolume * muffle) : 0f;
                _surfSrc.volume = Mathf.Lerp(_surfSrc.volume, targetSurf, Time.deltaTime * 1.6f);
            }
            // Gentle outdoor birdsong & occasional distant crow caw!
            if (!Muted && !indoors && RainLevel < 0.4f && Time.time >= _nextBirdCallTime)
            {
                if (Random.value < 0.35f) PlayCrowCaw(0.18f);
                else PlayBirdChirp(0.24f);
                _nextBirdCallTime = Time.time + Random.Range(5.5f, 11.5f);
            }
        }

        public void PlayCrowCaw(float vol = 0.28f)
        {
            if (Muted || _sfxSrc == null || _crowCawClip == null) return;
            _sfxSrc.pitch = Random.Range(0.90f, 1.12f);
            _sfxSrc.PlayOneShot(_crowCawClip, vol * MasterVolume * 2.2f);
            _sfxSrc.pitch = 1f;
        }

        public void PlayBirdChirp(float vol = 0.25f)
        {
            if (Muted || _sfxSrc == null || _birdChirpClip == null) return;
            _sfxSrc.pitch = Random.Range(0.88f, 1.18f);
            _sfxSrc.PlayOneShot(_birdChirpClip, vol * MasterVolume * 1.9f);
            _sfxSrc.pitch = 1f;
        }

        public void PlayFootstep(bool running = false)
        {
            if (Muted || _sfxSrc == null || _footstepClip == null) return;
            _sfxSrc.pitch = Random.Range(0.86f, 1.14f);
            _sfxSrc.PlayOneShot(_footstepClip, (running ? 0.26f : 0.16f) * MasterVolume * 2.0f);
            _sfxSrc.pitch = 1f;
        }

        public void ToggleMute() => Muted = !Muted;

        public void PlayThunder(float vol = 0.32f)
        {
            if (!Muted && _sfxSrc != null && _thunderClip != null) _sfxSrc.PlayOneShot(_thunderClip, vol * MasterVolume);
        }

        public void PlayCoconutThud(float vol = 0.45f)
        {
            if (!Muted && _sfxSrc != null && _thudClip != null) _sfxSrc.PlayOneShot(_thudClip, vol * MasterVolume);
        }

        public void PlayBatteryAlert(float vol = 0.38f)
        {
            if (!Muted && _sfxSrc != null && _chimeClip != null) _sfxSrc.PlayOneShot(_chimeClip, vol * MasterVolume);
        }

        private static AudioClip BuildFilteredNoiseClip(string name, float secs, float lowpass, float highpass, int seed)
        {
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(seed);
            float lp = 0f, hp = 0f;
            for (int i = 0; i < n; i++)
            {
                float white = (float)(rng.NextDouble() * 2.0 - 1.0);
                lp += (white - lp) * lowpass;
                hp += (lp - hp) * highpass;
                float edge = Mathf.Clamp01(Mathf.Min(i, n - i) / (SampleRate * 0.08f));
                data[i] = Mathf.Clamp((lp - hp) * 2.8f * edge, -1f, 1f);
            }
            var c = AudioClip.Create(name, n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildRustleClip(string name, float secs, int seed)
        {
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(seed);
            float lp1 = 0f, lp2 = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float white = (float)(rng.NextDouble() * 2.0 - 1.0);
                lp1 += (white - lp1) * 0.34f;
                lp2 += (lp1 - lp2) * 0.09f;
                float env = 0.55f + 0.45f * Mathf.Sin(t * 2f * Mathf.PI / secs * 2f);
                float edge = Mathf.Clamp01(Mathf.Min(i, n - i) / (SampleRate * 0.06f));
                data[i] = Mathf.Clamp((lp1 - lp2) * 1.4f * env * edge, -1f, 1f);
            }
            var c = AudioClip.Create(name, n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildRainClip(string name, float secs, int seed)
        {
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(seed);
            float lp = 0f, lp2 = 0f;
            for (int i = 0; i < n; i++)
            {
                // Soft warm filtered drizzle (ZERO sharp static crackle pops!)
                float white = (float)(rng.NextDouble() * 2.0 - 1.0);
                lp += (white - lp) * 0.12f;
                lp2 += (lp - lp2) * 0.10f;
                float edge = Mathf.Clamp01(Mathf.Min(i, n - i) / (SampleRate * 0.08f));
                data[i] = Mathf.Clamp(lp2 * 1.15f * edge, -1f, 1f);
            }
            var c = AudioClip.Create(name, n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildThunderClip()
        {
            float secs = 2.8f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(101);
            float lp = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float white = (float)(rng.NextDouble() * 2.0 - 1.0);
                lp += (white - lp) * 0.025f;
                float env = Mathf.Clamp01(t * 7f) * Mathf.Exp(-t * 1.15f) * (0.75f + 0.25f * Mathf.Sin(t * 13f));
                data[i] = Mathf.Clamp(lp * env * 6.5f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcThunder", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildCoconutThudClip()
        {
            float secs = 0.26f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(73);
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float freq = Mathf.Lerp(175f, 58f, t / secs);
                float tone = Mathf.Sin(2f * Mathf.PI * freq * t);
                float crunch = (float)(rng.NextDouble() * 2.0 - 1.0) * 0.18f * Mathf.Exp(-t * 36f);
                data[i] = Mathf.Clamp((tone * Mathf.Exp(-t * 16f) + crunch) * 0.85f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcCoconutThud", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildOceanSurfClip(string name, float secs, int seed)
        {
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(seed);
            float lp = 0f, lp2 = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float white = (float)(rng.NextDouble() * 2.0 - 1.0);
                // Rolling ocean wave envelope (slow ebb & swell!)
                float wave = 0.32f + 0.68f * Mathf.Pow(0.5f + 0.5f * Mathf.Sin(t * 2f * Mathf.PI / secs - 1.2f), 2.2f);
                float cutoff = Mathf.Lerp(0.03f, 0.16f, wave);
                lp += (white - lp) * cutoff;
                lp2 += (lp - lp2) * 0.08f;
                float edge = Mathf.Clamp01(Mathf.Min(i, n - i) / (SampleRate * 0.15f));
                data[i] = Mathf.Clamp(lp2 * 2.2f * wave * edge, -1f, 1f);
            }
            var c = AudioClip.Create(name, n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildCrowCawClip()
        {
            float secs = 0.42f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(211);
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float u = t / secs;
                float f = Mathf.Lerp(620f, 470f, u) + Mathf.Sin(t * 46f) * 28f;
                float rasp = (Mathf.Sin(2f * Mathf.PI * f * t) + 0.55f * Mathf.Sin(4f * Mathf.PI * f * t) + 0.25f * (float)(rng.NextDouble() * 2.0 - 1.0));
                float env = Mathf.Clamp01(u * 9f) * Mathf.Clamp01((1f - u) * 3.8f);
                data[i] = Mathf.Clamp(rasp * env * 0.24f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcCrowCaw", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildBirdChirpClip()
        {
            float secs = 0.36f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float s = 0f;
                if (t < 0.14f)
                {
                    float u = t / 0.14f;
                    float f = Mathf.Lerp(2100f, 3400f, u);
                    s = Mathf.Sin(2f * Mathf.PI * f * t) * Mathf.Sin(u * Mathf.PI);
                }
                else if (t > 0.18f && t < 0.34f)
                {
                    float u = (t - 0.18f) / 0.16f;
                    float f = Mathf.Lerp(2800f, 3950f, u);
                    s = Mathf.Sin(2f * Mathf.PI * f * t) * Mathf.Sin(u * Mathf.PI);
                }
                data[i] = Mathf.Clamp(s * 0.28f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcBirdChirp", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildFootstepClip()
        {
            float secs = 0.09f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            var rng = new System.Random(307);
            float lp = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float white = (float)(rng.NextDouble() * 2.0 - 1.0);
                lp += (white - lp) * 0.16f;
                float thud = Mathf.Sin(2f * Mathf.PI * Mathf.Lerp(115f, 52f, t / secs) * t) * 0.45f;
                data[i] = Mathf.Clamp((thud + lp * 0.85f) * Mathf.Exp(-t * 36f) * 0.6f, -1f, 1f);
            }
            var c = AudioClip.Create("ProcFootstep", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }

        private static AudioClip BuildBatteryChimeClip()
        {
            float secs = 0.45f;
            int n = Mathf.RoundToInt(secs * SampleRate);
            float[] data = new float[n];
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / SampleRate;
                float freq = t < 0.18f ? 660f : 495f;
                float env = Mathf.Exp(-(t < 0.18f ? t : t - 0.18f) * 11f);
                data[i] = Mathf.Sin(2f * Mathf.PI * freq * t) * env * 0.45f;
            }
            var c = AudioClip.Create("ProcBatteryAlert", n, 1, SampleRate, false);
            c.SetData(data, 0);
            return c;
        }
    }
}
