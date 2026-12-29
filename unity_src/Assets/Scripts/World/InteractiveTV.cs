#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Interactive smart TV placed inside cabins & homes (uses D:\3d\gustavorezende-tv-3865.glb!).
    /// Press E near the TV to turn ON/OFF or cycle channels with animated glowing screen colors.
    /// Must live in InteractiveTV.cs for clean Unity serialization.
    /// </summary>
    public class InteractiveTV : MonoBehaviour
    {
        public Renderer? ScreenRenderer;
        public Light? ScreenGlow;
        public float InteractRadius = 3.6f;

        private static readonly string[] Channels = {
            "OFF",
            "ORYON News — All Worlds Live",
            "Meadow Weather & Wind Radar",
            "Orbit Space Station Live Feed",
            "Kerala Nature & Wildlife Cam"
        };
        private static readonly Color[] ChannelColors = {
            new(0.05f, 0.06f, 0.08f),
            new(0.18f, 0.56f, 0.96f),
            new(0.16f, 0.78f, 0.48f),
            new(0.54f, 0.28f, 0.92f),
            new(0.96f, 0.64f, 0.18f)
        };

        public int ChannelIndex { get; private set; } = 1;
        public string CurrentChannelName => Channels[ChannelIndex];

        private void Start() => ApplyChannel();

        public string CycleChannel()
        {
            ChannelIndex = (ChannelIndex + 1) % Channels.Length;
            ApplyChannel();
            return CurrentChannelName;
        }

        private void ApplyChannel()
        {
            bool on = ChannelIndex > 0;
            Color c = ChannelColors[ChannelIndex];
            if (ScreenRenderer != null && ScreenRenderer.material != null)
            {
                var m = ScreenRenderer.material;
                if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
                if (on)
                {
                    m.EnableKeyword("_EMISSION");
                    if (m.HasProperty("_EmissionColor")) m.SetColor("_EmissionColor", c * 2.2f);
                }
                else if (m.HasProperty("_EmissionColor"))
                {
                    m.SetColor("_EmissionColor", Color.black);
                }
            }
            if (ScreenGlow != null)
            {
                ScreenGlow.enabled = on;
                ScreenGlow.color = c;
                ScreenGlow.intensity = on ? 6.5f : 0f;
            }
        }

        private void Update()
        {
            if (ChannelIndex == 0 || ScreenGlow == null) return;
            ScreenGlow.intensity = 5.8f + Mathf.Sin(Time.time * 4.2f) * 0.9f;
        }
    }
}
