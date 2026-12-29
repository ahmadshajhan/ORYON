#nullable enable
using UnityEngine;

namespace Oryon.AI
{
    /// <summary>
    /// Native on-device C# JEPA-inspired Latent World Model running at real-time inside Unity
    /// (works standalone even when Python backend is offline, AND syncs seamlessly when online!).
    /// Each agent encodes its world state into an 8-D latent vector, predicts outcomes across
    /// 6 candidate actions, updates predictor weights online from real prediction error, and
    /// coordinates emergent social conversations between nearby AI citizens!
    /// </summary>
    public class OryonLocalJepaBrain : MonoBehaviour
    {
        public static OryonLocalJepaBrain? Current { get; private set; }

        public int TotalSteps { get; private set; }
        public float AveragePredictionError { get; private set; }

        private const int S = 6;
        private const int Z = 8;
        private const int A = 6;
        private static readonly string[] Actions = { "patrol", "work", "socialize", "explore", "flee", "rest" };

        private readonly float[,] _wEnc = new float[Z, S];
        private readonly float[,] _wPred = new float[Z, Z + A];
        private float _stepTimer = 1.5f;
        private float _socialTimer = 9.0f;

        private void Awake()
        {
            Current = this;
            var rng = new System.Random(2027);
            for (int i = 0; i < Z; i++)
                for (int j = 0; j < S; j++)
                    _wEnc[i, j] = (float)(rng.NextDouble() * 0.8 - 0.4);
            for (int i = 0; i < Z; i++)
                for (int j = 0; j < Z + A; j++)
                    _wPred[i, j] = (float)(rng.NextDouble() * 0.4 - 0.2);
        }

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        private void Update()
        {
            _stepTimer -= Time.deltaTime;
            if (_stepTimer <= 0f)
            {
                _stepTimer = 2.5f;
                StepAllLocalAgents();
            }
            _socialTimer -= Time.deltaTime;
            if (_socialTimer <= 0f)
            {
                _socialTimer = 14.0f;
                TriggerEmergentAgentBanter();
            }
        }

        public void StepAllLocalAgents()
        {
            var agents = FindObjectsByType<JepaAgentVisual>();
            if (agents.Length == 0) return;

            float[] errSum = { 0f };
            int count = 0;
            float[] z = new float[Z];
            float[] zGoal = new float[Z];
            float[] zNext = new float[Z];
            float[] x = new float[Z + A];

            foreach (var ag in agents)
            {
                if (ag == null) continue;
                float energy = Mathf.Clamp01(0.55f + 0.35f * Mathf.Sin(Time.time * 0.08f + ag.AgentId.GetHashCode()));
                float social = Mathf.Clamp01(0.45f + 0.35f * Mathf.Cos(Time.time * 0.06f));
                float threat = 0f;
                float work = Mathf.Repeat(ag.Credits * 0.01f, 1f);
                float[] s = { energy, social, threat, work, Mathf.Clamp01(ag.transform.position.x / 50f + 0.5f), Mathf.Clamp01(ag.transform.position.z / 50f + 0.5f) };
                float[] sg = { 0.92f, 0.85f, 0.0f, 0.85f, 0.5f, 0.5f };

                Encode(s, z);
                Encode(sg, zGoal);

                int bestA = 0;
                float bestScore = -999f;
                float[] bestPred = new float[Z];

                for (int a = 0; a < A; a++)
                {
                    Predict(z, a, x, zNext);
                    float dist = 0f;
                    for (int k = 0; k < Z; k++) { float d = zNext[k] - zGoal[k]; dist += d * d; }
                    float util = (a == 1 ? 0.55f : (a == 2 ? 0.42f : 0.25f)) - 0.16f * dist;
                    if (util > bestScore)
                    {
                        bestScore = util;
                        bestA = a;
                        System.Array.Copy(zNext, bestPred, Z);
                    }
                }

                // Online transition & SGD weight update
                float[] sNext = { Mathf.Clamp01(energy + (bestA == 5 ? 0.2f : -0.04f)), Mathf.Clamp01(social + (bestA == 2 ? 0.18f : -0.02f)), 0f, Mathf.Clamp01(work + (bestA == 1 ? 0.22f : 0.02f)), s[4], s[5] };
                Encode(sNext, zNext);
                Predict(z, bestA, x, bestPred);

                float loss = 0f;
                const float lr = 0.03f;
                for (int i = 0; i < Z; i++)
                {
                    float e = bestPred[i] - zNext[i];
                    loss += e * e;
                    float g = e * (1f - bestPred[i] * bestPred[i]);
                    for (int j = 0; j < Z + A; j++)
                        _wPred[i, j] = (_wPred[i, j] - lr * g * x[j]) * 0.9997f;
                }
                loss /= Z;
                errSum[0] += loss;
                count++;

                int addCr = bestA == 1 ? 5 : 0;
                string mood = bestA == 1 ? "focused" : (bestA == 2 ? "happy" : (bestA == 5 ? "calm" : "curious"));
                ag.ApplyJepaUpdate(mood, Actions[bestA], ag.Credits + addCr, loss);
            }

            TotalSteps++;
            AveragePredictionError = count > 0 ? errSum[0] / count : 0f;
        }

        private void TriggerEmergentAgentBanter()
        {
            var agents = FindObjectsByType<JepaAgentVisual>();
            if (agents.Length < 2) return;
            var a = agents[Random.Range(0, agents.Length)];
            if (a == null || a.AgentId == "raccoon") return;
            string[] lines = {
                $"JEPA update complete — my error dropped to {a.JepaLoss:F3}.",
                $"Heading over to check the highway gate! ({a.Credits} cr earned)",
                $"Love this view — roads to all 9 Earth worlds look clear!",
                $"Ready to guide Ahmad anytime — press G near me!"
            };
            a.ShowTextSpeech(lines[Random.Range(0, lines.Length)], 3.8f);
        }

        private void Encode(float[] s, float[] z)
        {
            for (int i = 0; i < Z; i++)
            {
                float sum = 0f;
                for (int j = 0; j < S; j++) sum += _wEnc[i, j] * s[j];
                z[i] = (float)System.Math.Tanh(sum);
            }
        }

        private void Predict(float[] z, int actIdx, float[] x, float[] outZ)
        {
            for (int j = 0; j < Z; j++) x[j] = z[j];
            for (int a = 0; a < A; a++) x[Z + a] = a == actIdx ? 1f : 0f;
            for (int i = 0; i < Z; i++)
            {
                float sum = 0f;
                for (int j = 0; j < Z + A; j++) sum += _wPred[i, j] * x[j];
                outZ[i] = (float)System.Math.Tanh(sum);
            }
        }
    }
}
