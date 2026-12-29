#nullable enable
using System.Collections.Generic;
using Oryon.World;
using UnityEngine;

namespace Oryon.Core
{
    public enum WeatherState { ClearBreeze, Snowfall, TropicalRain, RainStorm }

    /// <summary>
    /// Living Dynamic Weather, Rain, Soft Snow, Wind-Driven Leaves, Ground Splashes & Real Wetness System.
    /// - Replaces ugly white square particles with runtime-generated soft radial snowflakes & sleek rain streaks.
    /// - Cycles automatically (ClearBreeze -> Snowfall -> TropicalRain -> RainStorm), or press R to cycle instantly.
    /// - Darkens and glosses world materials (_Smoothness -> 0.72) as trees, ground, roofs & roads get wet in rain,
    ///   then dries smoothly back when skies clear!
    /// </summary>
    public class DecemberAtmosphere : MonoBehaviour
    {
        public Transform? FollowTarget;
        public WeatherState InitialWeather = WeatherState.ClearBreeze;
        public WeatherState CurrentWeather { get; private set; } = WeatherState.ClearBreeze;
        public float Wetness { get; private set; } // 0=dry, 1=soaked
        public bool AutoCycleWeather = true;
        public float CycleDurationSeconds = 58f;

        private ParticleSystem? _snow;
        private ParticleSystem? _rain;
        private ParticleSystem? _leaves;
        private ParticleSystem? _splashes;
        private Texture2D? _snowTex;
        private Texture2D? _rainTex;
        private Texture2D? _leafTex;
        private float _cycleTimer;
        private float _thunderTimer = 9f;
        private float _flashAlpha;
        private float _baseFogDensity;
        private Color _baseFogColor;
        private bool _fogCaptured;

        private struct WetMatState
        {
            public Material Mat;
            public Color BaseColor;
            public float BaseSmooth;
            public bool HasBaseColor;
            public bool HasSmooth;
        }

        private readonly List<WetMatState> _wetMats = new();
        private float _lastAppliedWetness = -1f;

        private void Start()
        {
            _snowTex = BuildSoftCircleTexture(64);
            _rainTex = BuildRainStreakTexture(16, 64);
            _leafTex = BuildLeafTexture(32);

            _snow = BuildSnowSystem();
            _rain = BuildRainSystem();
            _leaves = BuildLeafSystem();
            _splashes = BuildSplashSystem();

            CacheWettableMaterials();
            if (RenderSettings.fog)
            {
                _baseFogDensity = RenderSettings.fogDensity;
                _baseFogColor = RenderSettings.fogColor;
                _fogCaptured = true;
            }
            CurrentWeather = InitialWeather;
            ApplyWeather(CurrentWeather, instant: true);
        }

        private void OnDestroy()
        {
            if (_snowTex != null) Destroy(_snowTex);
            if (_rainTex != null) Destroy(_rainTex);
            if (_leafTex != null) Destroy(_leafTex);
        }

        public void CycleWeather()
        {
            WeatherState next = CurrentWeather switch
            {
                WeatherState.ClearBreeze => WeatherState.Snowfall,
                WeatherState.Snowfall => WeatherState.TropicalRain,
                WeatherState.TropicalRain => WeatherState.RainStorm,
                _ => WeatherState.ClearBreeze
            };
            _cycleTimer = 0f;
            ApplyWeather(next, instant: false);
        }

