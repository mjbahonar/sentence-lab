from ... import importer, languages
from ...errors import ApiError
from ..router import route


@route("POST", r"/api/import/preview")
def preview(req):
    token = req.q.get("token")
    if not token:   # a new upload: the request body is the file itself
        if not req.body:
            raise ApiError(400, "No file received.")
        token = importer.stash(req.q.get("filename") or "file", req.body)
    flag = {"1": True, "0": False}.get(req.q.get("has_header"))
    return importer.build_preview(token, req.q.get("sheet"), flag, languages.of_db(req.q.get("db")))


@route("POST", r"/api/import/commit")
def commit(req):
    with req.session() as con:
        return importer.run_import(con, req.json())
