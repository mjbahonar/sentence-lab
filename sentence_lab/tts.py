"""Text to speech: Google Translate (free) or Edge neural voices (optional), saved inside the database."""
import hashlib
import sqlite3
import threading
import time
import urllib.parse
import urllib.request

from . import database, languages
from .config import AUDIO_DIR, EDGE_EN, RECORDINGS_DIR
from .errors import ApiError

edge_tts, HAS_EDGE = None, False


def load_edge():
    """edge-tts is optional; extras.py calls this again after installing it. Always read tts.HAS_EDGE, never import the name."""
    global edge_tts, HAS_EDGE
    try:
        import edge_tts as module  # type: ignore
        edge_tts, HAS_EDGE = module, True
    except Exception:  # pragma: no cover - depends on the environment
        edge_tts, HAS_EDGE = None, False


load_edge()


def sound_id(lang, engine="auto", voice="pernille"):
    """Which voice a request will be spoken with: "google", "edge-en" (the first English voice) or an Edge
    voice. `voice` can name one voice per language, separated by commas (languages.voice_for)."""
    if engine == "google" or not HAS_EDGE:
        return "google"
    v = languages.voice_for(lang, voice)
    return "edge-en" if v == EDGE_EN else v or "google"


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
        keys |= {lang + "|" + text + "|" + v for v in languages.NO_VOICES}
    return {hashlib.sha1(k.encode("utf-8")).hexdigest() for k in keys}


class Names(set):
    """Names of the saved audio of a database, and its practice language."""
    target = languages.DEFAULT[0]


def names(con):
    """Names of all saved audio of a database (no audio data is read)."""
    have = Names(r[0] for r in con.execute("SELECT name FROM audio"))
    have.target = languages.pair(con)[0]
    return have


def has(have, text, lang, engine="auto", voice="pernille"):
    """Is there audio for this text (a recording counts for the practice language)? `have` comes from names(con)."""
    return (lang == have.target and rec_name(text) in have) or audio_name(text, lang, engine, voice) in have


def _get(con, name):
    r = con.execute("SELECT data FROM audio WHERE name=?", (name,)).fetchone()
    return bytes(r[0]) if r and r[0] and len(r[0]) > 200 else None


def load(db, text, lang, engine="auto", voice="pernille", rec_only=False):
    """Saved audio as a Clip (a real recording wins for the practice language), or None."""
    text = (text or "").strip()
    with database.session(db) as con:
        if lang == languages.pair(con)[0]:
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
    name = languages.edge_name(languages.voice_for(lang, voice))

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


def synth_voice(db, text, lang, engine="auto", voice="pernille"):
    """Audio of the computer voice, also when there is a real recording."""
    text = text.strip()
    n = audio_name(text, lang, engine, voice)
    with database.session(db) as con:
        data = _get(con, n)
    if not data:
        data = _make(text, lang, engine, voice)
        with database.session(db) as con:
            store(con, n, "tts", data)
    return data


def _make(text, lang, engine, voice):
    order = ["edge"] if HAS_EDGE and languages.voice_for(lang) and (engine in ("auto", "edge") or not languages.google(lang)) else []
    if languages.google(lang):
        order.append("google")
    if not order:
        raise ApiError(502, "There is no online voice for %s%s." % (languages.name(lang), " without edge-tts. Install Natural voices in Settings > Programs and folders" if languages.voice_for(lang) else ". You can still practise by reading"))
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


# ---------------------------------------------------------------- background audio job
# One worker thread makes audio one by one. Work added while it runs joins the queue.
RETRY_WAIT = 1.0        # seconds before the second try of one text
MAX_STREAK = 5          # failures in a row that stop the job (no internet)
_JOB_GUARD = threading.Lock()
_QUEUE, _QUEUED, _FAILED = [], set(), []    # waiting items; keys queued in this run; items that failed
AJOB = {"run": 0, "running": False, "cancel": False, "db": "", "done": 0, "total": 0, "failed": 0, "message": "",
        "langs": {}, "current": None, "stopped": "", "started": 0, "ended": 0}


def _job_lang(lang):
    return AJOB["langs"].setdefault(lang, {"total": 0, "done": 0, "failed": 0})