        public void ApplyWeather(WeatherState state, bool instant = false)
        {
            CurrentWeather = state;
            if (_snow != null)
            {
                var em = _snow.emission;
                em.rateOverTime = state == WeatherState.Snowfall ? 190f : 0f;
            }
            if (_rain != null)
            {
                var em = _rain.emission;
                em.rateOverTime = state switch
                {
                    WeatherState.TropicalRain => 320f,
                    WeatherState.RainStorm => 620f,
                    _ => 0f
                };
            }
            if (_splashes != null)
            {
                var em = _splashes.emission;
                em.rateOverTime = state switch
                {
                    WeatherState.TropicalRain => 45f,
                    WeatherState.RainStorm => 110f,
                    _ => 0f
                };
            }
            if (_leaves != null)
            {
                var em = _leaves.emission;
                em.rateOverTime = state switch
                {
                    WeatherState.RainStorm => 18f,
                    WeatherState.ClearBreeze => 6f,
                    _ => 3f
                };
            }

            if (instant)
            {
                Wetness = (state == WeatherState.TropicalRain || state == WeatherState.RainStorm) ? 0.85f : 0f;
                ApplyWetnessToMaterials(Wetness);
            }
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (AutoCycleWeather)
            {
                _cycleTimer += dt;
                if (_cycleTimer >= CycleDurationSeconds)
                {
                    _cycleTimer = 0f;
                    CycleWeather();
                }
            }

            bool isRaining = CurrentWeather == WeatherState.TropicalRain || CurrentWeather == WeatherState.RainStorm;
            float targetRainAudio = CurrentWeather == WeatherState.RainStorm ? 1.0f : (CurrentWeather == WeatherState.TropicalRain ? 0.65f : 0f);
            float targetStormWind = CurrentWeather switch
            {
                WeatherState.RainStorm => 0.68f,
                WeatherState.TropicalRain => 0.34f,
                WeatherState.Snowfall => 0.14f,
                _ => 0.18f
            };

            if (WindAndNatureSystem.Current != null)
            {
                WindAndNatureSystem.Current.BaseWind = Mathf.Lerp(WindAndNatureSystem.Current.BaseWind, 0.24f + targetStormWind, dt * 1.4f);
                // Angle falling rain & snow with live wind vector!
                Vector3 w = WindAndNatureSystem.Current.WindDirection * (WindAndNatureSystem.Current.WindStrength * 4.5f);
                ApplyWindToParticle(_rain, w * 1.15f, -15f);
                ApplyWindToParticle(_snow, w * 0.45f, -1.6f);
                ApplyWindToParticle(_leaves, w * 0.95f, -0.85f);
            }

            if (NatureAudioEngine.Current != null)
                NatureAudioEngine.Current.RainLevel = Mathf.Lerp(NatureAudioEngine.Current.RainLevel, targetRainAudio, dt * 1.5f);

            // Real surface wetness builds smoothly in rain, dries gently after skies clear
            float targetWet = isRaining ? (CurrentWeather == WeatherState.RainStorm ? 1.0f : 0.82f) : 0f;
            float wetRate = isRaining ? 0.085f : 0.025f;
            Wetness = Mathf.MoveTowards(Wetness, targetWet, wetRate * dt);
            if (Mathf.Abs(Wetness - _lastAppliedWetness) > 0.015f)
                ApplyWetnessToMaterials(Wetness);

            // Subtle atmospheric mist in rain/storm
            if (_fogCaptured)
            {
                float targetDens = isRaining ? Mathf.Max(_baseFogDensity, CurrentWeather == WeatherState.RainStorm ? 0.0085f : 0.0062f) : _baseFogDensity;
                Color targetCol = isRaining ? Color.Lerp(_baseFogColor, new Color(0.28f, 0.34f, 0.42f), 0.55f) : _baseFogColor;
                RenderSettings.fogDensity = Mathf.Lerp(RenderSettings.fogDensity, targetDens, dt * 0.9f);
                RenderSettings.fogColor = Color.Lerp(RenderSettings.fogColor, targetCol, dt * 0.9f);
            }

            // Gentle distant thunder & subtle sky flash during RainStorm
            if (CurrentWeather == WeatherState.RainStorm)
            {
                _thunderTimer -= dt;
                if (_thunderTimer <= 0f)
                {
                    _thunderTimer = Random.Range(9f, 17f);
                    _flashAlpha = 0.24f;
                    NatureAudioEngine.Current?.PlayThunder(0.55f);
                    WindAndNatureSystem.Current?.TriggerGustPulse(0.75f);
                }
            }
            if (_flashAlpha > 0f) _flashAlpha = Mathf.MoveTowards(_flashAlpha, 0f, dt * 1.4f);
        }

        private void LateUpdate()
        {
            if (FollowTarget == null) return;
            Vector3 p = FollowTarget.position;
            if (_snow != null) _snow.transform.position = new Vector3(p.x, p.y + 15f, p.z);
            if (_rain != null) _rain.transform.position = new Vector3(p.x, p.y + 16f, p.z);
            if (_leaves != null) _leaves.transform.position = new Vector3(p.x, p.y + 10f, p.z);
            if (_splashes != null) _splashes.transform.position = new Vector3(p.x, 0.06f, p.z);
        }

