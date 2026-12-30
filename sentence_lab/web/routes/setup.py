from ... import extras, shortcut
from ..router import route


@route("GET", r"/api/setup")
def status(req):
    return extras.status()


@route("GET", r"/api/setup/job")
def job(req):
    return extras.job()


@route("POST", r"/api/setup/first")
def first(req):
    return extras.first()


@route("POST", r"/api/setup/install")
def install(req):
    return extras.install(req.json().get("items"))


@route("POST", r"/api/setup/cancel")
def cancel(req):
    return extras.cancel()


@route("POST", r"/api/setup/path")
def path(req):
    b = req.json()
    return extras.set_path(b.get("key"), b.get("path"))


@route("POST", r"/api/setup/pick")
def pick(req):
    b = req.json()
    return extras.pick(b.get("key"), b.get("current"))


@route("POST", r"/api/setup/open")
def open_data(req):
    return extras.open_data(req.json().get("what"))


@route("POST", r"/api/setup/icon")
def icon(req):
    b = req.json()
    return {"icon": shortcut.switch(b.get("place"), bool(b.get("on")))}
