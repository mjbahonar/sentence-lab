from ... import practice
from ..router import route


@route("POST", r"/api/practice/queue")
def queue(req):
    cfg = req.json()
    with req.session() as con:
        total, rows = practice.build_queue(con, cfg)
    if cfg.get("preview"):
        return {"total": total, "sample": [{"norwegian": r["norwegian"], "english": r["english"]} for r in rows[:5]] if cfg.get("words") else []}
    return {"total": total, "rows": rows}


@route("POST", r"/api/attempt")
def attempt(req):
    b = req.json()
    with req.session() as con:
        row = practice.record_attempt(con, int(b.get("id")), bool(b.get("correct")), str(b.get("mode") or "")[:20],
                                      int(b.get("ms") or 0), b.get("answer"))
    return {"row": row}
