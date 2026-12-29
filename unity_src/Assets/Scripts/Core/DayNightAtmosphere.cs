#nullable enable
using Oryon.Vehicles;
using UnityEngine;

namespace Oryon.Core
{
    public enum TimePreset { Dusk, Day, Night }

    /// <summary>
    /// Dynamic Day / Golden Winter Dusk / Cozy Night cycle (press T to cycle).
    /// Controls sun angle, skybox tint, fog, streetlamps, porch/tree fairy glow, and car headlights.
    /// </summary>
    public class DayNightAtmosphere : MonoBehaviour
    {
        public Light? SunLight;
        public Light? FillLight;
        public Light[] StreetLamps = new Light[0];
        public Light[] FestiveLamps = new Light[0];
        public ThunderVehicleController[] Vehicles = new ThunderVehicleController[0];
        public TimePreset Current { get; private set; } = TimePreset.Dusk;

        private Material? _skyMat;

        private void Start()
        {
            _skyMat = RenderSettings.skybox;
            Apply(Current);
        }

        public void CyclePreset()
        {
            Current = Current switch
            {
                TimePreset.Dusk => TimePreset.Night,
                TimePreset.Night => TimePreset.Day,
                _ => TimePreset.Dusk
            };
            Apply(Current);
        }

        public void Apply(TimePreset preset)
        {
            Current = preset;
            bool lampsOn = preset != TimePreset.Day;

            if (SunLight != null)
            {
                switch (preset)
                {
                    case TimePreset.Day:
                        SunLight.color = new Color(1.0f, 0.96f, 0.90f);
                        SunLight.intensity = 1.45f;
                        SunLight.transform.rotation = Quaternion.Euler(42f, -34f, 0f);
                        RenderSettings.ambientSkyColor = new Color(0.66f, 0.78f, 0.94f);
                        RenderSettings.ambientEquatorColor = new Color(0.48f, 0.54f, 0.62f);
                        RenderSettings.ambientGroundColor = new Color(0.35f, 0.37f, 0.40f);
                        RenderSettings.fogColor = new Color(0.72f, 0.85f, 0.96f);
                        RenderSettings.fogDensity = 0.0028f;
                        SetSky(1.12f, new Color(0.32f, 0.56f, 0.94f), new Color(0.36f, 0.54f, 0.42f), 0.78f);
                        break;
                    case TimePreset.Dusk:
                        SunLight.color = new Color(1.0f, 0.72f, 0.48f);
                        SunLight.intensity = 1.15f;
                        SunLight.transform.rotation = Quaternion.Euler(17f, -48f, 0f);
                        RenderSettings.ambientSkyColor = new Color(0.44f, 0.50f, 0.70f);
                        RenderSettings.ambientEquatorColor = new Color(0.42f, 0.36f, 0.38f);
                        RenderSettings.ambientGroundColor = new Color(0.24f, 0.25f, 0.30f);
                        RenderSettings.fogColor = new Color(0.42f, 0.46f, 0.58f);
                        RenderSettings.fogDensity = 0.0046f;
                        SetSky(0.95f, new Color(0.30f, 0.38f, 0.58f), new Color(0.68f, 0.48f, 0.38f));
                        break;
                    case TimePreset.Night:
                        SunLight.color = new Color(0.52f, 0.64f, 0.92f);
                        SunLight.intensity = 0.38f;
                        SunLight.transform.rotation = Quaternion.Euler(48f, 130f, 0f);
                        RenderSettings.ambientSkyColor = new Color(0.14f, 0.19f, 0.32f);
                        RenderSettings.ambientEquatorColor = new Color(0.10f, 0.12f, 0.18f);
                        RenderSettings.ambientGroundColor = new Color(0.06f, 0.07f, 0.10f);
                        RenderSettings.fogColor = new Color(0.08f, 0.11f, 0.18f);
                        RenderSettings.fogDensity = 0.0055f;
                        SetSky(1.4f, new Color(0.05f, 0.08f, 0.16f), new Color(0.09f, 0.12f, 0.22f));
                        break;
                }
            }

            if (FillLight != null)
                FillLight.intensity = preset == TimePreset.Day ? 0.45f : (preset == TimePreset.Dusk ? 0.34f : 0.20f);

            foreach (var l in StreetLamps)
                if (l != null) l.enabled = lampsOn;
            foreach (var l in FestiveLamps)
                if (l != null) l.enabled = lampsOn;

            foreach (var v in Vehicles)
                if (v != null && (lampsOn || v.IsOccupied)) v.SetLights(lampsOn);
        }

        private void SetSky(float exposure, Color tint, Color ground, float atmosphere = 0.95f)
        {
            if (_skyMat == null) _skyMat = RenderSettings.skybox;
            if (_skyMat == null) return;
            if (_skyMat.HasProperty("_Exposure")) _skyMat.SetFloat("_Exposure", exposure);
            if (_skyMat.HasProperty("_SkyTint")) _skyMat.SetColor("_SkyTint", tint);
            if (_skyMat.HasProperty("_GroundColor")) _skyMat.SetColor("_GroundColor", ground);
            if (_skyMat.HasProperty("_AtmosphereThickness")) _skyMat.SetFloat("_AtmosphereThickness", atmosphere);
        }
    }
}
