"""AI edit and Command Mode with the model call faked."""

import pytest

from voicebar import ai_edit, llm


def fake(answer, seen=None):
    def complete(system, user, **kwargs):
        if seen is not None:
            seen.update(system=system, user=user, **kwargs)
        return answer

    return complete


def test_edit_sends_transcript_style_and_terms_and_returns_the_answer():
    seen = {}
    out = ai_edit.edit(
        "um lets meet at 2 actually 3",
        style="casual",
        terms=["Supabase", "Priya"],
        complete=fake(" Let's meet at 3 \n", seen),
        profile="p",
    )
    assert out == "Let's meet at 3"
    assert "<transcript>\num lets meet at 2 actually 3\n</transcript>" in seen["user"]
    assert "<terms>Supabase, Priya</terms>" in seen["user"]
    assert ai_edit.STYLES["casual"] in seen["system"]
    assert seen["timeout"] == ai_edit.EDIT_TIMEOUT
    assert seen["profile"] == "p"


def test_unknown_style_falls_back_to_neutral():
    seen = {}
    ai_edit.edit("hello there", style="pirate", complete=fake("Hello there.", seen))
    assert ai_edit.STYLES["neutral"] in seen["system"]


def test_only_filler_becomes_empty_text():
    assert ai_edit.edit("uh um", complete=fake(ai_edit.EMPTY_MARK)) == ""


def test_an_answer_instead_of_an_edit_is_rejected():
    essay = "The capital of France is Paris. " * 10
    with pytest.raises(llm.LLMError):
        ai_edit.edit("What is the capital of France?", complete=fake(essay))


def test_plausible_edit_allows_cleanup_growth_only():
    raw = "hey priya comma can you review it question mark"
    assert ai_edit.plausible_edit(raw, "Hey Priya, can you review it?")
    assert ai_edit.plausible_edit("one ship it two test it", "1. Ship it.\n2. Test it.")
    assert ai_edit.plausible_edit(raw, "")
    assert not ai_edit.plausible_edit("hi", "Hello! How can I help you today? " * 3)


def test_model_failure_propagates_as_llm_error():
    def boom(*a, **k):
        raise llm.LLMError("timed out after 4s")

    with pytest.raises(llm.LLMError):
        ai_edit.edit("hello", complete=boom)


def test_command_sends_selection_and_instruction():
    seen = {}
    out = ai_edit.command("- a\n- b", "make it a sentence", complete=fake("\nA and b.\n", seen))
    assert out == "A and b."
    assert "<selection>\n- a\n- b\n</selection>" in seen["user"]
    assert "<instruction>\nmake it a sentence\n</instruction>" in seen["user"]
    assert seen["timeout"] == ai_edit.COMMAND_TIMEOUT


def test_command_with_an_empty_answer_fails():
    with pytest.raises(llm.LLMError):
        ai_edit.command("text", "do something", complete=fake("  "))


def test_style_for_app():
    assert ai_edit.style_for("com.apple.mail") == "formal"
    assert ai_edit.style_for("com.tinyspeck.slackmacgap") == "casual"
    assert ai_edit.style_for("com.apple.Terminal") == "code"
    assert ai_edit.style_for("com.example.unknown") == "neutral"
    assert ai_edit.style_for(None) == "neutral"


def test_config_overrides_the_builtin_style_map():
    overrides = {"com.apple.mail": "casual", "com.apple.Notes": "off", "x.y": "bogus"}
    assert ai_edit.style_for("com.apple.mail", overrides) == "casual"
    assert ai_edit.style_for("com.apple.Notes", overrides) == ai_edit.STYLE_OFF
    assert ai_edit.style_for("x.y", overrides) == "neutral"
