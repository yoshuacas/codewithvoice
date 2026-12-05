#!/usr/bin/env python3
"""Compare whisper models on accuracy, speed, and memory.

    uv run python scripts/bench_asr.py --synthetic            # Kokoro-spoken test set
    uv run python scripts/bench_asr.py --clips ~/Documents/codewithvoice-clips
    uv run python scripts/bench_asr.py --synthetic --models mlx-community/whisper-small-mlx-q4

Each model runs in its own subprocess so peak memory is measured per model.
`--clips` reads `<name>.wav` + `<name>.txt` pairs (the .txt is the reference
transcript — correct it by hand first; see "Save clips" in the docs).
`--synthetic` speaks a fixed set of sentences with Kokoro; it is not your
voice, so treat it as a sanity check, not the final word.

WER here is word error rate after lowercasing and stripping punctuation.
"""

from __future__ import annotations

import argparse
import json
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_MODELS = [
    "mlx-community/whisper-small-mlx-q4",
    "mlx-community/whisper-large-v3-turbo-q4",
    "mlx-community/whisper-large-v3-turbo",
]

# Everyday dictation plus the developer vocabulary whisper tends to mangle.
SENTENCES = [
    "Let's meet tomorrow at three to go over the quarterly numbers.",
    "Can you send me the latest draft before the end of the day?",
    "I think we should ship the smaller change first and measure it.",
    "The deploy failed because the Supabase migration was missing an index.",
    "Run kubectl get pods and check whether the Bedrock agent restarted.",
    "We moved the auth flow from Cognito to Amplify last sprint.",
    "Open the pull request against main and tag Priya and Joaquin for review.",
    "The Postgres query planner picked a sequential scan on the orders table.",
    "Add a retry with exponential backoff to the Lambda handler.",
    "Wispr Flow and Superwhisper both use a floating overlay.",
    "Rename the variable to user ID and update the TypeScript types.",
    "The CloudFront distribution still serves the stale Next.js build.",
]
VOCABULARY = [
    "Supabase", "kubectl", "Bedrock", "Cognito", "Amplify", "Priya", "Joaquin",
    "Postgres", "Lambda", "Wispr Flow", "Superwhisper", "TypeScript",
    "CloudFront", "Next.js",
]
VOICES = ["af_heart", "am_michael"]

_PUNCT = re.compile(r"[^\w\s']")


def norm(text: str) -> list[str]:
    return _PUNCT.sub(" ", text.lower()).split()


def word_errors(ref: list[str], hyp: list[str]) -> int:
    """Levenshtein distance over words."""
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i]
        for j, h in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h)))
        prev = cur
    return prev[-1]


def load_cases(args) -> list[dict]:
    """[{name, samples(list[float] path), reference}] — audio saved as wav files."""
    import soundfile as sf

    cases = []
    if args.clips:
        for wav in sorted(Path(args.clips).expanduser().glob("*.wav")):
            txt = wav.with_suffix(".txt")
            if txt.exists():
                cases.append({"name": wav.stem, "wav": str(wav), "reference": txt.read_text().strip()})
        return cases
    import scipy.signal as ss

    from voicebar.engine import tts

    out = Path(args.workdir)
    out.mkdir(parents=True, exist_ok=True)
    for vi, voice in enumerate(VOICES):
        for si, sentence in enumerate(SENTENCES):
            wav = out / f"synthetic-{vi}-{si:02d}.wav"
            if not wav.exists():
                samples, sr = tts.synthesize(sentence, voice=voice)
                samples = ss.resample_poly(samples, 16000, sr).astype("float32")
                sf.write(str(wav), samples, 16000, subtype="PCM_16")
            cases.append({"name": wav.stem, "wav": str(wav), "reference": sentence})
    return cases


