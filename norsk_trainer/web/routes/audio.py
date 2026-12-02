from ... import tts
from ...config import MAX_TTS_CHARS
from ...errors import ApiError
from ..router import Raw, route


@route("GET", r"/api/tts")
def speak(req):
    text = (req.q.get("text") or "").strip()
    if not text or len(text) > MAX_TTS_CHARS:
        raise ApiError(400, "Bad text")
    lang = "en" if req.q.get("lang") == "en" else "no"
    data = tts.synth(text, lang, req.q.get("engine", "auto"), req.q.get("voice", "pernille"))
    return Raw(data, "audio/mpeg", cache="public, max-age=31536000")


@route("POST", r"/api/audio/generate")
def generate(req):
    b = req.json()
    langs = [l for l in b.get("langs", ["no"]) if l in ("no", "en")]
    with req.session() as con:
        if "ids" in b:
            ids = ",".join(str(int(i)) for i in b["ids"]) or "NULL"
            rows = con.execute("SELECT norwegian, english FROM sentences WHERE id IN (%s)" % ids).fetchall()
        else:
            rows = con.execute("SELECT norwegian, english FROM sentences").fetchall()
    engine, voice = b.get("engine", "auto"), b.get("voice", "pernille")
    total = tts.start_job(tts.plan_items(rows, langs, engine, voice), engine, voice)
    return {"total": total}


@route("GET", r"/api/audio/status")
def status(req):
    return tts.job_status()


@route("POST", r"/api/audio/cancel")
def cancel(req):
    tts.cancel_job()
    return {"ok": True}


@route("POST", r"/api/audio/clear")
def clear(req):
    return {"removed": tts.clear_cache()}
