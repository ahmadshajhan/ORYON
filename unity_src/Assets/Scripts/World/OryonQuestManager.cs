#nullable enable
using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace Oryon.World
{
    [Serializable]
    public class QuestStateDef
    {
        public string id = "";
        public string choice = "";
        public string objective = "";
        public string weather_mood = "clear";
        public bool is_terminal;
        public int reward_credits;
        public string reward_summary = "";
        public string[] allowed_transitions = Array.Empty<string>();
    }

    [Serializable]
    public class QuestDataDef
    {
        public string quest_id = "";
        public string title = "";
        public string world = "";
        public string initial_state = "intro";
        public QuestStateDef[] states = Array.Empty<QuestStateDef>();
    }

    [Serializable]
    public class QuestSaveRecord
    {
        public string quest_id = "";
        public string current_state = "intro";
        public string remembered_choice = "";
        public int coconuts_collected;
        public bool relay_secured;
        public int total_credits_awarded;
        public string[] history = Array.Empty<string>();
    }

    /// <summary>
    /// Data-driven quest state machine for ORYON stories (LLM writes dialogue, NEVER owns quest state).
    /// Persists state & player choices to disk so restarts remember every decision.
    /// </summary>
    public class OryonQuestManager : MonoBehaviour
    {
        public string QuestResourcePath = "Quests/puranadu_harvest";
        public string CustomSavePath = "";

        public QuestDataDef? QuestDef { get; private set; }
        public QuestSaveRecord SaveData { get; private set; } = new();
        public event Action<string, QuestSaveRecord>? OnStateChanged;

        private readonly Dictionary<string, QuestStateDef> _stateMap = new();
        private readonly List<string> _history = new();

        public string CurrentStateId => SaveData.current_state;
        public string RememberedChoice => SaveData.remembered_choice;
        public bool IsComplete => GetStateDef(SaveData.current_state)?.is_terminal ?? false;

        public string EffectiveSavePath =>
            !string.IsNullOrEmpty(CustomSavePath)
                ? CustomSavePath
                : Path.Combine(Application.persistentDataPath, "oryon_quest_" + (QuestDef?.quest_id ?? "default") + ".json");

        private void Awake()
        {
            LoadDefinition();
            LoadProgress();
        }

        public void LoadDefinition(string? jsonOverride = null)
        {
            string raw = jsonOverride ?? "";
            if (string.IsNullOrEmpty(raw))
            {
                var asset = Resources.Load<TextAsset>(QuestResourcePath);
                if (asset == null)
                {
                    Debug.LogError($"[OryonQuestManager] Missing quest JSON resource: {QuestResourcePath}");
                    return;
                }
                raw = asset.text;
            }
            QuestDef = JsonUtility.FromJson<QuestDataDef>(raw);
            _stateMap.Clear();
            if (QuestDef?.states != null)
            {
                foreach (var st in QuestDef.states)
                    if (!string.IsNullOrEmpty(st.id)) _stateMap[st.id] = st;
            }
            if (string.IsNullOrEmpty(SaveData.quest_id) && QuestDef != null)
            {
                SaveData.quest_id = QuestDef.quest_id;
                SaveData.current_state = QuestDef.initial_state;
            }
        }

        public QuestStateDef? GetStateDef(string stateId)
        {
            return _stateMap.TryGetValue(stateId, out var def) ? def : null;
        }

        public bool CanTransitionTo(string nextStateId)
        {
            var cur = GetStateDef(SaveData.current_state);
            if (cur == null || cur.allowed_transitions == null) return false;
            foreach (var allowed in cur.allowed_transitions)
                if (string.Equals(allowed, nextStateId, StringComparison.Ordinal)) return true;
            return false;
        }

        public bool TryTransition(string nextStateId, bool persist = true)
        {
            if (!CanTransitionTo(nextStateId))
            {
                Debug.LogWarning($"[OryonQuestManager] Rejected invalid transition: {SaveData.current_state} -> {nextStateId}");
                return false;
            }
            var target = GetStateDef(nextStateId);
            if (target == null) return false;

            SaveData.current_state = nextStateId;
            if (!string.IsNullOrEmpty(target.choice) && string.IsNullOrEmpty(SaveData.remembered_choice))
                SaveData.remembered_choice = target.choice;
            if (nextStateId == "kuttan_done_check_meera" || nextStateId == "ending_meera_first")
                SaveData.coconuts_collected = Mathf.Max(SaveData.coconuts_collected, nextStateId == "kuttan_done_check_meera" ? 3 : 2);
            if (nextStateId == "meera_done_check_kuttan" || nextStateId == "ending_kuttan_first")
                SaveData.relay_secured = true;
            if (target.is_terminal && target.reward_credits > 0)
                SaveData.total_credits_awarded += target.reward_credits;

            _history.Add(nextStateId);
            SaveData.history = _history.ToArray();
            if (persist) SaveProgress();
            OnStateChanged?.Invoke(nextStateId, SaveData);
            return true;
        }

        public void RecordCoconutCollected(bool persist = true)
        {
            SaveData.coconuts_collected++;
            if (CurrentStateId == "kuttan_first" && SaveData.coconuts_collected >= 3)
                TryTransition("kuttan_done_check_meera", persist);
            else if (CurrentStateId == "meera_done_check_kuttan" && SaveData.coconuts_collected >= 2)
                TryTransition("ending_meera_first", persist);
            else if (persist)
                SaveProgress();
        }

        public void RecordRelaySecured(bool persist = true)
        {
            SaveData.relay_secured = true;
            if (CurrentStateId == "meera_first")
                TryTransition("meera_done_check_kuttan", persist);
            else if (CurrentStateId == "kuttan_done_check_meera")
                TryTransition("ending_kuttan_first", persist);
            else if (persist)
                SaveProgress();
        }

        public string GetDialogueContextForCharacter(string characterName)
        {
            var def = GetStateDef(CurrentStateId);
            string ch = SaveData.remembered_choice;
            string nm = (characterName ?? "").ToLowerInvariant();
            if (nm.Contains("kuttan"))
            {
                return CurrentStateId switch
                {
                    "intro" => "Rain is coming fast! Help me gather 3 coconuts before the storm? [1: Help Kuttan first]",
                    "kuttan_first" => $"Thank you! Gather {Mathf.Max(0, 3 - SaveData.coconuts_collected)} more coconuts along the palm grove.",
                    "kuttan_done_check_meera" => "Our whole harvest is safe in the Big Barn! Now check on Meera's east relay.",
                    "meera_first" => "You went to keep the relay alive first — I understand. Come grab what coconuts we can once it's dry!",
                    "meera_done_check_kuttan" => "Good to see you! Wind shook a few loose — help recover 2 coconuts for the Big Barn.",
                    "ending_kuttan_first" => "I'll never forget you saved our entire harvest before the storm!",
                    "ending_meera_first" => "The gate stayed bright thanks to you and Meera, and we saved most of the coconuts too.",
                    _ => def?.objective ?? ""
                };
            }
            if (nm.Contains("meera"))
            {
                return CurrentStateId switch
                {
                    "intro" => "The east wheat barn relay is exposed to the squall! Help me tarp and reset it? [2: Help Meera first]",
                    "meera_first" => "Press E at the east barn relay box to secure the tarp and keep the highway gate online!",
                    "meera_done_check_kuttan" => "Relay locked at 100%! Please help Kuttan salvage the remaining coconuts before nightfall.",
                    "kuttan_first" => "Glad you helped Kuttan's harvest first — just hurry over before the coil floods!",
                    "kuttan_done_check_meera" => "You saved the harvest! Press E here so we can seal the tarp and restore the relay.",
                    "ending_meera_first" => "I'll remember you protected the highway relay first — Puranadu never went dark!",
                    "ending_kuttan_first" => "Relay is back online, and Kuttan's harvest is completely safe. Great teamwork!",
                    _ => def?.objective ?? ""
                };
            }
            if (ch == "kuttan_first") return "Everyone saw you rush to Kuttan's coconut grove first — the harvest is safe!";
            if (ch == "meera_first") return "Everyone saw you keep Meera's highway relay lit through the storm!";
            return def?.objective ?? "A storm is building over Puranadu — Kuttan and Meera both need your help.";
        }

        public void SaveProgress()
        {
            try
            {
                string path = EffectiveSavePath;
                string? dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                File.WriteAllText(path, JsonUtility.ToJson(SaveData, true));
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[OryonQuestManager] Save failed: {ex.Message}");
            }
        }

        public void LoadProgress()
        {
            try
            {
                string path = EffectiveSavePath;
                if (!File.Exists(path)) return;
                var loaded = JsonUtility.FromJson<QuestSaveRecord>(File.ReadAllText(path));
                if (loaded != null && !string.IsNullOrEmpty(loaded.current_state) && _stateMap.ContainsKey(loaded.current_state))
                {
                    SaveData = loaded;
                    _history.Clear();
                    if (loaded.history != null) _history.AddRange(loaded.history);
                }
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[OryonQuestManager] Load failed: {ex.Message}");
            }
        }

        public void ResetQuest(bool deleteSave = true)
        {
            SaveData = new QuestSaveRecord
            {
                quest_id = QuestDef?.quest_id ?? "puranadu_harvest_storm",
                current_state = QuestDef?.initial_state ?? "intro",
            };
            _history.Clear();
            if (deleteSave && File.Exists(EffectiveSavePath))
                File.Delete(EffectiveSavePath);
            OnStateChanged?.Invoke(SaveData.current_state, SaveData);
        }
    }
}
