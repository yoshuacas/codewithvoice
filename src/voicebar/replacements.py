"""Phrase replacement files: the personal dictionary and snippets.

Both are plain text beside the config file, one rule per line:

    spoken phrase -> text to type

- dictionary.txt fixes words whisper keeps getting wrong
  (`super base -> Supabase`).
- snippets.txt expands a spoken trigger into longer text
  (`my calendar link -> https://cal.example.com/me`). Use `\\n` for a line
  break in the expansion.

Matching ignores case and tolerates punctuation between the words of a
phrase, since whisper may write "my calendar, link" or "Super-base".
"""

from __future__ import annotations

import re
from pathlib import Path

from .state import CONFIG_DIR

DICTIONARY_PATH = CONFIG_DIR / "dictionary.txt"
SNIPPETS_PATH = CONFIG_DIR / "snippets.txt"

DICTIONARY_TEMPLATE = """\
# CodeWithVoice dictionary — fix words the speech model keeps getting wrong.
# One rule per line:   what it hears -> what you want
# Lines starting with # are ignored. Changes apply to the next dictation.
#
# super base -> Supabase
# cube control -> kubectl
"""

SNIPPETS_TEMPLATE = """\
# CodeWithVoice snippets — say the phrase on the left, get the text on the right.
# One rule per line:   trigger phrase -> text to type     (\\n = line break)
# Lines starting with # are ignored. Changes apply to the next dictation.
#
# my calendar link -> https://cal.example.com/your-name
# email sign off -> Best regards,\\nYour Name
"""

Rule = tuple[str, str]
_WORD = re.compile(r"\w+")
_cache: dict[Path, tuple[float, list[tuple[re.Pattern, str]]]] = {}


def parse_rules(text: str) -> list[Rule]:
    """(phrase, replacement) pairs in file order. A later rule for the same
    phrase replaces the earlier one."""
    rules: dict[str, Rule] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "->" not in line:
            continue
        phrase, replacement = (part.strip() for part in line.split("->", 1))
        if not _WORD.search(phrase) or not replacement:
            continue
        replacement = replacement.replace("\\n", "\n").replace("\\t", "\t")
        rules[" ".join(_WORD.findall(phrase.casefold()))] = (phrase, replacement)
    return list(rules.values())


def compile_rules(rules: list[Rule]) -> list[tuple[re.Pattern, str]]:
    """Patterns matching each phrase as whole words, longest phrase first so
    "my calendar link" wins over "my calendar"."""
    compiled = []
    for phrase, replacement in sorted(rules, key=lambda r: -len(_WORD.findall(r[0]))):
        words = [re.escape(w) for w in _WORD.findall(phrase)]
        pattern = re.compile(r"(?<!\w)" + r"\W+".join(words) + r"(?!\w)", re.IGNORECASE)
        compiled.append((pattern, replacement))
    return compiled


def apply(text: str, compiled: list[tuple[re.Pattern, str]]) -> str:
    for pattern, replacement in compiled:
        text = pattern.sub(lambda _m, r=replacement: r, text)
    return text


def expand_snippets(text: str, compiled: list[tuple[re.Pattern, str]]) -> str:
    """Like apply(), except an utterance that is nothing but a trigger
    becomes exactly its expansion — no trailing period from whisper."""
    said = " ".join(_WORD.findall(text.casefold()))
    for pattern, replacement in compiled:
        if pattern.fullmatch(said):
            return replacement
    return apply(text, compiled)


def load(path: Path) -> list[tuple[re.Pattern, str]]:
    """Compiled rules from `path`; re-read only when the file changes."""
    try:
        mtime = path.stat().st_mtime
    except OSError:
        _cache.pop(path, None)
        return []
    cached = _cache.get(path)
    if cached is not None and cached[0] == mtime:
        return cached[1]
    try:
        compiled = compile_rules(parse_rules(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError):
        compiled = []
    _cache[path] = (mtime, compiled)
    return compiled


def targets(path: Path) -> list[str]:
    """The replacement side of every single-line rule: correct spellings
    worth handing to whisper as vocabulary hints."""
    return [r for _p, r in load(path) if "\n" not in r and len(r) <= 40]


def ensure_file(path: Path, template: str) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template, encoding="utf-8")
    return path