        private void OnGUI()
        {
            if (_flashAlpha > 0.005f)
            {
                var prev = GUI.color;
                GUI.color = new Color(0.86f, 0.92f, 1.0f, _flashAlpha);
                GUI.DrawTexture(new Rect(0, 0, Screen.width, Screen.height), Texture2D.whiteTexture);
                GUI.color = prev;
            }
        }

        private static void ApplyWindToParticle(ParticleSystem? ps, Vector3 windVel, float fallY)
        {
            if (ps == null) return;
            var vel = ps.velocityOverLifetime;
            vel.enabled = true;
            vel.space = ParticleSystemSimulationSpace.World;
            vel.x = new ParticleSystem.MinMaxCurve(windVel.x - 0.35f, windVel.x + 0.35f);
            vel.y = new ParticleSystem.MinMaxCurve(fallY - 0.4f, fallY + 0.4f);
            vel.z = new ParticleSystem.MinMaxCurve(windVel.z - 0.35f, windVel.z + 0.35f);
        }

        private void CacheWettableMaterials()
        {
            _wetMats.Clear();
            var seen = new HashSet<Material>();
            foreach (var r in FindObjectsByType<Renderer>())
            {
                if (r == null || r is ParticleSystemRenderer) continue;
                foreach (var m in r.materials)
                {
                    if (m == null || seen.Contains(m)) continue;
                    string mn = m.name.ToLowerInvariant();
                    if (mn.Contains("sky") || mn.Contains("water") || mn.Contains("hl") || mn.Contains("tl") || mn.Contains("glass"))
                        continue;
                    seen.Add(m);
                    bool hasBc = m.HasProperty("_BaseColor");
                    bool hasSm = m.HasProperty("_Smoothness");
                    if (!hasBc && !hasSm) continue;
                    _wetMats.Add(new WetMatState
                    {
                        Mat = m,
                        BaseColor = hasBc ? m.GetColor("_BaseColor") : Color.white,
                        BaseSmooth = hasSm ? m.GetFloat("_Smoothness") : 0.1f,
                        HasBaseColor = hasBc,
                        HasSmooth = hasSm
                    });
                }
            }
        }

        private void ApplyWetnessToMaterials(float w)
        {
            _lastAppliedWetness = w;
            float darken = Mathf.Lerp(1.0f, 0.72f, w);
            for (int i = 0; i < _wetMats.Count; i++)
            {
                var st = _wetMats[i];
                if (st.Mat == null) continue;
                if (st.HasBaseColor)
                {
                    Color c = new Color(st.BaseColor.r * darken, st.BaseColor.g * darken, st.BaseColor.b * darken, st.BaseColor.a);
                    st.Mat.SetColor("_BaseColor", c);
                }
                if (st.HasSmooth)
                {
                    float targetSmooth = Mathf.Max(st.BaseSmooth, Mathf.Lerp(st.BaseSmooth, 0.72f, w));
                    st.Mat.SetFloat("_Smoothness", targetSmooth);
                }
            }
        }

        private ParticleSystem BuildSnowSystem()
        {
            var go = new GameObject("SoftSnowParticles");
            go.transform.SetParent(transform, false);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.prewarm = false;
            main.startLifetime = 9.5f; main.startSpeed = 0.35f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.045f, 0.145f);
            main.startColor = new Color(0.97f, 0.99f, 1.0f, 0.88f);
            main.maxParticles = 1200;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = 0f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(54f, 2f, 54f);
            var noise = ps.noise;
            noise.enabled = true; noise.strength = 0.65f; noise.frequency = 0.35f; noise.scrollSpeed = 0.25f;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.material = MakeParticleMat(_snowTex, new Color(1f, 1f, 1f, 0.85f));
            return ps;
        }

