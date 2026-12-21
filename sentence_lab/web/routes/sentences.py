from ... import languages, sentences
from ...database import safe_name
from ..router import Raw, route


@route("GET", r"/api/tags")
def tags(req):
    with req.session() as con:
        return {"tags": sentences.tag_counts(con)}


@route("GET", r"/api/sentences")
def list_all(req):
    with req.session() as con:
        return sentences.list_sentences(con, req.q)


@route("POST", r"/api/sentences")
def add(req):
    with req.session() as con:
        return sentences.add_sentence(con, req.json())


@route("PUT", r"/api/sentences/(\d+)")
def update(req):
    with req.session() as con:
        return sentences.update_sentence(con, int(req.m.group(1)), req.json())


@route("GET", r"/api/sentences/(\d+)/history")
def history(req):
    with req.session() as con:
        return sentences.attempt_history(con, int(req.m.group(1)))


@route("POST", r"/api/bulk")
def bulk(req):
    with req.session() as con:
        return sentences.bulk_action(con, req.json())


@route("GET", r"/api/export")
def export(req):
    with req.session() as con:
        rows, langs = sentences.export_rows(con, req.q), languages.pair(con)
    name = safe_name(req.q.get("db")) or "sentences"
    if req.q.get("format") == "json":
        return Raw(sentences.to_json(rows), "application/json", filename=name + ".json")
    return Raw(sentences.to_csv(rows, langs), "text/csv; charset=utf-8", filename=name + ".csv")
