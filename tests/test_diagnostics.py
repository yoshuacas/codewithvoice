from voicebar import diagnostics


def test_report_has_every_section_and_the_log_tail(tmp_path):
    log = tmp_path / "app.log"
    log.write_text("\n".join(f"line {i}" for i in range(400)))
    report = diagnostics.build_report({"ptt state": "idle for 3s"}, log_path=log)
    for section in ("CodeWithVoice diagnostics", "app", "permissions", "audio",
                    "right option key", "log tail"):
        assert f"== {section}" in report
    assert "ptt state: idle for 3s" in report
    assert "line 399" in report
    assert "line 249" not in report  # only the last 150 lines


def test_missing_log_file_is_reported_not_raised(tmp_path):
    assert "no log file" in diagnostics.log_tail(tmp_path / "nope.log")