        private ParticleSystem BuildRainSystem()
        {
            var go = new GameObject("DiagonalRainParticles");
            go.transform.SetParent(transform, false);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.prewarm = false;
            main.startLifetime = 1.05f; main.startSpeed = 0.5f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.012f, 0.022f);
            main.startColor = new Color(0.86f, 0.91f, 0.96f, 0.22f);
            main.maxParticles = 1100;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = 0f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(52f, 2f, 52f);
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.Stretch;
            r.velocityScale = 0.032f;
            r.lengthScale = 2.4f;
            r.material = MakeParticleMat(_rainTex, new Color(0.84f, 0.90f, 0.95f, 0.22f));
            return ps;
        }

        private ParticleSystem BuildSplashSystem()
        {
            var go = new GameObject("RainGroundSplashes");
            go.transform.SetParent(transform, false);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.prewarm = false;
            main.startLifetime = 0.28f; main.startSpeed = 0.35f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.10f, 0.24f);
            main.startColor = new Color(0.84f, 0.93f, 1.0f, 0.42f);
            main.maxParticles = 300;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = 0f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(36f, 0.1f, 36f);
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.HorizontalBillboard;
            r.material = MakeParticleMat(_snowTex, new Color(0.84f, 0.93f, 1.0f, 0.45f));
            return ps;
        }

        private ParticleSystem BuildLeafSystem()
        {
            var go = new GameObject("WindLeavesParticles");
            go.transform.SetParent(transform, false);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.prewarm = false;
            main.startLifetime = 6.5f; main.startSpeed = 0.4f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.12f, 0.22f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(0.26f, 0.52f, 0.18f, 0.90f), new Color(0.68f, 0.46f, 0.18f, 0.90f));
            main.startRotation3D = true;
            main.maxParticles = 80;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = 5f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(40f, 4f, 40f);
            var rot = ps.rotationOverLifetime; rot.enabled = true; rot.z = 2.4f;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.material = MakeParticleMat(_leafTex, Color.white);
            return ps;
        }

        private static Material MakeParticleMat(Texture2D? tex, Color col)
        {
            var sh = Shader.Find("Universal Render Pipeline/Particles/Unlit") ?? Shader.Find("Particles/Standard Unlit") ?? Shader.Find("Sprites/Default");
            var m = new Material(sh);
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", col);
            m.color = col;
            if (tex != null)
            {
                m.mainTexture = tex;
                if (m.HasProperty("_BaseMap")) m.SetTexture("_BaseMap", tex);
            }
            if (m.HasProperty("_Surface")) m.SetFloat("_Surface", 1f);
            m.SetInt("_SrcBlend", (int)UnityEngine.Rendering.BlendMode.SrcAlpha);
            m.SetInt("_DstBlend", (int)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            m.SetInt("_ZWrite", 0);
            m.renderQueue = 3000;
            return m;
        }

        private static Texture2D BuildSoftCircleTexture(int size)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            float h = (size - 1) * 0.5f;
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float dx = (x - h) / h, dy = (y - h) / h;
                    float d = Mathf.Sqrt(dx * dx + dy * dy);
                    float a = Mathf.Clamp01(1f - d);
                    a = a * a;
                    tex.SetPixel(x, y, new Color(1f, 1f, 1f, a));
                }
            tex.Apply();
            return tex;
        }

        private static Texture2D BuildRainStreakTexture(int w, int h)
        {
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false);
            for (int y = 0; y < h; y++)
            {
                float ny = (float)y / (h - 1);
                float vy = Mathf.Sin(ny * Mathf.PI);
                for (int x = 0; x < w; x++)
                {
                    float nx = Mathf.Abs((x - (w - 1) * 0.5f) / ((w - 1) * 0.5f));
                    float a = Mathf.Clamp01(1f - nx) * vy;
                    tex.SetPixel(x, y, new Color(0.86f, 0.94f, 1f, a));
                }
            }
            tex.Apply();
            return tex;
        }

        private static Texture2D BuildLeafTexture(int size)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
            float h = (size - 1) * 0.5f;
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float nx = (x - h) / h;
                    float ny = (y - h) / h;
                    float shape = (nx * nx * 2.4f) + (ny * ny * 0.95f);
                    float a = shape <= 1f ? Mathf.Clamp01((1f - shape) * 4f) : 0f;
                    tex.SetPixel(x, y, new Color(1f, 1f, 1f, a));
                }
            tex.Apply();
            return tex;
        }
    }
}
