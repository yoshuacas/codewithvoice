from voicebar.overlay import BAR_MIN, bar_height, fit_tail


def measure(text: str) -> float:
    return float(len(text))  # 1 unit per character


def test_short_text_is_untouched():
    assert fit_tail("hello there", 50, measure) == "hello there"


def test_long_text_keeps_the_newest_words():
    text = "one two three four five six seven"
    assert fit_tail(text, 16, measure) == "… five six seven"  # exactly 16
    assert fit_tail(text, 15, measure) == "… six seven"


def test_cut_is_the_longest_tail_that_fits():
    text = " ".join(str(i) for i in range(100))
    out = fit_tail(text, 30, measure)
    assert out.startswith("… ") and out.endswith("99")
    assert measure(out) <= 30
    # One more word would not fit.
    words = out[2:].split(" ")
    assert measure("… " + " ".join([str(int(words[0]) - 1), *words])) > 30


def test_whitespace_is_collapsed():
    assert fit_tail("  a \n b\t c ", 50, measure) == "a b c"


def test_single_overlong_word_keeps_its_tail():
    out = fit_tail("supercalifragilistic", 8, measure)
    assert out.startswith("…") and out.endswith("istic")
    assert measure(out) <= 8


def test_bar_height_is_bounded_and_monotonic():
    heights = [bar_height(level, 22.0) for level in (0.0, 0.01, 0.05, 0.2, 1.0, 5.0)]
    assert heights[0] == BAR_MIN
    assert heights == sorted(heights)
    assert heights[-1] == 22.0
    assert bar_height(-1.0, 22.0) == BAR_MIN
