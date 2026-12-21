"""Backups, moving databases and progress between computers, starting again."""
import json

from ... import backups, database, transfer
from ...errors import ApiError
from ..router import Raw, route


@route("GET", r"/api/backups")
def backup_list(req):
    return {"settings": backups.config(), "backups": backups.listing(req.q.get("db"))}


@route("POST", r"/api/backups/settings")
def backup_settings(req):
    b = req.json()
    return {"settings": backups.set_config(b.get("every"), b.get("keep"))}


@route("POST", r"/api/backups/now")
def backup_now(req):
    p = backups.make(req.q.get("db"))
    backups.trim(p.parent.name, backups.config()["keep"])
    return {"file": p.name, "backups": backups.listing(req.q.get("db"))}


@route("POST", r"/api/backups/restore")
def backup_restore(req):
    r = backups.restore(req.q.get("db"), req.json().get("file"))
    r["backups"] = backups.listing(req.q.get("db"))
    return r


@route("GET", r"/api/backups/file")
def backup_download(req):
    p = backups.backup_file(req.q.get("db"), req.q.get("file"))
    return Raw(p.read_bytes(), "application/octet-stream", filename=p.name)


@route("GET", r"/api/export/db")
def export_db(req):
    name = database.safe_name(req.q.get("db"))
    progress, audio = req.q.get("progress") != "0", req.q.get("audio") != "0"
    data = transfer.export_db(name, progress=progress, voice_audio=audio)
    suffix = "" if progress else " (no progress)"
    return Raw(data, "application/octet-stream", filename="%s%s.db" % (name, suffix))


@route("POST", r"/api/import/db")
def import_db(req):
    name = transfer.import_db(req.q.get("filename"), req.body, req.q.get("name"))
    return {"name": name, "dbs": database.list_dbs()}


@route("GET", r"/api/export/progress")
def export_progress(req):
    name = database.safe_name(req.q.get("db"))
    with req.session() as con:
        data = transfer.export_progress(con, name)
    return Raw(json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json",
               filename="%s progress %s.json" % (name, transfer.stamp()))


@route("POST", r"/api/import/progress")
def import_progress(req):
    if not req.body:
        raise ApiError(400, "Choose a progress file.")
    with req.session() as con:
        return transfer.import_progress(con, req.body)


@route("POST", r"/api/progress/reset")
def reset(req):
    b = req.json()
    return transfer.reset_progress(req.q.get("db"), words=bool(b.get("words")), stars=bool(b.get("stars")))
