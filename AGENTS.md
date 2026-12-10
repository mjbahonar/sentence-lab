# AGENTS.md: technical guide for coding agents

This file is for AI coding agents (and humans) changing Norsk Trainer. `README.md` is the user manual; this file explains how the code is built, the rules it follows and the traps to avoid.

## What it is

A local web app for practising Norwegian sentences. A Python server (standard library only) serves a single-page app written in plain JavaScript (no framework, no build step). Data lives in one SQLite file per "database". Audio comes from Google Translate speech or optional Edge neural voices and is cached on disk. Sentences can be exported as Anki decks (`.apkg`) and as one self-contained HTML study page.

## Commands

```
python run.py                              start, open the browser (port 8765 or the next free one)
python run.py --port 9000 --no-browser     other port, no browser
python -m unittest discover -s tests -v    all tests (start the real server on a free port, temp data folder)
```

Set `NORSK_DATA_DIR` to a temporary folder when you run the app for manual checks, so the user's real `norsk_data/` is never touched:

```
NORSK_DATA_DIR=/tmp/nt-data python run.py --port 8801 --no-browser
```

## Hard rules

* **Standard library only, Python 3.8+.** No new runtime dependencies. `edge-tts` is the single optional extra and must stay optional (`tts.HAS_EDGE`). Do not use syntax newer than 3.8 (no `match`, no `dict | dict`, no `str.removeprefix`).
* **No frontend build.** Scripts are loaded in order by `web/static/index.html` and share globals. Keep that order when adding files.
* **Route modules stay thin.** `web/routes/*.py` only turn HTTP into function calls; all logic lives in the plain modules in `norsk_trainer/`.
* **One JavaScript file per view**, each registering its own handlers (see "Frontend").
* **Never touch the user's data** in tests or manual checks (use `NORSK_DATA_DIR`).
* **Security:** the server listens on `127.0.0.1` only (`config.HOST`). `web/handler.py::_foreign` rejects requests from other websites (Origin / Host checks, DNS rebinding). Keep it. Static files are served through `static_files.py`, which blocks `../`.
* Update `README.md` (user manual) and this file when behaviour or structure changes. Add or extend a test in `tests/test_app.py` for new API behaviour.

## Layout

