"""MP3 drill: count, make, follow and download (drill.py)."""
from ... import drill, sentences
from ...database import row_dict
from ..router import Raw, route


def _rows(con, body):
    ids = set(sentences.select_ids(con, body))
    return [row_dict(r) for r in con.execute("SELECT * FROM sentences ORDER BY id") if r["id"] in ids]


@route("POST", r"/api/drill/plan")
def plan(req):
    b = req.json()
    o = drill.parse_options(b, req.q.get("db"))
    with req.session() as con:
        rows = _rows(con, b)
        return dict(drill.plan(con, rows, o), selected=len(rows))


@route("POST", r"/api/drill/start")
def start(req):
    b = req.json()
    o = drill.parse_options(b, req.q.get("db"))
    with req.session() as con:
        rows = _rows(con, b)
    return drill.start(rows, o)


@route("GET", r"/api/drill/status")
def status(req):
    return drill.status()


@route("POST", r"/api/drill/cancel")
def cancel(req):
    drill.cancel()
    return {"ok": True}


@route("GET", r"/api/drill/file")
def download(req):
    data, name = drill.result(req.q.get("kind"))
    return Raw(data, "text/plain; charset=utf-8" if name.endswith(".lrc") else "audio/mpeg", filename=None if req.q.get("play") else name)
