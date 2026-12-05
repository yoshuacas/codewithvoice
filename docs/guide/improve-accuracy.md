# How to improve transcription accuracy

**Goal:** fewer wrong words, especially names and technical terms.

Do these in order. The first one gives the biggest gain for the least cost.

## 1. Add your vocabulary

Whisper spells unfamiliar names by sound: "Supabase" becomes "super base",
"kubectl" becomes "Q-Beck to". Give it the terms you use and it spells them
correctly.

1. Click the menu bar icon, then **Settings…** → **Words**. The first box is the vocabulary.
2. Add one name or term per line:

    ```text
    Supabase
    kubectl
    Priya
    Wispr Flow
    ```

3. Click **Save**. The next dictation uses the new list; no restart needed.

Keep the list to terms you actually say. Only about the first 600 characters
are used, so put the most important terms first.

In a test of 24 spoken sentences heavy with product names, the word error rate
of the default model fell from 11.9% to 3.0% with the test's 14 terms in the
vocabulary. The sentences were synthetic speech and the list matched them
exactly, so expect a smaller gain in daily use.

## 2. Set the language

**Settings… → Dictation → Language** defaults to English. Pick another language if you
dictate in it, or **Auto-detect** if you switch between languages. Auto-detect
can guess wrong on clips of a second or two; a fixed language is more
reliable.

## 3. Try a larger model

**Settings… → Dictation → Speech model** offers three models. The first switch to a model
downloads it.

| Model | Download | Memory | Time per pass | Errors without / with vocabulary |
|---|---|---|---|---|
| Small (default) | 200 MB | ~0.6 GB | 0.16 s | 11.9% / 3.0% |
| Large v3 Turbo, compact | 470 MB | ~0.8–1.2 GB | 0.54 s | 7.1% / 4.5% |
| Large v3 Turbo | 1.6 GB | ~1.8–2.3 GB | 0.53 s | 7.1% / 2.6% |

Measured on an Apple Silicon Mac with the synthetic test described above
(`scripts/bench_asr.py --synthetic`); clips averaged about 4 seconds.

The turbo models know more names without help, but each pass takes about
three times as long. Live typing re-transcribes the whole recording every
2.5 seconds, so on long dictations the turbo models update the screen less
often. If memory is tight, stay on Small: a model that gets paged out is far
slower than a smaller one that stays in memory (see
[Diagnose slow transcription](diagnose-slow-asr.md)).

## 4. Measure on your own voice

The numbers above are from synthetic speech. To compare models on yours:

1. Turn on **Save clips for benchmarking** under **Settings… → About**. From then on, each
   successful dictation saves its audio and the typed text to
   `~/Documents/codewithvoice-clips/` as a `.wav`/`.txt` pair. Nothing is
   saved while it is off, and nothing is uploaded.
2. Dictate normally until you have 20 or more clips.
3. Open the `.txt` files and correct any mistakes, so each one says what you
   actually said.
4. From a source checkout, run:

    ```bash
    uv run python scripts/bench_asr.py --clips ~/Documents/codewithvoice-clips --show
    ```

    Add `--vocab Supabase kubectl …` to see what a vocabulary list changes.

5. Turn **Save clips for benchmarking** off again and delete the folder when
   you are done.
