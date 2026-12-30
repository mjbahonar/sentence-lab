# AGENTS.md: technical guide for coding agents

This file is for AI coding agents (and humans) changing Sentence Lab (called Norsk Trainer until 1.3.1). `README.md` is the user manual; this file explains how the code is built, the rules it follows and the traps to avoid.

## What it is

A local web app for practising sentences of any language. A Python server (standard library only) serves a single-page app written in plain JavaScript (no framework, no build step). Data lives in one SQLite file per "database". Audio comes from Google Translate speech or optional Edge neural voices and is stored in the database. Sentences can be exported as Anki decks (`.apkg`) and as one self-contained HTML study page.

## Commands

```
python run.py                              start, open the browser (port 8765 or the next free one)
python run.py --port 9000 --no-browser     other port, no browser
python run.py --shortcut                   Windows: shortcut with icon.ico in the Start menu and the app folder (shortcut.py)
python -m unittest discover -s tests -v    all tests (start the real server on a free port, temp data folder)
```

Set `SENTENCE_LAB_DATA` (or its old name `NORSK_DATA_DIR`) to a temporary folder when you run the app for manual checks, so the user's real data (`norsk_data/` from the old name, else `lab_data/`) is never touched:

```
SENTENCE_LAB_DATA=/tmp/lab-data python run.py --port 8801 --no-browser
```

## Hard rules

* **Standard library only, Python 3.8+.** No new runtime dependencies. `edge-tts` (`tts.HAS_EDGE`) and `faster-whisper` (only in its own process, `speech.py`) and `wasmtime` (only in `tiny_worker.py`) are the optional extras and must stay optional: never import `faster_whisper` in the app. Do not use syntax newer than 3.8 (no `match`, no `dict | dict`, no `str.removeprefix`).
* **No frontend build.** Scripts are loaded in order by `web/static/index.html` and share globals. Keep that order when adding files.
* **Route modules stay thin.** `web/routes/*.py` only turn HTTP into function calls; all logic lives in the plain modules in `sentence_lab/`.
* **One JavaScript file per view**, each registering its own handlers (see "Frontend").
* **Never touch the user's data** in tests or manual checks (use `SENTENCE_LAB_DATA`).
* **Security:** the server listens on `127.0.0.1` only (`config.HOST`). `web/handler.py::_foreign` rejects requests from other websites (Origin / Host checks, DNS rebinding). Keep it. Static files are served through `static_files.py`, which blocks `../`.
* Update `README.md` (user manual), `README_fa.md` and this file when behaviour or structure changes.
* **Old data and decks must keep working.** Names that look outdated are on purpose: columns `norwegian` / `english`, the filters `no_missing` / `en_missing`, `missing_no`, the localStorage prefix `nt_`, the progress kind `norsk-trainer-progress`, the note types "Norsk Trainer" and "Norsk Trainer Words", the tag `norsk_trainer`, GUID prefixes, and the audio names of the first voices.
* Add or extend a test in `tests/` for new API behaviour.

## Layout

