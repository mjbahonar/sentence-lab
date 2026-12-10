"""Text to speech: Google Translate (free) or Edge neural voices (optional), cached on disk."""
import hashlib
import threading
import time
import uuid
import urllib.parse
import urllib.request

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


def recording_path(text):
    """Where a real recording of this Norwegian sentence is kept (imported with a Subtitle Studio package)."""
    return RECORDINGS_DIR / (hashlib.sha1(("rec|" + (text or "").strip()).encode("utf-8")).hexdigest() + ".mp3")


def save_recording(text, data):
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    p = recording_path(text)
    tmp = p.with_name("%s.%s.tmp" % (p.stem, uuid.uuid4().hex[:8]))
    tmp.write_bytes(data)
    tmp.replace(p)
    return p


def audio_path(text, lang, engine="auto", voice="pernille"):
    """Saved file for this text in this voice, so changing the voice does not reuse audio of another voice.

    A real recording of a Norwegian sentence (see `recording_path`) wins over every voice, so practice,
    Anki and HTML decks use it without any change. Clearing the voice cache never removes recordings.
    The default voice keeps the original file name (lang|text), so audio saved by earlier versions stays valid."""
    if lang == "no":
        rec = recording_path(text)
        if rec.exists():
            return rec
    sid = sound_id(lang, engine, voice)
    legacy = sid in ("pernille", "edge-en") or not HAS_EDGE
    key = lang + "|" + text + ("" if legacy else "|" + sid)
    return AUDIO_DIR / (hashlib.sha1(key.encode("utf-8")).hexdigest() + ".mp3")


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


def synth(text, lang, engine="auto", voice="pernille"):
    """Saved audio for (text, lang), created on first use. One request at a time per sentence."""
    p = audio_path(text, lang, engine, voice)
    with _LOCKS_GUARD:
        lock = _LOCKS.setdefault(p.name, threading.Lock())
    with lock:
        try:
            return _synth_locked(p, text, lang, engine, voice)
        finally:
            with _LOCKS_GUARD:
                _LOCKS.pop(p.name, None)


def _synth_locked(p, text, lang, engine, voice):
    if p.exists() and p.stat().st_size > 200:
        return p.read_bytes()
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
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name("%s.%s.tmp" % (p.stem, uuid.uuid4().hex[:8]))
    tmp.write_bytes(data)
    tmp.replace(p)
    return data


AJOB = {"running": False, "cancel": False, "done": 0, "total": 0, "failed": 0, "message": ""}


def run_audio_job(items, engine, voice):
    AJOB.update(running=True, cancel=False, done=0, total=len(items), failed=0, message="")
    streak = 0
    for text, lang in items:
        if AJOB["cancel"]:
            AJOB["message"] = "Cancelled"
            break
        try:
            synth(text, lang, engine, voice)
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


def audio_flags(d, engine="auto", voice="pernille"):
    """Add {"audio": {"no": bool, "en": bool|None}} telling which sentences already have saved audio."""
    d["audio"] = {"no": audio_path(d["norwegian"], "no", engine, voice).exists(),
                  "en": audio_path(d["english"], "en", engine, voice).exists() if d["english"] else None}
    return d


def plan_items(rows, langs, engine="auto", voice="pernille"):
    """Texts that still need audio, as a de-duplicated list of (text, lang)."""
    items, seen = [], set()
    for r in rows:
        for lang, text in (("no", r["norwegian"]), ("en", r["english"])):
            if lang in langs and text and (lang, text) not in seen and not audio_path(text, lang, engine, voice).exists():
                seen.add((lang, text))
                items.append((text, lang))
    return items


def start_job(items, engine="auto", voice="pernille"):
    if AJOB["running"]:
        raise ApiError(409, "Audio is already being generated.")
    if not items:
        return 0
    AJOB.update(running=True, cancel=False, done=0, total=len(items), failed=0, message="")
    threading.Thread(target=run_audio_job, args=(items, engine, voice), daemon=True).start()
    return len(items)


def job_status():
    return dict(AJOB)


def cancel_job():
    AJOB["cancel"] = True


def clear_cache():
    n = 0
    for p in AUDIO_DIR.glob("*.mp3"):
        p.unlink()
        n += 1
    return n
