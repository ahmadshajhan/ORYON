#nullable enable
using System;
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Realistic multi-layered volumetric campfire (NO plastic sphere!):
    /// - Dancing yellow-white inner flames + orange-red outer tongues + drifting smoke plume + rising sparks.
    /// - Naturally dims & steams during rainstorms, flares bright when dry.
    /// - Real fire hazard: if Hero steps inside (< 1.55m), automatically warns, jumps/runs back away from fire!
    /// Must live in CampfireFlicker.cs for clean Unity serialization.
    /// </summary>
    public class CampfireFlicker : MonoBehaviour
    {
        public static event Action<string>? OnFireBurn;

        public Light? FireLight;
        public float BaseIntensity = 22f;
        public float FlickerRange = 6.0f;
        public Transform? FlameCore; // kept nullable for scene compat
        public Transform? HeroTarget;
        public float BurnRadius = 1.55f;
        public float RainDimFactor { get; private set; } = 1.0f;
        public int BurnRecoilCount { get; private set; }

        private ParticleSystem? _innerFlames;
        private ParticleSystem? _outerFlames;
        private ParticleSystem? _smoke;
        private ParticleSystem? _embers;
        private Texture2D? _softTex;
        private Texture2D? _flameTex;
        private float _phase;
        private float _burnCooldown;

        private void Awake()
        {
            _phase = UnityEngine.Random.Range(0f, 10f);
            if (FireLight == null) FireLight = GetComponentInChildren<Light>();
        }

        private void Start()
        {
            BuildLayersIfMissing();

            if (HeroTarget == null)
            {
                var h = GameObject.Find("Hero_Raccoon");
                if (h != null) HeroTarget = h.transform;
            }
        }

        public void BuildLayersIfMissing()
        {
            if (_outerFlames != null) return;
            if (_softTex == null) _softTex = BuildSoftCircleTexture(48);
            if (_flameTex == null) _flameTex = BuildFlameTongueTexture(32, 64);

            _outerFlames = MakeFlameLayer("FireOuterFlames", 0.16f, 0.45f, 0.90f, 0.44f, 0.88f, 44,
                new Color(1.0f, 0.40f, 0.05f, 0.92f), new Color(0.88f, 0.12f, 0.02f, 0.68f), additive: true);
            _innerFlames = MakeFlameLayer("FireInnerFlames", 0.09f, 0.30f, 0.68f, 0.28f, 0.56f, 32,
                new Color(1.0f, 0.96f, 0.66f, 0.98f), new Color(1.0f, 0.70f, 0.18f, 0.90f), additive: true);
            _smoke = MakeSmokeLayer();
            _embers = MakeEmberLayer();
        }

        public void SimulatePreview(float seconds)
        {
            BuildLayersIfMissing();
            _outerFlames?.Simulate(seconds, true, true, true);
            _innerFlames?.Simulate(seconds, true, true, true);
            _smoke?.Simulate(seconds, true, true, true);
            _embers?.Simulate(seconds, true, true, true);
        }

        public void CleanupPreviewLayers()
        {
            foreach (var n in new[] { "FireOuterFlames", "FireInnerFlames", "CampfireSmoke", "CampfireEmbers" })
            {
                var c = transform.Find(n);
                if (c != null) DestroyImmediate(c.gameObject);
            }
            _outerFlames = _innerFlames = _smoke = _embers = null;
            if (_softTex != null) { DestroyImmediate(_softTex); _softTex = null; }
            if (_flameTex != null) { DestroyImmediate(_flameTex); _flameTex = null; }
        }

        private void OnDestroy()
        {
            if (_softTex != null) Destroy(_softTex);
            if (_flameTex != null) Destroy(_flameTex);
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (_burnCooldown > 0f) _burnCooldown -= dt;

            // Rain naturally dims the campfire & adds cozy steam/smoke!
            bool raining = NatureAudioEngine.Current != null && NatureAudioEngine.Current.RainLevel > 0.25f;
            float targetDim = raining ? 0.38f : 1.0f;
            RainDimFactor = Mathf.Lerp(RainDimFactor, targetDim, dt * 1.6f);

            float t = Time.time + _phase;
            float n = Mathf.PerlinNoise(t * 5.2f, 0.3f) * 0.6f + Mathf.Sin(t * 13.7f) * 0.22f + Mathf.Sin(t * 6.9f) * 0.18f;
            if (FireLight != null)
            {
                FireLight.intensity = Mathf.Max(3f, (BaseIntensity + (n - 0.5f) * FlickerRange * 2f) * RainDimFactor);
                FireLight.color = Color.Lerp(new Color(1.0f, 0.40f, 0.10f), new Color(1.0f, 0.72f, 0.28f), Mathf.Clamp01(n));
            }
            if (_outerFlames != null) { var em = _outerFlames.emission; em.rateOverTime = 38f * RainDimFactor; }
            if (_innerFlames != null) { var em = _innerFlames.emission; em.rateOverTime = 28f * RainDimFactor; }
            if (_smoke != null) { var em = _smoke.emission; em.rateOverTime = raining ? 22f : 9f; }

            // Real fire burn & automatic recoil away from flames!
            if (HeroTarget != null && _burnCooldown <= 0f && RainDimFactor > 0.5f)
            {
                Vector3 delta = HeroTarget.position - transform.position;
                delta.y = 0f;
                float d = delta.magnitude;
                if (d < BurnRadius)
                {
                    TriggerBurnRecoil(HeroTarget);
                }
            }
        }

        public void TriggerBurnRecoil(Transform hero)
        {
            _burnCooldown = 1.6f;
            BurnRecoilCount++;
            Vector3 away = hero.position - transform.position;
            away.y = 0f;
            away = away.sqrMagnitude > 0.01f ? away.normalized : Vector3.forward;

            var cc = hero.GetComponent<CharacterController>();
            if (cc != null) cc.enabled = false;
            Vector3 safe = transform.position + away * (BurnRadius + 1.45f);
            safe.y = hero.position.y;
            hero.position = safe;
            hero.rotation = Quaternion.LookRotation(away, Vector3.up);
            if (cc != null) cc.enabled = true;

            OnFireBurn?.Invoke("OUCH! Hot campfire — jumped back to safety!");
        }

        private ParticleSystem MakeFlameLayer(string name, float radius, float minLife, float maxLife, float minSz, float maxSz, float rate, Color c1, Color c2, bool additive)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.transform.localPosition = new Vector3(0f, 0.22f, 0f);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.prewarm = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(minLife, maxLife);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.8f, 1.85f);
            main.startSize = new ParticleSystem.MinMaxCurve(minSz, maxSz);
            main.startColor = new ParticleSystem.MinMaxGradient(c1, c2);
            main.maxParticles = 90;
            main.gravityModifier = -0.35f;
            main.simulationSpace = ParticleSystemSimulationSpace.World;

            var em = ps.emission; em.rateOverTime = rate;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 12f; sh.radius = radius;

            var sizeLife = ps.sizeOverLifetime; sizeLife.enabled = true;
            sizeLife.size = new ParticleSystem.MinMaxCurve(1f, new AnimationCurve(new Keyframe(0f, 0.8f), new Keyframe(0.35f, 1.0f), new Keyframe(1f, 0.1f)));

            var r = go.GetComponent<ParticleSystemRenderer>();
            r.renderMode = ParticleSystemRenderMode.Billboard;
            r.material = MakeMat(_flameTex, c1, additive);
            return ps;
        }

        private ParticleSystem MakeSmokeLayer()
        {
            var go = new GameObject("CampfireSmoke");
            go.transform.SetParent(transform, false);
            go.transform.localPosition = new Vector3(0f, 0.95f, 0f);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.prewarm = false;
            main.startLifetime = new ParticleSystem.MinMaxCurve(2.6f, 4.4f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.55f, 1.15f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.45f, 0.95f);
            main.startColor = new Color(0.52f, 0.54f, 0.58f, 0.22f);
            main.maxParticles = 80;
            main.gravityModifier = -0.10f;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = 9f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 16f; sh.radius = 0.25f;
            var sz = ps.sizeOverLifetime; sz.enabled = true;
            sz.size = new ParticleSystem.MinMaxCurve(1f, new AnimationCurve(new Keyframe(0f, 0.55f), new Keyframe(1f, 2.2f)));
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.material = MakeMat(_softTex, new Color(0.62f, 0.64f, 0.68f, 0.60f), false);
            return ps;
        }

        private ParticleSystem MakeEmberLayer()
        {
            var go = new GameObject("CampfireEmbers");
            go.transform.SetParent(transform, false);
            go.transform.localPosition = new Vector3(0f, 0.42f, 0f);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true; main.prewarm = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(1.4f, 2.8f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(1.1f, 2.4f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.03f, 0.08f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(1.0f, 0.80f, 0.26f, 0.95f), new Color(1.0f, 0.36f, 0.06f, 0.85f));
            main.maxParticles = 50;
            main.gravityModifier = -0.16f;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission; em.rateOverTime = 16f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 20f; sh.radius = 0.22f;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.material = MakeMat(_softTex, new Color(1f, 0.72f, 0.26f, 0.95f), true);
            return ps;
        }

        private static Material MakeMat(Texture2D? tex, Color col, bool additive)
        {
            var shd = Shader.Find("Universal Render Pipeline/Particles/Unlit") ?? Shader.Find("Sprites/Default");
            var m = new Material(shd) { mainTexture = tex };
            if (m.HasProperty("_BaseMap")) m.SetTexture("_BaseMap", tex);
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", col);
            m.color = col;
            if (m.HasProperty("_Surface")) m.SetFloat("_Surface", 1f);
            if (m.HasProperty("_Blend")) m.SetFloat("_Blend", additive ? 2f : 0f);
            if (m.HasProperty("_AlphaClip")) m.SetFloat("_AlphaClip", 0f);
            if (m.HasProperty("_ColorMode")) m.SetFloat("_ColorMode", 0f);
            m.DisableKeyword("_ALPHATEST_ON");
            m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            m.EnableKeyword(additive ? "_BLENDMODE_ADD" : "_BLENDMODE_ALPHA");
            m.SetOverrideTag("RenderType", "Transparent");
            m.SetInt("_SrcBlend", (int)UnityEngine.Rendering.BlendMode.SrcAlpha);
            m.SetInt("_DstBlend", (int)(additive ? UnityEngine.Rendering.BlendMode.One : UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha));
            m.SetInt("_ZWrite", 0);
            m.SetShaderPassEnabled("ShadowCaster", false);
            m.renderQueue = additive ? 3001 : 3000;
            return m;
        }

        private static Texture2D BuildSoftCircleTexture(int sz)
        {
            var tex = new Texture2D(sz, sz, TextureFormat.RGBA32, false);
            float h = (sz - 1) * 0.5f;
            for (int y = 0; y < sz; y++)
                for (int x = 0; x < sz; x++)
                {
                    float d = Mathf.Sqrt((x - h) * (x - h) + (y - h) * (y - h)) / h;
                    float a = Mathf.Clamp01(1f - d);
                    tex.SetPixel(x, y, new Color(1f, 1f, 1f, a * a));
                }
            tex.Apply();
            return tex;
        }

        private static Texture2D BuildFlameTongueTexture(int w, int h)
        {
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false);
            for (int y = 0; y < h; y++)
            {
                float ny = (float)y / (h - 1); // 0=base, 1=tip
                float widthAtY = Mathf.Lerp(0.95f, 0.10f, ny * ny);
                float vertFade = Mathf.Sin(Mathf.Clamp01(ny) * Mathf.PI);
                for (int x = 0; x < w; x++)
                {
                    float nx = Mathf.Abs((x - (w - 1) * 0.5f) / ((w - 1) * 0.5f));
                    float a = Mathf.Clamp01(1f - nx / Mathf.Max(0.08f, widthAtY)) * vertFade;
                    tex.SetPixel(x, y, new Color(1f, Mathf.Lerp(0.55f, 1f, 1f - ny), Mathf.Lerp(0.15f, 0.7f, 1f - ny), a * a));
                }
            }
            tex.Apply();
            return tex;
        }
    }
}
