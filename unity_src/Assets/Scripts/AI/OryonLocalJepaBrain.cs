#nullable enable
using Oryon.Core;
using UnityEngine;

namespace Oryon.AI
{
    /// <summary>
    /// Single-brain bridge on the Unity side:
    /// - When the Python core backend is connected, character mood/action/credits/loss come directly
    ///   from core/jepa_world.py via OryonBackendBridge.
    /// - When offline, falls back cleanly and honestly to deterministic plain rules ("Offline Rule Mode"),
    ///   with NO sine-wave fake energy and NO fake "JEPA update" banter lines.
    /// </summary>
    public class OryonLocalJepaBrain : MonoBehaviour
    {
        public static OryonLocalJepaBrain? Current { get; private set; }

        public int TotalSteps { get; private set; }
        public float AveragePredictionError { get; private set; }
        public bool IsUsingPythonBrain { get; private set; }
        public string ActiveBrainLabel => IsUsingPythonBrain ? "Python Core Brain" : "Offline Rule Mode";

        private OryonBackendBridge? _bridge;
        private float _stepTimer = 2.0f;

        private void Awake()
        {
            Current = this;
        }

        private void Start()
        {
            _bridge = FindFirstObjectByType<OryonBackendBridge>();
        }

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        private void Update()
        {
            _stepTimer -= Time.deltaTime;
            if (_stepTimer > 0f) return;
            _stepTimer = 3.0f;

            IsUsingPythonBrain = _bridge != null && _bridge.AssistantState != "OFFLINE" && _bridge.AssistantState != "ERROR";
            if (IsUsingPythonBrain && _bridge != null)
            {
                AveragePredictionError = _bridge.LastAvgJepaLoss;
                TotalSteps = _bridge.JepaStepCount;
                return;
            }
            StepOfflineRules();
        }

        public void StepAllLocalAgents() => StepOfflineRules();

        /// <summary>
        /// Plain deterministic fallback rules when Python core is unreachable.
        /// Keeps NPCs responsive without claiming learned model inference.
        /// </summary>
        public void StepOfflineRules()
        {
            var agents = FindObjectsByType<JepaAgentVisual>();
            var player = GameObject.Find("Hero_Raccoon");
            foreach (var ag in agents)
            {
                if (ag == null) continue;
                float dist = player != null ? Vector3.Distance(ag.transform.position, player.transform.position) : 99f;
                string action;
                string mood;
                if (ag.IsSpeaking)
                {
                    action = "talk";
                    mood = "engaged";
                }
                else if (dist < 4.5f)
                {
                    action = "greet_player";
                    mood = "happy";
                }
                else
                {
                    action = "work_task";
                    mood = "focused";
                }
                ag.ApplyJepaUpdate(mood, action, ag.Credits, 0f);
            }
            TotalSteps++;
            AveragePredictionError = 0f;
        }
    }
}