def run_model(model: str, cases: list[dict], prompt: str | None, gain: float) -> dict:
    import mlx_whisper
    import numpy as np
    import soundfile as sf

    t0 = time.time()
    mlx_whisper.transcribe(np.zeros(16000, dtype=np.float32), path_or_hf_repo=model, fp16=True)
    load_s = time.time() - t0
    errors = words = 0
    audio_s = compute_s = 0.0
    rows = []
    for case in cases:
        samples, sr = sf.read(case["wav"], dtype="float32", always_2d=False)
        assert sr == 16000, f"{case['wav']}: expected 16 kHz"
        samples = samples * gain
        t0 = time.time()
        result = mlx_whisper.transcribe(
            samples,
            path_or_hf_repo=model,
            fp16=True,
            language="en",
            condition_on_previous_text=False,
            initial_prompt=prompt,
        )
        dt = time.time() - t0
        hyp = (result.get("text") or "").strip()
        ref_words, hyp_words = norm(case["reference"]), norm(hyp)
        e = word_errors(ref_words, hyp_words)
        errors += e
        words += len(ref_words)
        audio_s += len(samples) / 16000
        compute_s += dt
        rows.append({"name": case["name"], "errors": e, "seconds": round(dt, 3), "text": hyp})
    return {
        "model": model,
        "prompt": bool(prompt),
        "gain": gain,
        "wer": errors / max(1, words),
        "errors": errors,
        "words": words,
        "load_s": round(load_s, 2),
        "mean_latency_s": round(compute_s / max(1, len(cases)), 3),
        "rtf": round(audio_s / compute_s, 1) if compute_s else 0.0,
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // (1024 * 1024),
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    ap.add_argument("--clips", help="directory of <name>.wav + <name>.txt reference pairs")
    ap.add_argument("--synthetic", action="store_true", help="use Kokoro-spoken test sentences")
    ap.add_argument("--workdir", default="build/bench", help="where synthetic clips are cached")
    ap.add_argument("--vocab", nargs="*", help="vocabulary hint terms (default: built-in list for --synthetic)")
    ap.add_argument("--gain", type=float, default=1.0, help="scale audio (e.g. 0.02 simulates soft speech)")
    ap.add_argument("--show", action="store_true", help="print every transcript with errors")
    ap.add_argument("--_one", help=argparse.SUPPRESS)  # internal: run one model, print JSON
    ap.add_argument("--_prompt", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if not args.clips and not args.synthetic:
        ap.error("pass --synthetic or --clips DIR")
    cases = load_cases(args)
    if not cases:
        ap.error("no clips found (need <name>.wav + <name>.txt pairs)")

    if args._one:
        print(json.dumps(run_model(args._one, cases, args._prompt or None, args.gain)))
        return

    vocab = args.vocab if args.vocab is not None else (VOCABULARY if args.synthetic else [])
    prompts = [None] + ([", ".join(vocab) + "."] if vocab else [])
    print(f"{len(cases)} clips, gain {args.gain}\n")
    print(f"{'model':46} {'hints':5} {'WER':>6} {'errs':>5} {'latency':>8} {'rtf':>6} {'load':>6} {'peak RSS':>9}")
    for model in args.models:
        for prompt in prompts:
            cmd = [sys.executable, __file__, "--_one", model, "--gain", str(args.gain),
                   "--workdir", args.workdir]
            cmd += ["--clips", args.clips] if args.clips else ["--synthetic"]
            if prompt:
                cmd += ["--_prompt", prompt]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                print(f"{model:46} FAILED: {proc.stderr.strip().splitlines()[-1] if proc.stderr else '?'}")
                continue
            r = json.loads(proc.stdout.strip().splitlines()[-1])
            print(
                f"{model.split('/')[-1]:46} {'yes' if prompt else 'no':5} {r['wer'] * 100:5.1f}% "
                f"{r['errors']:5d} {r['mean_latency_s']:7.2f}s {r['rtf']:5.1f}x {r['load_s']:5.1f}s "
                f"{r['peak_rss_mb']:6d} MB"
            )
            if args.show:
                for row in r["rows"]:
                    if row["errors"]:
                        print(f"    [{row['errors']}] {row['name']}: {row['text']}")


if __name__ == "__main__":
    main()