```
run.py, sentence_lab/__main__.py   entry points -> launcher.main(); a second start with the same data and version only opens the browser (not with --no-browser)
sentence_lab/
  config.py        paths (DATA_DIR, DB_DIR, BACKUP_DIR, STATIC_DIR; AUDIO_DIR / RECORDINGS_DIR only for moving old audio), constants, VERSION
  errors.py        ApiError(status, msg): raise it for any user-facing error; the handler turns it into JSON
  languages.py     the table of languages (Google?, Edge voices, RTL, no spaces) and the two languages of a database
  database.py      SCHEMA (CREATE IF NOT EXISTS, run on every connect = the migration mechanism), session(),
                   create / rename / delete databases, row_dict()
  filters.py       build_where(params): the ONE filter used by library, bulk actions, export, practice, Anki
  sentences.py     list / add / edit, bulk actions, tags, CSV / JSON export, select_ids()
  importer.py      .xlsx reader (zip + XML, no openpyxl), CSV / TSV, Sub Studio .zip packages, column guessing, import with duplicate rules
  practice.py      session queue strategies, Leitner spaced repetition (INTERVALS, MASTERED_BOX in config)
  stats.py         dashboard numbers
  tts.py           Google / Edge speech, audio stored in the database (table audio), background audio job (AJOB)
  drill.py         MP3 drill: joins saved clips frame by frame with silent frames, writes .mp3 + .lrc, own job
  extras.py        Settings > Programs and folders: download queue (pip packages, Whisper models), chosen places, first start
  shortcut.py      Windows shortcuts with the icon: --shortcut, and the switches in Settings
  speech.py        Check my words: finds a Python with faster-whisper, keeps one whisper_worker.py with its model loaded
  whisper_worker.py  that process: JSON lines over stdin / stdout; imports nothing from this package
  tiny_worker.py   the same protocol with TinyASR (a WebAssembly engine run by wasmtime); also its download, with checksums
  backups.py       automatic backups (settings backup_every / backup_keep), copy_db(), restore
  transfer.py      export / import of a database file and of progress (.json), reset progress
  anki.py          Anki export: saved decks, note type + templates + card CSS, .apkg writer, HTML export, build job
  anki_html.py     the self-contained HTML study page (PAGE template with __TITLE__, __CSS__, __DATA__)
  dictionary.py    read-only lookups in Anki Card Generator's Lexin databases: entry HTML -> data, compounds
  words.py         My words (per database), vocabulary of the sentences, sentences with N new words
  words_anki.py    Anki deck of My words (own note type, reuses anki.write_apkg)
  settings.py      server-side settings in DATA_DIR/settings.json (dictionary folder, backups, the browser preferences)
  launcher.py      free-port search, server start, browser opening
  web/handler.py   ThreadingHTTPServer + request dispatch, origin checks, JSON / Raw responses
  web/router.py    @route(method, regex), Req (query, json(), session()), Raw (non-JSON responses)
  web/routes/      system, databases, sentences, importing, practice, audio, anki, drill, words, speech
  web/static/      index.html, css/ (base tokens, components, views, responsive, layout, theme-calm), js/ (see below)
tests/harness.py         temporary data folder + real server (AppCase)
tests/test_app.py        end-to-end API tests
tests/test_languages.py  other languages, their decks, the MP3 drill
tests/test_setup.py      downloads and places in Settings, with a fake pip
tests/test_speech.py     the process around Whisper, with a fake worker
```

## Backend conventions

* Add an endpoint: write the logic in a plain module, then in `web/routes/<area>.py`:
  ```python
  @route("POST", r"/api/thing")
  def thing(req):
      with req.session() as con:          # database from ?db=Name, commits on success
          return module.do_thing(con, req.json())
  ```
  Return a dict for JSON or `Raw(bytes, ctype, filename=...)` for files. New route modules must be imported in `web/routes/__init__.py`. Only GET, POST and PUT exist (no DELETE): use `POST .../delete`.
* Schema changes: add `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` to `database.SCHEMA`. Adding a column to an existing table needs an explicit, idempotent `ALTER TABLE` guarded by `PRAGMA table_info`.
* Every request opens its own connection (`database.session`). Background threads (audio job, Anki build) must open their own session too and must not keep `sqlite3.Row` objects from a closed connection: convert with `row_dict()` first.
* Selections from the UI arrive either as `{"ids": [...]}` or `{"all_matching": true, "filter": {...}}`; resolve them with `sentences.select_ids(con, body)`.

### Languages (`languages.py`)

* Each database has a pair `(target, translation)`; translation `""` = none. It is stored in `meta` (`lang_target`, `lang_trans`); without these keys the database is from before 2.0 and is `("no", "en")`. Read it with `languages.pair(con)` or `languages.of_db(name)`. `sentences.norwegian` always holds the practice language, `sentences.english` the translation. Never hard-code `"no"` / `"en"` in shared code.
* `set_pair` refuses (409) once a deck was exported: its cards belong to the languages.
* Codes are Google's (`no`, `zh-CN`, `fa`); `locale(code)` gives `nb-NO` etc. for browsers and Anki. The voice parameter of every request is a comma list with one voice per language; `voice_for(code, voice)` picks the right one. Edge's list of voices leaves out some that still work (Sonia, Denise, Katja): do not regenerate the table blindly. `EDGE_EN` (Sonia) must stay the English default.
* `NO_SPACES` languages have no Fill the gap / Word order and are compared by character.

### Tables

