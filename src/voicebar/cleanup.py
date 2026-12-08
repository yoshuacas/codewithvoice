"""Rule-based transcript cleanup. Every function is pure `str -> str`.

These run on the paste path (Live typing off) through pipeline.run. They are
deliberately conservative: a rule that fires wrongly changes what the user
said, so each one acts only on patterns that are rarely meant literally.
"""

from __future__ import annotations

import re

# Marks a spot where a rule started a new sentence or line; the next letter
# after it is capitalized and the mark removed (see _finish).
_CAP = "\x00"

# ---------- filler words ----------

# um / umm / uh / uhh / uhm / er / erm — as whole words, not inside
# "uh-huh" or "umbrella".
_FILLER = r"(?:u+m+|u+h+m*|e+r+m*)"
_FILLER_RE = re.compile(
    rf"(?P<pre>[ \t]*,?[ \t]*)(?<![\w-]){_FILLER}(?![\w-])(?P<post>[ \t]*,?[ \t]*)",
    re.IGNORECASE,
)
# "you know" only when set off as an aside: ", you know," or "You know, …".
_YOU_KNOW_MID = re.compile(r",[ \t]*you know[ \t]*,", re.IGNORECASE)
_YOU_KNOW_START = re.compile(r"(^|[.!?]\s+|\n)you know,[ \t]*", re.IGNORECASE)


def remove_fillers(text: str) -> str:
    def _sub(m: re.Match) -> str:
        word = m.group(0).strip(" \t,")
        if len(word) > 1 and word.isupper():
            return m.group(0)  # "the ER", "UM": an acronym, not a hesitation
        before = text[: m.start()].rstrip()
        if not before or before[-1] in ".!?\n":
            # Sentence start: drop the filler and capitalize what follows.
            return (" " if before and before[-1] != "\n" else "") + _CAP
        if "," in m.group("pre") or "," in m.group("post"):
            return ", "
        return " "

    out = _FILLER_RE.sub(_sub, text)
    out = _YOU_KNOW_MID.sub(",", out)
    out = _YOU_KNOW_START.sub(lambda m: m.group(1) + _CAP, out)
    return text if out == text else _finish(out)


# ---------- spoken punctuation ----------

_NEWLINES = {"new paragraph": "\n\n", "new line": "\n", "newline": "\n"}
# All of these are also ordinary words ("a period of time", "add a question
# mark", "a new line of code"), so a command is left alone when the words
# around it show the literal meaning (see _LITERAL_BEFORE / _LITERAL_AFTER).
_SYMBOLS = {
    "question mark": "?",
    "exclamation mark": "!",
    "exclamation point": "!",
    "full stop": ".",
    "period": ".",
    "comma": ",",
    "semicolon": ";",
    "semi colon": ";",
    "colon": ":",
}
_LITERAL_BEFORE = frozenset(
    ["a", "an", "the", "this", "that", "these", "those", "each", "every", "one", "any", "no", "some", "my", "your", "his", "her", "our", "their", "its", "of", "per", "long", "short", "time", "trial", "grace", "same", "last", "next", "first", "second", "whole", "entire", "certain", "brief"]
)
_LITERAL_AFTER = frozenset(["of"])

_COMMANDS = {**_NEWLINES, **_SYMBOLS}
_COMMAND_RE = re.compile(
    r"(?P<pre>[ \t]*[,;:.!?]*[ \t]*)(?<!\w)(?P<cmd>"
    + "|".join(re.escape(c).replace(r"\ ", r"[ \t]+") for c in sorted(_COMMANDS, key=len, reverse=True))
    + r")(?!\w)(?P<post>[ \t]*[,;:.!?]*[ \t]*)",
    re.IGNORECASE,
)
_LAST_WORD = re.compile(r"(\w+)\W*$")
_FIRST_WORD = re.compile(r"^\W*(\w+)")


