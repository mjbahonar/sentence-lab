"""Text to speech: Google Translate (free) or Edge neural voices (optional), saved inside the database."""
import hashlib
import sqlite3
import threading
import time
import urllib.parse
import urllib.request

from . import database
from .config import AUDIO_DIR, EDGE_EN, EDGE_VOICES, RECORDINGS_DIR
from .errors import ApiError

try:  # optional: pip install edge-tts
    import edge_tts  # type: ignore
    HAS_EDGE = True
except Exception:  # pragma: no cover - depends on the environment
    edge_tts = None
    HAS_EDGE = False


def sound_id(lang, engine="auto", voice="pernille"):
    """Which voice a request will be spoken with: "google", "edge-en" or a Norwegian Edge voice name."""
    if engine == "google" or not HAS_EDGE:
        return "google"
    if lang == "en":
        return "edge-en"
    return voice if voice in EDGE_VOICES else "pernille"


# Audio lives inside each database (table `audio`), so one .db file carries its sentences, progress
# and sound. A row is named like the files of earlier versions (sha1 hex), kind 'tts' (made by a
# voice, can be made again) or 'rec' (a real recording imported with sentences, cannot be made again).

class Clip:
    """Saved audio: a name (unique per text and voice) and the mp3 bytes."""
    def __init__(self, name, data):
        self.name, self.data = name + ".mp3", data

    def read_bytes(self):
        return self.data


def rec_name(text):
    return hashlib.sha1(("rec|" + (text or "").strip()).encode("utf-8")).hexdigest()


def audio_name(text, lang, engine="auto", voice="pernille"):
    """Name of the voice audio for this text, so changing the voice does not reuse audio of another voice.
    The default voice keeps the original name (lang|text), so audio saved by earlier versions stays valid."""
    sid = sound_id(lang, engine, voice)
    legacy = sid in ("pernille", "edge-en") or not HAS_EDGE
    key = lang + "|" + text + ("" if legacy else "|" + sid)
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


def all_audio_names(text, lang):
    """Every name this text can have in any voice (used to move the old audio folder into databases)."""
    keys = {lang + "|" + text, lang + "|" + text + "|google"}
    if lang == "no":
        keys |= {lang + "|" + text + "|" + v for v in EDGE_VOICES}
    return {hashlib.sha1(k.encode("utf-8")).hexdigest() for k in keys}


def names(con):
    """Names of all saved audio of a database (no audio data is read)."""
    return {r[0] for r in con.execute("SELECT name FROM audio")}


def has(have, text, lang, engine="auto", voice="pernille"):
    """Is there audio for this text (a recording counts for Norwegian)? `have` comes from names(con)."""
    return (lang == "no" and rec_name(text) in have) or audio_name(text, lang, engine, voice) in have


def _get(con, name):
    r = con.execute("SELECT data FROM audio WHERE name=?", (name,)).fetchone()
    return bytes(r[0]) if r and r[0] and len(r[0]) > 200 else None


def load(db, text, lang, engine="auto", voice="pernille", rec_only=False):
    """Saved audio as a Clip (a real recording wins for Norwegian), or None."""
    text = (text or "").strip()
    with database.session(db) as con:
        if lang == "no":
            d = _get(con, rec_name(text))
            if d:
                return Clip(rec_name(text), d)
        if rec_only:
            return None
        n = audio_name(text, lang, engine, voice)
        d = _get(con, n)
        return Clip(n, d) if d else None


def store(con, name, kind, data):
    con.execute("INSERT OR REPLACE INTO audio(name, kind, data, created_at) VALUES(?,?,?,?)",
                (name, kind, sqlite3.Binary(data), int(time.time())))


def save_recording(con, text, data):
    store(con, rec_name(text), "rec", data)


def synth_google(text, lang):
    url = "https://translate.google.com/translate_tts?" + urllib.parse.urlencode(
        {"ie": "UTF-8", "q": text, "tl": lang, "client": "tw-ob", "ttsspeed": 1})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://translate.google.com/"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read()


def synth_edge(text, lang, voice):
    import asyncio
    name = EDGE_EN if lang == "en" else EDGE_VOICES.get(voice, EDGE_VOICES["pernille"])

    async def go():
        buf = bytearray()
        async for ch in edge_tts.Communicate(text, name).stream():
            if ch["type"] == "audio":
                buf.extend(ch["data"])
        return bytes(buf)
    return asyncio.run(go())


_LOCKS, _LOCKS_GUARD = {}, threading.Lock()


