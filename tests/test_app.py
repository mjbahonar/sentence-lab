"""Run with:  python -m unittest discover -s tests -v

The tests start the real server on a free port and use a temporary data folder, so your own
databases are never touched.
"""
import time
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
from unittest import mock

from harness import _TMP, CSV, AppCase

from sentence_lab import config, dictionary, importer, launcher, shortcut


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


def lexin_entry(head, cls_spans, gloss, lang="en", forms=(), items=(), pron="", sound=None):
    """Entry HTML shaped like Lexin's (as saved by Anki Card Generator)."""
    tr = {"en": "Engelsk", "fa": "persisk"}[lang]
    p = '<span class="pronunciation"><!-- --><span class="pronunciation">%s</span></span>' % pron if pron else ""
    out = ['<div class="lexin-content"><ul class="search-table">',
           '<li><dl class="row"><dt><span class="dynamic">Bokmål</span><span class="nor-text-new">oppslagsord</span></dt>'
           '<dd lang="nb"><div><span><span class="grunnform">%s</span></span>%s</div></dd></dl></li>' % (head, p),
           '<li><dl class="row"><dt><span class="dynamic">%s</span></dt><dd lang="%s"><b>%s</b></dd></dl></li>' % (tr, lang, gloss)]
    table = ""
    if forms:
        cells = "".join('<td class="cell"><div><span>%s</span>%s</div></td>' % (
            f, '<button class="lexin-form-play">▶</button><audio class="lexin-form-audio" src="%s"></audio>' % sound
            if sound and i == 0 else "") for i, (_, f) in enumerate(forms))
        table = ('<div class="dictionary-ordbank"><table class="inflection-table"><thead><tr>%s</tr></thead>'
                 '<tbody><tr>%s</tr></tbody></table></div>' % ("".join("<th>%s</th>" % h for h, _ in forms), cells))
    out.append('<li class="ordbank-boyning"><dl class="row"><dt><span class="dynamic">Bokmål</span>'
               '<span class="nor-text-new">ordklasse</span></dt><dd><span>%s</span></dd></dl>%s</li>'
               % ("".join("<span>%s</span>" % c for c in cls_spans), table))
    for kind, nb, t in items:
        out.append('<li><dl class="row"><dt><span class="dynamic">Bokmål</span><span class="nor-text-new">%s</span></dt>'
                   '<dd lang="nb"><span>%s</span></dd></dl></li>' % (kind, nb))
        out.append('<li><dl class="row"><dt><span class="dynamic">%s</span></dt><dd lang="%s">%s</dd></dl></li>' % (tr, lang, t))
    return "".join(out) + "</ul></div>"


def make_dictionary(folder):
    """A small dictionary file in the layout of Anki Card Generator's databases."""
    import hashlib
    import sqlite3
    import zlib
    folder.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(folder / "dictionaries+Lexin.sqlite3"))
    con.executescript("""
      CREATE TABLE entries (id TEXT PRIMARY KEY, source TEXT NOT NULL, variant TEXT NOT NULL, headword TEXT NOT NULL,
        headword_key TEXT NOT NULL, lexin_id TEXT NOT NULL, html BLOB NOT NULL, raw BLOB NOT NULL, saved_at TEXT);
      CREATE TABLE entry_forms (form TEXT NOT NULL, entry_id TEXT NOT NULL, PRIMARY KEY (form, entry_id));
      CREATE TABLE entry_media (entry_id TEXT NOT NULL, filename TEXT NOT NULL, kind TEXT NOT NULL, digest TEXT NOT NULL,
        PRIMARY KEY (entry_id, filename, kind));
      CREATE TABLE assets (digest TEXT PRIMARY KEY, data BLOB NOT NULL);""")
    verb = ("infinitiv", "presens", "preteritum")

    def add(head, lexin, variant, markup, forms, media=None):
        eid = hashlib.sha256((variant + markup).encode()).hexdigest()
        con.execute("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?)", (eid, "lexin", variant, head, head, lexin,
                    zlib.compress(markup.encode()), zlib.compress(b""), "2026-01-01"))
        con.executemany("INSERT OR IGNORE INTO entry_forms VALUES (?,?)", [(f, eid) for f in forms])
        if media:
            dg = hashlib.sha256(media[1]).hexdigest()
            con.execute("INSERT OR IGNORE INTO assets VALUES (?,?)", (dg, media[1]))
            con.execute("INSERT INTO entry_media VALUES (?,?,?,?)", (eid, media[0], "audio", dg))
    snd = "lexin_table_no_å_gå_1.mp3"
    gaa = (("infinitiv", "<em>å</em> gå"), ("presens", "går"), ("preteritum", "gikk"))
    add("gå", "1", "bokmal", lexin_entry("gå", ["verb"], "go, walk", forms=gaa, sound=snd,
        items=[("forklaring", "forflytte seg", "move forward"), ("eksempel", "gå en tur", "go for a walk")]),
        ["gå", "går", "gikk"], (snd, b"ID3-gaa"))
    add("gå", "1", "bokmal-persian", lexin_entry("gå", ["verb"], "راه رفتن", "fa", forms=gaa,
        items=[("forklaring", "forflytte seg", "حرکت"), ("eksempel", "gå en tur", "پیاده‌روی رفتن")]), ["gå", "går", "gikk"])
    add("vi", "2", "bokmal", lexin_entry("vi", ["personlig", "pronomen"], "we"), ["vi"])
    add("vie", "3", "bokmal", lexin_entry("vie", ["verb"], "marry", forms=(("imperativ", "vi"),)), ["vie", "vi"])
    add("vie", "3", "bokmal", lexin_entry("vie", ["verb"], "devote", forms=(("imperativ", "vi"),)), ["vie", "vi"])
    add("bo", "4", "bokmal", lexin_entry("bo", ["verb"], "live", forms=tuple(zip(verb, ("<em>å</em> bo", "bor", "bodde")))), ["bo", "bor", "bodde"])
    add("bor", "5", "bokmal", lexin_entry("bor", ["substantiv", "hankjønn"], "drill"), ["bor", "boren"])
    add("i", "6", "bokmal", lexin_entry("i", ["preposisjon"], "in"), ["i"])
    add("hus", "7", "bokmal", lexin_entry("hus", ["substantiv", "<em>intetkjønn</em>"], "house", pron="/hu:s/",
        forms=(("ubestemt form", "<em>et</em> hus"), ("bestemt form", "huset"))), ["hus", "huset"])
    add("huse", "8", "bokmal", lexin_entry("huse", ["verb"], "accommodate", forms=tuple(zip(verb, ("<em>å</em> huse", "huser", "huset")))), ["huse", "huser", "huset"])
    add("bensin", "9", "bokmal", lexin_entry("bensin", ["substantiv", "hankjønn"], "petrol"), ["bensin"])
    add("stasjon", "10", "bokmal", lexin_entry("stasjon", ["substantiv", "hankjønn"], "station"), ["stasjon", "stasjonen"])
    con.commit()
    con.close()


