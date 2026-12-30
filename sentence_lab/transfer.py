"""Moving data between computers: a database file with or without progress, progress on its own,
and starting again (reset progress).

* Database file (.db): sentences, Anki decks, real recordings and (optionally) voice audio and progress.
  Importing one adds it as a new database.
* Progress file (.json): the practice history and review schedule of each sentence, stars and My words.
  Sentences are found by their text (textutil.dup_key), so progress fits any database that
  has the same sentences, whatever their order or numbers."""
import datetime
import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path

from . import backups
from .config import DB_DIR
from .database import db_path, safe_name
from .errors import ApiError
from .textutil import dup_key

PROGRESS_KIND, PROGRESS_VERSION = "norsk-trainer-progress", 1
SCHEDULE = ("attempts", "correct", "last_result", "last_at", "box", "due_at")


def _clear_progress(con, words=True, stars=True):
    con.execute("DELETE FROM attempts")
    con.execute("UPDATE sentences SET attempts=0, correct=0, last_result=NULL, last_at=NULL, box=0, due_at=NULL"
                + (", starred=0" if stars else ""))
    if words:
        for t in ("words", "word_forms", "word_choice"):
            con.execute("DELETE FROM %s" % t)


# ---------------------------------------------------------------- database file
def export_db(name, progress=True, voice_audio=True):
    """The database as one .db file (bytes)."""
    src = db_path(name)
    if not src.exists():
        raise ApiError(404, "Database not found")
    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    tmp = Path(tmp)
    try:
        backups.copy_db(src, tmp, voice_audio=voice_audio)
        if not progress:
            c = backups.connect_path(tmp)
            try:
                _clear_progress(c)
                c.execute("DELETE FROM anki_items")
                c.execute("UPDATE anki_decks SET last_export=NULL, exports=0, last_cards=0")
                c.commit()
                c.execute("VACUUM")
            finally:
                c.close()
        return tmp.read_bytes()
    finally:
        tmp.unlink(missing_ok=True)


def import_db(filename, data, name=None):
    """Add an uploaded .db file as a new database. Returns its name."""
    if not data or not data.startswith(b"SQLite format 3\0"):
        raise ApiError(400, "That is not a Sentence Lab database file (.db).")
    base = safe_name(name or Path(filename or "").stem) or "Imported"
    DB_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(suffix=".upload", dir=str(DB_DIR))
    os.close(fd)
    tmp = Path(tmp)
    try:
        tmp.write_bytes(data)
        try:
            c = sqlite3.connect(str(tmp))
            try:
                ok = c.execute("PRAGMA quick_check").fetchone()[0] == "ok"
                has = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sentences'").fetchone()
            finally:
                c.close()
        except sqlite3.Error:
            ok, has = False, None
        if not ok or not has:
            raise ApiError(400, "That file is damaged or is not a Sentence Lab database.")
        final, n = base, 2
        while db_path(final).exists():
            final = safe_name("%s %d" % (base[:36], n))
            n += 1
        c = backups.connect_path(tmp)      # brings an older file up to the current schema
        try:
            if final != base:              # a second copy next to the first: its Anki notes are its own
                c.execute("DELETE FROM meta WHERE key='anki_db'")
                c.commit()
        finally:
            c.close()
        os.replace(str(tmp), str(db_path(final)))
        return final
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------- progress file
def export_progress(con, name):
    out = {"kind": PROGRESS_KIND, "version": PROGRESS_VERSION, "database": name, "exported_at": int(time.time()),
           "sentences": [], "words": [], "word_forms": [], "word_choice": []}
    hist = {}
    for r in con.execute("SELECT sentence_id, ts, correct, mode, ms, answer FROM attempts ORDER BY ts"):
        hist.setdefault(r[0], []).append([r[1], r[2], r[3], r[4], r[5]])
    for r in con.execute("SELECT * FROM sentences WHERE attempts>0 OR starred=1 OR id IN (SELECT sentence_id FROM attempts)"):
        d = {"norwegian": r["norwegian"], "starred": r["starred"], "history": hist.get(r["id"], [])}
        d.update({k: r[k] for k in SCHEDULE})
        out["sentences"].append(d)
    out["words"] = [dict(r) for r in con.execute("SELECT * FROM words")]
    out["word_forms"] = [list(r) for r in con.execute("SELECT form, key FROM word_forms")]
    out["word_choice"] = [list(r) for r in con.execute("SELECT form, key FROM word_choice")]
    return out


