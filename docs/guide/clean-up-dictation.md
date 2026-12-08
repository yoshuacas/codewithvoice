# Clean up dictated text

Text cleanup is three rules that run on your Mac before the text is pasted. To use them, turn Live typing off, choose the rules, and add your dictionary entries and snippets.

## 1. Turn Live typing off

Text cleanup rewrites the whole sentence, and CodeWithVoice can't change words that Live typing has already typed. Open **Settings… → Dictation** and turn **Live typing** off. You still see your words while you speak, in the Flow Bar, and the cleaned text is pasted when you release the dictation key.

## 2. Choose the rules

**Settings… → Text cleanup** has three rules. All three are on by default.

| Rule | You say | CodeWithVoice types |
|---|---|---|
| Remove filler words | "Um, so, uh, we need a plan" | "So, we need a plan" |
| Spoken punctuation | "Hey Priya comma can you review it question mark new line thanks" | "Hey Priya, can you review it?" and "Thanks" on a new line |
| Numbered lists | "One, write the tests. Two, fix the mic." | "1. Write the tests." and "2. Fix the mic." on separate lines |

Spoken punctuation understands these commands: new line, new paragraph, comma, period, full stop, question mark, exclamation mark, exclamation point, colon, and semicolon.

Every one of those commands is also an ordinary word. The rule leaves a command alone when a word such as "a", "the", or "of" next to it shows that you meant the word. "We tested it over a period of two weeks" and "add a comma after the name" are typed as you said them.

If a rule changes something it shouldn't, turn that rule off and [open an issue](https://github.com/yoshuacas/codewithvoice/issues) with the sentence.

## 3. Add dictionary entries

A dictionary entry replaces what the speech model hears with what you want.

1. Open **Settings… → Words**. The second box is the dictionary.
2. Add one entry per line, with what it hears on the left:

    ```text
    super base -> Supabase
    cube control -> kubectl
    ```

3. Click **Save**. Your next dictation uses it.

The right-hand side of each entry is also added to the terms the speech model expects, the same way the [vocabulary](improve-accuracy.md) is.

## 4. Add snippets

A snippet types a longer text when you say a short phrase.

1. Open **Settings… → Words**. The third box holds snippets.
2. Add one snippet per line. Write `\n` where you want a line break:

    ```text
    my calendar link -> https://cal.example.com/your-name
    email sign off -> Best regards,\nYour Name
    ```

3. Click **Save**, then dictate the phrase.

If you say only "my calendar link", CodeWithVoice types the link and nothing else. If you say the phrase inside a sentence, it replaces the phrase where it stands. Choose phrases you wouldn't say by accident.
