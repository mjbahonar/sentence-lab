import urllib.parse

from ... import anki, languages, sentences
from ...database import row_dict
from ...errors import ApiError
from ..router import Raw, route


def _rows(con, ids):
    rows = []
    for i in range(0, len(ids), 400):
        chunk = ids[i:i + 400]
        rows += [row_dict(r) for r in con.execute(
            "SELECT * FROM sentences WHERE id IN (%s)" % ",".join("?" * len(chunk)), chunk)]
    return sorted(rows, key=lambda r: r["id"])


@route("GET", r"/api/anki/decks")
def decks(req):
    with req.session() as con:
        return anki.list_decks(con)


@route("POST", r"/api/anki/decks")
def save(req):
    b = req.json()
    opts = anki.parse_options(b, req.q.get("db"))
    with req.session() as con:
        return anki.save_deck(con, opts, create=bool(b.get("create")))


@route("POST", r"/api/anki/decks/(\d+)/delete")
def delete(req):
    with req.session() as con:
        return anki.delete_deck(con, int(req.m.group(1)))


@route("POST", r"/api/anki/items")
def items(req):
    """Correct which sentences count as "in this deck": {deck, present, ids | all_matching + filter}."""
    b = req.json()
    with req.session() as con:
        return anki.mark_items(con, b.get("deck"), sentences.select_ids(con, b), bool(b.get("present")))


@route("POST", r"/api/anki/count")
def count(req):
    """How many sentences and cards a selection gives (cards are estimated from the text and saved audio)."""
    b = req.json()
    types = [k for k in anki.TYPE_KEYS if k in (b.get("types") or [])]
    with req.session() as con:
        ids = sentences.select_ids(con, b)
        rows, langs = _rows(con, ids), languages.pair(con)
    translated = sum(1 for r in rows if (r["english"] or "").strip()) if langs[1] else 0
    n = len(rows)
    per = {"listen": n, "dictation": n, "read": n if anki.note_type(langs) is anki.NORSK else translated, "translate": translated}
    no, en = anki.missing_audio(rows, {"db": req.q.get("db"), "engine": b.get("engine") or "auto", "voice": b.get("voice") or "pernille",
                                       "en_audio": bool(b.get("en_audio"))})
    return {"sentences": n, "cards": sum(per[t] for t in types), "missing_no": no, "missing_en": en}


@route("POST", r"/api/anki/preview")
def preview(req):
    """HTML preview of the cards of one sentence, with audio played through /api/tts."""
    b = req.json()
    b.setdefault("name", "Preview")
    b.setdefault("deck_id", 2)
    b["formats"] = ["html"]
    opts = anki.parse_options(b, req.q.get("db"))
    opts["order"] = "sequential"
    with req.session() as con:
        rows = _rows(con, [int(b.get("id") or 0)])
    if not rows:
        raise ApiError(404, "Sentence not found")
    src = {}
    for lang, text in zip(opts["langs"], (rows[0]["norwegian"], rows[0]["english"])):
        if lang and text:
            src[(lang, text.strip())] = "/api/tts?" + urllib.parse.urlencode(
                {"text": text.strip(), "lang": lang, "db": opts["db"], "engine": opts["engine"], "voice": opts["voice"]})
    page, _ = anki.build_html(rows, opts, src, embed=True, theme=b.get("theme") or "auto")
    return {"html": page}


@route("POST", r"/api/anki/build")
def build(req):
    b = req.json()
    opts = anki.parse_options(b, req.q.get("db"))
    with req.session() as con:
        anki.save_deck(con, opts)
        rows = _rows(con, sentences.select_ids(con, b))
    return anki.start(rows, opts)


@route("GET", r"/api/anki/status")
def status(req):
    return anki.status()


@route("POST", r"/api/anki/cancel")
def cancel(req):
    anki.cancel()
    return {"ok": True}


@route("GET", r"/api/anki/file")
def download(req):
    data, name = anki.result(req.q.get("kind"))
    ctype = "text/html; charset=utf-8" if name.endswith(".html") else "application/octet-stream"
    return Raw(data, ctype, filename=name)