class AppTest(AppCase):
    # --- tests
    def test_database_lifecycle(self):
        self.assertEqual(self.call("dbs", "POST", {"name": "Life"})[0], 200)
        self.assertEqual(self.call("dbs", "POST", {"name": "Life"})[0], 409)
        self.assertEqual(self.call("dbs/rename", "POST", {"name": "Life", "new": "Life2"})[1]["name"], "Life2")
        self.assertIn("Life2", [d["name"] for d in self.call("info")[1]["dbs"]])
        self.assertEqual(self.call("stats", db="Missing")[0], 404)
        self.call("dbs/delete", "POST", {"name": "Life2"})
        self.assertNotIn("Life2", [d["name"] for d in self.call("info")[1]["dbs"]])

    def test_rename_keeps_anki_notes_and_backups(self):
        from sentence_lab import anki, backups, database, transfer
        self.call("dbs", "POST", {"name": "RnA"})
        self.assertEqual(database.anki_db("RnA"), "RnA")
        backups.make("RnA")
        self.call("dbs/rename", "POST", {"name": "RnA", "new": "RnB"})
        self.assertEqual(database.anki_db("RnB"), "RnA")
        files = backups.listing("RnB")
        self.assertEqual(len(files), 1)
        backups.restore("RnB", files[0]["file"])                    # made before the rename: does not know the first name
        self.assertEqual(database.anki_db("RnB"), "RnA")
        copy = transfer.import_db("RnB.db", transfer.export_db("RnB"))
        self.assertEqual(database.anki_db(copy), copy)              # a second copy makes its own notes

    def test_real_recording_survives_a_new_comma(self):
        from sentence_lab import database, sentences, tts
        database.create_db("RecC")
        with database.session("RecC") as con:
            sid = sentences.add_sentence(con, {"norwegian": "Hei du."})["id"]
            tts.save_recording(con, "Hei du.", b"r" * 300)
        for text, kept in (("Hei, du!", True), ("Noe annet.", False)):
            with database.session("RecC") as con:
                sentences.update_sentence(con, sid, {"norwegian": text})
            self.assertEqual(bool(tts.load("RecC", text, "no", rec_only=True)), kept)

    def test_separator_is_the_one_that_fits_all_rows(self):
        from sentence_lab import importer
        rows = lambda t: importer.parse_table("a.csv", t.encode())[2]
        self.assertEqual(rows("Ja, takk, gjerne;Yes, please, thanks\nHei du;Hi you\nNei;No\n")[1], ["Hei du", "Hi you"])
        self.assertEqual(rows("Ja, takk;Yes, thanks\nHei, du;Hi, you\n")[0], ["Ja, takk", "Yes, thanks"])
        self.assertEqual(rows('Norwegian,English\n"Ja, takk",Yes\nHei; du,Hi\n')[2], ["Hei; du", "Hi"])

    def test_audio_job_starts_again_after_stop(self):
        from sentence_lab import database, tts
        database.create_db("AuS")
        real, tts.synth = tts.synth, lambda d, text, *a, **k: time.sleep(.8 if text == "a" else 0)
        try:
            tts.start_job("AuS", [("a", "no"), ("b", "no")])
            time.sleep(.2)
            tts.cancel_job()
            self.assertEqual(tts.start_job("AuS", [("c", "no"), ("d", "no")]), {"no": 2})
            end = time.time() + 15
            while tts.AJOB["running"] and time.time() < end:
                time.sleep(.1)
            s = tts.job_status()
            self.assertEqual((s["done"], s["total"], s["stopped"]), (2, 2, ""))
        finally:
            tts.synth = real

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
        c = queue["rows"][2]["id"]                     # Fill the gap and Word order are recorded like any mode
        self.call("attempt", "POST", {"id": c, "correct": True, "mode": "cloze", "ms": 3000, "answer": "bil"}, db="Prac")
        self.call("attempt", "POST", {"id": c, "correct": False, "mode": "order", "ms": 4000, "answer": "har jeg en bil"}, db="Prac")
        by_mode = {m["mode"]: (m["n"], m["ok"]) for m in self.call("stats", db="Prac")[1]["by_mode"]}
        self.assertEqual((by_mode["cloze"], by_mode["order"]), ((1, 1), (1, 0)))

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
        self.assertIn("Sentence Lab", html)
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

    def test_search_ignores_case_of_every_letter(self):
        self.new_db("Case", "Norwegian,English\nÅpne døren.,Open the door.\nJeg er glad.,I am happy.\n".encode("utf-8"))
        for q in ("åpne", "ÅPNE DØ", "open"):
            self.assertEqual(self.call("sentences", db="Case", q=q)[1]["total"], 1, q)

    def test_text_files_from_excel_and_notepad(self):
        def rows(name, data):
            return importer.parse_table(name, data)[2]
        text = "Norsk;Engelsk\r\nJeg spiser brød;I eat bread\r\n"
        want = [["Norsk", "Engelsk"], ["Jeg spiser brød", "I eat bread"]]
        with mock.patch("locale.getpreferredencoding", return_value="cp1252"):
            for data in (text.encode("cp1252"), text.encode("utf-8"), text.encode("utf-8-sig"), text.replace(";", "\t").encode("utf-16")):
                self.assertEqual(rows("a.csv", data), want)
        self.assertEqual(rows("a.txt", b"Hi, you.\nGood day, Per, and Kari.\n"), [["Hi, you."], ["Good day, Per, and Kari."]])
        self.assertEqual(rows("a.txt", b"Hi you.,Hei\nBye.,Ha det\n"), [["Hi you.", "Hei"], ["Bye.", "Ha det"]])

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
        from sentence_lab import database
        self.new_db("Safe")
        base = datetime.date(2026, 1, 1)
        for i in range(5):
            database.backup_all(keep=3, today=base + datetime.timedelta(days=i), every="day")
        self.assertEqual(database.backup_all(keep=3, today=base + datetime.timedelta(days=4), every="day"), [])  # same day: no new copy
        files = [b["file"] for b in database.list_backups("Safe")]
        self.assertEqual(files, ["Safe-2026-01-05.db", "Safe-2026-01-04.db", "Safe-2026-01-03.db"])
        import sqlite3
        con = sqlite3.connect(str(config.BACKUP_DIR / "Safe" / files[0]))
        self.assertGreater(con.execute("SELECT COUNT(*) FROM sentences").fetchone()[0], 0)
        con.close()
        info = [d for d in self.call("info")[1]["dbs"] if d["name"] == "Safe"][0]
        self.assertEqual((info["backups"], info["last_backup"]), (3, "2026-01-05"))
        # weekly (the default): a new copy only 7 days after the last one
        self.assertIn("Safe", database.backup_all(keep=3, today=base + datetime.timedelta(days=11), every="week"))
        self.assertNotIn("Safe", database.backup_all(keep=3, today=base + datetime.timedelta(days=17), every="week"))
        self.assertIn("Safe", database.backup_all(keep=3, today=base + datetime.timedelta(days=18), every="week"))
        self.assertEqual(database.backup_all(keep=3, today=base + datetime.timedelta(days=30), every="off"), [])

    def get_raw(self, path, **query):
        with urllib.request.urlopen("%s/api/%s?%s" % (self.base, path, urllib.parse.urlencode(query))) as r:
            return r.read()

    def test_one_file_backups_transfer_and_reset(self):
        import sqlite3
        from sentence_lab import database, tts
        self.new_db("Move")
        rows = self.call("sentences", db="Move")[1]["rows"]
        a, b = rows[0], rows[1]
        # audio of older versions (audio/ and recordings/ folders) moves into the database once
        config.AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        config.RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
        voice = b"ID3" + b"v" * 400
        (config.AUDIO_DIR / (tts.audio_name(a["norwegian"], "no") + ".mp3")).write_bytes(voice)
        (config.AUDIO_DIR / (tts.audio_name(a["english"], "en") + ".mp3")).write_bytes(voice)
        (config.RECORDINGS_DIR / (tts.rec_name(b["norwegian"]) + ".mp3")).write_bytes(b"ID3" + b"r" * 400)
        self.assertEqual(tts.migrate_folder("Move"), 3)
        self.assertEqual(tts.migrate_folder("Move"), 0)                    # only once
        self.assertEqual(tts.synth("Move", a["norwegian"], "no"), voice)    # from the database, no network
        flags = {r["id"]: r["audio"] for r in self.call("sentences", db="Move")[1]["rows"]}
        self.assertEqual((flags[a["id"]], flags[b["id"]]["no"]), ({"no": True, "en": True}, True))
        # practice, a star and a word
        self.call("attempt", "POST", {"id": a["id"], "correct": True, "mode": "listen", "ms": 900}, db="Move")
        self.call("attempt", "POST", {"id": b["id"], "correct": False, "mode": "read", "ms": 900}, db="Move")
        self.assertEqual(self.call("bulk", "POST", {"ids": [b["id"]], "action": "star"}, db="Move")[0], 200)
        with database.session("Move") as con:
            con.execute("INSERT INTO words(key, headword, status, added_at, changed_at) VALUES('bil','bil','learning',1,1)")
        # a backup has everything except voice audio; restoring keeps the voice audio of the database
        self.assertEqual(self.call("backups/settings", "POST", {"every": "month"})[0], 400)
        self.assertEqual(self.call("backups/settings", "POST", {"every": "week", "keep": 5})[1]["settings"], {"every": "week", "keep": 5})
        f = self.call("backups/now", "POST", db="Move")[1]["file"]
        c = sqlite3.connect(str(config.BACKUP_DIR / "Move" / f))
        self.assertEqual([tuple(r) for r in c.execute("SELECT kind, COUNT(*) FROM audio GROUP BY kind")], [("rec", 1)])
        self.assertEqual(c.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 2)
        c.close()
        self.call("attempt", "POST", {"id": a["id"], "correct": True, "mode": "listen", "ms": 900}, db="Move")
        self.assertEqual(self.call("backups/restore", "POST", {"file": "../x.db"}, db="Move")[0], 404)
        r = self.call("backups/restore", "POST", {"file": f}, db="Move")[1]
        self.assertIn("before-restore", r["safety"])
        with database.session("Move") as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 2)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM audio").fetchone()[0], 3)
        # progress on its own: export, reset, import again
        prog = json.loads(self.get_raw("export/progress", db="Move"))
        self.assertEqual((prog["kind"], len(prog["sentences"]), len(prog["words"])), ("norsk-trainer-progress", 2, 1))
        r = self.call("progress/reset", "POST", {"words": True, "stars": True}, db="Move")[1]
        self.assertEqual(r["answers"], 2)
        st = self.call("stats", db="Move")[1]
        self.assertEqual(st["attempts"], 0)
        self.assertEqual(self.call("import/progress", "POST", raw=b"{}", db="Move")[0], 400)
        r = self.call("import/progress", "POST", raw=json.dumps(prog).encode(), db="Move")[1]
        self.assertEqual((r["sentences"], r["answers"], r["missing"], r["words"]), (2, 2, 0, 1))
        r = self.call("import/progress", "POST", raw=json.dumps(prog).encode(), db="Move")[1]
        self.assertEqual(r["answers"], 0)                                   # nothing counted twice
        by_id = {x["id"]: x for x in self.call("sentences", db="Move")[1]["rows"]}
        self.assertEqual((by_id[a["id"]]["attempts"], by_id[b["id"]]["starred"]), (1, 1))
        # the database as one file, with or without progress, imported as a new database
        full = self.get_raw("export/db", db="Move")
        bare = self.get_raw("export/db", db="Move", progress="0", audio="0")
        self.assertEqual(self.call("import/db", "POST", raw=b"not a db", filename="x.db")[0], 400)
        n1 = self.call("import/db", "POST", raw=full, filename="Move.db")[1]["name"]
        n2 = self.call("import/db", "POST", raw=bare, filename="Move (no progress).db")[1]["name"]
        self.assertEqual(n1, "Move 2")
        with database.session(n1) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 2)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM audio").fetchone()[0], 3)
        with database.session(n2) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM attempts").fetchone()[0], 0)
            self.assertEqual([tuple(r) for r in con.execute("SELECT kind FROM audio")], [("rec",)])   # real recordings stay
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sentences").fetchone()[0], 3)
        for n in (n1, n2):
            self.call("dbs/delete", "POST", {"name": n})

    def test_audio_is_saved_per_voice(self):
        from sentence_lab import tts
        old = tts.HAS_EDGE
        try:
            tts.HAS_EDGE = True
            default = tts.audio_name("Hei", "no")
            self.assertEqual(default, tts.audio_name("Hei", "no", "auto", "pernille"))   # names from older versions stay valid
            self.assertNotEqual(default, tts.audio_name("Hei", "no", "auto", "finn"))
            self.assertNotEqual(default, tts.audio_name("Hei", "no", "google"))
            self.assertEqual(tts.audio_name("Hi", "en", "auto", "finn"), tts.audio_name("Hi", "en"))  # one English voice
            self.assertTrue({default, tts.audio_name("Hei", "no", "auto", "finn")} <= tts.all_audio_names("Hei", "no"))
        finally:
            tts.HAS_EDGE = old

    def test_subtitle_studio_package_brings_recordings(self):
        import io as _io
        import zipfile as _zip
        from sentence_lab import tts
        clip = b"ID3" + b"\x01" * 600
        buf = _io.BytesIO()
        with _zip.ZipFile(buf, "w") as z:
            z.writestr("sentences.csv", "Norwegian,English,Tags,Level,Audio\n"
                                        "Hva lager du?,What are you making?,peppa,3,audio/001.mp3\n"
                                        "Tre? Du sa en.,Three? You said one.,peppa,3,\n")
            z.writestr("audio/001.mp3", clip)
        self.call("dbs", "POST", {"name": "Pkg"})
        _, p = self.call("import/preview", "POST", raw=buf.getvalue(), db="Pkg", filename="peppa.zip")
        self.assertEqual((p["package"], p["audio"], p["total"], p["mapping"]["audio"]), (True, 1, 2, 4))
        body = {"token": p["token"], "sheet": p["sheet"], "has_header": True, "mapping": p["mapping"]}
        r = self.call("import/commit", "POST", body, db="Pkg")[1]
        self.assertEqual((r["added"], r["audio"]), (2, 1))
        rows = {x["norwegian"]: x for x in self.call("sentences", db="Pkg")[1]["rows"]}
        self.assertEqual((rows["Hva lager du?"]["level"], rows["Hva lager du?"]["tags"]), (3, ["peppa"]))
        self.assertTrue(rows["Hva lager du?"]["audio"]["no"])            # counts as saved audio for every voice
        self.assertFalse(rows["Tre? Du sa en."]["audio"]["no"])
        self.assertEqual(tts.load("Pkg", "Hva lager du?", "no", "auto", "finn").name, tts.rec_name("Hva lager du?") + ".mp3")
        self.assertEqual(tts.synth("Pkg", "Hva lager du?", "no", "google"), clip)  # no network needed
        url = "%s/api/tts?%s" % (self.base, urllib.parse.urlencode({"text": "Hva lager du?", "lang": "no", "rec": "1", "db": "Pkg"}))
        with urllib.request.urlopen(url) as resp:
            self.assertEqual(resp.read(), clip)
        miss = "%s/api/tts?%s" % (self.base, urllib.parse.urlencode({"text": "Tre? Du sa en.", "lang": "no", "rec": "1", "db": "Pkg"}))
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(miss)
        tts.clear_cache("Pkg")                                             # the voice audio only
        self.assertTrue(tts.load("Pkg", "Hva lager du?", "no", rec_only=True))

    def test_anki_deck_export(self):
        import sqlite3
        import time as _time
        from sentence_lab import anki, tts
        self.new_db("Deck")
        rows = self.call("sentences", db="Deck")[1]["rows"]
        self.assertEqual(len(rows), 3)
        from sentence_lab import database
        with database.session("Deck") as con:    # audio saved for two sentences; the third cannot be made (no network in tests)
            for r in rows[:2]:
                tts.store(con, tts.audio_name(r["norwegian"], "no", "google"), "tts", b"ID3" + r["norwegian"].encode() + b"\0" * 400)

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

    def test_library_topics_decks_and_audio_filters(self):
        from sentence_lab import anki, database, tts
        self.new_db("Lib")
        get = lambda **q: self.call("sentences", db="Lib", **q)[1]
        self.assertEqual(get(tags="transport,weather")["total"], 3)
        self.assertEqual(get(tags="transport,adjectives", tag_mode="all")["total"], 1)
        rows = get()["rows"]
        self.assertEqual([r["decks"] for r in rows], [[], [], []])
        with database.session("Lib") as con:
            for num, name in ((11, "Norsk::B"), (12, "Norsk::A")):
                con.execute("INSERT INTO anki_decks(id,name,settings,created_at) VALUES(?,?,'{}',0)", (num, name))
                anki.record_export(con, num, [rows[0]["id"]], 1)
            tts.store(con, tts.audio_name(rows[0]["norwegian"], "no", "google"), "tts", b"ID3" + b"\0" * 400)
            tts.store(con, tts.audio_name(rows[0]["english"], "en", "google"), "tts", b"ID3" + b"\0" * 400)
            tts.save_recording(con, rows[1]["norwegian"], b"ID3" + b"\0" * 400)
        self.assertEqual([d["name"] for d in get()["rows"][0]["decks"]], ["Norsk::A", "Norsk::B"])
        self.assertEqual([r["id"] for r in get(anki_deck="any", anki_in="yes")["rows"]], [rows[0]["id"]])
        self.assertEqual(get(anki_deck="any", anki_in="no")["total"], 2)
        self.assertEqual(get(audio="ready", engine="google")["total"], 1)
        self.assertEqual(get(audio="no_missing", engine="google")["total"], 1)      # a recording counts
        self.assertEqual(get(audio="en_missing", engine="google")["total"], 2)
        # cards deleted inside Anki: the record is corrected by hand
        mark = lambda **b: self.call("anki/items", "POST", b, db="Lib")
        self.assertEqual(mark(deck="11", present=False, ids=[rows[0]["id"]])[1]["changed"], 1)
        self.assertEqual([d["id"] for d in get()["rows"][0]["decks"]], ["12"])
        self.assertEqual(mark(deck="12", present=True, ids=[rows[0]["id"], rows[1]["id"], 999])[1]["changed"], 1)
        self.assertEqual(mark(deck="any", present=False, all_matching=True, filter={})[1]["changed"], 2)
        self.assertEqual(get(anki_deck="any", anki_in="yes")["total"], 0)
        self.assertEqual((mark(deck="99", present=True, ids=[1])[0], mark(deck="any", present=True, ids=[1])[0]), (404, 400))
        c = get(tags="transport", status="mastered", counts="1")
        self.assertEqual((c["total"], c["counts"]["total"], c["counts"]["new"], c["counts"]["due"]), (0, 2, 2, 0))
        ids = self.call("bulk", "POST", {"action": "ids", "all_matching": True, "filter": {"audio": "no_missing", "engine": "google"}}, db="Lib")[1]["ids"]
        self.assertEqual(ids, [rows[2]["id"]])

    def test_audio_job_counts_per_language_and_retries(self):
        import time as _time
        from sentence_lab import tts
        self.new_db("Job")
        body = {"langs": ["no", "en"], "engine": "google"}
        p = self.call("audio/generate", "POST", dict(body, preview=True), db="Job")[1]
        self.assertEqual((p["sentences"], p["no"], p["en"]["missing"]), (3, {"texts": 3, "ready": 0, "missing": 3}, 3))

        def wait():
            for _ in range(200):
                s = self.call("audio/status")[1]
                if not s["running"]:
                    return s
                _time.sleep(0.05)
            self.fail("the audio job did not end")
        broken = [True]

        def fake(text, lang, engine, voice):
            if broken[0] and lang == "en":
                raise RuntimeError("no luck")
            return b"ID3" + b"\0" * 400
        old, wait_old = tts._make, tts.RETRY_WAIT
        tts._make, tts.RETRY_WAIT = fake, 0
        try:
            r = self.call("audio/generate", "POST", dict(body, langs=["no"]), db="Job")[1]
            self.assertEqual((r["total"], r["langs"]), (3, {"no": 3}))
            r = self.call("audio/generate", "POST", body, db="Job")[1]          # joins the running job; Norwegian is not queued twice
            self.assertEqual(r["langs"], {"en": 3})
            s = wait()
            self.assertEqual(s["langs"], {"no": {"total": 3, "done": 3, "failed": 0}, "en": {"total": 3, "done": 0, "failed": 3}})
            self.assertEqual((s["can_retry"], s["failed_items"][0]["lang"]), (3, "en"))
            broken[0] = False
            self.assertEqual(self.call("audio/retry", "POST", {}, db="Job")[1]["total"], 3)
            s = wait()
            self.assertEqual((s["done"], s["failed"], s["can_retry"]), (3, 0, 0))
        finally:
            tts._make, tts.RETRY_WAIT = old, wait_old
        self.assertEqual(self.call("audio/generate", "POST", body, db="Job")[1]["total"], 0)

    def test_dictionary_and_my_words(self):
        import sqlite3
        from sentence_lab import tts, words_anki
        csv = ("Norwegian,English\nVi bor i huset.,We live in the house.\nVi gikk i Oslo.,We walked in Oslo.\n"
               "Vi gikk til bensinstasjonen.,We walked to the petrol station.\n").encode("utf-8")
        self.new_db("Ord", csv)
        # not connected yet
        self.assertEqual(self.call("dict/word", db="Ord", w="gikk")[0], 409)
        self.assertEqual(self.call("words/vocab", db="Ord")[1], {"dict": False})
        self.assertEqual(self.call("dict/folder", "POST", {"folder": str(Path(_TMP.name) / "nothing")})[0], 400)
        empty = Path(_TMP.name) / "empty-dict"
        empty.mkdir()
        self.assertEqual(self.call("dict/folder", "POST", {"folder": str(empty)})[0], 400)
        folder = Path(_TMP.name) / "Cache"
        make_dictionary(folder)
        st = self.call("dict/folder", "POST", {"folder": str(folder)})[1]
        self.assertTrue(st["ok"])
        self.assertEqual(st["files"][0]["words"], 10)

        w = self.call("dict/word", db="Ord", w="gikk")[1]
        gaa = w["lemmas"][0]
        self.assertEqual((gaa["headword"], gaa["cls_en"]), ("gå", "verb"))
        self.assertEqual((gaa["form_label"]["label"], gaa["form_label"]["label_en"]), ("preteritum", "past"))
        self.assertEqual((gaa["gloss_en"], gaa["gloss_fa"]), ("go, walk", "راه رفتن"))
        ex = [i for i in gaa["meanings"][0]["items"] if i["kind"] == "eksempel"][0]
        self.assertEqual((ex["nb"], ex["en"], ex["fa"]), ("gå en tur", "go for a walk", "پیاده‌روی رفتن"))
        self.assertIn('class="wd-say"', gaa["tables"][0])
        self.assertNotIn("▶", gaa["tables"][0])
        self.assertEqual(sorted(gaa["all_forms"]), sorted(["gikk", "går", "gå"]))
        self.assertEqual(gaa["used"]["total"], 2)
        with urllib.request.urlopen("%s/api/dict/sound?%s" % (self.base, urllib.parse.urlencode(gaa["sound"]))) as r:
            self.assertEqual(r.read(), b"ID3-gaa")
        # the dictionary replaces its recordings under new names and keeps id and saved_at: the saved copy must not be used
        import zlib
        old, new = gaa["sound"]["n"], "lexin_real_gå.mp3"
        con = sqlite3.connect(str(folder / "dictionaries+Lexin.sqlite3"))
        page = zlib.decompress(con.execute("SELECT html FROM entries WHERE id=?", (gaa["sound"]["e"],)).fetchone()[0]).decode()
        con.execute("UPDATE entries SET html=? WHERE id=?", (zlib.compress(page.replace(old, new).encode()), gaa["sound"]["e"]))
        con.execute("UPDATE entry_media SET filename=? WHERE filename=?", (new, old))
        con.commit()
        con.close()
        again = self.call("dict/word", db="Ord", w="gikk")[1]["lemmas"][0]
        self.assertEqual(again["sound"]["n"], new)
        self.assertIn(new, again["tables"][0])
        with urllib.request.urlopen("%s/api/dict/sound?%s" % (self.base, urllib.parse.urlencode(again["sound"]))) as r:
            self.assertEqual(r.read(), b"ID3-gaa")
        hus = self.call("dict/word", db="Ord", w="huset")[1]["lemmas"]
        self.assertEqual([(l["headword"], l["article"], l["cls_en"]) for l in hus], [("hus", "et", "noun"), ("huse", "", "verb")])
        self.assertEqual(hus[0]["pron"], "/hu:s/")
        self.assertEqual([l["headword"] for l in self.call("dict/word", db="Ord", w="bor")[1]["lemmas"]], ["bo", "bor"])
        self.assertEqual([l["headword"] for l in self.call("dict/word", db="Ord", w="vi")[1]["lemmas"]], ["vi", "vie"])
        self.assertEqual(len(self.call("dict/word", db="Ord", w="vie")[1]["lemmas"][0]["meanings"]), 2)
        comp = self.call("dict/word", db="Ord", w="bensinstasjonen")[1]
        self.assertEqual([p["headword"] for p in comp["compound"]["parts"]], ["bensin", "stasjon"])
        self.assertTrue(self.call("dict/word", db="Ord", w="Oslo")[1]["name"])

        # My words
        item = {k: gaa[k] for k in ("key", "headword", "ids", "gloss_en", "gloss_fa", "cls_en", "article")}
        self.assertEqual(self.call("words/set", "POST", {"status": "learning", "items": [item]}, db="Ord")[1], {"changed": 1})
        self.assertEqual(self.call("words/marks", "POST", {"forms": ["gikk", "GÅR", "huset"]}, db="Ord")[1]["marks"],
                         {"gikk": "learning", "går": "learning"})
        self.assertEqual(self.call("words/set", "POST", {"status": "wrong", "items": [item]}, db="Ord")[0], 400)
        v = self.call("words/vocab", db="Ord")[1]
        by = {x["key"]: x for x in v["words"]}
        self.assertEqual((by["gå"]["status"], by["gå"]["sentences"]), ("learning", 2))
        self.assertEqual(by["bo"]["forms"], ["bor"])
        self.assertIn("stasjon", by)                         # parts of compounds are words to learn too
        unknown = {u["form"]: u for u in v["unknown"]}
        self.assertTrue(unknown["oslo"]["name"])
        self.assertEqual(unknown["bensinstasjonen"]["parts"]["parts"][1]["key"], "stasjon")
        self.assertFalse(unknown["til"]["name"] or unknown["til"]["parts"])
        known = [by[k] for k in ("vi", "bo", "i", "hus", "bensin", "stasjon")]
        self.call("words/set", "POST", {"status": "known", "items": known}, db="Ord")
        ids = [r["id"] for r in self.call("sentences", db="Ord", sort="id")[1]["rows"]]
        self.assertEqual(self.call("words/iplus", "POST", {"max_new": 0}, db="Ord")[1]["ids"], [ids[0]])
        self.assertEqual(self.call("words/iplus", "POST", {"max_new": 1, "min_new": 1}, db="Ord")[1]["ids"], [ids[1]])
        self.assertEqual(self.call("words/vocab", db="Ord")[1]["new_per_sentence"], {"0": 1, "1": 1, "2": 1})
        with urllib.request.urlopen("%s/api/words/missing?db=Ord" % self.base) as r:
            self.assertEqual(r.read().decode(), "til\n")
        # "huset" means the verb huse in these sentences
        self.call("words/choose", "POST", {"form": "huset", "key": "huse"}, db="Ord")
        self.assertEqual(self.call("words/marks", "POST", {"forms": ["huset"]}, db="Ord")[1]["marks"], {})
        self.assertEqual(self.call("dict/word", db="Ord", w="huset")[1]["lemmas"][0]["headword"], "huse")
        self.call("words/choose", "POST", {"form": "huset", "key": ""}, db="Ord")
        self.assertEqual(self.call("words/marks", "POST", {"forms": ["huset"]}, db="Ord")[1]["marks"], {"huset": "known"})

        # word deck
        def offline(*a, **k):
            raise RuntimeError("offline")
        old = tts.synth
        tts.synth = offline
        try:
            url = "%s/api/words/anki?db=Ord" % self.base
            body = {"name": "Norsk::Ord", "types": ["recognize", "produce"], "which": "all", "persian": True}
            with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode())) as r:
                self.assertIn("Norsk - Ord.apkg", urllib.parse.unquote(r.headers["Content-Disposition"]))
                data = r.read()
        finally:
            tts.synth = old
        z = zipfile.ZipFile(io.BytesIO(data))
        media = json.loads(z.read("media"))
        self.assertIn(b"ID3-gaa", [z.read(n) for n in media])
        tmp = Path(_TMP.name) / "words.anki2"
        tmp.write_bytes(z.read("collection.anki2"))
        con = sqlite3.connect(str(tmp))
        models = json.loads(con.execute("SELECT models FROM col").fetchone()[0])
        self.assertEqual(list(models), [str(words_anki.WORDS_MODEL_ID)])
        notes = {n[0].split("\x1f")[0]: n[0].split("\x1f") for n in con.execute("SELECT flds FROM notes")}
        self.assertEqual(len(notes), 7)
        g = notes["gå"]
        self.assertEqual(g[words_anki.WORD_FIELDS.index("Persian")], "راه رفتن")
        self.assertEqual(g[words_anki.WORD_FIELDS.index("Example")], "Vi <b>gikk</b> i Oslo.")
        self.assertTrue(g[words_anki.WORD_FIELDS.index("WordAudio")].startswith("[sound:ntw-"))
        self.assertEqual(con.execute("SELECT COUNT(*) FROM cards").fetchone()[0], 14)
        con.close()
        bad = urllib.request.Request(url, data=json.dumps(dict(body, types=[])).encode())
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(bad)
        self.call("words/set", "POST", {"status": "", "items": [item]}, db="Ord")
        self.assertEqual(self.call("words/marks", "POST", {"forms": ["gikk"]}, db="Ord")[1]["marks"], {})

    def test_subdecks_by_card_type(self):
        import sqlite3
        from sentence_lab import anki
        opts = anki.parse_options({"name": "N::A", "deck_id": 5, "types": ["translate", "read"], "subdecks": "type"})
        rows = [{"id": i, "norwegian": "Hei %d" % i, "english": "Hi", "tags": [], "level": 1, "notes": ""} for i in (1, 2)]
        data, notes, cards = anki.build_apkg(rows, opts, {})
        self.assertEqual((notes, cards), (2, 4))
        path = Path(_TMP.name) / "type.anki2"
        path.write_bytes(zipfile.ZipFile(io.BytesIO(data)).read("collection.anki2"))
        con = sqlite3.connect(str(path))
        names = {int(k): v["name"] for k, v in json.loads(con.execute("SELECT decks FROM col").fetchone()[0]).items()}
        got = sorted((names[d], o) for d, o in con.execute("SELECT did, ord FROM cards"))
        con.close()
        self.assertEqual(got, [("N::A::Read", 3)] * 2 + [("N::A::Translate", 1)] * 2)

    def test_preferences_are_kept_on_the_server(self):
        self.assertEqual(self.call("ui", "POST", {"prefs": {"skin": "calm", "theme": "dark"}, "evil": 1})[0], 200)
        self.assertEqual(self.call("ui", "POST", {"db": "X"})[0], 200)
        self.assertEqual(self.call("ui")[1], {"prefs": {"skin": "calm", "theme": "dark"}, "db": "X"})

    def test_second_start_opens_the_running_app(self):
        port = self.port
        self.assertEqual(launcher.running_url(port), "http://127.0.0.1:%d/" % port)
        with mock.patch.object(launcher, "VERSION", "0.1"):         # an older one still runs after an update: start the new one
            self.assertIsNone(launcher.running_url(port))
        with mock.patch.object(launcher.webbrowser, "open") as show, mock.patch.object(launcher, "Server") as server:
            launcher.main(["--port", str(port)])
        show.assert_called_once()
        server.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_shortcut_has_the_icon(self):
        with tempfile.TemporaryDirectory() as d:
            made = shortcut.create([d])
            self.assertEqual([Path(p).name for p in made], ["Sentence Lab.lnk"])
            self.assertIn("icon.ico".encode("utf-16-le"), Path(made[0]).read_bytes())
        self.assertEqual(shortcut.ICON.read_bytes()[:4], b"\x00\x00\x01\x00")

    def test_find_free_port_skips_busy_ports(self):
        s = socket.socket()
        s.bind((config.HOST, 0))
        busy = s.getsockname()[1]
        try:
            self.assertNotEqual(launcher.find_free_port(busy), busy)
        finally:
            s.close()

    def test_body_that_is_not_an_object(self):
        for body in ([], "x", 3):
            for path in ("anki/build", "words/anki", "progress/reset"):
                self.assertEqual(self.call(path, "POST", body, db="Ord")[0], 400, (path, body))


if __name__ == "__main__":
    unittest.main()