def synth(db, text, lang, engine="auto", voice="pernille"):
    """Saved audio bytes for (text, lang), created on first use and stored in the database `db`.
    One request at a time per sentence."""
    text = (text or "").strip()
    c = load(db, text, lang, engine, voice)
    if c:
        return c.data
    n = audio_name(text, lang, engine, voice)
    with _LOCKS_GUARD:
        lock = _LOCKS.setdefault((db, n), threading.Lock())
    with lock:
        try:
            c = load(db, text, lang, engine, voice)
            if c:
                return c.data
            data = _make(text, lang, engine, voice)
            with database.session(db) as con:
                store(con, n, "tts", data)
            return data
        finally:
            with _LOCKS_GUARD:
                _LOCKS.pop((db, n), None)


def _make(text, lang, engine, voice):
    order = ["edge", "google"] if (HAS_EDGE and engine in ("auto", "edge")) else ["google"]
    data, errs = None, []
    for eng in order:
        try:
            data = synth_edge(text, lang, voice) if eng == "edge" else synth_google(text, lang)
            if data and len(data) > 200:
                break
            data = None
        except Exception as e:
            errs.append("%s: %s" % (eng, e))
    if not data:
        raise ApiError(502, "Text-to-speech failed (%s). Check your internet connection." % "; ".join(errs))
    return data


AJOB = {"running": False, "cancel": False, "done": 0, "total": 0, "failed": 0, "message": ""}


def run_audio_job(db, items, engine, voice):
    AJOB.update(running=True, cancel=False, done=0, total=len(items), failed=0, message="")
    streak = 0
    for text, lang in items:
        if AJOB["cancel"]:
            AJOB["message"] = "Cancelled"
            break
        try:
            synth(db, text, lang, engine, voice)
            streak = 0
        except Exception as e:
            AJOB["failed"] += 1
            streak += 1
            AJOB["message"] = str(getattr(e, "msg", e))[:200]
            if streak >= 5:
                AJOB["message"] = "Stopped after 5 failures in a row. " + AJOB["message"]
                break
        AJOB["done"] += 1
        time.sleep(0.3)
    AJOB["running"] = False


def audio_flags(d, have, engine="auto", voice="pernille"):
    """Add {"audio": {"no": bool, "en": bool|None}} telling which sentences already have saved audio."""
    d["audio"] = {"no": has(have, d["norwegian"], "no", engine, voice),
                  "en": has(have, d["english"], "en", engine, voice) if d["english"] else None}
    return d


def plan_items(rows, langs, have, engine="auto", voice="pernille"):
    """Texts that still need audio, as a de-duplicated list of (text, lang)."""
    items, seen = [], set()
    for r in rows:
        for lang, text in (("no", r["norwegian"]), ("en", r["english"])):
            text = (text or "").strip()
            if lang in langs and text and (lang, text) not in seen and not has(have, text, lang, engine, voice):
                seen.add((lang, text))
                items.append((text, lang))
    return items


def start_job(db, items, engine="auto", voice="pernille"):
    if AJOB["running"]:
        raise ApiError(409, "Audio is already being generated.")
    if not items:
        return 0
    AJOB.update(running=True, cancel=False, done=0, total=len(items), failed=0, message="")
    threading.Thread(target=run_audio_job, args=(db, items, engine, voice), daemon=True).start()
    return len(items)


def job_status():
    return dict(AJOB)


def cancel_job():
    AJOB["cancel"] = True


def clear_cache(db):
    """Delete the voice audio of a database (real recordings stay) and give the space back."""
    with database.session(db) as con:
        n = con.execute("DELETE FROM audio WHERE kind='tts'").rowcount
    con = database.connect(db)
    try:
        con.execute("VACUUM")
    finally:
        con.close()
    return n


def migrate_folder(db):
    """Copy the audio of the old audio/ and recordings/ folders that belongs to this database's
    sentences into it, once. The old folders are left as they are."""
    with database.session(db) as con:
        if con.execute("SELECT value FROM meta WHERE key='audio_folder_moved'").fetchone():
            return 0
        n = 0
        if AUDIO_DIR.is_dir() or RECORDINGS_DIR.is_dir():
            have = names(con)
            for nor, eng in con.execute("SELECT norwegian, english FROM sentences").fetchall():
                cands = [(RECORDINGS_DIR, rec_name(nor), "rec")]
                cands += [(AUDIO_DIR, x, "tts") for x in all_audio_names(nor.strip(), "no")]
                if (eng or "").strip():
                    cands += [(AUDIO_DIR, x, "tts") for x in all_audio_names(eng.strip(), "en")]
                for folder, name, kind in cands:
                    p = folder / (name + ".mp3")
                    if name not in have and p.is_file() and p.stat().st_size > 200:
                        store(con, name, kind, p.read_bytes())
                        have.add(name)
                        n += 1
        con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('audio_folder_moved', ?)", (str(int(time.time())),))
    return n
