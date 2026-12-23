from ... import speech
from ..router import route


@route("GET", r"/api/speech")
def status(req):
    return speech.status()


@route("POST", r"/api/speech/warm")
def warm(req):
    return speech.warm(str(req.json().get("model") or ""))


@route("POST", r"/api/speech/check")
def check(req):
    b = req.json()
    return speech.check(str(b.get("model") or ""), b.get("pcm"), b.get("lang"), b.get("digits"))
