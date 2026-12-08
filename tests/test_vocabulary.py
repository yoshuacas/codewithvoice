import os

from voicebar import vocabulary
from voicebar.vocabulary import build_prompt, parse_terms


def test_parse_skips_comments_blanks_and_duplicates():
    text = "# header\nSupabase\n\n  kubectl  # the CLI\nsupabase\nWispr   Flow\n"
    assert parse_terms(text) == ["Supabase", "kubectl", "Wispr Flow"]


def test_prompt_lists_terms_as_a_sentence():
    assert build_prompt(["Supabase", "kubectl"]) == "Supabase, kubectl."
    assert build_prompt([]) is None


def test_prompt_is_capped_and_keeps_the_first_terms():
    terms = [f"term{i:03d}" for i in range(500)]
    prompt = build_prompt(terms, max_chars=60)
    assert prompt.startswith("term000, term001")
    assert len(prompt) <= 60
    assert "term499" not in prompt


def test_file_is_reloaded_only_when_it_changes(tmp_path):
    path = tmp_path / "vocabulary.txt"
    assert vocabulary.load_terms(path) == []  # missing file is fine
    assert vocabulary.current_prompt(path) is None
    path.write_text("Bedrock\n")
    assert vocabulary.load_terms(path) == ["Bedrock"]
    path.write_text("Bedrock\nCognito\n")
    os.utime(path, (1, 1))  # force a different mtime
    assert vocabulary.current_prompt(path) == "Bedrock, Cognito."


def test_ensure_file_creates_a_commented_template_once(tmp_path):
    path = tmp_path / "sub" / "vocabulary.txt"
    vocabulary.ensure_file(path)
    assert parse_terms(path.read_text()) == []
    path.write_text("Priya\n")
    vocabulary.ensure_file(path)
    assert path.read_text() == "Priya\n"
