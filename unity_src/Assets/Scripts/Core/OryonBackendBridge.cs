using System;
using System.Collections;
using System.Collections.Concurrent;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Networking;

namespace Oryon.Core
{
    /// <summary>
    /// Connects Unity World to the local Python ORYON AI/Voice/MCP backend (http://127.0.0.1:8765).
    /// Releases mouse cursor automatically whenever desktop automation runs (§11 Safety).
    /// </summary>
    public class OryonBackendBridge : MonoBehaviour
    {
        public string BackendHttpUrl = "http://127.0.0.1:8765";
        public string BackendWsUrl = "ws://127.0.0.1:8765/ws";

        public string AssistantState { get; private set; } = "OFFLINE";
        public string LastHeard { get; private set; } = "";
        public string LastReply { get; private set; } = "";
        public bool IsDesktopControlActive { get; private set; }
        public float LastAvgJepaLoss { get; private set; }
        public int JepaStepCount { get; private set; }

        public event Action<string, string>? OnWorldCommand; // (action, rawJson)
        public event Action<string>? OnStatusChanged;
        public event Action<string, string>? OnAgentSpoken; // (speaker, text)

        private ClientWebSocket? _ws;
        private CancellationTokenSource? _cts;
        private readonly ConcurrentQueue<string> _mainThreadQueue = new();
        private float _jepaTimer = 4.0f;

        public string LoadLocalSessionToken()
        {
            string? envTok = Environment.GetEnvironmentVariable("ORYON_AUTH_TOKEN");
            if (!string.IsNullOrWhiteSpace(envTok)) return envTok.Trim();
            string[] candidates =
            {
                @"C:\Assistant\data\.session_token",
                System.IO.Path.Combine(Application.dataPath, "..", ".session_token")
            };
            foreach (string path in candidates)
            {
                try
                {
                    if (System.IO.File.Exists(path))
                    {
                        string tok = System.IO.File.ReadAllText(path).Trim();
                        if (!string.IsNullOrEmpty(tok)) return tok;
                    }
                }
                catch { }
            }
            return "";
        }

        private void AttachAuthHeaders(UnityWebRequest req)
        {
            string tok = LoadLocalSessionToken();
            if (!string.IsNullOrEmpty(tok))
                req.SetRequestHeader("X-Oryon-Token", tok);
        }

        private void Start()
        {
            _cts = new CancellationTokenSource();
            _ = ConnectLoopAsync(_cts.Token);
        }

        private void OnDestroy()
        {
            _cts?.Cancel();
            try { _ws?.Dispose(); } catch { }
        }

        private void Update()
        {
            while (_mainThreadQueue.TryDequeue(out string msg))
            {
                HandleBackendMessage(msg);
            }
            if (AssistantState != "OFFLINE")
            {
                _jepaTimer -= Time.unscaledDeltaTime;
                if (_jepaTimer <= 0f)
                {
                    _jepaTimer = 9.0f;
                    StartCoroutine(StepJepaCoroutine());
                }
            }
        }

        public void SendChatText(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return;
            LastHeard = text.Trim();
            StartCoroutine(SendVoiceCommandThenChatCoroutine(LastHeard));
        }

        public void AskAgentToSpeak(Oryon.AI.JepaAgentVisual agent, string userText, string weather = "clear")
        {
            if (agent == null) return;
            string world = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            StartCoroutine(AgentSpeakCoroutine(agent, userText, world, weather));
        }

        private IEnumerator SendVoiceCommandThenChatCoroutine(string text)
        {
            string world = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            string esc = EscapeJson(text);
            string json = $"{{\"text\":\"{esc}\",\"world\":\"{world}\",\"weather\":\"clear\",\"synthesize\":true}}";
            using var req = new UnityWebRequest($"{BackendHttpUrl}/api/agents/voice_command", "POST");
            req.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(json));
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader("Content-Type", "application/json");
            AttachAuthHeaders(req);
            req.timeout = 25;
            yield return req.SendWebRequest();
            if (req.result == UnityWebRequest.Result.Success)
            {
                string body = req.downloadHandler.text;
                string kind = ExtractJsonString(body, "kind");
                if (kind == "world_interact")
                {
                    string act = ExtractJsonString(body, "action");
                    OnWorldCommand?.Invoke(act, body);
                    yield break;
                }
                if (kind == "agent_reply" || kind == "system_action")
                {
                    HandleAgentReplyJson(body);
                    yield break;
                }
            }
            // Fallback to full ORYON /api/chat tool-calling orchestrator
            yield return PostChatCoroutine(text);
        }

