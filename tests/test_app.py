"""Run with:  python -m unittest discover -s tests -v

The tests start the real server on a free port and use a temporary data folder, so your own
databases are never touched.
"""
import io
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["NORSK_DATA_DIR"] = _TMP.name           # must be set before the package is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from norsk_trainer import config, launcher  # noqa: E402
from norsk_trainer.web.handler import Handler, Server  # noqa: E402

CSV = ("Norwegian,English,Tags,Level\n"
       "Jeg har en bil.,I have a car.,transport,1\n"
       "Bussen er rask.,The bus is fast.,\"transport, adjectives\",2\n"
       "Det regner i dag.,It rains today.,weather,3\n"
       "jeg har en bil,duplicate of the first,,1\n").encode("utf-8")


def make_xlsx(rows):
    """Smallest possible .xlsx file, written by hand (inline strings)."""
    def cell(ref, v):
        return '<c r="%s" t="inlineStr"><is><t>%s</t></is></c>' % (ref, v) if isinstance(v, str) else '<c r="%s"><v>%s</v></c>' % (ref, v)
    sheet = "".join('<row r="%d">%s</row>' % (i + 1, "".join(cell("ABCD"[j] + str(i + 1), v) for j, v in enumerate(r)))
                    for i, r in enumerate(rows))
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns="%s" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                   '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>' % ns)
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>' % (ns, sheet))
    return buf.getvalue()


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config.ensure_dirs()
        cls.port = launcher.find_free_port(18765)
        cls.httpd = Server((config.HOST, cls.port), Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://%s:%d" % (config.HOST, cls.port)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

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

    # --- tests
    def test_database_lifecycle(self):
        self.assertEqual(self.call("dbs", "POST", {"name": "Life"})[0], 200)
        self.assertEqual(self.call("dbs", "POST", {"name": "Life"})[0], 409)
        self.assertEqual(self.call("dbs/rename", "POST", {"name": "Life", "new": "Life2"})[1]["name"], "Life2")
        self.assertIn("Life2", [d["name"] for d in self.call("info")[1]["dbs"]])
        self.assertEqual(self.call("stats", db="Missing")[0], 404)
        self.call("dbs/delete", "POST", {"name": "Life2"})
        self.assertNotIn("Life2", [d["name"] for d in self.call("info")[1]["dbs"]])

    def test_csv_import_skips_duplicates(self):
        r = self.new_db("Csv")
        self.assertEqual((r["added"], r["skipped"], r["total"]), (3, 1, 3))
        again = self.call("import/preview", "POST", raw=CSV, db="Csv", filename="x.csv")[1]
        r2 = self.call("import/commit", "POST", {"token": again["token"], "has_header": True, "mapping": again["mapping"]}, db="Csv")[1]
        self.assertEqual(r2["added"], 0)

    def test_xlsx_import_with_extra_tag_and_default_level(self):
        data = make_xlsx([["Norsk", "Engelsk", "Tags"], ["Hei!", "Hi!", "greetings"], ["Takk", "Thanks", ""]])
        self.call("dbs", "POST", {"name": "Xl"})
        _, p = self.call("import/preview", "POST", raw=data, db="Xl", filename="a.xlsx")
        self.assertEqual((p["has_header"], p["mapping"]["norwegian"], p["mapping"]["english"]), (True, 0, 1))
        r = self.call("import/commit", "POST", {"token": p["token"], "has_header": True, "mapping": p["mapping"],
                                                  "extra_tags": "week-1", "default_level": 4}, db="Xl")[1]
        self.assertEqual(r["added"], 2)
        rows = self.call("sentences", db="Xl")[1]["rows"]
        self.assertTrue(all(row["level"] == 4 and "week-1" in row["tags"] for row in rows))

    def test_filters_and_search(self):
        self.new_db("Filt")
        self.assertEqual(self.call("sentences", db="Filt", lmin=2, lmax=3)[1]["total"], 2)
        self.assertEqual(self.call("sentences", db="Filt", tags="transport")[1]["total"], 2)
        self.assertEqual(self.call("sentences", db="Filt", tags="transport,weather", tag_mode="all")[1]["total"], 0)
        self.assertEqual(self.call("sentences", db="Filt", q="regner")[1]["total"], 1)

    def test_practice_and_spaced_repetition(self):
        self.new_db("Prac")
        queue = self.call("practice/queue", "POST", {"strategy": "new"}, db="Prac")[1]
        self.assertEqual(len(queue["rows"]), 3)
        a, b = queue["rows"][0]["id"], queue["rows"][1]["id"]
        right = self.call("attempt", "POST", {"id": a, "correct": True, "mode": "listen", "ms": 2000}, db="Prac")[1]["row"]
        wrong = self.call("attempt", "POST", {"id": b, "correct": False, "mode": "translate", "ms": 5000}, db="Prac")[1]["row"]
        self.assertEqual((right["box"], wrong["box"]), (1, 0))
        self.assertEqual(self.call("practice/queue", "POST", {"strategy": "missed", "preview": True}, db="Prac")[1]["total"], 1)
        self.assertEqual(self.call("practice/queue", "POST", {"strategy": "wrong_since", "days": 1, "preview": True}, db="Prac")[1]["total"], 1)
        self.assertEqual(self.call("practice/queue", "POST", {"strategy": "correct_since", "days": 1, "preview": True}, db="Prac")[1]["total"], 1)
        self.assertEqual(self.call("practice/queue", "POST", {"strategy": "new", "preview": True}, db="Prac")[1]["total"], 1)
        self.assertEqual(len(self.call(f"sentences/{b}/history", db="Prac")[1]["history"]), 1)
        stats = self.call("stats", db="Prac")[1]
        self.assertEqual((stats["attempts"], stats["correct"], stats["today"]), (2, 1, 2))

    def test_bulk_actions(self):
        self.new_db("Bulk")
        ids = self.call("bulk", "POST", {"action": "ids", "all_matching": True, "filter": {}}, db="Bulk")[1]["ids"]
        self.assertEqual(len(ids), 3)
        self.call("bulk", "POST", {"action": "set_level", "value": 7, "ids": ids}, db="Bulk")
        self.call("bulk", "POST", {"action": "add_tags", "value": "Extra, More", "ids": ids[:2]}, db="Bulk")
        self.assertEqual(self.call("sentences", db="Bulk", tags="extra")[1]["total"], 2)
        self.call("bulk", "POST", {"action": "remove_tags", "value": "extra", "all_matching": True, "filter": {"tags": "extra"}}, db="Bulk")
        self.assertEqual(self.call("sentences", db="Bulk", tags="extra")[1]["total"], 0)
        self.assertEqual(self.call("sentences", db="Bulk", lmin=7, lmax=7)[1]["total"], 3)
        self.assertEqual(self.call("bulk", "POST", {"action": "delete", "ids": ids[:1]}, db="Bulk")[1]["affected"], 1)
        self.assertEqual(self.call("bulk", "POST", {"action": "nonsense", "ids": ids[1:]}, db="Bulk")[0], 400)

    def test_manual_add_and_export(self):
        self.new_db("Exp")
        self.assertEqual(self.call("sentences", "POST", {"norwegian": "Takk!", "english": "Thanks!", "tags": "Polite"}, db="Exp")[0], 200)
        self.assertEqual(self.call("sentences", "POST", {"norwegian": "takk"}, db="Exp")[0], 409)
        raw = urllib.request.urlopen("%s/api/export?db=Exp&format=csv" % self.base).read().decode("utf-8-sig")
        self.assertIn("Norwegian,English,Tags,Level", raw)
        self.assertIn("Takk!", raw)

    def test_static_files_are_safe(self):
        html = urllib.request.urlopen(self.base + "/").read().decode()
        self.assertIn("Norsk Trainer", html)
        self.assertEqual(urllib.request.urlopen(self.base + "/static/js/util.js").status, 200)
        for bad in ("/static/../config.py", "/static/%2e%2e/config.py", "/static/nothing.js"):
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(self.base + bad)
            self.assertEqual(cm.exception.code, 404)

    def test_requests_from_other_websites_are_refused(self):
        self.new_db("Guard")
        def post(headers):
            req = urllib.request.Request(self.base + "/api/bulk?db=Guard", data=b'{"action":"ids","all_matching":true}',
                                         method="POST", headers=headers)
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                return e.code
        self.assertEqual(post({"Origin": "https://evil.example"}), 403)
        self.assertEqual(post({"Host": "evil.example:%d" % self.port}), 403)   # DNS rebinding
        self.assertEqual(post({"Origin": self.base}), 200)                      # the app itself
        self.assertEqual(post({}), 200)                                         # scripts and tests

    def test_search_wildcards_empty_ids_and_duplicate_words(self):
        self.new_db("Edge", "Norwegian,English\nJeg er glad.,I am happy.\n100% sikker,100 percent sure\n".encode())
        self.assertEqual(self.call("sentences", db="Edge", q="%")[1]["total"], 1)
        self.assertEqual(self.call("practice/queue", "POST", {"ids": []}, db="Edge")[1]["total"], 0)
        # "Jeger." is a different sentence from "Jeg er." and must not be skipped as a duplicate
        self.assertEqual(self.call("sentences", "POST", {"norwegian": "Jeger glad."}, db="Edge")[0], 200)
        self.assertEqual(self.call("sentences", "POST", {"norwegian": "jeg er glad"}, db="Edge")[0], 409)

    def test_update_duplicates_keeps_level_without_level_column(self):
        self.new_db("Lv", "Norwegian,English,Level\nHei.,Hi.,7\n".encode())
        _, p = self.call("import/preview", "POST", raw="Norwegian,English\nHei.,Hello.\n".encode(), db="Lv", filename="y.csv")
        body = {"token": p["token"], "sheet": p["sheet"], "has_header": True, "mapping": p["mapping"], "duplicates": "update"}
        self.assertEqual(self.call("import/commit", "POST", body, db="Lv")[1]["updated"], 1)
        row = self.call("sentences", db="Lv")[1]["rows"][0]
        self.assertEqual((row["english"], row["level"]), ("Hello.", 7))

    def test_rename_database_case_only(self):
        self.call("dbs", "POST", {"name": "casey"})
        st, r = self.call("dbs/rename", "POST", {"name": "casey", "new": "Casey"})
        self.assertEqual((st, r["name"]), (200, "Casey"))

    def test_daily_backups_once_per_day_and_pruned(self):
        import datetime
        from norsk_trainer import database
        self.new_db("Safe")
        base = datetime.date(2026, 1, 1)
        for i in range(5):
            database.backup_all(keep=3, today=base + datetime.timedelta(days=i))
        self.assertEqual(database.backup_all(keep=3, today=base + datetime.timedelta(days=4)), [])  # same day: no new copy
        files = [b["file"] for b in database.list_backups("Safe")]
        self.assertEqual(files, ["Safe-2026-01-05.db", "Safe-2026-01-04.db", "Safe-2026-01-03.db"])
        import sqlite3
        con = sqlite3.connect(str(config.BACKUP_DIR / "Safe" / files[0]))
        self.assertGreater(con.execute("SELECT COUNT(*) FROM sentences").fetchone()[0], 0)
        con.close()
        info = [d for d in self.call("info")[1]["dbs"] if d["name"] == "Safe"][0]
        self.assertEqual((info["backups"], info["last_backup"]), (3, "2026-01-05"))

    def test_audio_is_saved_per_voice(self):
        from norsk_trainer import tts
        old = tts.HAS_EDGE
        try:
            tts.HAS_EDGE = True
            default = tts.audio_path("Hei", "no")
            self.assertEqual(default, tts.audio_path("Hei", "no", "auto", "pernille"))   # files from older versions stay valid
            self.assertNotEqual(default, tts.audio_path("Hei", "no", "auto", "finn"))
            self.assertNotEqual(default, tts.audio_path("Hei", "no", "google"))
            self.assertEqual(tts.audio_path("Hi", "en", "auto", "finn"), tts.audio_path("Hi", "en"))  # one English voice
        finally:
            tts.HAS_EDGE = old

    def test_anki_deck_export(self):
        import sqlite3
        import time as _time
        from norsk_trainer import anki, tts
        self.new_db("Deck")
        rows = self.call("sentences", db="Deck")[1]["rows"]
        self.assertEqual(len(rows), 3)
        config.AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        for r in rows[:2]:     # audio saved for two sentences; the third cannot be made (no network in tests)
            tts.audio_path(r["norwegian"], "no", "google").write_bytes(b"ID3" + r["norwegian"].encode() + b"\0" * 400)

        def offline(*a, **k):
            raise RuntimeError("offline")
        old = tts.synth
        tts.synth = offline
        try:
            bad = self.call("anki/build", "POST", {"name": "X", "deck_id": "1", "types": ["listen"], "ids": [1]}, db="Deck")
            self.assertEqual(bad[0], 400)
            st, r = self.call("anki/build", "POST", {"name": "Norsk :: A1", "deck_id": "1733111222333", "types": ["listen", "translate"],
                                                     "order": "random", "engine": "google", "all_matching": True, "filter": {},
                                                     "formats": ["apkg", "html"], "subdecks": "level",
                                                     "footer": "Kilde: [Ordbøkene](https://ordbokene.no)\nwww.example.no."}, db="Deck")
            self.assertEqual((st, r["total"]), (200, 3))
            for _ in range(100):
                s = self.call("anki/status")[1]
                if not s["running"]:
                    break
                _time.sleep(0.05)
        finally:
            tts.synth = old
        self.assertEqual((s["error"], s["notes"], s["cards"], s["audio"], s["filename"]), ("", 3, 5, 2, "Norsk - A1"))
        self.assertEqual(s["ready"], ["apkg", "html"])
        self.assertEqual((s["missing"], s["missing_examples"]), (1, [rows[2]["norwegian"]]))   # reported, not silently dropped
        c = self.call("anki/count", "POST", {"all_matching": True, "filter": {}, "types": ["listen", "translate"], "engine": "google"}, db="Deck")[1]
        self.assertEqual((c["sentences"], c["cards"], c["missing_no"]), (3, 6, 1))
        with urllib.request.urlopen(self.base + "/api/anki/file?db=Deck&kind=html") as resp:
            page = resp.read().decode("utf-8")
        self.assertIn("Bussen er rask.", page)
        self.assertEqual(page.count("data:audio/mpeg;base64,"), 2)
        # the deck is saved with its settings and the exported sentences are remembered
        decks = self.call("anki/decks", db="Deck")[1]["decks"]
        self.assertEqual([(d["id"], d["name"], d["items"], d["exports"]) for d in decks], [("1733111222333", "Norsk::A1", 3, 1)])
        self.assertEqual(decks[0]["settings"]["subdecks"], "level")
        self.assertEqual(self.call("sentences", db="Deck", anki_deck="1733111222333", anki_in="no")[1]["total"], 0)
        clash = self.call("anki/decks", "POST", {"name": "norsk::a1", "deck_id": "99", "types": ["read"]}, db="Deck")
        self.assertEqual(clash[0], 409)
        pv = self.call("anki/preview", "POST", {"id": rows[0]["id"], "types": ["listen", "read"]}, db="Deck")[1]["html"]
        self.assertIn("/api/tts?", pv)
        with urllib.request.urlopen(self.base + "/api/anki/file?db=Deck") as resp:
            data = resp.read()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(len(json.loads(z.read("media"))), 2)
            path = Path(_TMP.name) / "check.anki2"
            path.write_bytes(z.read("collection.anki2"))
        con = sqlite3.connect(str(path))
        decks = json.loads(con.execute("SELECT decks FROM col").fetchone()[0])
        self.assertEqual(decks["1733111222333"]["name"], "Norsk::A1")
        names = sorted(d["name"] for d in decks.values())
        self.assertEqual(names, ["Default", "Norsk", "Norsk::A1", "Norsk::A1::Level 1", "Norsk::A1::Level 2", "Norsk::A1::Level 3"])
        model = json.loads(con.execute("SELECT models FROM col").fetchone()[0])[str(anki.MODEL_ID)]
        self.assertEqual([t["name"] for t in model["tmpls"]], ["Listen", "Translate", "Dictation", "Read"])
        ords = sorted(o for (o,) in con.execute("SELECT ord FROM cards"))
        self.assertEqual(ords, [0, 0, 1, 1, 1])
        self.assertEqual(sorted(d for (d,) in con.execute("SELECT due FROM cards")), [1, 2, 3, 4, 5])
        flds = con.execute("SELECT flds FROM notes ORDER BY id").fetchone()[0].split("\x1f")
        self.assertEqual(len(flds), len(anki.FIELDS))
        self.assertTrue(flds[2].startswith("[sound:nt-"))
        self.assertEqual(flds[anki.FIELDS.index("Footer")], 'Kilde: <a href="https://ordbokene.no" target="_blank" rel="noopener">Ordbøkene</a>'
                         '<br><a href="https://www.example.no" target="_blank" rel="noopener">www.example.no</a>.')
        self.assertEqual(flds[anki.FIELDS.index("FooterFront")], "")
        self.assertEqual(anki.footer_html("[x](javascript:alert(1)) <b>"), "[x](javascript:alert(1)) &lt;b&gt;")
        con.close()
        self.assertEqual(self.call("anki/decks/1733111222333/delete", "POST", {}, db="Deck")[0], 200)
        self.assertEqual(self.call("anki/decks", db="Deck")[1]["decks"], [])

    def test_find_free_port_skips_busy_ports(self):
        s = socket.socket()
        s.bind((config.HOST, 0))
        busy = s.getsockname()[1]
        try:
            self.assertNotEqual(launcher.find_free_port(busy), busy)
        finally:
            s.close()


if __name__ == "__main__":
    unittest.main()