* `sentences(id, norwegian, english, tags, level 1-10, starred, notes, created_at, attempts, correct, last_result, last_at, box 0-6, due_at)`. `tags` is a comma list, lower case, no spaces around commas (`textutil.norm_tags`).
* `attempts(sentence_id, ts, correct, mode, ms, answer)`.
* `anki_decks(id = deck number chosen by the user, name, settings JSON, created_at, last_export, exports, last_cards)`.
* `anki_items(deck_id, sentence_id, exported_at)`: which sentences went into which deck (used by the filter `anki_deck` (a number or `any`) + `anki_in=yes|no` and by `decks` in the sentence list). The app cannot see deletions inside Anki; `anki.mark_items` (`POST /api/anki/items`) corrects the record by hand. Deleting sentences also deletes their `anki_items` rows.
* `words(key = normalized headword, headword, status 'learning'|'known', gloss_en, gloss_fa, cls_en, article, added_at, changed_at)`: My words. A copy of the meaning is kept so lists and decks work without the dictionary.
* `word_forms(form, key)`: every written form of a saved word (copied from the dictionary when the word is saved), so sentences can be marked without the dictionary.
* `word_choice(form, key)`: the user's choice of headword for an ambiguous form (*huset* -> *huse*).

### Backups, moving data, progress (`backups.py`, `transfer.py`)

* Backups: `backups/<name>/<name>-YYYY-MM-DD.db` (automatic, `backup_every` 'day' | 'week' | 'off', default week, `backup_keep` default 5) and `<name>-before-restore-…` / `<name>-before-reset-…` safety copies (last 3 kept). `copy_db(src, dst, voice_audio=False)` uses SQLite's backup API (safe while the app runs), then drops `tts` audio and VACUUMs. `restore` copies the current `tts` audio into the restored file so nothing has to be downloaded again.
* `export_db(name, progress, voice_audio)`: a .db file; without progress `attempts`, the schedule columns, stars, My words and `anki_items` are cleared. `import_db` checks the SQLite header and `quick_check`, brings it to the current SCHEMA and adds it under a free name.
* Progress file: `{"kind": "norsk-trainer-progress", "version": 1, sentences: [{norwegian, starred, attempts, correct, last_result, last_at, box, due_at, history: [[ts, correct, mode, ms, answer]]}], words, word_forms, word_choice}`. Import matches sentences by `textutil.dup_key(norwegian)`, adds answers not already there (same `ts` + `mode`), takes the schedule when its `last_at` is newer, ORs stars, keeps the newer `changed_at` of a word. Raise `PROGRESS_VERSION` when the format changes and keep reading older versions.
* `reset_progress(name, words, stars)` always makes a `before-reset` backup first.

### Audio (`tts.py`)

* **A database is one file with everything in it**, audio included: table `audio(name, kind, data, created_at)`. `kind` is `tts` (made by a voice, may be deleted: `clear_cache(db)`, backups leave it out) or `rec` (a real recording, cannot be made again: never delete it).
* `audio_name(text, lang, engine, voice)` is the row name. The default voice keeps the legacy name `sha1(lang|text)` (the file names of older versions); other voices add `|voice`. Do not change this scheme. `rec_name(text)` = `sha1("rec|" + text)`.
* Every audio function takes the database name: `load(db, ...)` returns a `Clip` (`.name`, `.data`, `.read_bytes()`; a recording wins for the practice language), `synth(db, ...)` returns bytes and stores new audio. For many sentences read `names(con)` once and test with `has(have, ...)`. The browser sends `db` with every `/api/tts` request.
* `migrate_folder(db)` (run at start-up by `launcher.backup_loop`) copies matching files of the old `audio/` and `recordings/` folders into a database once (`meta` key `audio_folder_moved`); the folders are never deleted by the app.
* `synth()` tries Edge then Google (when Edge is installed) and locks per (database, name). Long jobs run in a thread with a status dict polled by the browser (`AJOB` for audio, `anki.JOB` for decks).
* Audio job: one worker, a queue (`_enqueue`; work added while it runs joins it, duplicates are skipped), counts per language in `AJOB["langs"]`, failures kept in `_FAILED` for `retry_job()`. `POST /api/audio/generate` with `preview: true` only counts. In the browser everything goes through `js/audio_job.js` (`audioDialog(target)`, `startAudio(body)`, `pollAudio()`), which draws the chip in the top bar.
* Filter `audio=ready|no_missing|en_missing` uses the SQL functions `nt_audio` / `nt_rec` that `database.connect` registers; it needs `engine` and `voice` in the filter.

