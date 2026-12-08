"""hooks/speak-summary.py: picking the reply that ended the turn."""

import importlib.util
import json
import threading
import time
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "hooks" / "speak-summary.py"
spec = importlib.util.spec_from_file_location("speak_summary", HOOK)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)


def user(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def tool_result():
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}


def assistant(*blocks, **extra):
    content = [{"type": "text", "text": b} if isinstance(b, str) else b for b in blocks]
    return {"type": "assistant", "message": {"content": content}, **extra}


THINKING = {"type": "thinking", "thinking": "..."}
TOOL_USE = {"type": "tool_use", "name": "Bash", "input": {}}


def lines(*entries):
    return [json.dumps(e) for e in entries]


def write(path, *entries):
    path.write_text("\n".join(lines(*entries)) + "\n")


def test_reply_is_the_last_text_after_the_latest_prompt():
    log = lines(
        user("first question"), assistant("first answer"),
        user("second question"), assistant(THINKING), assistant("Let me check."),
        assistant(TOOL_USE), tool_result(), assistant("second answer"),
    )
    assert hook.reply_after_last_prompt(log) == "second answer"


def test_previous_reply_is_not_returned_for_a_new_prompt():
    """The 2026-12-07 bug: the hook ran before the new reply was on disk and
    summarized the reply to the previous prompt."""
    log = lines(user("first question"), assistant("first answer"), user("second question"))
    assert hook.reply_after_last_prompt(log) == ""
    log += lines(assistant(THINKING))
    assert hook.reply_after_last_prompt(log) == ""


def test_tool_results_meta_notes_and_subagent_replies_are_not_prompts_or_replies():
    log = lines(
        user("question"), assistant("answer"),
        tool_result(),
        {"type": "user", "isMeta": True, "message": {"content": "harness note"}},
        assistant("subagent text", isSidechain=True),
        "not json",
    )
    assert hook.reply_after_last_prompt(log) == "answer"


def test_payload_message_is_used_when_claude_code_provides_it(tmp_path):
    transcript = tmp_path / "t.jsonl"
    write(transcript, user("q"), assistant("stale text on disk"))
    payload = {"transcript_path": str(transcript), "last_assistant_message": " the real reply "}
    assert hook.final_text(payload) == "the real reply"


def test_waits_for_the_reply_to_reach_the_transcript(tmp_path):
    transcript = tmp_path / "t.jsonl"
    write(transcript, user("first"), assistant("first answer"), user("second"))

    def finish_writing():
        time.sleep(0.3)
        with transcript.open("a") as f:
            f.write("\n".join(lines(assistant(THINKING), assistant("second answer"))) + "\n")

    threading.Thread(target=finish_writing).start()
    t0 = time.monotonic()
    assert hook.final_text({"transcript_path": str(transcript)}, wait=5, poll=0.05) == "second answer"
    assert time.monotonic() - t0 < 2


def test_says_nothing_when_the_reply_never_arrives(tmp_path):
    transcript = tmp_path / "t.jsonl"
    write(transcript, user("first"), assistant("first answer"), user("second"))
    assert hook.final_text({"transcript_path": str(transcript)}, wait=0.3, poll=0.05) == ""


def test_missing_transcript_or_path_is_empty(tmp_path):
    assert hook.final_text({}) == ""
    assert hook.final_text({"transcript_path": str(tmp_path / "nope.jsonl")}) == ""
