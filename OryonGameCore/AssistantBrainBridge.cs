using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace OryonGameCore;

/// <summary>
/// Connects the C# WorldManager & RLNavigationAgent directly to the unified ORYON Python AI brain (:8765).
/// </summary>
public sealed class AssistantBrainBridge
{
    private readonly HttpClient _http;
    private readonly string _baseUrl;

    public AssistantBrainBridge(string baseUrl = "http://127.0.0.1:8765")
    {
        _baseUrl = baseUrl.TrimEnd('/');
        _http = new HttpClient { Timeout = System.TimeSpan.FromSeconds(10) };
    }

    public async Task<string?> SendVoiceCommandAsync(string text, bool speak = true)
    {
        var payload = JsonSerializer.Serialize(new { text, speak });
        using var content = new StringContent(payload, Encoding.UTF8, "application/json");
        var resp = await _http.PostAsync($"{_baseUrl}/api/chat", content);
        return resp.IsSuccessStatusCode ? await resp.Content.ReadAsStringAsync() : null;
    }

    public async Task<bool> TriggerWorldInteractionAsync(string action, bool? enabled = null, string? mode = null)
    {
        var body = new System.Collections.Generic.Dictionary<string, object> { ["action"] = action };
        if (enabled.HasValue) body["enabled"] = enabled.Value;
        if (!string.IsNullOrWhiteSpace(mode)) body["mode"] = mode!;
        using var content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json");
        var resp = await _http.PostAsync($"{_baseUrl}/api/world/interact", content);
        return resp.IsSuccessStatusCode;
    }

    public async Task<string?> FetchWorldStateAsync()
    {
        var resp = await _http.GetAsync($"{_baseUrl}/api/world/state");
        return resp.IsSuccessStatusCode ? await resp.Content.ReadAsStringAsync() : null;
    }
}
