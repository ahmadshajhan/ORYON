#nullable enable
using Oryon.Core;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace Oryon.World
{
    /// <summary>
    /// Wires Puranadu's "The Harvest Before the Storm" quest state machine to visible world props,
    /// weather shifts, character dialogue context, and simple player controls (1/2 choose, E interact).
    /// </summary>
    public class HarvestStormQuestController : MonoBehaviour
    {
        public OryonQuestManager? Quest;
        public Transform? Player;
        public GameObject[] CoconutPickups = new GameObject[0];
        public GameObject? EastBarnRelayBeacon;
        public GameObject? HarvestCrateStack;
        public GameObject? RelayTarpCanopy;
        public Light[] StormLanterns = new Light[0];
        public DecemberAtmosphere? Weather;
        public DayNightAtmosphere? Atmosphere;

        private GUIStyle? _boxStyle;
        private int _pickedUpCount;

        private void Awake()
        {
            if (Quest == null) Quest = GetComponent<OryonQuestManager>();
        }

        private void OnEnable()
        {
            if (Quest != null) Quest.OnStateChanged += HandleQuestStateChanged;
        }

        private void OnDisable()
        {
            if (Quest != null) Quest.OnStateChanged -= HandleQuestStateChanged;
        }

        private void Start()
        {
            if (Player == null)
            {
                var hero = GameObject.Find("Hero_Raccoon");
                if (hero != null) Player = hero.transform;
            }
            if (Weather == null) Weather = FindFirstObjectByType<DecemberAtmosphere>();
            if (Atmosphere == null) Atmosphere = FindFirstObjectByType<DayNightAtmosphere>();
            if (Quest != null) ApplyVisualState(Quest.CurrentStateId);
        }

        private void Update()
        {
            if (Quest == null) return;
#if ENABLE_INPUT_SYSTEM
            var kb = Keyboard.current;
            if (kb == null) return;
            if (Quest.CurrentStateId == "intro")
            {
                if (kb.digit1Key.wasPressedThisFrame) Quest.TryTransition("kuttan_first");
                else if (kb.digit2Key.wasPressedThisFrame) Quest.TryTransition("meera_first");
            }
            if (kb.eKey.wasPressedThisFrame && Player != null)
            {
                TryInteractNearby(Player.position);
            }
#endif
        }

        public bool TryInteractNearby(Vector3 pos, float maxDist = 4.0f)
        {
            if (Quest == null) return false;
            foreach (var c in CoconutPickups)
            {
                if (c != null && c.activeSelf && Vector3.Distance(pos, c.transform.position) <= maxDist)
                {
                    c.SetActive(false);
                    _pickedUpCount++;
                    Quest.RecordCoconutCollected();
                    return true;
                }
            }
            if (EastBarnRelayBeacon != null && Vector3.Distance(pos, EastBarnRelayBeacon.transform.position) <= maxDist)
            {
                Quest.RecordRelaySecured();
                return true;
            }
            return false;
        }

        private void HandleQuestStateChanged(string stateId, QuestSaveRecord save)
        {
            ApplyVisualState(stateId);
        }

        public void ApplyVisualState(string stateId)
        {
            bool showCoconuts = stateId == "intro" || stateId == "kuttan_first" || stateId == "meera_done_check_kuttan";
            for (int i = 0; i < CoconutPickups.Length; i++)
            {
                if (CoconutPickups[i] != null)
                    CoconutPickups[i].SetActive(showCoconuts && i >= _pickedUpCount);
            }

            if (HarvestCrateStack != null)
                HarvestCrateStack.SetActive(stateId == "kuttan_done_check_meera" || stateId == "ending_kuttan_first" || stateId == "ending_meera_first");

            if (RelayTarpCanopy != null)
                RelayTarpCanopy.SetActive(stateId == "meera_done_check_kuttan" || stateId == "ending_meera_first" || stateId == "ending_kuttan_first");

            if (EastBarnRelayBeacon != null)
            {
                var r = EastBarnRelayBeacon.GetComponentInChildren<Renderer>();
                if (r != null && r.material != null)
                {
                    bool lit = stateId == "meera_done_check_kuttan" || stateId == "ending_meera_first" || stateId == "ending_kuttan_first";
                    r.material.color = lit ? new Color(0.15f, 0.90f, 0.98f) : new Color(0.95f, 0.55f, 0.12f);
                }
            }

            bool stormLit = stateId == "kuttan_first" || stateId == "meera_first" || stateId == "kuttan_done_check_meera" || stateId == "meera_done_check_kuttan";
            foreach (var l in StormLanterns)
                if (l != null) l.enabled = stormLit || stateId.StartsWith("ending_");
        }

        private void OnGUI()
        {
            if (Quest == null || Quest.QuestDef == null) return;
            var def = Quest.GetStateDef(Quest.CurrentStateId);
            if (def == null) return;
            if (_boxStyle == null)
            {
                _boxStyle = new GUIStyle(GUI.skin.box)
                {
                    fontSize = 12,
                    alignment = TextAnchor.MiddleLeft,
                    wordWrap = true,
                    padding = new RectOffset(10, 10, 6, 6),
                    normal = { textColor = new Color(0.95f, 0.97f, 1.0f) }
                };
            }
            string choiceLine = string.IsNullOrEmpty(Quest.RememberedChoice)
                ? " [1: Help Kuttan first | 2: Help Meera first]"
                : $" (Choice remembered: {Quest.RememberedChoice})";
            string text = $"{Quest.QuestDef.title} — {def.objective}{choiceLine}";
            GUI.Box(new Rect(14f, 14f, Mathf.Min(540f, Screen.width - 28f), 46f), text, _boxStyle);
        }
    }
}