### MP3 drill (`drill.py`)

* Clips are 24 kHz mono MP3 (Edge 48, Google 64 kbit/s), so `mp3_frames` + `SILENT` frames are joined without encoding. `_length_frame` writes the Xing header (duration, seeking), `_id3` the title and text. Clips of another format (recordings) go through ffmpeg; without it the computer voice replaces them (`JOB["replaced"]`). Slow playback needs ffmpeg too.
* `script(o, sec, translated)` is the order of one sentence; `plan()` estimates length and missing audio with the same function.

### Programs and folders (`extras.py`, `setup.js`)

* Anything new that can be downloaded, or that has a place on the computer, belongs here: a row in `suHtml()`, a status in `extras.status()`, and `set_path()` when it can be chosen. Chosen places are in `settings.json`: `models_folder`, `whisper_python`, `ffmpeg`, `dict_folder`.
* `install()` fills one queue; one download runs at a time. Packages go through pip into `sys.executable` (an update of faster-whisper into the Python that has it). `POST /api/setup/first` (sent by the page at start-up) installs missing packages once per data folder (`setup_done`).
* Read `tts.HAS_EDGE` through the module: it changes when edge-tts is installed while the app runs.
* `status()` must stay quick. The dictionary has its own request, because its files can be gigabytes.
* Tests replace `extras._stream`: never let a test run pip.

### Check my words (`speech.py`, `whisper_worker.py`)

* Models are folders in `config.MODELS_DIR` (`models/`, or `SENTENCE_LAB_MODELS`) with a `model.bin`. The folder is in `.gitignore` and must never reach git. `python run.py --get-model small` downloads one. `speech.MADE_FOR` lists models for one language only (`nb-whisper-` = Norwegian, from `NbAiLab/`): `default(lang)` picks them for that language and never for another.
* The model of a language: `shPicked` (list in Shadowing, until the page closes), else `P.models[lang]` (Settings), else `""` = the server uses `default(lang)`. Always send `lang` too.
* `GET /api/speech` = what is installed; `POST /api/speech/warm {model, lang}` loads it in the background; `POST /api/speech/check {model, lang, pcm, digits}` → `{text, model}`. `pcm` is base64 of 16 kHz mono int16, made by the browser. Recordings stay in memory, never write them to disk.
* The worker ends with the app (stdin closes) or after `IDLE` seconds. `short_window()` makes Whisper work through 10 s instead of 30 s (4 times faster; below 10 s it repeats itself, `repeats()` then tries a larger window). It uses the processor only.
* TinyASR is the model `tinyasr` (`speech.TINY`, folder `models/tinyasr/`, `tiny_worker.FILES`). It runs with `sys.executable` and the package `wasmtime`, not with the Python of faster-whisper. `speech.KNOWS` says it has only no / en / fa: `usable(lang)` leaves it out for other languages, and `default()` takes it only when there is no Whisper model (in a test with foreign voices reading Norwegian it got 3 to 15 % of the words, Whisper about 50 %). `Tiny.short()` puts a fixed Norwegian lead-in (`tiny_no.pcm.gz`, two synthetic sentences, 3 s) before a short Norwegian recording and drops its words: without it an accent comes out as English. Never use the expected sentence for that. In a test with foreign voices the right words went from about 6 % to 33 %. In Norwegian it may write no English: `only_norwegian()` makes the pieces of `tiny_no.json` (English, Dutch, Swedish...) impossible in the engine's memory (the downloaded file stays as it is), and `without_english()` listens again without a word that is in the list `words` there, and leaves it out in the end. Never add a word to that list that a Norwegian sentence needs. `spell()` turns its digits into words. Whisper `tiny` and `tinyasr` are different models: the interface always shows `suName()`; a chosen model that is not on this computer gives a warning and the automatic one is used. The class `Tiny` is the same in Sub Studio: change both. The PyPI package `tinyasr` is not made by Telegram: do not use it.

## Anki export (`anki.py`)