def import_progress(con, data):
    """Merge a progress file into a database. Practice answers are added (none twice), the review
    schedule of a sentence is taken when the file's last answer is newer, stars are added, and My
    words take the newer status."""
    try:
        d = json.loads(data.decode("utf-8")) if isinstance(data, (bytes, bytearray)) else data
    except (ValueError, UnicodeDecodeError):
        d = None
    if not isinstance(d, dict) or d.get("kind") != PROGRESS_KIND:
        raise ApiError(400, "That is not a Sentence Lab progress file (.json).")
    if int(d.get("version") or 0) > PROGRESS_VERSION:
        raise ApiError(400, "This progress file comes from a newer version of Sentence Lab. Update the app first.")
    ids = {}
    for r in con.execute("SELECT id, norwegian FROM sentences"):
        ids.setdefault(dup_key(r[1]), r[0])
    res = {"sentences": 0, "missing": 0, "missing_examples": [], "answers": 0, "words": 0}
    for s in d.get("sentences") or []:
        sid = ids.get(dup_key(s.get("norwegian")))
        if not sid:
            res["missing"] += 1
            if len(res["missing_examples"]) < 5:
                res["missing_examples"].append(s.get("norwegian") or "")
            continue
        res["sentences"] += 1
        have = {(r[0], r[1]) for r in con.execute("SELECT ts, mode FROM attempts WHERE sentence_id=?", (sid,))}
        added = ok = 0
        for h in s.get("history") or []:
            ts, correct, mode, ms, answer = (list(h) + [None] * 5)[:5]
            if not isinstance(ts, int) or (ts, mode or "") in have:
                continue
            con.execute("INSERT INTO attempts(sentence_id, ts, correct, mode, ms, answer) VALUES(?,?,?,?,?,?)",
                        (sid, ts, 1 if correct else 0, mode or "", ms, answer))
            have.add((ts, mode or ""))
            added += 1
            ok += 1 if correct else 0
        res["answers"] += added
        cur = con.execute("SELECT last_at, starred FROM sentences WHERE id=?", (sid,)).fetchone()
        con.execute("UPDATE sentences SET attempts=attempts+?, correct=correct+?, starred=? WHERE id=?",
                    (added, ok, 1 if (cur[1] or s.get("starred")) else 0, sid))
        if (s.get("last_at") or 0) > (cur[0] or 0):
            con.execute("UPDATE sentences SET last_result=?, last_at=?, box=?, due_at=? WHERE id=?",
                        (s.get("last_result"), s.get("last_at"), int(s.get("box") or 0), s.get("due_at"), sid))
    cols = ("key", "headword", "status", "gloss_en", "gloss_fa", "cls_en", "article", "added_at", "changed_at")
    for w in d.get("words") or []:
        if not w.get("key") or w.get("status") not in ("learning", "known"):
            continue
        cur = con.execute("SELECT changed_at FROM words WHERE key=?", (w["key"],)).fetchone()
        if cur and (cur[0] or 0) >= (w.get("changed_at") or 0):
            continue
        con.execute("INSERT OR REPLACE INTO words(%s) VALUES(%s)" % (",".join(cols), ",".join("?" * len(cols))),
                    tuple(w.get(c) if w.get(c) is not None else ("" if c not in ("added_at", "changed_at") else 0) for c in cols))
        res["words"] += 1
    con.executemany("INSERT OR IGNORE INTO word_forms(form, key) VALUES(?,?)",
                    [tuple(x[:2]) for x in d.get("word_forms") or [] if len(x) >= 2])
    con.executemany("INSERT OR IGNORE INTO word_choice(form, key) VALUES(?,?)",
                    [tuple(x[:2]) for x in d.get("word_choice") or [] if len(x) >= 2])
    return res


# ---------------------------------------------------------------- start again
def reset_progress(name, words=False, stars=False):
    """Forget all practice of a database (a backup is made first). Sentences, audio and decks stay."""
    safety = backups.make(name, "before-reset")
    from .database import session
    with session(name) as con:
        n = con.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        _clear_progress(con, words=words, stars=stars)
    return {"answers": n, "safety": safety.name}


def stamp():
    return datetime.date.today().isoformat()
