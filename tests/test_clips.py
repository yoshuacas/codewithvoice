from voicebar import clips


def test_clip_pair_is_written_and_never_overwritten(tmp_path):
    a = clips.save(b"RIFFone", " hello world ", directory=tmp_path / "clips")
    b = clips.save(b"RIFFtwo", "second", directory=tmp_path / "clips")
    assert a != b
    assert a.read_bytes() == b"RIFFone"
    assert a.with_suffix(".txt").read_text() == "hello world\n"
    assert b.with_suffix(".txt").read_text() == "second\n"
