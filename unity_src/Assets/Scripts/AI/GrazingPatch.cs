#nullable enable
using UnityEngine;

namespace Oryon.AI
{
    /// <summary>
    /// Renewable grass/scrub grazing node. Herbivores (Cow, Horse, Stag, Deer, Donkey, Rabbit)
    /// actively seek out healthy patches, eat them (visually shrinking biomass), and patches regrow over time.
    /// Must live in GrazingPatch.cs for clean Unity serialization.
    /// </summary>
    public class GrazingPatch : MonoBehaviour
    {
        [Range(0f, 1f)] public float Biomass = 1.0f;
        public float RegrowPerSecond = 0.018f;
        public float EatRadius = 1.6f;

        private Vector3 _fullScale = Vector3.one;
        private bool _captured;

        public bool IsAvailable => Biomass > 0.22f;

        private void Awake()
        {
            _fullScale = transform.localScale;
            _captured = true;
        }

        private void Update()
        {
            if (Biomass < 1.0f)
            {
                Biomass = Mathf.Min(1.0f, Biomass + RegrowPerSecond * Time.deltaTime);
                ApplyScale();
            }
        }

        public float Consume(float amount)
        {
            if (!_captured) { _fullScale = transform.localScale; _captured = true; }
            float taken = Mathf.Min(Biomass, amount);
            Biomass -= taken;
            ApplyScale();
            return taken;
        }

        private void ApplyScale()
        {
            float sY = Mathf.Lerp(0.28f, 1.0f, Biomass);
            float sXZ = Mathf.Lerp(0.72f, 1.0f, Biomass);
            transform.localScale = new Vector3(_fullScale.x * sXZ, _fullScale.y * sY, _fullScale.z * sXZ);
        }
    }
}
