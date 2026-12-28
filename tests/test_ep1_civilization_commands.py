"""Regression tests for Episode 1 bilingual commands: ML_WIKI, ML_SEARCH, EN/ML set_wallpaper & showcase suite."""

from core.planner import plan_utterance


def test_ml_wikipedia_strips_trailing_verb():
    p = plan_utterance("വിക്കിപീഡിയയിൽ കേരളം സെർച്ച് ചെയ്യൂ")
    assert p.mode == "execute"
    assert len(p.steps) == 1
    assert p.steps[0].action == "wikipedia_search"
    assert p.steps[0].args["query"] == "കേരളം"


def test_ml_google_search_extracts_clean_query():
    p = plan_utterance("ഗൂഗിളിൽ പുതിയ കാറുകൾ സെർച്ച് ചെയ്യൂ")
    assert p.mode == "execute"
    assert len(p.steps) == 1
    assert p.steps[0].action == "web_search"
    assert "പുതിയ കാറുകൾ" in p.steps[0].args["query"]


def test_en_and_ml_set_wallpaper():
    for q in ("change my wallpaper", "set desktop background", "വാൾപേപ്പർ മാറ്റൂ"):
        p = plan_utterance(q)
        assert p.mode == "execute", f"Failed mode for {q}"
        assert p.steps[0].action == "set_wallpaper", f"Failed action for {q}: {p.steps}"


def test_episode1_full_bilingual_showcase_commands():
    cases = [
        ("play Avengers Doomsday trailer on YouTube", "youtube_play"),
        ("യൂട്യൂബിൽ പാട്ട് പ്ലേ ചെയ്യൂ", "youtube_play"),
        ("send an email to friend@example.com saying hello from ORYON", "send_email"),
        ("search Kerala on Wikipedia", "wikipedia_search"),
        ("search best AI news", "web_search"),
        ("go to Cobalt City", "world_goto_place"),
        ("go to Last Tide", "world_goto_place"),
        ("go to Snow Peak", "world_goto_place"),
        ("തെങ്ങിൽ കയറി തേങ്ങ ഇടൂ", "world_drop_coconuts"),
    ]
    for utterance, expected_action in cases:
        p = plan_utterance(utterance)
        assert p.steps and p.steps[0].action == expected_action, f"{utterance} -> {p.to_dict()}"
