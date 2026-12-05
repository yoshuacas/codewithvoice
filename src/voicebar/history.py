"""Local history of dictations (SQLite).

Stores what was typed, the raw transcript behind it, the app it went to, and
how long the recording was — on this Mac only, in
`~/.local/state/codewithvoice/history.db`. Entries older than the retention
period are deleted as new ones arrive. Turn it off with the `history` setting;
nothing is written while it is off.
"""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from pathlib import Path

DB_PATH = Path.home() / ".local" / "state" / "codewithvoice" / "history.db"
DEFAULT_DAYS = 30

_SCHEMA = """
CREATE TABLE IF NOT EXISTS dictations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    app TEXT,
    mode TEXT NOT NULL DEFAULT 'dictation',
    raw TEXT NOT NULL DEFAULT '',
    final TEXT NOT NULL,
    seconds REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS dictations_ts ON dictations (ts);
"""


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=5)
    db.row_factory = sqlite3.Row
    db.executescript(_SCHEMA)
    return db


def add(
    final: str,
    raw: str = "",
    app: str | None = None,
    seconds: float = 0.0,
    mode: str = "dictation",
    days: int = DEFAULT_DAYS,
    path: Path = DB_PATH,
    now: float | None = None,
) -> None:
    """Record one dictation and drop entries older than `days`."""
    now = time.time() if now is None else now
    with closing(_connect(path)) as db, db:
        db.execute(
            "INSERT INTO dictations (ts, app, mode, raw, final, seconds) VALUES (?, ?, ?, ?, ?, ?)",
            (now, app, mode, raw, final, float(seconds)),
        )
        db.execute("DELETE FROM dictations WHERE ts < ?", (now - max(1, int(days)) * 86400,))


def search(query: str = "", limit: int = 200, path: Path = DB_PATH) -> list[dict]:
    """Newest first; `query` matches the typed text or the raw transcript."""
    if not path.exists():
        return []
    sql = "SELECT id, ts, app, mode, raw, final, seconds FROM dictations"
    args: list = []
    query = query.strip()
    if query:
        like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        sql += " WHERE final LIKE ? ESCAPE '\\' OR raw LIKE ? ESCAPE '\\'"
        args += [like, like]
    sql += " ORDER BY ts DESC, id DESC LIMIT ?"
    args.append(int(limit))
    with closing(_connect(path)) as db:
        return [dict(row) for row in db.execute(sql, args)]


def delete(entry_id: int, path: Path = DB_PATH) -> None:
    if path.exists():
        with closing(_connect(path)) as db, db:
            db.execute("DELETE FROM dictations WHERE id = ?", (int(entry_id),))


def clear(path: Path = DB_PATH) -> None:
    if path.exists():
        with closing(_connect(path)) as db, db:
            db.execute("DELETE FROM dictations")


def stats(path: Path = DB_PATH) -> dict:
    """Totals over the stored history: dictations, words typed, seconds
    spoken, and words per minute (dictations only, not Command Mode)."""
    empty = {"count": 0, "words": 0, "seconds": 0.0, "wpm": 0, "since": None}
    if not path.exists():
        return empty
    with closing(_connect(path)) as db:
        rows = db.execute(
            "SELECT ts, final, seconds FROM dictations WHERE mode = 'dictation'"
        ).fetchall()
    if not rows:
        return empty
    words = sum(len(r["final"].split()) for r in rows)
    seconds = sum(r["seconds"] for r in rows)
    return {
        "count": len(rows),
        "words": words,
        "seconds": round(seconds, 1),
        "wpm": round(words / (seconds / 60)) if seconds > 0 else 0,
        "since": min(r["ts"] for r in rows),
    }
