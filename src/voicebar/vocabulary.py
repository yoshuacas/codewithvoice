"""Personal vocabulary: names and terms whisper should expect.

A plain text file, one term per line, at
`~/.config/codewithvoice/vocabulary.txt`. The terms are handed to whisper as
its `initial_prompt`, which biases spelling toward them ("Supabase" instead of
"super base") without forcing them into the output.
"""

from __future__ import annotations

from pathlib import Path

from .state import CONFIG_DIR

VOCABULARY_PATH = CONFIG_DIR / "vocabulary.txt"

# Whisper keeps only the last ~224 tokens of a prompt, and a long prompt slows
# every pass. ~600 characters is roughly 150 tokens of names and terms.
MAX_PROMPT_CHARS = 600

TEMPLATE = """\
# CodeWithVoice vocabulary — one name or term per line.
# These bias spelling during dictation (e.g. "Supabase", "kubectl", a
# colleague's name). Lines starting with # are ignored. Changes apply to the
# next dictation; no restart needed.
"""

_cache: tuple[float, list[str]] | None = None


def parse_terms(text: str) -> list[str]:
    """Terms in file order, without comments, blanks, or duplicates."""
    terms: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        term = " ".join(line.split("#", 1)[0].split())
        if term and term.casefold() not in seen:
            seen.add(term.casefold())
            terms.append(term)
    return terms


def build_prompt(terms: list[str], max_chars: int = MAX_PROMPT_CHARS) -> str | None:
    """The whisper prompt for `terms`, or None when there are none.

    Terms are listed like a sentence so whisper treats them as prior text.
    When the list is too long, the earliest lines of the file win.
    """
    kept: list[str] = []
    length = 0
    for term in terms:
        extra = len(term) + 2
        if length + extra > max_chars:
            break
        kept.append(term)
        length += extra
    if not kept:
        return None
    return ", ".join(kept) + "."


def load_terms(path: Path = VOCABULARY_PATH) -> list[str]:
    """Terms from the vocabulary file; re-read only when it changes."""
    global _cache
    try:
        mtime = path.stat().st_mtime
    except OSError:
        _cache = None
        return []
    if _cache is not None and _cache[0] == mtime:
        return _cache[1]
    try:
        terms = parse_terms(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        terms = []
    _cache = (mtime, terms)
    return terms


def current_prompt(path: Path = VOCABULARY_PATH) -> str | None:
    return build_prompt(load_terms(path))


def ensure_file(path: Path = VOCABULARY_PATH) -> Path:
    """Create the file with an explanatory header if it doesn't exist."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(TEMPLATE, encoding="utf-8")
    return path
