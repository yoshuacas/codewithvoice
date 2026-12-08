import pytest

from voicebar.cleanup import format_lists, remove_fillers, spoken_punctuation


@pytest.mark.parametrize(
    ("said", "typed"),
    [
        ("Um, I think we should ship it.", "I think we should ship it."),
        ("So, um, we need a plan.", "So, we need a plan."),
        ("so uh we need a plan", "so we need a plan"),
        ("That works. Uh, let me check.", "That works. Let me check."),
        ("I think we should, um.", "I think we should."),
        ("It was, uh, fine, you know, mostly.", "It was, fine, mostly."),
        ("You know, it might just work.", "It might just work."),
        ("Erm... okay", "Okay"),
        ("umm uhh", ""),
    ],
)
def test_fillers_are_removed(said, typed):
    assert remove_fillers(said) == typed


@pytest.mark.parametrize(
    "text",
    [
        "Send the report tomorrow.",
        "The umbrella is in the summer house.",
        "She said uh-huh and left.",
        "I went to the ER last night.",
        "Do you know the answer?",
        "kubectl get pods  --all-namespaces",  # untouched text keeps its spacing
    ],
)
def test_text_without_fillers_is_untouched(text):
    assert remove_fillers(text) == text


@pytest.mark.parametrize(
    ("said", "typed"),
    [
        ("Hello comma how are you question mark", "Hello, how are you?"),
        ("Hello, comma, how are you? Question mark.", "Hello, how are you?"),
        ("That is great exclamation point", "That is great!"),
        ("Dear John, new line thanks for the update", "Dear John\nThanks for the update"),
        ("Dear John. New line. Thanks for the update.", "Dear John.\nThanks for the update."),
        ("First point. New paragraph. Second point.", "First point.\n\nSecond point."),
        ("It works period next step", "It works. Next step"),
        ("Two options colon ship or wait", "Two options: ship or wait"),
        ("I agree semicolon let's go", "I agree; let's go"),
    ],
)
def test_spoken_punctuation_becomes_symbols(said, typed):
    assert spoken_punctuation(said) == typed


@pytest.mark.parametrize(
    "text",
    [
        "We tested it over a period of two weeks.",
        "The trial period ended yesterday.",
        "Add a comma after the name.",
        "Put a question mark at the end.",
        "It is a new line of products.",
        "Start each new line with a dash.",
        "Nothing to change here.",
    ],
)
def test_literal_uses_are_left_alone(text):
    assert spoken_punctuation(text) == text


def test_numbered_list_from_spoken_markers():
    said = "My priorities: one, ship the overlay. Two, fix the mic. Three, write the docs."
    assert format_lists(said) == (
        "My priorities:\n1. Ship the overlay.\n2. Fix the mic.\n3. Write the docs."
    )


def test_numbered_list_from_digits_and_number_prefix():
    assert format_lists("1. Buy milk. 2. Call the bank.") == "1. Buy milk.\n2. Call the bank."
    assert format_lists("Number one, buy milk, number two, call the bank") == (
        "1. Buy milk\n2. Call the bank"
    )


@pytest.mark.parametrize(
    "text",
    [
        "One, two, three, go.",
        "I have one, maybe two options.",
        "One, ship the overlay. Three, write the docs.",
        "Two, fix the mic.",
        "It costs 2, maybe 3, dollars.",
        "Just a normal sentence.",
    ],
)
def test_non_lists_are_left_alone(text):
    assert format_lists(text) == text
