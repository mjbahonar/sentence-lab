"""SQLite access: one file per database inside the data folder."""
import datetime
import os
import re
import sqlite3
from contextlib import contextmanager

from .config import BACKUP_DIR, BACKUP_KEEP, DB_DIR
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
CREATE TABLE IF NOT EXISTS word_choice(
  form TEXT PRIMARY KEY,           -- "this form means that headword" (huset -> hus, not huse)
  key TEXT NOT NULL
);
"""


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
    out = []
    for p in sorted(DB_DIR.glob("*.db"), key=lambda x: x.stem.lower()):
        n = pr = 0
        try:
            c = sqlite3.connect(str(p))
            n = c.execute("SELECT COUNT(*) FROM sentences").fetchone()[0]
            pr = c.execute("SELECT COUNT(*) FROM sentences WHERE attempts>0").fetchone()[0]
            c.close()
        except Exception:
            pass
        st = p.stat()
        backups = sorted((BACKUP_DIR / p.stem).glob(p.stem + "-????-??-??.db"))
        out.append({"name": p.stem, "sentences": n, "practiced": pr, "size": st.st_size, "modified": int(st.st_mtime),
                    "backups": len(backups), "last_backup": backups[-1].stem[-10:] if backups else None})
    return out


def create_db(name):
    name = safe_name(name)
    if db_path(name).exists():
        raise ApiError(409, "A database called '%s' already exists." % name)
    connect(name, must_exist=False).close()
    return name


def delete_db(name):
    p = db_path(name)
    if not p.exists():
        raise ApiError(404, "Database not found")
    p.unlink()


def rename_db(name, new):
    src, dst = db_path(name), db_path(new)
    if not src.exists():
        raise ApiError(404, "Database not found")
    if dst.exists() and not os.path.samefile(src, dst):
        raise ApiError(409, "That name is already used.")
    src.rename(dst)
    return dst.stem


def row_dict(r):
    d = dict(r)
    d["tags"] = [t for t in (d.get("tags") or "").split(",") if t]
    d["accuracy"] = round(100 * d["correct"] / d["attempts"]) if d["attempts"] else None
    return d


def backup_all(keep=BACKUP_KEEP, today=None):
    """Make today's backup of every database (once per day) and keep the newest `keep` of each.

    Backups go to backups/<name>/<name>-YYYY-MM-DD.db. SQLite's backup API copies a consistent
    snapshot even while the app is using the database. Returns the names that were backed up."""
    day = (today or datetime.date.today()).isoformat()
    made = []
    for p in DB_DIR.glob("*.db"):
        folder = BACKUP_DIR / p.stem
        target = folder / ("%s-%s.db" % (p.stem, day))
        if target.exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        try:
            src, dst = sqlite3.connect(str(p)), sqlite3.connect(str(tmp))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            tmp.replace(target)
            made.append(p.stem)
        except sqlite3.Error:
            tmp.unlink(missing_ok=True)   # a damaged database is skipped, the others are still backed up
            continue
        for old in sorted(folder.glob(p.stem + "-????-??-??.db"))[:-keep]:
            old.unlink()
    return made


def list_backups(name):
    folder = BACKUP_DIR / safe_name(name)
    return [{"file": f.name, "size": f.stat().st_size} for f in sorted(folder.glob("*.db"), reverse=True)]
