from ... import languages, sentences, tts
from ...config import MAX_TTS_CHARS
from ...errors import ApiError
from ..router import Raw, route


@route("GET", r"/api/tts")
def speak(req):
    text = (req.q.get("text") or "").strip()
    if not text or len(text) > MAX_TTS_CHARS:
        raise ApiError(400, "Bad text")
    lang = req.q.get("lang") if req.q.get("lang") in languages.BY_CODE else "no"
    db = req.q.get("db")
    if req.q.get("rec") == "1":     # only a real recording (browser-voice mode), else 404
        rec = tts.load(db, text, lang, rec_only=True)
        if not rec:
            raise ApiError(404, "No recording")
        return Raw(rec.data, "audio/mpeg", cache="no-cache")
    data = tts.synth(db, text, lang, req.q.get("engine", "auto"), req.q.get("voice", "pernille"))
    # no-cache: a recording imported later must replace the computer voice the browser already heard
    return Raw(data, "audio/mpeg", cache="no-cache")


@route("POST", r"/api/audio/generate")
def generate(req):
    b = req.json()
    with req.session() as con:
        pair = languages.pair(con)
        langs = [l for l in b.get("langs", pair[:1]) if l and l in pair]
        rows = con.execute("SELECT id, norwegian, english FROM sentences").fetchall()
        if "ids" in b or b.get("all_matching"):
            ids = set(sentences.select_ids(con, b))
            rows = [r for r in rows if r["id"] in ids]
        have = tts.names(con)
    engine, voice = b.get("engine", "auto"), b.get("voice", "pernille")
    if b.get("preview"):        # only count: what is there already and what would be made
        out = {"sentences": len(rows)}
        for lang, col in zip(pair, ("norwegian", "english")):
            if not lang:
                continue
            texts = {r[col].strip() for r in rows} - {""}
            missing = len(tts.plan_items(rows, [lang], have, engine, voice, pair))
            out[lang] = {"texts": len(texts), "ready": len(texts) - missing, "missing": missing}
        return out
    added = tts.start_job(req.q.get("db"), tts.plan_items(rows, langs, have, engine, voice, pair), engine, voice)
    return {"total": sum(added.values()), "langs": added}


@route("POST", r"/api/audio/retry")
def retry(req):
    return {"total": sum(tts.retry_job().values())}


@route("GET", r"/api/audio/status")
def status(req):
    return tts.job_status()


@route("POST", r"/api/audio/cancel")
def cancel(req):
    tts.cancel_job()
    return {"ok": True}


@route("POST", r"/api/audio/clear")
def clear(req):
    return {"removed": tts.clear_cache(req.q.get("db"))}
