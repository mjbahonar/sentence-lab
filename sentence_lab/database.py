"""SQLite access: one file per database inside the data folder."""
import datetime
import os
import re
import sqlite3
from contextlib import contextmanager

from .config import BACKUP_DIR, DB_DIR
from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS sentences(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  norwegian TEXT NOT NULL,
  english TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '',
  level INTEGER NOT NULL DEFAULT 1,
  starred INTEGER NOT NULL DEFAULT 0,
  notes TEXT NOT NULL DEFAULT '',
  created_at INTEGER NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  correct INTEGER NOT NULL DEFAULT 0,
  last_result INTEGER,
  last_at INTEGER,
  box INTEGER NOT NULL DEFAULT 0,
  due_at INTEGER
);
CREATE TABLE IF NOT EXISTS attempts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sentence_id INTEGER NOT NULL REFERENCES sentences(id) ON DELETE CASCADE,
  ts INTEGER NOT NULL,
  correct INTEGER NOT NULL,
  mode TEXT NOT NULL DEFAULT '',
  ms INTEGER,
  answer TEXT
);
CREATE INDEX IF NOT EXISTS ix_att_s ON attempts(sentence_id);
CREATE INDEX IF NOT EXISTS ix_att_ts ON attempts(ts);
CREATE TABLE IF NOT EXISTS anki_decks(
  id INTEGER PRIMARY KEY,          -- the deck number chosen by the user
  name TEXT NOT NULL,
  settings TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER NOT NULL,
  last_export INTEGER,
  exports INTEGER NOT NULL DEFAULT 0,
  last_cards INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS anki_items(
  deck_id INTEGER NOT NULL,
  sentence_id INTEGER NOT NULL,
  exported_at INTEGER NOT NULL,
  PRIMARY KEY(deck_id, sentence_id)
);
CREATE TABLE IF NOT EXISTS words(
  key TEXT PRIMARY KEY,            -- normalized headword (dictionary.normalize)
  headword TEXT NOT NULL,
  status TEXT NOT NULL,            -- 'learning' or 'known'
  gloss_en TEXT NOT NULL DEFAULT '',
  gloss_fa TEXT NOT NULL DEFAULT '',
  cls_en TEXT NOT NULL DEFAULT '',
  article TEXT NOT NULL DEFAULT '',
  added_at INTEGER NOT NULL,
  changed_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS word_forms(
  form TEXT NOT NULL,              -- every written form of a saved word (gikk, går, gått ... -> gå)
  key TEXT NOT NULL,
  PRIMARY KEY(form, key)
);
CREATE INDEX IF NOT EXISTS ix_wf_key ON word_forms(key);
CREATE TABLE IF NOT EXISTS audio(
  name TEXT PRIMARY KEY,           -- sha1 of the text and voice (tts.audio_name / tts.rec_name)
  kind TEXT NOT NULL,              -- 'tts' (made by a voice) or 'rec' (real recording, cannot be made again)
  data BLOB NOT NULL,              -- mp3
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS meta(
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS word_choice(
  form TEXT PRIMARY KEY,           -- "this form means that headword" (huset -> hus, not huse)
  key TEXT NOT NULL
);
"""


BUSY = "The database is busy (audio is being made?). Try again in a moment."


def safe_name(name):
    return re.sub(r"[^\w\- ]", "", str(name or ""), flags=re.UNICODE).strip()[:40]


def db_path(name):
    n = safe_name(name)
    if not n:
        raise ApiError(400, "Please use a name with letters or numbers.")
    return DB_DIR / (n + ".db")


def connect(name, must_exist=True):
    p = db_path(name)
    if must_exist and not p.exists():
        raise ApiError(404, "Database not found. Create one first.")
    con = sqlite3.connect(str(p), timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    from . import languages, textutil, tts       # here, because tts imports this module
    langs = languages.pair(con)        # role 0 = practice language, 1 = translation
    con.create_function("nt_audio", 4, lambda t, role, engine, voice: tts.audio_name((t or "").strip(), langs[role], engine, voice))
    con.create_function("nt_rec", 1, tts.rec_name)
    con.create_function("nt_word", 4, lambda t, role, words, start: int(bool(langs[role]) and textutil.has_word(
        t, words, bool(start), langs[role] not in languages.NO_SPACES)))
    con.create_function("nt_has", 4, lambda q, a, b, c: int(textutil.has_text(q, a, b, c)))
    con.create_function("nt_translated", 0, lambda: 1 if langs[1] else 0)
    return con


@contextmanager
def session(name, must_exist=True):
    """Open a database, commit on success, always close."""
    con = connect(name, must_exist)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def list_dbs():
    from . import languages
    out = []
    for p in sorted(DB_DIR.glob("*.db"), key=lambda x: x.stem.lower()):
        n = pr = 0
        langs = languages.DEFAULT
        try:
            c = sqlite3.connect(str(p))
            n = c.execute("SELECT COUNT(*) FROM sentences").fetchone()[0]
            pr = c.execute("SELECT COUNT(*) FROM sentences WHERE attempts>0").fetchone()[0]
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='meta'").fetchone():
                langs = languages.pair(c)
            c.close()
        except Exception:
            pass
        st = p.stat()
        backups = sorted((BACKUP_DIR / p.stem).glob(p.stem + "-????-??-??.db"))
        out.append({"name": p.stem, "target": langs[0], "translation": langs[1], "sentences": n, "practiced": pr, "size": st.st_size, "modified": int(st.st_mtime),
                    "backups": len(backups), "last_backup": backups[-1].stem[-10:] if backups else None})
    return out


def create_db(name, target=None, translation=None):
    """A new, empty database. Without a target language it is Norwegian with English (as in the first versions)."""
    from . import languages
    if target:
        languages.check(target, translation)
    name = safe_name(name)
    if db_path(name).exists():
        raise ApiError(409, "A database called '%s' already exists." % name)
    with session(name, must_exist=False) as con:
        if target:
            languages.set_pair(con, target, translation)
    return name


def delete_db(name):
    p = db_path(name)
    if not p.exists():
        raise ApiError(404, "Database not found")
    try:
        p.unlink()
    except PermissionError:             # Windows: open files cannot be deleted or renamed
        raise ApiError(409, BUSY)


def anki_db(name):
    """The name this database has in the ids of its Anki notes: the first one, so a rename makes no duplicates in Anki."""
    if not name or not db_path(name).exists():
        return name or ""
    with session(name) as con:
        r = con.execute("SELECT value FROM meta WHERE key='anki_db'").fetchone()
    return r[0] if r else name


def rename_db(name, new):
    src, dst = db_path(name), db_path(new)
    if not src.exists():
        raise ApiError(404, "Database not found")
    if dst.exists() and not os.path.samefile(src, dst):
        raise ApiError(409, "That name is already used.")
    old = src.resolve().stem            # as it is written on the disk
    try:
        with session(name) as con:
            con.execute("INSERT OR IGNORE INTO meta(key, value) VALUES('anki_db', ?)", (old,))
        src.rename(dst)
    except (PermissionError, sqlite3.OperationalError):
        raise ApiError(409, BUSY)
    from . import backups
    backups.rename(old, dst.stem)
    return dst.stem


def row_dict(r):
    d = dict(r)
    d["tags"] = [t for t in (d.get("tags") or "").split(",") if t]
    d["accuracy"] = round(100 * d["correct"] / d["attempts"]) if d["attempts"] else None
    return d


def backup_all(keep=None, today=None, every=None):
    """Automatic backups (see backups.py)."""
    from . import backups
    return backups.backup_all(today=today, every=every, keep=keep)


def list_backups(name):
    from . import backups
    return backups.listing(name)
