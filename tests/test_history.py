from voicebar import history


def test_add_search_delete_clear(tmp_path):
    db = tmp_path / "h.db"
    assert history.search(path=db) == []
    history.add("Let's meet at 3.", raw="um lets meet at 2 actually 3", app="com.apple.mail",
                seconds=4.0, path=db, now=1000.0)
    history.add("Deploy 100% of it_now", app="com.apple.Terminal", seconds=2.0, path=db, now=2000.0)
    rows = history.search(path=db)
    assert [r["final"] for r in rows] == ["Deploy 100% of it_now", "Let's meet at 3."]  # newest first
    assert rows[1]["raw"] == "um lets meet at 2 actually 3" and rows[1]["app"] == "com.apple.mail"
    assert [r["final"] for r in history.search("MEET", path=db)] == ["Let's meet at 3."]
    assert [r["final"] for r in history.search("actually", path=db)] == ["Let's meet at 3."]  # raw too
    assert [r["final"] for r in history.search("100%", path=db)] == ["Deploy 100% of it_now"]
    assert history.search("it_no", path=db) and not history.search("itXno", path=db)  # _ is literal
    history.delete(rows[0]["id"], path=db)
    assert len(history.search(path=db)) == 1
    history.clear(path=db)
    assert history.search(path=db) == []


def test_old_entries_are_pruned_on_add(tmp_path):
    db = tmp_path / "h.db"
    day = 86400
    history.add("old", path=db, now=1 * day)
    history.add("recent", path=db, now=28 * day)
    history.add("new", days=30, path=db, now=40 * day)
    assert [r["final"] for r in history.search(path=db)] == ["new", "recent"]


def test_stats_count_dictations_only(tmp_path):
    db = tmp_path / "h.db"
    assert history.stats(path=db)["count"] == 0
    history.add("one two three four five six", seconds=3.0, path=db, now=500.0)
    history.add("seven eight nine ten", seconds=3.0, path=db, now=600.0)
    history.add("rewritten selection text", seconds=2.0, mode="command", path=db, now=700.0)
    s = history.stats(path=db)
    assert (s["count"], s["words"], s["seconds"], s["wpm"], s["since"]) == (2, 10, 6.0, 100, 500.0)