        private IEnumerator AgentSpeakCoroutine(Oryon.AI.JepaAgentVisual agent, string text, string world, string weather)
        {
            string json = $"{{\"agent_id\":\"{EscapeJson(agent.AgentId)}\",\"text\":\"{EscapeJson(text)}\",\"world\":\"{EscapeJson(world)}\",\"weather\":\"{EscapeJson(weather)}\",\"language\":\"auto\",\"synthesize\":true}}";
            using var req = new UnityWebRequest($"{BackendHttpUrl}/api/agents/speak", "POST");
            req.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(json));
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader("Content-Type", "application/json");
            AttachAuthHeaders(req);
            req.timeout = 35;
            yield return req.SendWebRequest();
            if (req.result == UnityWebRequest.Result.Success)
            {
                HandleAgentReplyJson(req.downloadHandler.text);
            }
            else
            {
                agent.ShowTextSpeech($"{agent.DisplayName} (offline — run_oryon.ps1 for live Sarvam voice)", 3.5f);
            }
        }

        private IEnumerator StepJepaCoroutine()
        {
            string world = UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
            string json = $"{{\"active_world\":\"{world}\",\"weather\":\"clear\",\"persist\":false}}";
            using var req = new UnityWebRequest($"{BackendHttpUrl}/api/jepa/step", "POST");
            req.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(json));
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader("Content-Type", "application/json");
            AttachAuthHeaders(req);
            req.timeout = 6;
            yield return req.SendWebRequest();
            if (req.result == UnityWebRequest.Result.Success)
            {
                string body = req.downloadHandler.text;
                if (float.TryParse(ExtractJsonNumber(body, "avg_jepa_loss"), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float loss))
                    LastAvgJepaLoss = loss;
                if (int.TryParse(ExtractJsonNumber(body, "step"), out int st))
                    JepaStepCount = st;
            }
        }

        private void HandleAgentReplyJson(string body)
        {
            string aid = ExtractJsonString(body, "agent_id");
            string spk = ExtractJsonString(body, "speaker");
            string txt = ExtractJsonString(body, "text");
            string audioUrl = ExtractJsonString(body, "audio_url");
            if (!string.IsNullOrEmpty(txt))
            {
                LastReply = $"{spk}: {txt}";
                OnAgentSpoken?.Invoke(spk, txt);
            }
            Oryon.AI.JepaAgentVisual? target = null;
            foreach (var v in FindObjectsByType<Oryon.AI.JepaAgentVisual>())
            {
                if (v != null && string.Equals(v.AgentId, aid, StringComparison.OrdinalIgnoreCase)) { target = v; break; }
            }
            if (target != null)
            {
                if (!string.IsNullOrEmpty(audioUrl))
                    StartCoroutine(PlayAgentWavCoroutine(target, BackendHttpUrl + audioUrl, txt));
                else
                    target.ShowTextSpeech(txt, 4.5f);
            }
        }

        private IEnumerator PlayAgentWavCoroutine(Oryon.AI.JepaAgentVisual target, string url, string txt)
        {
            using var req = UnityWebRequestMultimedia.GetAudioClip(url, AudioType.WAV);
            AttachAuthHeaders(req);
            req.timeout = 12;
            yield return req.SendWebRequest();
            if (req.result == UnityWebRequest.Result.Success)
            {
                var clip = DownloadHandlerAudioClip.GetContent(req);
                if (clip != null) { target.SpeakClip(clip, txt); yield break; }
            }
            target.ShowTextSpeech(txt, 4.5f);
        }

        private static string EscapeJson(string s) => (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"");

        public static string ExtractJsonNumber(string json, string key)
        {
            if (string.IsNullOrEmpty(json)) return "";
            string needle = $"\"{key}\":";
            int idx = json.IndexOf(needle, StringComparison.Ordinal);
            if (idx < 0) return "";
            int start = idx + needle.Length;
            while (start < json.Length && json[start] == ' ') start++;
            int end = start;
            while (end < json.Length && (char.IsDigit(json[end]) || json[end] == '.' || json[end] == '-' || json[end] == 'e' || json[end] == 'E')) end++;
            return json.Substring(start, end - start);
        }

        public void TriggerEmergencyStop()
        {
            StartCoroutine(PostEmptyCoroutine("/api/kill_switch"));
            AssistantState = "STOPPED";
            IsDesktopControlActive = false;
            ReleaseCursor();
            OnStatusChanged?.Invoke(AssistantState);
        }

        public static void ReleaseCursor()
        {
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
        }

        private IEnumerator PostChatCoroutine(string text)
        {
            string escaped = text.Replace("\\", "\\\\").Replace("\"", "\\\"");
            string json = $"{{\"text\":\"{escaped}\",\"speak\":true}}";
            using var req = new UnityWebRequest($"{BackendHttpUrl}/api/chat", "POST");
            req.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(json));
            req.downloadHandler = new DownloadHandlerBuffer();
            req.SetRequestHeader("Content-Type", "application/json");
            AttachAuthHeaders(req);
            req.timeout = 15;
            yield return req.SendWebRequest();
            if (req.result == UnityWebRequest.Result.Success)
            {
                LastReply = ExtractJsonString(req.downloadHandler.text, "text");
                OnStatusChanged?.Invoke(AssistantState);
            }
            else
            {
                AssistantState = "ERROR";
                LastReply = "Backend offline — start C:\\Assistant\\scripts\\run_oryon.ps1";
                OnStatusChanged?.Invoke(AssistantState);
            }
        }

        private IEnumerator PostEmptyCoroutine(string path)
        {
            using var req = new UnityWebRequest($"{BackendHttpUrl}{path}", "POST");
            req.downloadHandler = new DownloadHandlerBuffer();
            AttachAuthHeaders(req);
            req.timeout = 5;
            yield return req.SendWebRequest();
        }

        private async Task ConnectLoopAsync(CancellationToken ct)
        {
            while (!ct.IsCancellationRequested)
            {
                try
                {
                    using var ws = new ClientWebSocket();
                    string tok = LoadLocalSessionToken();
                    if (!string.IsNullOrEmpty(tok))
                        ws.Options.SetRequestHeader("X-Oryon-Token", tok);
                    ws.Options.SetRequestHeader("Origin", BackendHttpUrl);
                    _ws = ws;
                    await ws.ConnectAsync(new Uri(BackendWsUrl), ct);
                    _mainThreadQueue.Enqueue("{\"type\":\"_connected\"}");

                    var buf = new byte[16384];
                    var sb = new StringBuilder();
                    while (ws.State == WebSocketState.Open && !ct.IsCancellationRequested)
                    {
                        var res = await ws.ReceiveAsync(new ArraySegment<byte>(buf), ct);
                        if (res.MessageType == WebSocketMessageType.Close) break;
                        sb.Append(Encoding.UTF8.GetString(buf, 0, res.Count));
                        if (res.EndOfMessage)
                        {
                            _mainThreadQueue.Enqueue(sb.ToString());
                            sb.Clear();
                        }
                    }
                }
                catch
                {
                    _mainThreadQueue.Enqueue("{\"type\":\"_disconnected\"}");
                }
                await Task.Delay(3000, ct);
            }
        }

        private void HandleBackendMessage(string raw)
        {
            string type = ExtractJsonString(raw, "type");
            if (type == "_connected")
            {
                AssistantState = "LISTENING";
                OnStatusChanged?.Invoke(AssistantState);
                return;
            }
            if (type == "_disconnected")
            {
                AssistantState = "OFFLINE";
                IsDesktopControlActive = false;
                OnStatusChanged?.Invoke(AssistantState);
                return;
            }
            if (type == "state" || type == "hello")
            {
                string st = ExtractJsonString(raw, "state");
                if (!string.IsNullOrEmpty(st))
                {
                    AssistantState = st;
                    IsDesktopControlActive = st == "DOING";
                    if (IsDesktopControlActive) ReleaseCursor();
                    OnStatusChanged?.Invoke(AssistantState);
                }
            }
            else if (type == "transcript_user")
            {
                LastHeard = ExtractJsonString(raw, "text");
            }
            else if (type == "transcript_done")
            {
                LastReply = ExtractJsonString(raw, "text");
            }
            else if (type == "world_interact")
            {
                string act = ExtractJsonString(raw, "action");
                OnWorldCommand?.Invoke(act, raw);
            }
            else if (type == "agent_reply")
            {
                HandleAgentReplyJson(raw);
            }
            else if (type == "jepa_step")
            {
                if (float.TryParse(ExtractJsonNumber(raw, "avg_jepa_loss"), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float loss))
                    LastAvgJepaLoss = loss;
                if (int.TryParse(ExtractJsonNumber(raw, "step"), out int st))
                    JepaStepCount = st;
            }
        }

        public static string ExtractJsonString(string json, string key)
        {
            if (string.IsNullOrEmpty(json)) return "";
            string needle = $"\"{key}\":\"";
            int idx = json.IndexOf(needle, StringComparison.Ordinal);
            if (idx < 0)
            {
                needle = $"\"{key}\": \"";
                idx = json.IndexOf(needle, StringComparison.Ordinal);
            }
            if (idx < 0) return "";
            int start = idx + needle.Length;
            var sb = new StringBuilder();
            bool esc = false;
            for (int i = start; i < json.Length; i++)
            {
                char c = json[i];
                if (esc)
                {
                    sb.Append(c == 'n' ? '\n' : c);
                    esc = false;
                }
                else if (c == '\\') esc = true;
                else if (c == '"') break;
                else sb.Append(c);
            }
            return sb.ToString();
        }
    }
}
