import os

from voicebar import pipeline, replacements
from voicebar.replacements import apply, compile_rules, expand_snippets, parse_rules


def test_parse_rules_skips_comments_and_bad_lines_and_unescapes():
    text = "# c\nsuper base -> Supabase\nno arrow here\n -> x\ny -> \nsign off -> Best,\\nDavid\n"
    assert parse_rules(text) == [("super base", "Supabase"), ("sign off", "Best,\nDavid")]


def test_later_rule_for_the_same_phrase_wins():
    assert parse_rules("Super Base -> A\nsuper base -> B") == [("super base", "B")]


def test_dictionary_matches_whole_words_any_case_and_punctuation():
    rules = compile_rules(parse_rules("super base -> Supabase\ncube control -> kubectl"))
    assert apply("The Super-base migration ran.", rules) == "The Supabase migration ran."
    assert apply("Run cube, control get pods", rules) == "Run kubectl get pods"
    assert apply("superbased", rules) == "superbased"  # not a whole-word match


def test_longest_phrase_wins():
    rules = compile_rules(parse_rules("my calendar -> CAL\nmy calendar link -> https://x.test/me"))
    assert apply("here is my calendar link", rules) == "here is https://x.test/me"


def test_replacement_text_is_literal():
    rules = compile_rules(parse_rules(r"regex thing -> \1 and \g<0>"))
    assert apply("a regex thing", rules) == r"a \1 and \g<0>"


def test_snippet_alone_becomes_exactly_its_expansion():
    rules = compile_rules(parse_rules("my calendar link -> https://x.test/me"))
    assert expand_snippets("My calendar link.", rules) == "https://x.test/me"
    assert expand_snippets("Here is my calendar link.", rules) == "Here is https://x.test/me."


def test_file_is_cached_until_it_changes(tmp_path):
    path = tmp_path / "dictionary.txt"
    assert replacements.load(path) == []
    path.write_text("a b -> AB\n")
    assert apply("a b", replacements.load(path)) == "AB"
    path.write_text("a b -> XY\n")
    os.utime(path, (5, 5))
    assert apply("a b", replacements.load(path)) == "XY"
    assert replacements.targets(path) == ["XY"]


def test_ensure_file_writes_template_once(tmp_path):
    path = tmp_path / "snippets.txt"
    replacements.ensure_file(path, replacements.SNIPPETS_TEMPLATE)
    assert parse_rules(path.read_text()) == []  # examples are commented out
    path.write_text("x y -> z\n")
    replacements.ensure_file(path, replacements.SNIPPETS_TEMPLATE)
    assert path.read_text() == "x y -> z\n"


def test_pipeline_runs_enabled_stages_and_survives_a_broken_one(capsys):
    def boom(_text):
        raise ValueError("bad rule")

    stages = [
        pipeline.Stage("upper", str.upper, "upper"),
        pipeline.Stage("boom", boom),
        pipeline.Stage("exclaim", lambda t: t + "!", "exclaim", default=False),
        pipeline.Stage("dash", lambda t: t + "-"),
    ]
    assert pipeline.run("hi", stages, {}) == "HI-"
    assert "stage boom failed" in capsys.readouterr().out
    assert pipeline.run("hi", stages, {"upper": False, "exclaim": True}) == "hi!-"
