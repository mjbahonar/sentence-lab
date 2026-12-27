from ... import speech
from ..router import route


@route("GET", r"/api/speech")
def status(req):
    return speech.status()


@route("POST", r"/api/speech/warm")
def warm(req):
    b = req.json()
    return speech.warm(str(b.get("model") or ""), str(b.get("lang") or ""))


@route("POST", r"/api/speech/check")
def check(req):
    b = req.json()
    return speech.check(str(b.get("model") or ""), b.get("pcm"), b.get("lang"), b.get("digits"))
