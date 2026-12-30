"""HTTP server: turns requests into calls of the registered routes."""
import json
import os
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..config import HOST, MAX_BODY, VERSION
from ..errors import ApiError
from .router import ROUTES, Raw, Req
from .static_files import serve_static


class Handler(BaseHTTPRequestHandler):
    server_version = "SentenceLab/" + VERSION

    def log_message(self, *args):  # keep the terminal quiet
        pass

    def _send(self, status, ctype, data, headers=None):
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            for k, v in (headers or {"Cache-Control": "no-store"}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # the browser went away

    def _json(self, obj, status=200):
        self._send(status, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _raw(self, res):
        headers = {"Cache-Control": res.cache or "no-store"}
        if res.filename:
            headers["Content-Disposition"] = "attachment; filename*=UTF-8''" + urllib.parse.quote(res.filename)
        self._send(res.status, res.ctype, res.data, headers)

    def _foreign(self, method):
        """True when the request comes from another website, which must not read or change the user's data.

        A page on any site can send requests to 127.0.0.1; browsers add an Origin header to them, and a
        DNS-rebinding page arrives with its own host name in the Host header."""
        host = (self.headers.get("Host") or "").lower()
        name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
        if HOST in ("127.0.0.1", "localhost", "::1") and name not in ("127.0.0.1", "localhost", "[::1]"):
            return True
        origin = self.headers.get("Origin")
        if origin and origin != "null":
            return urllib.parse.urlparse(origin).netloc.lower() != host
        return method != "GET" and origin == "null"

    def _dispatch(self, method):
        if self._foreign(method):
            return self._json({"error": "Requests from other websites are not allowed."}, 403)
        url = urllib.parse.urlparse(self.path)
        query = {k: v[-1] for k, v in urllib.parse.parse_qs(url.query, keep_blank_values=True).items()}
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            while length > 0:           # read it all, or the browser shows "Failed to fetch" and not this message
                part = self.rfile.read(min(length, 1 << 20))
                length = length - len(part) if part else 0
            return self._json({"error": "File is too large."}, 413)
        body = self.rfile.read(length) if length else b""
        if method == "GET":
            static = serve_static(url.path)
            if static:
                return self._raw(static)
        for m, pattern, fn in ROUTES:
            match = pattern.match(url.path) if m == method else None
            if not match:
                continue
            try:
                res = fn(Req(query, body, match))
            except ApiError as e:
                return self._json({"error": e.msg}, e.status)
            except Exception as e:
                traceback.print_exc()
                return self._json({"error": "%s: %s" % (type(e).__name__, e)}, 500)
            return self._raw(res) if isinstance(res, Raw) else self._json(res)
        self._json({"error": "Not found"}, 404)

    def do_GET(self): self._dispatch("GET")
    def do_POST(self): self._dispatch("POST")
    def do_PUT(self): self._dispatch("PUT")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"   # on Windows this flag would let two programs share a port
