"""What the test files share: a temporary data folder and the real server on a free port."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["NORSK_DATA_DIR"] = _TMP.name           # must be set before the package is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sentence_lab import config, dictionary, launcher  # noqa: E402
from sentence_lab.web.handler import Handler, Server  # noqa: E402

dictionary.GUESS = Path(_TMP.name) / "no-such-folder"   # never find a real dictionary on the test machine

CSV = ("Norwegian,English,Tags,Level\n"
       "Jeg har en bil.,I have a car.,transport,1\n"
       "Bussen er rask.,The bus is fast.,\"transport, adjectives\",2\n"
       "Det regner i dag.,It rains today.,weather,3\n"
       "jeg har en bil,duplicate of the first,,1\n").encode("utf-8")


class AppCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config.ensure_dirs()
        cls.port = launcher.find_free_port(int(os.environ.get("TEST_PORT", 18765)))
        cls.httpd = Server((config.HOST, cls.port), Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://%s:%d" % (config.HOST, cls.port)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        dictionary.close_cache()

    # --- helpers
    def call(self, path, method="GET", body=None, raw=None, **query):
        url = "%s/api/%s?%s" % (self.base, path, urllib.parse.urlencode(query))
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(url, data=data, method=method)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def new_db(self, name, csv_bytes=CSV, **opts):
        self.assertEqual(self.call("dbs", "POST", {"name": name})[0], 200)
        _, p = self.call("import/preview", "POST", raw=csv_bytes, db=name, filename="x.csv")
        body = {"token": p["token"], "sheet": p["sheet"], "has_header": p["has_header"], "mapping": p["mapping"], **opts}
        return self.call("import/commit", "POST", body, db=name)[1]
