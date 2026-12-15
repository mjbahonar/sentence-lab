# Norsk Trainer

Practise Norwegian sentences in your browser. Import your own Excel list, then train by **listening**, **translating**, **dictation** or **reading**. The app remembers every answer, schedules reviews for you and shows your progress on a dashboard.

Everything runs on your own computer. There is nothing to install except Python.

**راهنمای فارسی:** [README_fa.md](README_fa.md) (a short guide to every feature, in Persian).

## Quick start

1. Install **Python 3.8 or newer** from [python.org](https://www.python.org/downloads/).
2. Unzip this folder and open a terminal in it.
3. Start the app:

   ```
   python run.py          (on macOS / Linux you may need: python3 run.py)
   ```

The program checks that its port is free (it starts at 8765 and uses the next free port if that one is busy), starts a small local server, confirms that it answers, and opens your browser. Press `Ctrl+C` in the terminal to stop it.

**Optional, for nicer voices:** `pip install -r requirements.txt` adds natural Norwegian neural voices. Without it the app uses Google Translate speech, which works well too.

## First steps in the app

1. **Create a database.** A database holds your sentences and your progress. You can have several, for example "A1" and "Work".
2. **Import your Excel file** (Import page). Check the detected columns, then import. Importing the same file twice is safe, duplicates are skipped.
3. **Practise.** Pick a mode and which sentences you want, then start.

## Excel / CSV format

The first row can contain column names. These are recognised automatically:

| Column | Recognised names | Notes |
|---|---|---|
| Norwegian | Norwegian, Norsk | required |
| English | English, Engelsk | the translation |
| Tags | Tags, Topic, Category | separate several with commas, for example `food, past tense` |
| Level | Level, Nivå | a number from 1 (easiest) to 10 (hardest) |

You can change the column matching on the preview screen, choose another sheet, say what happens with duplicates (skip, update, add again), add an extra tag to everything you import (for example `week-1`) and set a level for rows that have none. CSV and TSV files work too.

**From Subtitle Studio (real audio).** Subtitle Studio (the `sub-audio` app) can export the sentences of a video as a `.norsk.zip`: the sentences, their translation, your tags and level, and the real audio clip of each sentence. Import that `.zip` here like any other file. The clips are kept in `norsk_data/recordings/` and are played instead of the computer voice everywhere (practice, Anki, HTML). Clearing the voice cache does not remove them.

## Practice

**Modes**

| Mode | What happens |
|---|---|
| Listen | You hear the Norwegian sentence and say or type what it means. |
| Translate | You read the English and say or type it in Norwegian. |
| Dictation | You hear the Norwegian and type what you heard. |
| Read | You read the Norwegian and recall the meaning. |
| Fill the gap | One word of the Norwegian sentence is missing (with the English as a clue). Type it. Words you marked *To learn* are hidden first. |
| Word order | The words of the sentence are mixed up. Tap them in the right order (`Backspace` takes the last one back). |

Tick one or more modes; with several ticked, each sentence uses one of them at random. Fill the gap needs at least 2 words, Word order 3 to 16 words; shorter or longer sentences use another ticked mode. **Hint** shows the first letter of the missing word, or the next word in Word order.

**Show answer** reveals the Norwegian text and the English text, each with its own play button. If you typed an answer, the words are compared with the correct sentence and the differences are highlighted. You then mark the sentence **Got it** or **Not yet**. The time of every answer is stored.

**Choosing sentences.** Filter by level range and by topic (any or all of the selected tags), then pick the order:

| Pick by | Meaning |
|---|---|
| Smart mix | reviews that are due first, then new sentences |
| Random | anything that matches the filters |
| Not tried yet | never practised |
| Last answer was wrong | most recent attempt was marked wrong |
| Never correct | tried, but never marked right |
| Weakest first | lowest accuracy first |
| Due for review | spaced-repetition reviews that are due now |
| Wrong recently | marked wrong in the last N days |
| Correct recently | marked right in the last N days |
| Not seen for a while | not practised in the last N days |
| Starred only | your favourites |

Other options: session size, audio speed (0.6x to 1.2x), shuffle, automatic audio, typing box on or off, and asking missed sentences again at the end of the session. A microphone button lets you speak your answer in browsers that support speech recognition (Chrome, Edge).

**Spaced repetition.** Each sentence sits in a box from 0 to 6. A right answer moves it up one box and schedules the next review after 1, 3, 7, 14, 30 and 60 days. A wrong answer moves it down two boxes and brings it back in 10 minutes. Box 5 and higher counts as mastered.

**Keyboard:** `Space` or `Enter` show answer, `1` or `→` got it, `2` or `←` not yet, `R` replay Norwegian, `E` play English, `S` star, `H` hint.

## Library (monitor and bulk actions)

Browse every sentence with its level, accuracy, status (New, Learning, Mastered, Due), last practice time, next review, **the Anki decks it was exported to** and its saved audio (NO / EN). Narrow windows hide some columns. Search, sort by any column and combine filters: status, level, **several topics at once** (*Any of them* or *All of them*), in an Anki deck or not, audio missing or saved. The active filters are listed above the table; click one to remove it. Select rows (or "all N matching") and practise them, make an Anki deck or audio, add a topic, or open **More…**: level, topics, star, make due now, reset progress, remove from a deck's list.

**Deleted cards in Anki?** The app cannot see what you do inside Anki. Click the Anki column of a sentence and untick the deck, use **More… → Remove from a deck's list** for many, or **Empty its list** in the deck's settings when you deleted the whole deck. Only the app's list changes; export again to get the cards back.

**Make audio** shows first how many Norwegian and English files are missing. While it works, the top bar of every page shows the progress per language; click it for details, to stop, or to try failed files again. You can start more while it runs: it joins the queue.
 Click the pencil to edit a sentence and see its full answer history with times.

## Words and dictionary

Norsk Trainer can read the dictionaries saved by [Anki Card Generator](https://github.com/mjbahonar/Anki-Card-Generator) (Lexin, with English and Persian meanings). It only reads them, even while Anki Card Generator is running, and nothing goes online. The first time, open the **Words** page and choose the dictionary folder (the `Cache` folder of Anki Card Generator; when it sits next to this project as `Meaning-Ankidroid/Cache` it is found by itself).

The whole feature can be switched off in **Settings → Dictionary** (or with *turn the dictionary off* at the bottom of the Words page): the Words page disappears and sentences become plain text again.

* **Click any word** of a sentence (in the Library, in the answer during practice, in the session summary) to open its **word card**:
  * the base word, its word class and gender (`en`/`ei`/`et`), pronunciation and the recorded voice;
  * which form you clicked, for example *gikk is the past form of gå (preteritum)*;
  * all its meanings in English (and Persian with the **فا** button), explanations, examples, expressions and compounds;
  * the table of word forms, each with its recording;
  * your own sentences that use the word in any form.
* When a form belongs to more than one word (*huset*: the noun *hus* or the verb *huse*) the card shows both. **Use this one** makes the app use that word for this form everywhere.
* Compounds that are not in the dictionary as one word are split into parts (*bensinstasjonen = bensin + stasjon*, *parkeringsplassen = parkering + s + plass*). Words that are always written with a capital letter are treated as names.
* **My words**: mark a word **To learn** or **I know it** on its card or in the word list. Words to learn are highlighted in your sentences.
* The **Words** page lists every word of your sentences, most used first, with meaning, type, how many sentences use it and its status. Search it, filter it (*Not marked*, *To learn*, *Known*) and mark many words at once.
* **Sentences ready for you** counts your sentences by how many words in them you do not know yet. **Practise the ones with one new word**: you understand the rest of the sentence, so the new word is easy to learn. **Review** practises the sentences you fully understand.
* **Not in the dictionary** lists the words of your sentences that the dictionary does not have; **Download list** gives them as a text file to look up in Anki Card Generator. Afterwards they show up by themselves.
* **Anki deck** (on the Words page) makes a deck of your words: *word → meaning* and *meaning → word* cards with the recorded pronunciation, word forms, the Persian meaning if you want it, and an example from your own sentences with its audio. Exporting again with the same deck name updates the cards.

## Anki decks

The **Anki** page turns sentences into a ready-to-import Anki deck (`.apkg`) with audio, and/or one HTML page with all cards.

1. **Pick a deck** from the list or press **New deck** (a small window asks for the name and shows its unique number). Every deck keeps its name, number and settings, and **every change is saved automatically** (the label next to *Deck settings* shows *Saving…* and then *Saved*). Names must be unique; if a name is already used, the change is not saved and the reason appears under the name. The list shows each deck's card types, how many sentences it has and when it was last exported. **Copy as new deck** makes a deck with the same settings and its own new number.
2. **Pick sentences**: tick one, several or a whole page, or "Select all matching". Filter by search, topic, level, status and **Not in this deck yet**, which makes it easy to export only what is new. From the Library you can also press **Anki deck** (everything matching the filters) or select rows and choose **Anki deck** in the bulk bar.
3. **Choose card types** (one or more):

| Card type | Front | Back |
|---|---|---|
| Listen (main) | Norwegian audio | Norwegian and English text |
| Translate (main) | English text | Norwegian text and audio |
| Dictation | Norwegian audio and a typing box | your typing compared with the sentence |
| Read | Norwegian text | English text and audio |

4. Options: order of new cards (**in order** or **random**), **sub-decks** by card type, by topic or by level (for example `Norsk::A1::Listen` or `Norsk::A1::food`), English audio on the back, and which files to make. **Info at the end of every card**: a note in a small info box under each card (on the back, optionally on the front too), for example a source or a link. Write links as `[text](https://…)`, paste a web address, or use **Insert link**. The **card preview** shows the front and back of every card of a sentence in light or dark.
5. **Build**. Audio that is not saved yet is downloaded first with your voice setting (each failed file is tried again), then the files download. The list shows which sentences already have audio, the summary says how many files are missing (with **Download now**), and if some audio still cannot be downloaded the result names those sentences and offers **Try again**.

* **Anki deck (.apkg)**: open it with Anki (double-click, or File → Import), AnkiDroid or AnkiMobile. The cards follow Anki's light or dark theme. Anki joins decks by name, so two saved decks cannot share a name. Exporting the same deck again updates its cards instead of adding copies (a deck exported before the footer field existed needs **Merge note types** ticked once in Anki's import window); "Copy as new deck" gives a new number and therefore a separate set of cards.
* **HTML page**: one file with every card and its audio inside, which works in any browser, even offline. **Study** shows one card at a time (`Space` show / good, `1` again, `2` good, `R` replay); cards marked "again" come back a few cards later and you get a score at the end. **All cards** lists front and back side by side with search and **Print**. Filter by card type, shuffle (`S`) and switch light / dark (`T`).

## Dashboard

Daily goal and streak, accuracy, minutes practised, due reviews, a 30-day activity chart, progress split (new, learning, mastered), results per level and per topic, hardest sentences, recent answers and audio status.

## Audio

* **Google Translate speech** (default): free, needs an internet connection. It uses the same endpoint as the listen button on translate.google.com. It is unofficial, so it may be limited or change; for personal practice it works well.
* **Edge neural voices** (optional, `pip install edge-tts`): natural Pernille, Iselin and Finn voices.
* **Browser voices**: work offline, quality depends on your device.

Audio is saved inside the database file, so each sentence is only downloaded once and the database takes its audio along when you move it. Audio is saved separately for each voice, so switching voices never plays an old recording. Use "Make audio" on the dashboard or in the Library to prepare everything in advance; after that practice works without internet. If no server audio is available the app falls back to your browser's voice automatically.

The layout adapts to phones (bottom navigation, sentence cards in the Library, finger-sized buttons). By default the app only accepts connections from this computer (`HOST` in `norsk_trainer/config.py`), so a phone cannot reach it unless you change that setting.

## Your data

Everything is stored in the `norsk_data/` folder next to the program. **Each database is one file** (`norsk_data/databases/<name>.db`) with everything in it: sentences, progress, My words, Anki decks, real recordings and voice audio. To move to another computer, that one file is enough: **Settings → Databases → Export** it, and on the other computer use **Import database** (or copy the file into its `databases` folder).

* **Export** asks whether to include your progress and the voice audio. Without progress you get a clean copy to share or to start again; sentences, decks and real recordings are always included.
* **Backups** (Settings → Backups): automatic every week (or every day, or off), the last 5 are kept (you can change both). They go to `norsk_data/backups/<name>/` and contain everything except voice audio, which is made again when needed, so they stay small. **Back up now** makes one at once, **Restore** puts one back (a copy of the current state is made first, and the voice audio of the database is kept).
* **Progress** (Settings → Progress): **Export progress** saves the practice history, review schedule, stars and My words as a small `.json` file; **Import progress** adds it to a database with the same sentences (matched by their Norwegian text, answers are never counted twice). **Reset progress** starts again from zero (optionally also My words and stars); a backup is made first.

Older versions kept audio in `norsk_data/audio/` and `norsk_data/recordings/`. At start-up that audio is copied into the databases once; afterwards those two folders are not used any more and can be deleted. The dictionary cache `norsk_data/dict_cache.sqlite3` can be deleted at any time.

To keep your data somewhere else, set the environment variable `NORSK_DATA_DIR` to a folder before starting.

Nothing leaves your computer except the text of a sentence when audio is created with Google or Edge, and microphone audio if you use speech recognition (handled by your browser).

## Command line

```
python run.py                 start and open the browser
python run.py --port 9000     try port 9000 first
python run.py --no-browser    do not open the browser
python -m norsk_trainer       same as run.py
```

## Project structure

```
norsk-trainer/
├── run.py                      start the app
├── requirements.txt            optional extras
├── README.md
├── README_fa.md                guide in Persian
├── AGENTS.md                   technical guide for coding agents
├── tests/test_app.py           automated tests
└── norsk_trainer/
    ├── config.py               paths and constants
    ├── errors.py               ApiError
    ├── textutil.py             tag / level / duplicate-key helpers
    ├── database.py             SQLite schema, connections, create / rename / delete
    ├── filters.py              one WHERE builder shared by library, bulk, export, practice
    ├── sentences.py            list, add, edit, bulk actions, tags, export
    ├── importer.py             .xlsx / CSV reader (standard library) and import logic
    ├── practice.py             choosing sentences, spaced repetition
    ├── stats.py                dashboard numbers
    ├── anki.py                 Anki export: saved decks, card templates and design, .apkg and HTML
    ├── anki_html.py            the self-contained HTML study page
    ├── dictionary.py           reads Anki Card Generator's dictionaries (read only)
    ├── words.py                My words, vocabulary of the sentences, one-new-word sentences
    ├── words_anki.py           Anki deck of My words
    ├── settings.py             server settings and preferences (theme, voice, …) in norsk_data/settings.json
    ├── backups.py              automatic and manual backups, restore
    ├── transfer.py             export / import of databases and progress, reset progress
    ├── tts.py                  speech (Google / Edge), audio cache, background job
    ├── launcher.py             free-port check, server start, browser opening
    └── web/
        ├── router.py           @route decorator, Req, Raw
        ├── handler.py          HTTP server
        ├── static_files.py     serves web/static safely
        ├── routes/             thin API modules: system, databases, sentences,
        │                       importing, practice, audio, anki, words
        └── static/
            ├── index.html
            ├── css/            base, components, views, responsive, layout, theme-calm
            └── js/             util, state, audio, ui, shell, audio_job, dashboard, practice_setup,
                                practice_session, library, anki, words, import, settings, events, main
```

Rules of the design: route modules only translate HTTP into function calls, all logic lives in the plain modules next to `config.py`, and each browser view is one JavaScript file that registers its own click and change handlers.

## Tests

```
python -m unittest discover -s tests -v
```

The tests start the real server on a free port with a temporary data folder, so your databases are not touched.

## Troubleshooting

* **The browser did not open:** open the address printed in the terminal, for example `http://127.0.0.1:8765/`.
* **Port busy:** nothing to do, the app moves to the next free port and prints it.
* **No sound:** check your internet connection (Google speech), try Settings → Voice → Browser voices, or press "Test Norwegian".
* **Æ, ø, å look wrong in Excel after exporting CSV:** the export includes a byte-order mark so Excel opens it correctly; use Data → From Text/CSV if it still does not.
* **An Excel file is not read:** save it as `.xlsx` (not the old `.xls`) or export it as CSV.
