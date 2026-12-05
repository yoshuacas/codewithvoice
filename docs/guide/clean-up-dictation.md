# How to clean up dictated text

**Goal:** get tidy text out of natural speech: no "um", punctuation and line
breaks by voice, your own corrections and shortcuts.

## 1. Turn Live typing off

Cleanup rewrites the whole sentence, and words that Live typing has already
typed cannot be taken back. So cleanup runs only when **Live typing** is off
(in the menu, or under **Settings… → Dictation**). You still see your words as you speak, in the Flow Bar; the
cleaned text is pasted when you release the key.

With Live typing on, text is typed exactly as heard and none of the steps
below apply.

## 2. Choose the rules

**Settings… → Text cleanup** has three rules, all on by default:

| Rule | You say | You get |
|---|---|---|
| Remove filler words | "Um, so, uh, we need a plan" | "So, we need a plan" |
| Spoken punctuation | "Hey Priya comma can you review it question mark new line thanks" | "Hey Priya, can you review it?" then "Thanks" on a new line |
| Numbered lists | "One, ship the overlay. Two, fix the mic." | "1. Ship the overlay." and "2. Fix the mic." on separate lines |

Spoken punctuation understands: new line, new paragraph, comma, period, full
stop, question mark, exclamation mark, exclamation point, colon, semicolon.

The rules are cautious about words that are also ordinary English. "We
tested it over a period of two weeks" and "add a comma after the name" are
left alone, because "a" or "of" next to the word shows you meant the word
itself. If a rule changes something it should not, turn that rule off and
please report the sentence.

## 3. Fix words the model keeps getting wrong

1. Open **Settings… → Words**. The second box is the dictionary.
2. Add one rule per line, what it hears on the left and what you want on the
   right:

    ```text
    super base -> Supabase
    cube control -> kubectl
    ```

3. Click **Save**. The next dictation uses it.

The corrected spellings are also given to the speech model as hints, the same
way the [vocabulary](improve-accuracy.md) is, so over time it should hear them
right in the first place.

## 4. Add snippets

A snippet types a longer text when you say a short phrase.

1. Open **Settings… → Words**. The third box is for snippets.
2. Add one rule per line; write `\n` where you want a line break:

    ```text
    my calendar link -> https://cal.example.com/your-name
    email sign off -> Best regards,\nYour Name
    ```

3. Click **Save**, then dictate the phrase. Saying only "my calendar link" types just
   the link. Saying it inside a sentence replaces the phrase in place.

Pick trigger phrases you would not say by accident.
