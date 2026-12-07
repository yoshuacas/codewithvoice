# Improve accuracy

Start with your vocabulary. In our test it cut word errors from 11.9% to 3.0%, and it adds about 0.02 seconds to each transcription pass. The later steps help less.

## 1. Add your vocabulary

The speech model spells unfamiliar names by sound. "Supabase" comes out as "super base" and "kubectl" as "Q-Beck to". The vocabulary is a list of the terms you use, and the speech model reads it before each dictation.

1. Click the menu bar icon and open **Settings… → Words**. The first box is the vocabulary.
2. Add one name or term per line:

    ```text
    Supabase
    kubectl
    Priya
    ```

3. Click **Save**. Your next dictation uses the list.

Only about the first 600 characters are used, so list the terms you say most often first.

We tested this on 24 spoken sentences full of product and people names. With the default speech model, the word error rate fell from 11.9% to 3.0% once the 14 names were in the vocabulary. The sentences were synthetic speech and the list matched them exactly, so expect a smaller gain in daily use.

## 2. Set the language

**Settings… → Dictation → Language** is English by default. Choose another language if you dictate in it. Choose **Auto-detect** only if you switch languages often, because detection can be wrong on a recording of a second or two.

## 3. Try a larger speech model

**Settings… → Dictation → Speech model** offers three models. The first time you choose one, CodeWithVoice downloads it.

| Speech model | Download | Memory | Time per pass | Word errors without and with vocabulary |
|---|---|---|---|---|
| Small (default) | 200 MB | about 0.6 GB | 0.16 s | 11.9% and 3.0% |
| Large v3 Turbo, compact | 470 MB | 0.8 to 1.2 GB | 0.54 s | 7.1% and 4.5% |
| Large v3 Turbo | 1.6 GB | 1.8 to 2.3 GB | 0.53 s | 7.1% and 2.6% |

These numbers come from the same 24-sentence test on an Apple Silicon Mac, with recordings of about 4 seconds each. You can repeat it with `scripts/bench_asr.py --synthetic`.

The Turbo models know more names without a vocabulary. Each pass takes about three times as long, so with Live typing on, words reach your app less often on a long dictation. If your Mac is short on memory, stay with Small. Transcription can be 10 to 50 times slower once macOS moves a larger speech model out of memory. See [Fix slow transcription](diagnose-slow-asr.md).

## 4. Measure with your own voice

The table above used synthetic speech. To compare speech models on your voice:

1. Turn on **Save clips for benchmarking** under **Settings… → About**. Each dictation then saves its audio and text to `~/Documents/codewithvoice-clips/` as a `.wav` and `.txt` pair. Nothing is uploaded.
2. Dictate as usual until you have 20 or more clips.
3. Open each `.txt` file and correct it so that it says what you said.
4. From a source checkout, run:

    ```bash
    uv run python scripts/bench_asr.py --clips ~/Documents/codewithvoice-clips --show
    ```

    Add `--vocab Supabase kubectl` with your own terms to see what a vocabulary changes.

5. Turn **Save clips for benchmarking** off and delete the folder.
