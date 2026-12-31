# Sentence Lab

![Sentence Lab: learn any language with your own sentences](docs/social-preview.png)

**Sentence Lab is a free, open-source language learning app: learn any language with your own sentences.** Import a list, or write sentences yourself, then practise listening, translation, dictation, word order and pronunciation with **shadowing** (record your voice and compare it with the speaker). **Spaced repetition** (SRS) plans your reviews, and your sentences become **Anki decks with audio** and **MP3 drills** for the road.

It runs on your own computer, in your browser. No account, no subscription, nothing to install except Python.

[Watch the 8 second promo](assets/promo.mp4)

![Shadowing: the speaker and your own recording on the same time scale](docs/shadowing.png)

**راهنمای فارسی:** [README_fa.md](README_fa.md) (a short guide to every feature, in Persian)

## What it does

* **87 languages, one database for each.** Every database has its own practice language and translation language: Spanish with English, English with Persian, Arabic with English, or **only English, without translations**. Right-to-left scripts and languages without spaces between words are supported.
* **Seven ways to practise:** listen, translate, dictation, read, fill the gap, word order, shadowing.
* **Spaced repetition:** sentences come back just before you forget them.
* **Natural voices** (Microsoft Edge neural voices or Google), saved inside your database, so practice works offline afterwards.
* **Anki decks** with audio and four card types, for Anki, AnkiDroid and AnkiMobile, or one HTML page that needs no Anki at all.
* **MP3 drill:** one audio file with pauses to repeat, for a walk or the car.
* **Dashboard:** streak, accuracy, results by level and topic, hardest sentences.
* **Your data stays with you:** one file per database, automatic backups, export and import.
* For Norwegian there is more: click any word for its meaning, forms and recorded pronunciation ([Words and dictionary](#words-and-dictionary-norwegian)).

| | |
|---|---|
| ![Dashboard](docs/dashboard.png) | ![Library](docs/library.png) |
| ![Practice modes](docs/practice.png) | ![MP3 drill](docs/mp3-drill.png) |
| ![Persian, dark theme](docs/persian-dark.png) | |

## Quick start

1. Install **Python 3.8 or newer** from [python.org](https://www.python.org/downloads/).
2. Download the app: the zip of the [latest release](https://github.com/mjbahonar/sentence-lab/releases/latest), or

   ```
   git clone https://github.com/mjbahonar/sentence-lab.git
   ```
3. Open a terminal in its folder and start it (on Windows you can double-click `run.bat`):

   ```
   python run.py          (on macOS / Linux you may need: python3 run.py)
   ```

Your browser opens by itself. Press `Ctrl+C` in the terminal to stop the app. If its port (8765) is busy it uses the next free one. Starting it a second time only opens the browser again.

**The first start** installs three free packages by itself: natural voices (`edge-tts`), speech recognition (`faster-whisper`) and `ffmpeg` if the computer has none. This needs internet, about 300 MB, and goes on in the background. A window shows the progress and offers the speech models. The app also works without them.

**Windows, Start menu and taskbar:** turn on the icon in **Settings > Programs and folders**, or double-click `Add to Start menu.bat` once. Then press the Windows key and type *Sentence Lab*. To pin it, right-click it there and choose *Pin to taskbar*. The app runs in a minimised window; close that window to stop it. If you move the folder, run the file again.

### Programs and folders

**Settings > Programs and folders** has everything the app can download or use from your computer:

| | Get it | Already have it? |
|---|---|---|
| Natural voices (`edge-tts`) | Install, Update | found by itself |
| Speech recognition (`faster-whisper`) | Install, Update | choose the Python that has it |
| Speech models | Download | choose the folder with your models |
| `ffmpeg` | Install | choose the program |
| Norwegian dictionary | made by Anki Card Generator, no download | choose its folder |
| App icon (Windows) | switches for the Start menu and the desktop | |

It also shows where your data is. Without natural voices the app uses Google Translate speech; some languages, such as Persian, have only natural voices. By hand: `pip install -r requirements.txt`.

## First steps in the app

1. **Create a database.** Choose the language you practise and the language of the translations, or *No translation*.
2. **Add sentences.** Import an Excel or CSV file (Import page), or write them one by one (Library → *Add sentence*). Importing the same file twice is safe, duplicates are skipped.
3. **Practise.** Tick one or more modes, choose which sentences, and start.

## Languages

* The languages of the open database are shown at the top; click them (or **Settings → Languages**) to change them. This changes names, voices and card texts. Your sentences are not translated. After an export to Anki the languages are fixed, because those cards belong to them: make a new database for another language.
* **Voices** are chosen per language in **Settings → Voices**; the button next to each voice plays it. English, Spanish, Arabic and others have voices of many countries.
* Without a translation language, *Translate* and *Read* are hidden, in practice and in Anki. *Fill the gap* and *Word order* need words with spaces between them, so they are hidden for Chinese, Japanese, Thai and a few others.
* Typed answers are compared without case and punctuation, and without the short vowel marks of Arabic, Persian and Hebrew. In languages without spaces they are compared character by character.

## Excel / CSV format

The first row can contain column names. These are recognised automatically:

| Column | Recognised names | Notes |
|---|---|---|
| Sentence | the name of the language you practise (Spanish, Español), or Sentence, Text, Phrase, Front | required |
| Translation | the name of the translation language (English), or Translation, Meaning, Back | optional |
| Tags | Tags, Topic, Category | separate several with commas, for example `food, past tense` |
| Level | Level, Nivå | a number from 1 (easiest) to 10 (hardest) |

You can change the column matching on the preview screen, choose another sheet, say what happens with duplicates (skip, update, add again), add an extra tag to everything you import (for example `week-1`) and set a level for rows that have none. CSV and TSV files work too. Without column names the first column is the sentence and the second the translation; a plain list with one sentence per line is fine for a database without translations.

**From Sub Studio (real audio).** [Sub Studio](https://github.com/mjbahonar/sub-studio) can export the sentences of a video as a `.lab.zip` (older versions: `.norsk.zip`, which works too): the sentences, their translation, your tags and level, and the real audio clip of each sentence. Import that `.zip` here like any other file. The clips are kept inside the database and are played instead of the computer voice everywhere (practice, Anki, HTML). Clearing the voice cache does not remove them.

## Practice

**Modes**

| Mode | What happens |
|---|---|
| Listen | You hear the sentence and say it again, or say or type what it means. |
| Translate | You read the translation and say or type the sentence. |
| Dictation | You hear the sentence and type what you heard. |
| Read | You read the sentence and recall the meaning. |
| Fill the gap | One word is missing (with the translation as a clue). Type it. In Norwegian, words you marked *To learn* are hidden first. |
| Word order | The words of the sentence are mixed up. Tap them in the right order (`Backspace` takes the last one back). |
| Shadowing | You repeat after the speaker, record yourself and compare the two. |

Tick one or more modes; with several ticked, each sentence uses one of them at random. Fill the gap needs at least 2 words, Word order 3 to 16 words; shorter or longer sentences use another ticked mode. **Hint** shows the first letter of the missing word, or the next word in Word order.

**Show answer** reveals the sentence and its translation, each with its own play button. If you typed an answer, it is compared with the correct sentence and the differences are highlighted. You then mark the sentence **Got it** or **Not yet**. The time of every answer is stored.

When an answer you typed, said or built is exactly right, a little confetti flies up, in every mode that can check it. In *Listen* that means the sentence itself, or word for word the translation. It does not appear when your computer is set to show less motion.

### Say your answer

In **Translate** press the microphone (or `Space` in the empty box, `V` without a box) and say the sentence. It stops by itself when you are silent, and what you said is written down. Then **Show answer** marks every word: green right, amber nearly right, red wrong. **Your voice** plays the recording. *Listen* and *Dictation* have a microphone next to the box. In *Listen*, choose under the box which language you speak: the sentence again, or its meaning.

This uses Whisper on your own computer; [Check my words](#check-my-words) tells how to install it. Without Whisper the speech recognition of the browser is used (Chrome, Edge), which hears less well.

After the answer of any exercise, **Shadow this sentence** (`P`) opens the same sentence for shadowing. `Esc` goes back to the answer.

### Shadowing

Shadowing means saying a sentence right after (or together with) a native speaker, copying the rhythm and melody.

1. Press the **microphone** (or `Space`). The browser asks once for permission.
2. **After the speaker:** the sentence is played, then it is your turn. **Together:** you speak while the sentence plays; use headphones, so that only your voice is recorded. With **Auto-stop** the recording ends by itself about a second after you stop speaking.
3. Your recording is played at once. **Hear both** plays the speaker and then you. The two waves have the same time scale and start at the same place, so you see where you were slower or paused. Click a wave to play from there.
4. The line over each wave is the **melody**: how high or low the voice is. In your row the dotted line is the speaker, stretched to your length, so a high and a low voice can be compared. Under the record button you read how fast you were compared with the speaker, and whether you paused more often.
5. A hard sentence? Practise **one part**: *First half*, *Second half*, or drag over the speaker's wave. **Loop** (`L`) repeats the speaker until you stop it. **Rounds** records 3, 5 or 10 times in a row, and **Hands-free** then goes on to the next sentence by itself. Those sentences are not marked right or wrong.
6. Record again as often as you like, change the speed, or hide the text. Then mark *Got it* or *Not yet* yourself.

All of this works without internet, once the audio of the sentence is saved. Recordings are never saved to disk or sent to the internet, and are gone at the next sentence. Keys: `Space` record or stop, `R` speaker, `M` your voice, `B` both, `L` loop, `K` check my words.

#### Check my words

Turn on **Check my words** and [Whisper](https://github.com/SYSTRAN/faster-whisper), a free speech recognition program, writes down what it heard in your recording. Each word of the sentence is then shown as green (right), amber (nearly right) or red (wrong), with what was heard under it. `+` is an extra word. Grey is not judged, because Whisper misses that word in the speaker's voice too. It compares words, it does not grade your accent, and it can be wrong: sometimes it silently corrects a small mistake.

Whisper runs on your own computer and is optional. Get it in **Settings > Programs and folders**, or by hand:

```
pip install faster-whisper
python run.py --get-model small              480 MB, about 1 second per check
python run.py --get-model large-v3-turbo     1.6 GB, 2 to 3 seconds per check, hears better
python run.py --get-model nb-whisper-medium  3 GB, only for Norwegian
```

[TinyASR](https://github.com/dkaraush/tinyasr), by Telegram, is a second, much smaller engine: 114 MB, for Norwegian, English and Persian, usually under a second per check. It needs no Whisper. Download `tinyasr` in **Settings > Programs and folders** (one button), or by hand: `pip install wasmtime`, then `python run.py --get-model tinyasr`. It hears clear speech well, but understands a strong foreign accent less than Whisper. That is why the app never picks it by itself when a Whisper model is there: choose it in **Settings > Programs and folders > Speech models**.

`nb-whisper-medium` is made by the National Library of Norway. When it is there, the app uses it for Norwegian and a general model for other languages. **Settings > Programs and folders > Speech models** has a default model for each language; the list in Shadowing changes it until you close the page. **Programs and folders** shows for every model if it is downloaded, its folder and the languages it is used for, and under a checked sentence you see which model heard it.

The times are from a laptop with a Core i7 processor. Loading the model takes 10 to 30 seconds the first time you open Shadowing. Models are kept in the `models/` folder of the app, or in the folder you choose; delete a folder there to remove a model.

**Only sentences with a word.** Write a word or phrase in *Contains the word* (several with commas between them) and choose where to look: in the sentence, in the translation, or both. It finds whole words; tick *Longer words too* to find *cats* with *cat*. The page shows the first sentences it found. In *Fill the gap* this word is the one that is hidden.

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

Other options: session size, audio speed (0.6x to 1.2x), shuffle, automatic audio, typing box on or off, and asking missed sentences again at the end of the session.

**Spaced repetition.** Each sentence sits in a box from 0 to 6. A right answer moves it up one box and schedules the next review after 1, 3, 7, 14, 30 and 60 days. A wrong answer moves it down two boxes and brings it back in 10 minutes. Box 5 and higher counts as mastered.

**Keyboard:** `Space` or `Enter` show answer, `1` or `→` got it, `2` or `←` not yet, `R` replay the sentence, `E` play the translation, `S` star, `H` hint.

## Library (monitor and bulk actions)

Browse every sentence with its level, accuracy, status (New, Learning, Mastered, Due), last practice time, next review, **the Anki decks it was exported to** and its saved audio (one mark per language). Narrow windows hide some columns. Search, sort by any column and combine filters: status, level, **several topics at once** (*Any of them* or *All of them*), in an Anki deck or not, audio missing or saved. The active filters are listed above the table; click one to remove it. Select rows (or "all N matching") and practise them, make an Anki deck or audio, add a topic, or open **More…**: level, topics, star, make due now, reset progress, remove from a deck's list.

**Deleted cards in Anki?** The app cannot see what you do inside Anki. Click the Anki column of a sentence and untick the deck, use **More… → Remove from a deck's list** for many, or **Empty its list** in the deck's settings when you deleted the whole deck. Only the app's list changes; export again to get the cards back.

**Make audio** shows first how many files are missing in each language. While it works, the top bar of every page shows the progress per language; click it for details, to stop, or to try failed files again. You can start more while it runs: it joins the queue.

Click the pencil to edit a sentence and see its full answer history with times.

## MP3 drill

**Library → MP3 drill** makes one audio file of the sentences shown (or of the selected ones), for a walk, the car or before sleep.

| Style | What you hear |
|---|---|
| Listen and repeat | the sentence, a pause to say it, and again; the translation before or after it, or not at all |
| Say it yourself | the translation, a pause to say the sentence, then the right answer |
| Just listen | the sentences one after the other, without long pauses |

Choose how many sentences, their order, how often each one is played and how long the pauses are; the pause always fits the length of the sentence. The window shows how long the file will be. Missing audio is made first. With the file comes a text file (`.lrc`): put it next to the MP3 with the same name, and many music players show the sentences while they play.

*Play it slowly first*, and real recordings in another audio format, need the free program [ffmpeg](https://ffmpeg.org). Everything else works without it.

## Words and dictionary (Norwegian)

This part works in databases for Norwegian. Sentence Lab can read the dictionaries saved by [Anki Card Generator](https://github.com/mjbahonar/Anki-Card-Generator) (Lexin, with English and Persian meanings). It only reads them, even while Anki Card Generator is running, and nothing goes online. The first time, open the **Words** page and choose the dictionary folder (the `Cache` folder of Anki Card Generator; when it sits next to this project as `Meaning-Ankidroid/Cache` it is found by itself).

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
| Listen (main) | audio | sentence and translation |
| Translate (main) | translation | sentence and audio |
| Dictation | audio and a typing box | your typing compared with the sentence |
| Read | sentence | translation and audio |

4. Options: order of new cards (**in order** or **random**), **sub-decks** by card type, by topic or by level (for example `Spanish::A1::Listen` or `Spanish::A1::food`), audio of the translation on the back, and which files to make. **Info at the end of every card**: a note in a small info box under each card (on the back, optionally on the front too), for example a source or a link. Write links as `[text](https://…)`, paste a web address, or use **Insert link**. The **card preview** shows the front and back of every card of a sentence in light or dark.
5. **Build**. Audio that is not saved yet is downloaded first with your voice setting (each failed file is tried again), then the files download. The list shows which sentences already have audio, the summary says how many files are missing (with **Download now**), and if some audio still cannot be downloaded the result names those sentences and offers **Try again**.

* **Anki deck (.apkg)**: open it with Anki (double-click, or File → Import), AnkiDroid or AnkiMobile. The cards follow Anki's light or dark theme. Anki joins decks by name, so two saved decks cannot share a name. Exporting the same deck again updates its cards instead of adding copies (a deck exported before the footer field existed needs **Merge note types** ticked once in Anki's import window); "Copy as new deck" gives a new number and therefore a separate set of cards.
* **HTML page**: one file with every card and its audio inside, which works in any browser, even offline. **Study** shows one card at a time (`Space` show / good, `1` again, `2` good, `R` replay); cards marked "again" come back a few cards later and you get a score at the end. **All cards** lists front and back side by side with search and **Print**. Filter by card type, shuffle (`S`) and switch light / dark (`T`).

## Dashboard

Daily goal and streak, accuracy, minutes practised, due reviews, a 30-day activity chart, progress split (new, learning, mastered), results per level and per topic, hardest sentences, recent answers and audio status.

## Audio

* **Edge neural voices** (free, `pip install edge-tts`): natural voices for 76 of the languages, several for most of them. Used first when installed.
* **Google Translate speech**: works without installing anything. It uses the same endpoint as the listen button on translate.google.com. It is unofficial, so it may be limited or change; for personal practice it works well.
* **Browser voices**: work offline, quality depends on your device.

Audio is saved inside the database file, so each sentence is only downloaded once and the database takes its audio along when you move it. Audio is saved separately for each voice, so switching voices never plays an old recording. Use "Make audio" on the dashboard or in the Library to prepare everything in advance; after that practice works without internet. If no server audio is available the app falls back to your browser's voice automatically.

The layout adapts to phones (bottom navigation, sentence cards in the Library, finger-sized buttons). By default the app only accepts connections from this computer (`HOST` in `sentence_lab/config.py`), so a phone cannot reach it unless you change that setting.

## Your data

Everything is stored in the `lab_data/` folder next to the program. **Each database is one file** (`lab_data/databases/<name>.db`) with everything in it: sentences, progress, My words, Anki decks, real recordings and voice audio. To move to another computer, that one file is enough: **Settings → Databases → Export** it, and on the other computer use **Import database** (or copy the file into its `databases` folder).

* **Export** asks whether to include your progress and the voice audio. Without progress you get a clean copy to share or to start again; sentences, decks and real recordings are always included.
* **Backups** (Settings → Backups): automatic every week (or every day, or off), the last 5 are kept (you can change both). They go to `lab_data/backups/<name>/` and contain everything except voice audio, which is made again when needed, so they stay small. **Back up now** makes one at once, **Restore** puts one back (a copy of the current state is made first, and the voice audio of the database is kept).
* **Progress** (Settings → Progress): **Export progress** saves the practice history, review schedule, stars and My words as a small `.json` file; **Import progress** adds it to a database with the same sentences (matched by their text, answers are never counted twice). **Reset progress** starts again from zero (optionally also My words and stars); a backup is made first.

Older versions kept audio in `lab_data/audio/` and `lab_data/recordings/`. At start-up that audio is copied into the databases once; afterwards those two folders are not used any more and can be deleted. The dictionary cache `lab_data/dict_cache.sqlite3` can be deleted at any time.

To keep your data somewhere else, set the environment variable `SENTENCE_LAB_DATA` to a folder before starting.

Nothing leaves your computer except the text of a sentence when audio is created with Google or Edge, and, only if Whisper is not installed, what you say as an answer (the speech recognition of your browser may send it to its maker). Shadowing recordings never leave your computer: they stay in the memory of the page, and with Whisper they also go to the app on your own computer, which does not save them.

## Command line

```
python run.py                 start and open the browser
python run.py --port 9000     try port 9000 first
python run.py --no-browser    do not open the browser
python run.py --get-model small    download a Whisper model (Check my words) and stop
python run.py --shortcut      Windows: put it in the Start menu, with its icon, and stop
python -m sentence_lab        same as run.py
```

## Project structure

```
sentence-lab/
├── run.py                      start the app
├── requirements.txt            optional extras
├── README.md
├── README_fa.md                guide in Persian
├── AGENTS.md                   technical guide for coding agents
├── docs/                       pictures for this page
├── tests/                      automated tests
└── sentence_lab/
    ├── config.py               paths and constants
    ├── errors.py               ApiError
    ├── textutil.py             tag / level / duplicate-key helpers
    ├── languages.py            the languages, their voices, the two languages of a database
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
    ├── settings.py             server settings and preferences (theme, voice, …) in lab_data/settings.json
    ├── backups.py              automatic and manual backups, restore
    ├── transfer.py             export / import of databases and progress, reset progress
    ├── tts.py                  speech (Google / Edge), audio cache, background job
    ├── extras.py               Settings > Programs and folders: downloads and places
    ├── shortcut.py             the icon in the Start menu and on the desktop
    ├── speech.py               Check my words: keeps the Whisper process
    ├── whisper_worker.py       that process (optional, needs faster-whisper)
    ├── tiny_worker.py          the same with TinyASR (optional, needs wasmtime)
    ├── drill.py                MP3 drill: joins the clips to one file
    ├── launcher.py             free-port check, server start, browser opening
    └── web/
        ├── router.py           @route decorator, Req, Raw
        ├── handler.py          HTTP server
        ├── static_files.py     serves web/static safely
        ├── routes/             thin API modules: system, databases, sentences,
        │                       importing, practice, audio, anki, drill, words, speech, setup
        └── static/
            ├── index.html
            ├── css/            base, components, views, responsive, layout, theme-calm, theme-mac
            └── js/             util, state, lang, audio, ui, shell, audio_job, dashboard, practice_setup,
                                practice_session, shadow_mic, shadow_words, shadow, practice_say, library, drill, anki, words, import, setup, settings, events, main
```

Rules of the design: route modules only translate HTTP into function calls, all logic lives in the plain modules next to `config.py`, and each browser view is one JavaScript file that registers its own click and change handlers.

## Coming from Norsk Trainer

Sentence Lab is the new name of Norsk Trainer (version 2.0). Nothing has to be converted:

* Put the new version in the same folder, or copy your `norsk_data` folder next to the new one. If `norsk_data` is there, the app keeps using it (instead of `lab_data`). `NORSK_DATA_DIR` still works too.
* Your databases open as *Norwegian → English*, with all progress and audio.
* Your Anki decks stay the same decks. For Norwegian with English the cards, their note type (still called "Norsk Trainer" inside Anki) and their numbers did not change, so exporting again updates your existing cards and keeps their review history.

## Tests

```
python -m unittest discover -s tests -v
```

The tests start the real server on a free port with a temporary data folder, so your databases are not touched.

## Troubleshooting

* **The browser did not open:** open the address printed in the terminal, for example `http://127.0.0.1:8765/`.
* **Port busy:** nothing to do, the app moves to the next free port and prints it.
* **No sound:** check your internet connection (Google speech), try Settings → Voices → Browser voices, or play the voice test there.
* **The microphone does not work in Shadowing:** allow it with the icon in the address bar. Browsers allow the microphone only at `127.0.0.1` / `localhost` or on https pages.
* **Special letters look wrong in Excel after exporting CSV:** the export includes a byte-order mark so Excel opens it correctly; use Data → From Text/CSV if it still does not.
* **An Excel file is not read:** save it as `.xlsx` (not the old `.xls`) or export it as CSV.

## License

[MIT](LICENSE): free to use, change and share, as long as the copyright notice stays with it.