```
run.py, norsk_trainer/__main__.py   entry points -> launcher.main()
norsk_trainer/
  config.py        paths (DATA_DIR, DB_DIR, AUDIO_DIR, BACKUP_DIR, STATIC_DIR), constants, VERSION
  errors.py        ApiError(status, msg): raise it for any user-facing error; the handler turns it into JSON
  database.py      SCHEMA (CREATE IF NOT EXISTS, run on every connect = the migration mechanism), session(),
                   create / rename / delete databases, row_dict(), daily backups
  filters.py       build_where(params): the ONE filter used by library, bulk actions, export, practice, Anki
  sentences.py     list / add / edit, bulk actions, tags, CSV / JSON export, select_ids()
  importer.py      .xlsx reader (zip + XML, no openpyxl), CSV / TSV, column guessing, import with duplicate rules
  practice.py      session queue strategies, Leitner spaced repetition (INTERVALS, MASTERED_BOX in config)
  stats.py         dashboard numbers
  tts.py           Google / Edge speech, disk cache, background audio job (AJOB)
  anki.py          Anki export: saved decks, note type + templates + card CSS, .apkg writer, HTML export, build job
  anki_html.py     the self-contained HTML study page (PAGE template with __TITLE__, __CSS__, __DATA__)
  launcher.py      free-port search, server start, browser opening
  web/handler.py   ThreadingHTTPServer + request dispatch, origin checks, JSON / Raw responses
  web/router.py    @route(method, regex), Req (query, json(), session()), Raw (non-JSON responses)
  web/routes/      system, databases, sentences, importing, practice, audio, anki
  web/static/      index.html, css/ (base tokens, components, views, responsive), js/ (see below)
tests/test_app.py  end-to-end API tests against a real server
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

### Tables

* `sentences(id, norwegian, english, tags, level 1-10, starred, notes, created_at, attempts, correct, last_result, last_at, box 0-6, due_at)`. `tags` is a comma list, lower case, no spaces around commas (`textutil.norm_tags`).
* `attempts(sentence_id, ts, correct, mode, ms, answer)`.
* `anki_decks(id = deck number chosen by the user, name, settings JSON, created_at, last_export, exports, last_cards)`.
* `anki_items(deck_id, sentence_id, exported_at)`: which sentences went into which deck (used by the filter `anki_deck` + `anki_in=yes|no`). Deleting sentences also deletes their `anki_items` rows.

### Audio (`tts.py`)

* `audio_path(text, lang, engine, voice)` is the cache file name. The default voice keeps the legacy name `sha1(lang|text)` so audio from old versions stays valid; other voices add `|voice`. Do not change this scheme.
* `synth()` tries Edge then Google (when Edge is installed), writes atomically, and locks per file. Long jobs run in a thread with a status dict polled by the browser (`AJOB` for audio, `anki.JOB` for decks).

## Anki export (`anki.py`)

* The `.apkg` is written by hand: a zip with `collection.anki2` (SQLite, legacy schema version 11), a `media` JSON index and media files named `0`, `1`, ... It is verified to import into current Anki desktop.
* **One note type, `MODEL_ID = 1733000000001`, name "Norsk Trainer".** Its `FIELDS` list is part of the public contract: **only append fields, never rename, remove or reorder.** Changing the fields makes Anki treat the note type as different; users then have to tick "Merge note types" when importing (this already happened once, when `Footer` and `FooterFront` were added).
* Four templates in `CARD_TYPES` order: listen, translate, dictation, read (template `ord` = index). Each card exists only when its flag field (`Listen`, `Translate`, ...) and its required content are filled (`needs`); the front template is wrapped in `{{#Flag}}{{#Needed}}...` so Anki's own card generation agrees.
* Note GUID = `"nt" + sha1(deck_id | database | sentence id)`. Same deck number => re-export updates the same notes; a new number => separate notes. Modern Anki matches decks by **name**, not id, so saved deck names must be unique (`save_deck` enforces it).
* Sub-decks (`subdecks`: none / topic / level) get ids from `_sub_id()`; parent decks of `A::B::C` are created too.
* Card CSS (`CSS`) follows Anki's theme through the `.nightMode` / `.night_mode` classes; colours are CSS variables on `.card`. Templates are plain strings in `TEMPLATES`; a footer block is appended to every template.
* The footer text is converted by `footer_html()`: HTML escaped, `[label](url)` and bare `http(s)://` / `www.` addresses become links, only `http`, `https` and `mailto` are allowed.
* The HTML export renders the same templates with `render_template()` (a tiny subset of Anki's syntax: sections, fields, `{{type:Field}}`), embeds audio as `data:` URIs and injects them into `anki_html.PAGE`. The in-app preview uses the same page with `embed=True` and audio URLs pointing at `/api/tts`.
* Saved decks in the UI (`js/anki.js`): there are no unsaved drafts. **New deck** / **Copy as new deck** open a dialog and create the deck at once (`POST /api/anki/decks` with `create: true`, which refuses an existing number). Every later change marks the deck dirty and is saved 600 ms later (`akChanged` -> `akSaveNow`), always into the database the deck belongs to (`A.formDb`), before switching decks or building, and with a `keepalive` request on `pagehide`. A refused save (empty or duplicate name) shows the server message under the name field.
* Build job (`start` -> `_run` thread): download missing audio (2 tries each, then one more pass for failures, stops after 8 failures in a row), build the requested files into `DATA_DIR/exports/`, record the export in `anki_items`, report `downloaded`, `missing`, `missing_examples` in `status()`.
* To check a change against real Anki without touching the user's profile, use Anki's bundled Python (Windows: `%LOCALAPPDATA%\AnkiProgramFiles\.venv\Scripts\python.exe`) with `anki.collection.Collection` on a temporary file and `import_anki_package(...)`, then inspect `col.find_cards(...)`, `card.question()`, `card.answer()`.

## Frontend (`web/static/js`)

Load order (from `index.html`): `util, state, audio, ui, shell, dashboard, practice_setup, practice_session, library, anki, import, settings, events, main`.

* `util.js`: `$`, `$$`, `esc` (always escape user text in templates), `LS` (localStorage, keys prefixed `nt_`), formatting helpers, the `ICONS` set and `ic(name, size)`, and the three handler registries `ACT`, `CHG`, `INP`.
* `state.js`: modes, preferences `P` (saved), app state `S` (`S.db` = current database, `S.view`), `NAV`, `api(path, {method, body, params})` which always adds `db`, `engine` and `voice` to the query.
* `events.js`: one delegated listener per event type:
  * `data-act="name"` on a clickable element -> `ACT.name(el, event)`
  * `data-chg="name"` -> `CHG.name(el)` on change
  * `data-inp="name"` -> `INP.name(el)` on input, debounced **per field** (250 ms)
  * `data-play="text" data-lang="no|en"` plays audio
  Errors thrown by handlers become toasts.
* `shell.js`: page frame, `TITLES`, `route()` maps `#/view` to `vDashboard`, `vPractice`, `vLibrary`, `vAnki`, `vImport`, `vSettings`.
* `ui.js`: `toast`, `modal({title, body, actions, onOpen})` (Promise; an action with `collect(el)` returns its value or `false` to keep the dialog open), `askText`, `askLevel`, `confirmBox`.

Add a view: create `js/<view>.js` with `async function vName()` that renders into `#view` and registers handlers with `Object.assign(ACT, {...})`; add it to `NAV` (state.js), `TITLES` and the `route()` map (shell.js) and a `<script>` tag before `events.js`. Use the existing CSS classes (`card`, `btn`, `seg`, `chip`, `mode`, `tbl`, `pill`, `switch`, `f`, `hint`) and the design tokens in `css/base.css` (`--fjord`, `--rorbu`, `--birch`, `--amber`, `--paper`, `--line`, ...); dark mode is `html[data-theme=dark]`.

## Testing and checking

* `tests/test_app.py` sets `NORSK_DATA_DIR` to a temporary folder before importing the package, starts the server on a free port and calls the API with `urllib`. Network speech is not available in tests: write fake audio files with `tts.audio_path(...)` and replace `tts.synth` with a function that raises.
* For UI changes, start the app with a temporary `NORSK_DATA_DIR`, create a database through the API (`POST /api/dbs`, `POST /api/import/preview`, `POST /api/import/commit`) and look at the page in a browser. Check light and dark theme and a phone-width layout (bottom navigation below 900 px).

## Releases

`config.VERSION` is shown in the app and in the server header. Bump it for a release, tag `vX.Y` and describe user-visible changes in the release notes.
