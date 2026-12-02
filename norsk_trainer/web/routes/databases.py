from ... import database
from ...errors import ApiError
from ..router import Raw, route


@route("POST", r"/api/dbs")
def create(req):
    name = database.create_db(req.json().get("name"))
    return {"name": name, "dbs": database.list_dbs()}


@route("POST", r"/api/dbs/delete")
def delete(req):
    database.delete_db(req.json().get("name"))
    return {"dbs": database.list_dbs()}


@route("POST", r"/api/dbs/rename")
def rename(req):
    b = req.json()
    name = database.rename_db(b.get("name"), b.get("new"))
    return {"name": name, "dbs": database.list_dbs()}


@route("GET", r"/api/dbfile")
def download(req):
    p = database.db_path(req.q.get("db"))
    if not p.exists():
        raise ApiError(404, "Database not found")
    return Raw(p.read_bytes(), "application/octet-stream", filename=p.name)
