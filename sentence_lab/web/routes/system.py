from ... import database, languages, settings
from ...config import DATA_DIR, VERSION
from ...stats import get_stats
from ...tts import HAS_EDGE
from ..router import route


@route("GET", r"/api/ping")
def ping(req):
    return {"ok": True}


@route("GET", r"/api/info")
def info(req):
    return {"version": VERSION, "edge": HAS_EDGE, "dbs": database.list_dbs(), "languages": languages.table(), "data_dir": str(DATA_DIR)}


@route("GET", r"/api/ui")
def ui(req):
    return settings.ui()


@route("POST", r"/api/ui")
def save_ui(req):
    return settings.put_ui(req.json())


@route("GET", r"/api/stats")
def stats(req):
    with req.session() as con:
        return get_stats(con, req.q.get("engine") or "auto", req.q.get("voice") or "pernille")
