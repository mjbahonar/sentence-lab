"""SQLite access: one file per database inside the data folder."""
import os
import re
import sqlite3
from contextlib import contextmanager

from .config import DB_DIR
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
        out.append({"name": p.stem, "sentences": n, "practiced": pr, "size": st.st_size, "modified": int(st.st_mtime)})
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
