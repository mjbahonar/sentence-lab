"""A tiny router: route modules register functions with @route, the handler dispatches to them."""
import json
import re

from .. import database
from ..errors import ApiError

ROUTES = []   # (method, compiled pattern, function)


class Raw:
    """A non-JSON response (HTML, audio, a file download)."""
    def __init__(self, data, ctype="application/octet-stream", filename=None, status=200, cache=None):
        self.data, self.ctype, self.filename, self.status, self.cache = data, ctype, filename, status, cache


class Req:
    def __init__(self, query, body, match):
        self.q, self.body, self.m, self._json = query, body, match, None

    def json(self):
        if self._json is None:
            try:
                self._json = json.loads(self.body.decode("utf-8")) if self.body else {}
            except ValueError:
                raise ApiError(400, "Bad JSON")
            if not isinstance(self._json, dict):
                self._json = None
                raise ApiError(400, "Bad JSON")
        return self._json

    def session(self, must_exist=True):
        """Database chosen by the browser with ?db=Name."""
        return database.session(self.q.get("db"), must_exist)


def route(method, pattern):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn))
        return fn
    return deco