* The `.apkg` is written by hand: a zip with `collection.anki2` (SQLite, legacy schema version 11), a `media` JSON index and media files named `0`, `1`, ... It is verified to import into current Anki desktop.
* **Two note types** (`NoteType`, chosen by `note_type(langs)`): `NORSK` for `("no", "en")` and `LAB` (`LAB_MODEL_ID = 1733000000003`, "Sentence Lab") for all other pairs, with the language names and codes as fields. `_templates()` builds both. **`NORSK` must stay byte for byte as in 1.3.1** (id, fields, templates, CSS, tag): compare an export of an old database with the old version when you touch it.
* `NORSK`: `MODEL_ID = 1733000000001`, name "Norsk Trainer". Its `FIELDS` list is part of the public contract: **only append fields, never rename, remove or reorder.** Changing the fields makes Anki treat the note type as different; users then have to tick "Merge note types" when importing (this already happened once, when `Footer` and `FooterFront` were added). `LAB_FIELDS` follows the same rule.
* Four templates in `CARD_TYPES` order: listen, translate, dictation, read (template `ord` = index). Each card exists only when its flag field (`Listen`, `Translate`, ...) and its required content are filled (`needs`); the front template is wrapped in `{{#Flag}}{{#Needed}}...` so Anki's own card generation agrees.
* Note GUID = `"nt" + sha1(deck_id | database | sentence id)`. "database" is `database.anki_db()`: the first name (`meta.anki_db`, written by a rename, kept by a restore), so renaming makes no duplicates in Anki. Same deck number => re-export updates the same notes; a new number => separate notes. Modern Anki matches decks by **name**, not id, so saved deck names must be unique (`save_deck` enforces it).
* Sub-decks (`subdecks`: none / type / topic / level; `type` is per card, the others per sentence) get ids from `_sub_id()`; parent decks of `A::B::C` are created too.
* Card design (the user asked for colour; a plainer version was rejected): centred, with a coloured frame. The question (`.top` + `.q`) fills the upper part with the tint of the card type and is identical on both sides; the answer (`.a`) comes under it on white. Colours per type: `--listen` blue, `--translate` red, `--dictation` amber, `--read` green, each with `-bg` and `-edge`. Norwegian uses the serif stack `--serif`. Build templates with `_panel`, `_q`, `_a`, `_line`; `words_anki.py` uses the same helpers. Avoid `color-mix` and other new CSS: old Android WebViews show these cards.
* Card CSS (`CSS`) follows Anki's theme through the `.nightMode` / `.night_mode` classes; colours are CSS variables on `.card`. Templates are plain strings in `TEMPLATES`; a footer block is appended to every template.
* The footer text is converted by `footer_html()`: HTML escaped, `[label](url)` and bare `http(s)://` / `www.` addresses become links, only `http`, `https` and `mailto` are allowed.
* The HTML export renders the same templates with `render_template()` (a tiny subset of Anki's syntax: sections, fields, `{{type:Field}}`), embeds audio as `data:` URIs and injects them into `anki_html.PAGE`. The in-app preview uses the same page with `embed=True` and audio URLs pointing at `/api/tts`.
* Saved decks in the UI (`js/anki.js`): there are no unsaved drafts. **New deck** / **Copy as new deck** open a dialog and create the deck at once (`POST /api/anki/decks` with `create: true`, which refuses an existing number). Every later change marks the deck dirty and is saved 600 ms later (`akChanged` -> `akSaveNow`), always into the database the deck belongs to (`A.formDb`), before switching decks or building, and with a `keepalive` request on `pagehide`. A refused save (empty or duplicate name) shows the server message under the name field.
* Build job (`start` -> `_run` thread): download missing audio (2 tries each, then one more pass for failures, stops after 8 failures in a row), build the requested files into `DATA_DIR/exports/`, record the export in `anki_items`, report `downloaded`, `missing`, `missing_examples` in `status()`.
* To check a change against real Anki without touching the user's profile, use Anki's own packages with a matching Python (Anki 26.11 on Windows: `PYTHONPATH="C:\Program Files\Anki\app_packages" PYTHONDONTWRITEBYTECODE=1 py -3.13`) with `anki.collection.Collection` on a temporary file and `import_anki_package(...)`, then inspect `col.find_cards(...)`, `card.question()`, `card.answer()`.

## Dictionary and words (`dictionary.py`, `words.py`)

* The dictionary is **another program's data**: Anki Card Generator (Meaning-Ankidroid) keeps writing to those SQLite files. Open them only through `dictionary._open` (`?mode=ro`, `PRAGMA query_only`, 2 s timeout, closed after each request) and never write to them. A locked file becomes `ApiError(503)`. Their layout is described in that project's `docs/database.md` (tables `entries`, `entry_forms`, `entry_media`, `assets`; `PRAGMA user_version` 3).
* Folder: `settings.json` key `dict_folder`, else `dictionary.GUESS` (`../Meaning-Ankidroid/Cache` next to this project). Every `*.sqlite3` with Bokmål entries is used (`files()`, cached 60 s); `*.before-*` backups are skipped. Tests set `dictionary.GUESS` to a missing folder and build a small fake dictionary (`make_dictionary` in the tests).
* Look-ups go through `entry_forms` (indexed; `entries.headword_key` has no index, so never filter on it alone). Variants used: `bokmal` (English) and `bokmal-persian`; a Persian entry is matched to an English one by `lexin_id` and the Norwegian texts they share, and its translations are copied onto the English meanings.
* `parse_entry` turns Lexin's card HTML into data with `html.parser`: headword, pronunciation, word class (`class_info` -> English name and article), translation, items by section (`forklaring`, `eksempel`, `uttrykk`, `sammensetning`, `grammatikk`, `kommentar`, ...) and the inflection tables. Tables are rebuilt from scratch with only safe tags (text escaped); recordings become `<button class="wd-say" data-snd="file">`, played through `GET /api/dict/sound?f=&e=&n=` (bytes from `assets`). Parsed entries are kept in `dict_cache.sqlite3` under a checksum of the entry's page, because the other program replaces recordings without changing `saved_at`; the copy in memory also depends on the size and time of the file (`_stamp`). A recording that is missing anyway is spoken with the computer voice (`AU.url(src, btn, say)`). `_labels` gives each table cell its headers (`gikk` -> `preteritum`, English in `GRAMMAR_EN`).
* Choosing the headword of a form (`_rank`): its own headword first, except a noun against a verb whose present or past tense the form is (*bor* -> *bo*), otherwise the headword with more meanings. Duplicate meanings (same text) are dropped. `word_choice` and words already in My words override this in `words.analysis`.
* Unknown words: `split_compound` tries head + tail (with linking *s*/*e* and the three-equal-letters rule); words always capitalised and seen inside a sentence are names. Names do not count as new words; a compound counts as known when all its parts are.
* `words.analysis(con)` maps every word of every sentence to a unit (`w:` headword, `c:` compound, `n:` name, `u:` unknown); `vocab`, `iplus` (sentences with N new words) and `missing_text` are built on it. `dictionary.analyse` only parses the first meaning per headword and parsed entries are cached in memory (`CACHE_SIZE`, keyed by file name and entry id) and on disk in `DATA_DIR/dict_cache.sqlite3` (keyed by file, id and `saved_at`; bump `PARSE_VERSION` when `parse_entry` output changes). The cache is our own file and can be deleted at any time.
* The word deck uses its own note type `WORDS_MODEL_ID = 1733000000002` ("Norsk Trainer Words"). **`WORD_FIELDS` follows the same rule as `FIELDS`: only append.** Deck id = hash of the deck name; note GUID = `"ntw" + sha1(deck id | headword key)`.
* Frontend (`js/words.js`): `nwords(text)` renders a sentence with every word as `<span class="wd" data-act="word">`, `markWords(root)` colours words to learn (cached per database in `W.marks`), `openWord(word)` shows the word card in a modal (nested look-ups keep a Back stack). The Persian switch is the preference `P.fa`; the whole feature is switched by `P.dict` (default on, `setDict` in words.js): when off, `nwords` returns plain escaped text, `markWords`/`prefetchMarks` do nothing, `NAV` hides Words and `vWords` shows a turn-on card.

## Frontend (`web/static/js`)

Load order (from `index.html`): `util, state, lang, audio, ui, shell, audio_job, dashboard, practice_setup, cheer, practice_session, shadow_mic, shadow_words, shadow, practice_say, library, drill, anki, words, import, setup, settings, events, main`.

* `util.js`: `$`, `$$`, `esc` (always escape user text in templates), `LS` (saved preferences: kept by the server in `settings.json` under `ui` through `/api/ui`, because localStorage is per port and the port can change; localStorage is only a fallback; a new key must be added to `settings.UI_KEYS`), formatting helpers, the `ICONS` set and `ic(name, size)`, and the three handler registries `ACT`, `CHG`, `INP`.
* `lang.js`: `LX.t` / `LX.s` (codes of the open database, `LX.s` may be `''`), `tName()`, `sName()`, `trOf(row)` (translation or `''`), `tAttr()` / `sAttr()` (`lang` + `dir` for an element with such text; always use them), `fill('{t} … {s}')`, `voiceParam()`, `normTxt` / `pieces` (comparing answers), `modeOn(mode)`. After changing the database call `renderShell()`.
* `shadow.js`: Shadowing. `shRecord` runs the rounds, `shOnce` one listen → record → own voice; `SH.gen` marks the card and `SH.turn` the current action, so late results are dropped; `shStop()` switches everything off and must run whenever the card or page changes. Hands-free (`P.shNext`) calls `ACT.skip` and `SH.run` starts the next card; it never writes an attempt. A sound is `{buf, a, b, from, to}`: the voice goes from `a` to `b`, it is played `from`–`to`; `shPlace` puts both waves on one scale with their voices starting at the same place.
* `shadow_mic.js`: `micOn` / `micTake` / `micOff`. Raw samples from an AudioWorklet, not MediaRecorder: a recording begins only when samples arrive, otherwise the first half second is lost. The microphone stays open `MIC_KEEP` ms after use (`micLater`) and is closed when practice ends. Browser noise suppression and automatic volume are off (they swallow the first sounds), `micLevel` sets the volume; echo cancelling only for Together. A recording ends after the silence given as `quiet` (1 s, or longer than the speaker's longest pause).
* `shadow_words.js`: Check my words. `shDiff` lays the heard words under the wanted ones (good / close / wrong / extra). `shHeard` asks Whisper for the speaker's voice too, once per sentence and part: words it misses there become `unclear` (grey), and for a part it tells which words belong to it. `shAhead` does the slow work when the card opens. Never send the expected sentence to Whisper.
* `practice_say.js`: spoken answers (`say`: micTake → Whisper, or the browser's SpeechRecognition only when Whisper is missing; `SAY.state`; `SES.heard` / `SES.heardIn` / `SES.said`; in Listen `P.sayMeaning` chooses the language that Whisper is told) and `shOpen` / `shClose`: the shadowing card over an answered card (`shInline()`), where Hands-free is off because the answer must still be graded. `shStop()` also ends a spoken answer.
* `cheer.js`: `cheer(el)` draws 1.5 s of confetti over an answer that is exactly right (`same` in `reveal()`; for Listen `sameMeaning`: word for word the translation). It is not shown with "reduce motion" and stops when the card changes.
* `practice_setup.js`: `PW` is the "Contains the word" filter (memory only, reset per database). The server does the search: `words` / `word_in` (`both`, `t`, `s`) / `word_start` in `filters.build_where`, SQL function `nt_word`, `textutil.has_word`. `norm_text` (Python) and `normTxt` (`lang.js`) must normalise in the same way.
* `shadow.js`, comparing: `shPitch` (melody in semitones around the middle of that voice), `shPauses`, `shCompare` (speed and pauses only, never a score), `SH.part` (seconds inside the speaker's sound), `shSpeak` plays the part, `SH.round` for hands-free rounds. States: idle, ask, listen, rec, mine (own voice between rounds), loop. All of it is offline. For a test with speech start Chrome with `--use-fake-device-for-media-stream --use-file-for-fake-audio-capture=x.wav`.
* Practice modes are `MODES` in `state.js`; the server stores the mode name as text, so a new mode needs no backend change. `practice_session.js::modeFits` says which modes suit a sentence (Fill the gap >= 2 words, Word order 3-16 words); the gap word (`SES.gap`, `clozePick` prefers My words *to learn*, marks prefetched by `prefetchMarks` in `beginSession`) and the tiles (`SES.order`) are drawn once per card, like the mode.
* `state.js`: modes, preferences `P` (saved), app state `S` (`S.db` = current database, `S.view`), `NAV`, `api(path, {method, body, params})` which always adds `db`, `engine` and `voice` to the query.
* `events.js`: one delegated listener per event type:
  * `data-act="name"` on a clickable element -> `ACT.name(el, event)`; return its promise, then errors are shown and a double click runs it once (except `sh-*`, `say` and `voicetest`, where the second click stops it)
  * `data-chg="name"` -> `CHG.name(el)` on change
  * `data-inp="name"` -> `INP.name(el)` on input, debounced **per field** (250 ms)
  * `data-play="text" data-lang="<code>"` plays audio
  Errors thrown by handlers become toasts.
* `shell.js`: page frame, `TITLES`, `route()` maps `#/view` to `vDashboard`, `vPractice`, `vLibrary`, `vWords`, `vAnki`, `vImport`, `vSettings`. A view that waits for the server takes `const here = onPage('library')` first and returns when `!here()` after the wait, so a late answer is not drawn over another page. Call `leaveDb()` whenever `S.db` changes: selections and the session hold ids of the old database.
* `ui.js`: `toast`, `modal({title, body, actions, onOpen})` (Promise; an action with `collect(el)` returns its value or `false` to keep the dialog open), `askText`, `askLevel`, `confirmBox`.

Add a view: create `js/<view>.js` with `async function vName()` that renders into `#view` and registers handlers with `Object.assign(ACT, {...})`; add it to `NAV` (state.js), `TITLES` and the `route()` map (shell.js) and a `<script>` tag before `events.js`. Use the existing CSS classes (`card`, `btn`, `seg`, `chip`, `mode`, `tbl`, `pill`, `switch`, `f`, `hint`) and the design tokens in `css/base.css` (`--fjord`, `--rorbu`, `--birch`, `--amber`, `--paper`, `--line`, ...); dark mode is `html[data-theme=dark]`.

Themes: `P.skin` (`SKINS` in state.js) sets `html[data-skin]`; light/dark (`P.theme` → `html[data-theme]`) is separate. All themes share one layout, `css/layout.css` (rail | foldable side panel | work area); a theme changes only colours and fonts. `classic` is the tokens in base.css, `calm` is `css/theme-calm.css`, `mac` is `css/theme-mac.css`. `mac` follows the macOS theme of the Dictionary app and is the one exception to "no shadows, no gradients": a wallpaper (`body::before`), see-through bars, `.work` and the single cards as windows with decorative buttons (`--lights`), white buttons with a hairline, sliding switches. The layout stays that of layout.css. Keep those rules in its own file, with `html[data-skin=mac]` and `!important` against the no-shadow rule. Its bars are translucent, so check text contrast against the wallpaper colours too, not only the nearest background. A view with options renders `cols(fold(id, title, body), work)` (ui.js). Use the CSS variables, never fixed colours, and the `--ch-*` ones for charts. Style rules: `--fjord` / `--tint` only for selected, active or playing; one filled button (`--solid`) per screen; green (`--birch`) = right, clay (`--rorbu`) = wrong or delete, ochre (`--amber`) = learning, each as text on its `-tint`; soft fills and thin lines, no outlined boxes, shadows or gradients. Keep text contrast at 4.5:1 or more. To add a theme: a `SKINS` entry, `css/theme-<id>.css` with all tokens for light and dark, linked in index.html, and `.sk-<id>` preview colours in components.css.

## Testing and checking

* **Real recordings (Sub Studio packages).** A `.zip` with one top-level `.csv` (`Sentence, Translation, Tags, Level, Audio`; older: `Norwegian, English, …`) and the MP3s its `Audio` column names (`importer.read_package`; an `.xlsx` is told apart by `[Content_Types].xml`). On import every named clip is saved with `tts.save_recording(con, norwegian, bytes)` as a `rec` row, also for duplicates. `tts.load(db, text, "no", ...)` returns it for every voice, so practice, Anki and HTML export use it with no other change; `clear_cache()` never touches it. `/api/tts` is `no-cache` so a recording imported later replaces audio the browser already heard; `?rec=1` serves only a recording (404 otherwise), used by `AU.play` in browser-voice mode. The packages are written by Sub Studio (`nt_export.py` in the `sub-audio` repo) — keep the column names in step.
* `tests/harness.py` sets `NORSK_DATA_DIR` to a temporary folder before importing the package, starts the server on a free port and calls the API with `urllib`. Network speech is not available in tests: write fake audio files with `tts.audio_path(...)` and replace `tts.synth` with a function that raises.
* For UI changes, start the app with a temporary `NORSK_DATA_DIR`, create a database through the API (`POST /api/dbs`, `POST /api/import/preview`, `POST /api/import/commit`) and look at the page in a browser. Check light and dark theme and a phone-width layout (bottom navigation below 900 px).

## Releases

`config.VERSION` is shown in the app and in the server header. Bump it for a release, tag `vX.Y` and describe user-visible changes in the release notes.