def run_audio_job():
    streak = 0
    while True:
        with _JOB_GUARD:
            if AJOB["cancel"]:
                AJOB["stopped"] = "cancelled"
            elif streak >= MAX_STREAK:
                AJOB["stopped"] = "offline"
            if AJOB["stopped"] or not _QUEUE:
                _FAILED.extend(_QUEUE if AJOB["stopped"] == "offline" else [])     # "Try again" does the rest too
                del _QUEUE[:]
                AJOB.update(running=False, current=None, ended=time.time())
                return
            item, run = _QUEUE.pop(0), AJOB["run"]
            db, text, lang, engine, voice = item
            AJOB["db"], AJOB["current"] = db, {"text": text, "lang": lang}
        error = None
        for attempt in range(2):
            try:
                synth(db, text, lang, engine, voice)
                error = None
                break
            except Exception as e:
                error = str(getattr(e, "msg", e))[:200]
                if attempt or AJOB["cancel"] or streak:     # no second try when the one before failed too
                    break
                time.sleep(RETRY_WAIT)
        with _JOB_GUARD:
            if run != AJOB["run"]:                  # stopped and started again meanwhile: not part of the new job
                streak = 0
                continue
            n = _job_lang(lang)
            if error is None:
                streak = 0
                AJOB["done"] += 1
                n["done"] += 1
            else:
                streak += 1
                AJOB["failed"] += 1
                n["failed"] += 1
                AJOB["message"] = error
                _FAILED.append(item)
        time.sleep(0.3)


def audio_flags(d, have, langs, engine="auto", voice="pernille"):
    """Add {"audio": {language: bool or None}} (for example {"no": True, "en": None}): is the audio saved?"""
    d["audio"] = {lang: has(have, d[col], lang, engine, voice) if d[col] else None
                  for lang, col in zip(langs, ("norwegian", "english")) if lang}
    return d


def plan_items(rows, langs, have, engine="auto", voice="pernille", pair=languages.DEFAULT):
    """Texts that still need audio in `langs`, as a de-duplicated list of (text, lang). pair: the languages of the database."""
    items, seen = [], set()
    for r in rows:
        for lang, text in zip(pair, (r["norwegian"], r["english"])):
            text = (text or "").strip()
            if lang and lang in langs and text and (lang, text) not in seen and not has(have, text, lang, engine, voice):
                seen.add((lang, text))
                items.append((text, lang))
    return items


def start_job(db, items, engine="auto", voice="pernille"):
    """Queue (text, lang) items; returns how many were added per language, e.g. {"no": 12, "en": 3}."""
    return _enqueue([(db, text, lang, engine, voice) for text, lang in items])


def _enqueue(items):
    added = {}
    with _JOB_GUARD:
        running = AJOB["running"]
        new = not running or AJOB["cancel"]         # stopped, but its last sentence is still being made: start afresh
        if new:
            _QUEUED.clear()
        items = [i for i in items if i not in _QUEUED]
        if not items:
            return added
        if new:
            del _FAILED[:], _QUEUE[:]
            AJOB.update(run=AJOB["run"] + 1, running=True, cancel=False, db=items[0][0], done=0, total=0, failed=0, message="", langs={},
                        current=None, stopped="", started=time.time(), ended=0)
        for i in items:
            _QUEUED.add(i)
            _QUEUE.append(i)
            _job_lang(i[2])["total"] += 1
            added[i[2]] = added.get(i[2], 0) + 1
        AJOB["total"] += len(items)
        if not running:
            threading.Thread(target=run_audio_job, daemon=True).start()
    return added


def retry_job():
    """Queue again what failed (and what was left when the job stopped without internet)."""
    with _JOB_GUARD:
        items = [] if AJOB["running"] else list(_FAILED)
    return _enqueue(items)


def job_status():
    with _JOB_GUARD:
        d = dict(AJOB, langs={k: dict(v) for k, v in AJOB["langs"].items()})
        d["failed_items"] = [{"text": i[1], "lang": i[2]} for i in _FAILED[:20]]
        d["can_retry"] = len(_FAILED)
    d["seconds"] = round((d["ended"] or time.time()) - d["started"], 1) if d["started"] else 0
    return d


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
