#nullable enable
using UnityEngine;

namespace Oryon.AI
{
    /// <summary>
    /// Visual + Spatial Audio representation of a JEPA-guided autonomous ORYON citizen/companion/animal.
    /// Plays real synthesized Sarvam AI WAV speech straight from the character's 3D AudioSource,
    /// animates speaking bounce/nod motion, and shows compact name/mood/credits tag when nearby.
    /// </summary>
    public class JepaAgentVisual : MonoBehaviour
    {
        public string AgentId = "robot";
        public string DisplayName = "ORYON Robot";
        public string Role = "AI Systems Architect";
        public string DefaultLang = "en-IN";
        public string Mood = "curious";
        public string CurrentAction = "walk_patrol";
        public int Credits = 100;
        public float JepaLoss = 0f;
        public string LastReply = "";

        private AudioSource? _audio;
        private float _talkTimer;
        private float _baseLocalY;
        private GUIStyle? _tagStyle;

        private void Awake()
        {
            _audio = GetComponent<AudioSource>();
            if (_audio == null)
            {
                _audio = gameObject.AddComponent<AudioSource>();
                _audio.spatialBlend = 0.65f;
                _audio.minDistance = 4f;
                _audio.maxDistance = 38f;
                _audio.playOnAwake = false;
            }
            _baseLocalY = transform.localPosition.y;
        }

        public void ApplyJepaUpdate(string mood, string action, int credits, float loss)
        {
            if (!string.IsNullOrEmpty(mood)) Mood = mood;
            if (!string.IsNullOrEmpty(action)) CurrentAction = action;
            if (credits > 0) Credits = credits;
            JepaLoss = loss;
        }

        public void SpeakClip(AudioClip clip, string text)
        {
            LastReply = text;
            _talkTimer = Mathf.Clamp(clip.length + 0.4f, 1.5f, 16f);
            if (_audio != null)
            {
                _audio.Stop();
                _audio.clip = clip;
                _audio.Play();
            }
        }

        public void ShowTextSpeech(string text, float seconds = 4.0f)
        {
            LastReply = text;
            _talkTimer = seconds;
        }

        private void Update()
        {
            if (_talkTimer > 0f)
            {
                _talkTimer -= Time.deltaTime;
                // Subtle alive speaking nod/bounce synced while Sarvam AI voice plays
                float bounce = Mathf.Abs(Mathf.Sin(Time.time * 9.5f)) * 0.045f;
                var lp = transform.localPosition;
                lp.y = _baseLocalY + bounce;
                transform.localPosition = lp;
            }
            else
            {
                _baseLocalY = transform.localPosition.y;
            }
        }

        private void OnGUI()
        {
            var cam = Camera.main;
            if (cam == null) return;
            float dist = Vector3.Distance(cam.transform.position, transform.position);
            if (dist > 14f && _talkTimer <= 0f) return;

            Vector3 wp = transform.position + Vector3.up * 2.15f;
            Vector3 sp = cam.WorldToScreenPoint(wp);
            if (sp.z <= 0f) return;

            if (_tagStyle == null)
            {
                _tagStyle = new GUIStyle(GUI.skin.box)
                {
                    fontSize = 10,
                    alignment = TextAnchor.MiddleCenter,
                    wordWrap = true,
                    normal = { textColor = new Color(0.94f, 0.97f, 1f) }
                };
            }
            string txt = _talkTimer > 0f && !string.IsNullOrEmpty(LastReply)
                ? $"{DisplayName}: {LastReply}"
                : $"{DisplayName} · {Mood} · {Credits}cr [G]";
            float w = _talkTimer > 0f ? Mathf.Clamp(txt.Length * 5.8f, 180f, 340f) : 172f;
            float h = _talkTimer > 0f ? 38f : 20f;
            GUI.Box(new Rect(sp.x - w * 0.5f, Screen.height - sp.y - h, w, h), txt, _tagStyle);
        }
    }
}
