import io
import re

from voicebar.logutil import StampedStream

STAMP = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} "


def test_every_line_gets_one_timestamp():
    buf = io.StringIO()
    s = StampedStream(buf)
    s.write("[asr] one\n[asr] two\n")
    lines = buf.getvalue().splitlines()
    assert len(lines) == 2
    assert re.fullmatch(STAMP + r"\[asr\] one", lines[0])
    assert re.fullmatch(STAMP + r"\[asr\] two", lines[1])


def test_a_line_written_in_pieces_is_stamped_once():
    buf = io.StringIO()
    s = StampedStream(buf)
    s.write("[load] ")  # print() writes the text and the newline separately
    s.write("ready")
    s.write("\n")
    s.write("next\n")
    assert re.fullmatch(STAMP + r"\[load\] ready\n" + STAMP + r"next\n", buf.getvalue())


def test_passes_through_stream_attributes():
    buf = io.StringIO()
    assert StampedStream(buf).getvalue() == ""
