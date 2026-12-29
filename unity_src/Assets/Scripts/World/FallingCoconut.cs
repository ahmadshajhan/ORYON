#nullable enable
using UnityEngine;

namespace Oryon.World
{
    /// <summary>
    /// Physical falling coconut spawned from palm climbing, shaking (K), or storm gusts.
    /// Falls under gravity with wind drift, bounces naturally on ground, plays woody thud audio, and increments counter.
    /// </summary>
    public class FallingCoconut : MonoBehaviour
    {
        private Vector3 _vel;
        private int _bounces;
        private float _life;
        private bool _settled;

        public static GameObject Spawn(Vector3 worldPos, Vector3 initialImpulse)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            go.name = "DroppedCoconut";
            go.transform.position = worldPos;
            go.transform.localScale = new Vector3(0.32f, 0.36f, 0.32f);
            var r = go.GetComponent<Renderer>();
            if (r != null)
            {
                var sh = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
                var m = new Material(sh);
                var col = new Color(0.28f, 0.16f, 0.07f);
                m.color = col;
                if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", col);
                if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0.24f);
                r.material = m;
            }
            Destroy(go.GetComponent<Collider>());
            var fc = go.AddComponent<FallingCoconut>();
            fc._vel = initialImpulse;
            return go;
        }

        private void Update()
        {
            _life += Time.deltaTime;
            if (_life > 28f) { Destroy(gameObject); return; }
            if (_settled) return;

            if (WindAndNatureSystem.Current != null)
                _vel += WindAndNatureSystem.Current.WindDirection * (WindAndNatureSystem.Current.WindStrength * 0.65f * Time.deltaTime);

            _vel += Vector3.down * (14.5f * Time.deltaTime);
            Vector3 next = transform.position + _vel * Time.deltaTime;
            if (next.y <= 0.18f)
            {
                next.y = 0.18f;
                if (Mathf.Abs(_vel.y) > 1.2f && _bounces < 3)
                {
                    NatureAudioEngine.Current?.PlayCoconutThud(Mathf.Clamp01(Mathf.Abs(_vel.y) / 9f));
                    _vel.y = -_vel.y * 0.36f;
                    _vel.x *= 0.62f;
                    _vel.z *= 0.62f;
                    _bounces++;
                }
                else
                {
                    _settled = true;
                    _vel = Vector3.zero;
                }
            }
            transform.position = next;
            transform.Rotate(_vel.z * 90f * Time.deltaTime, 0f, -_vel.x * 90f * Time.deltaTime, Space.World);
        }
    }
}
