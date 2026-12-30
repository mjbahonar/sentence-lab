"""Automatic and manual backups of the databases, and restoring them.

A backup is a copy of one database in backups/<name>/<name>-YYYY-MM-DD.db with its sentences,
progress, words, Anki decks and real recordings, but without the voice audio (kind 'tts'), which
can be made again: so backups stay small. How often and how many are kept is set in Settings
(settings.json: backup_every 'day' | 'week' | 'off', backup_keep)."""
import datetime
import os
import re
import sqlite3
import time
from pathlib import Path

from . import settings
from .config import BACKUP_DIR, DB_DIR
from .database import BUSY, db_path, safe_name
from .errors import ApiError

EVERY = ("day", "week", "off")
DEFAULT_EVERY, DEFAULT_KEEP = "week", 5
SAFETY_KEEP = 3                 # copies made before a restore or a reset


def config():
    every = settings.get("backup_every", DEFAULT_EVERY)
    keep = settings.get("backup_keep", DEFAULT_KEEP)
    return {"every": every if every in EVERY else DEFAULT_EVERY,
            "keep": keep if isinstance(keep, int) and 1 <= keep <= 100 else DEFAULT_KEEP}


def set_config(every=None, keep=None):
    if every is not None:
        if every not in EVERY:
            raise ApiError(400, "Choose day, week or off.")
        settings.put("backup_every", every)
    if keep is not None:
        try:
            keep = int(keep)
        except (TypeError, ValueError):
            raise ApiError(400, "Keep must be a number.")
        if not 1 <= keep <= 100:
            raise ApiError(400, "Keep between 1 and 100 backups.")
        settings.put("backup_keep", keep)
    return config()


def copy_db(src, dst, voice_audio=True):
    """A consistent copy of a database file (works while the app uses it), optionally without voice audio."""
    dst = Path(dst)
    tmp = dst.with_name(dst.name + ".tmp")
    tmp.unlink(missing_ok=True)
    try:
        s, d = sqlite3.connect(str(src)), sqlite3.connect(str(tmp))
        try:
            s.backup(d)
            if not voice_audio and d.execute("SELECT 1 FROM sqlite_master WHERE name='audio'").fetchone():
                d.execute("DELETE FROM audio WHERE kind='tts'")
                d.commit()
                d.execute("VACUUM")
        finally:
            d.close()
            s.close()
        os.replace(str(tmp), str(dst))
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return dst


def _regular(stem):
    return sorted((BACKUP_DIR / stem).glob(stem + "-????-??-??.db"))


def _date(p):
    try:
        return datetime.date.fromisoformat(p.stem[-10:])
    except ValueError:
        return None


def make(name, label="", today=None):
    """Back up one database now. label: 'before-restore' / 'before-reset' copies are kept apart."""
    src = db_path(name)
    if not src.exists():
        raise ApiError(404, "Database not found")
    folder = BACKUP_DIR / src.stem
    folder.mkdir(parents=True, exist_ok=True)
    day = (today or datetime.date.today()).isoformat()
    if label:
        target = folder / ("%s-%s-%s-%s.db" % (src.stem, label, day, time.strftime("%H%M%S")))
    else:
        target = folder / ("%s-%s.db" % (src.stem, day))
    copy_db(src, target, voice_audio=False)
    if label:
        for old in sorted(folder.glob("%s-%s-*.db" % (src.stem, label)))[:-SAFETY_KEEP]:
            old.unlink()
    return target


def trim(stem, keep):
    for old in _regular(stem)[:-keep]:
        old.unlink()


def backup_all(today=None, every=None, keep=None):
    """Make the automatic backups that are due and keep the newest `keep` of each database.
    Returns the names that were backed up."""
    cfg = config()
    every, keep = every or cfg["every"], keep or cfg["keep"]
    today = today or datetime.date.today()
    made = []
    if every == "off":
        return made
    for p in DB_DIR.glob("*.db"):
        last = next((d for d in map(_date, reversed(_regular(p.stem))) if d), None)
        if last and (today - last).days < (7 if every == "week" else 1):
            continue
        try:
            make(p.stem, today=today)
            made.append(p.stem)
        except (sqlite3.Error, OSError, ApiError):
            continue                # a damaged database is skipped, the others are still backed up
        trim(p.stem, keep)
    return made


def rename(old, new):
    """The backups follow a renamed database. Backups that are already there under the new name stay."""
    src, dst = BACKUP_DIR / old, BACKUP_DIR / new
    if not src.is_dir():
        return
    try:
        dst.mkdir(parents=True, exist_ok=True)
        for f in list(src.glob("*.db")):
            if not f.name.lower().startswith(old.lower()):
                continue
            stem, n = new + f.stem[len(old):], 2
            to = dst / (stem + ".db")
            while to.exists() and not os.path.samefile(f, to):
                to = dst / ("%s-%d.db" % (stem, n))
                n += 1
            f.rename(to)
        if not os.path.samefile(src, dst):
            src.rmdir()
    except OSError:
        pass                            # a file in use or left over: the database itself is renamed


def listing(name):
    folder = BACKUP_DIR / safe_name(name)
    out = []
    for f in sorted(folder.glob("*.db"), key=lambda f: f.stat().st_mtime, reverse=True):
        info = {"file": f.name, "size": f.stat().st_size, "date": int(f.stat().st_mtime),
                "kind": "before-restore" if "-before-restore-" in f.name else "before-reset" if "-before-reset-" in f.name else "auto"}
        try:
            c = sqlite3.connect(f.resolve().as_uri() + "?mode=ro", uri=True)
            try:
                info["sentences"] = c.execute("SELECT COUNT(*) FROM sentences").fetchone()[0]
                info["practiced"] = c.execute("SELECT COUNT(*) FROM sentences WHERE attempts>0").fetchone()[0]
            finally:
                c.close()
        except sqlite3.Error:
            info["damaged"] = True
        out.append(info)
    return out


def backup_file(name, file):
    """Path of one backup of a database (only names from listing() are accepted)."""
    folder = BACKUP_DIR / safe_name(name)
    if not re.fullmatch(r"[\w\- ]+\.db", file or "", flags=re.UNICODE) or not (folder / file).is_file():
        raise ApiError(404, "Backup not found")
    return folder / file


def restore(name, file):
    """Replace a database with one of its backups. A copy of the current state is made first, and the
    voice audio of the current database is kept, so nothing has to be downloaded again."""
    src = backup_file(name, file)
    cur = db_path(name)
    if not cur.exists():
        raise ApiError(404, "Database not found")
    safety = make(name, "before-restore")
    tmp = cur.with_name(cur.name + ".restore")
    copy_db(src, tmp)
    c = connect_path(tmp)
    try:
        c.execute("ATTACH DATABASE ? AS cur", (str(cur),))
        c.execute("INSERT OR IGNORE INTO audio SELECT * FROM cur.audio WHERE kind='tts'")
        c.execute("DELETE FROM meta WHERE key='anki_db'")            # who the Anki notes belong to does not go back
        c.execute("INSERT INTO meta SELECT * FROM cur.meta WHERE key='anki_db'")
        c.commit()
        c.execute("DETACH DATABASE cur")
    finally:
        c.close()
    try:
        os.replace(str(tmp), str(cur))
    except OSError:
        tmp.unlink(missing_ok=True)
        raise ApiError(409, BUSY)
    return {"restored": file, "safety": safety.name}


def connect_path(p):
    """Open a database file by path with the current schema (for files that are not in databases/ yet)."""
    from .database import SCHEMA
    c = sqlite3.connect(str(p), timeout=15)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c