def spoken_punctuation(text: str) -> str:
    """"new line", "question mark", "comma", … become the symbol."""

    def _sub(m: re.Match) -> str:
        cmd = " ".join(m.group("cmd").lower().split())
        prev = _LAST_WORD.search(text[: m.start()])
        nxt = _FIRST_WORD.search(text[m.end() :])
        if (prev and prev.group(1).lower() in _LITERAL_BEFORE) or (
            nxt and nxt.group(1).lower() in _LITERAL_AFTER
        ):
            return m.group(0)  # "a period of time": leave it alone
        symbol = _COMMANDS[cmd]
        if cmd in _NEWLINES:
            # Keep a sentence end whisper put before the command
            # ("Dear John. New line."), drop commas and what follows it.
            kept = "".join(ch for ch in m.group("pre") if ch in ".!?")
            return kept + symbol + _CAP
        if symbol in ".?!":
            return symbol + " " + _CAP
        return symbol + " "

    out = _COMMAND_RE.sub(_sub, text)
    return text if out == text else _finish(out)


# ---------- spoken lists ----------

_NUMBER_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
_VALUE = {w: i + 1 for i, w in enumerate(_NUMBER_WORDS)} | {str(i): i for i in range(1, 21)}
# A list marker opens a clause: start of text, or after punctuation.
_MARKER_RE = re.compile(
    r"(?:^|(?<=[.!?,;:\n]))[ \t]*(?:number[ \t]+)?(?P<n>"
    + "|".join(_NUMBER_WORDS)
    + r"|\d{1,2})[,.:)][ \t]+",
    re.IGNORECASE,
)
MIN_LIST_ITEMS = 2
MIN_ITEM_WORDS = 2


def format_lists(text: str) -> str:
    """"One, buy milk. Two, call the bank." becomes a numbered list.

    Fires only for markers counting up from one, each opening a clause and
    followed by an item of at least MIN_ITEM_WORDS words — so "one, two,
    three, go" and "I have one, maybe two options" are left alone.
    """
    markers = [m for m in _MARKER_RE.finditer(text)]
    run: list[re.Match] = []
    for m in markers:
        value = _VALUE.get(m.group("n").lower())
        if value == len(run) + 1:
            run.append(m)
        elif value == 1:
            run = [m]
    if len(run) < MIN_LIST_ITEMS:
        return text
    items = []
    for i, m in enumerate(run):
        end = run[i + 1].start() if i + 1 < len(run) else len(text)
        item = text[m.end() : end].strip().rstrip(",;").strip()
        if len(item.split()) < MIN_ITEM_WORDS:
            return text
        items.append(item[:1].upper() + item[1:])
    intro = text[: run[0].start()].rstrip()
    lines = [f"{i}. {item}" for i, item in enumerate(items, 1)]
    return (intro + "\n" if intro else "") + "\n".join(lines)


# ---------- shared tidy-up ----------

_SPACE_BEFORE_PUNCT = re.compile(r"[ \t]+([,.;:!?])")
_COMMA_THEN_END = re.compile(r",[ \t]*([.!?])")
_REPEATED_COMMAS = re.compile(r",(?:[ \t]*,)+")
_SPACES = re.compile(r"[ \t]{2,}")
_SPACE_AROUND_NEWLINE = re.compile(r"[ \t]*\n[ \t]*")
_CAP_NEXT = re.compile(_CAP + r"+([\s.,;:]*)(\w?)")


def _finish(text: str) -> str:
    """Repair the seams a rule leaves: capitalize after _CAP marks, and fix
    spacing around the punctuation next to a removed or inserted word."""
    text = _CAP_NEXT.sub(lambda m: m.group(1) + m.group(2).upper(), text)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = _REPEATED_COMMAS.sub(",", text)
    text = _COMMA_THEN_END.sub(r"\1", text)
    text = _SPACE_AROUND_NEWLINE.sub("\n", text)
    text = _SPACES.sub(" ", text)
    return text.strip(" \t").lstrip(",;:. \t") if text.strip(" \t,;:.") else ""
