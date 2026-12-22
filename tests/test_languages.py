"""Databases in other languages, their Anki decks, and the MP3 drill."""
import json
import sqlite3
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

from harness import AppCase

from sentence_lab import anki, database, drill, languages, textutil, tts

FRAME = bytes([0xFF, 0xF3, 0x64, 0xC4]) + b"\x01" * 140         # MPEG-2 layer III, 48 kbit/s, 24 kHz, mono: 24 ms


def clip(n):
    return FRAME * n


class LanguageTest(AppCase):
    def make(self, name, target, translation, csv):
        self.assertEqual(self.call("dbs", "POST", {"name": name, "target": target, "translation": translation})[0], 200)
        p = self.call("import/preview", "POST", raw=csv.encode("utf-8"), db=name, filename="x.csv")[1]
        r = self.call("import/commit", "POST", {k: p[k] for k in ("token", "sheet", "has_header", "mapping")}, db=name)[1]
        self.mapping = p["mapping"]
        return r

    def wait(self, path):
        for _ in range(200):
            s = self.call(path)[1]
            if not s["running"]:
                return s
            time.sleep(.03)
        self.fail("the job did not end")

    def test_every_database_has_its_own_languages(self):
        self.make("Farsi", "fa", "en", "English,Persian\nHello.,سلام.\nWater.,آب.\n")
        self.assertEqual((self.mapping["norwegian"], self.mapping["english"]), (1, 0))      # found by the names of the languages
        self.call("dbs", "POST", {"name": "Plain"})                                          # without languages: as in the first versions
        got = {d["name"]: (d["target"], d["translation"]) for d in self.call("info")[1]["dbs"]}
        self.assertEqual((got["Farsi"], got["Plain"]), (("fa", "en"), ("no", "en")))
        rows = self.call("sentences", db="Farsi")[1]["rows"]
        self.assertEqual(sorted(r["norwegian"] for r in rows), ["آب.", "سلام."])
        self.assertEqual(rows[0]["audio"], {"fa": False, "en": False})
        for bad in (("xx", "en"), ("en", "en"), ("", "en")):
            self.assertEqual(self.call("dbs/languages", "POST", {"name": "Farsi", "target": bad[0], "translation": bad[1]})[0], 400)
        self.assertEqual(self.call("dbs/languages", "POST", {"name": "Farsi", "target": "fa", "translation": "de"})[0], 200)
        self.assertEqual(self.call("sentences", db="Farsi")[1]["rows"][0]["audio"], {"fa": False, "de": False})
        with urllib.request.urlopen(self.base + "/api/export?db=Farsi&format=csv") as r:
            self.assertTrue(r.read().decode("utf-8-sig").startswith("Persian,German,"))

    def test_one_language_without_translation(self):
        self.make("Mono", "en", "", "I am here.\nWhere are you?\n")
        d = self.call("sentences", db="Mono")[1]
        self.assertEqual((d["total"], d["rows"][0]["audio"]), (2, {"en": False}))
        with database.session("Mono") as con:
            for r in d["rows"]:
                tts.store(con, tts.audio_name(r["norwegian"], "en", "google"), "tts", clip(50))
        self.assertEqual(self.call("sentences", db="Mono", audio="ready", engine="google")[1]["total"], 2)
        self.assertEqual(self.call("anki/build", "POST", {"name": "X", "deck_id": "5", "types": ["translate"], "all_matching": True}, db="Mono")[0], 400)
        self.assertEqual(self.call("drill/plan", "POST", {"style": "recall", "all_matching": True}, db="Mono")[0], 400)

    def test_columns_of_a_file(self):
        from sentence_lab.importer import guess_mapping

        def cols(first_row, langs):
            m, header = guess_mapping([first_row], None, langs)
            return m["norwegian"], m["english"], header
        new, old = ["Sentence", "Translation", "Tags", "Level", "Audio"], ["Norwegian", "English", "Tags", "Level", "Audio"]    # Subtitle Studio
        for langs in (("no", "en"), ("es", "en"), ("ar", "fa")):
            self.assertEqual(cols(new, langs), (0, 1, True))
            self.assertEqual(cols(old, langs), (0, 1, True))
        self.assertEqual(cols(["English", "Español"], ("es", "en")), (1, 0, True))
        self.assertEqual(cols(["Front", "Back"], ("de", "en")), (0, 1, True))
        self.assertEqual(cols(["I love English."], ("en", "")), (0, -1, False))
        self.assertEqual(cols(["Hola.", "Hello."], ("es", "en")), (0, 1, False))

    def test_sentences_with_a_word(self):
        self.call("dbs", "POST", {"name": "Word", "target": "en", "translation": "fa"})
        for no, en in (("I want coffee.", "قهوه می‌خواهم."), ("My cat sleeps.", "گربه‌ی من خواب است."), ("Two CATS!", "دو گربه‌"),
                       ("Education is good.", "آموزش خوب است."), ("A cup of tea, please.", "لطفا یک چای.")):
            self.assertEqual(self.call("sentences", "POST", {"norwegian": no, "english": en}, db="Word")[0], 200)

        def found(words, **cfg):
            code, r = self.call("practice/queue", "POST", {"words": words, "count": 0, **cfg}, db="Word")
            self.assertEqual(code, 200)
            return sorted(x["norwegian"][:6] for x in r["rows"])
        self.assertEqual(found("cat"), ["My cat"])                                  # a whole word: not education, not cats
        self.assertEqual(found("cat", word_start=True), ["My cat", "Two CA"])
        self.assertEqual(found("گربه"), ["My cat", "Two CA"])                       # in the translation
        self.assertEqual(found("گربه", word_in="t"), [])
        self.assertEqual(found("cat", word_in="s"), [])
        self.assertEqual(found("Coffee, cup of tea"), ["A cup ", "I want"])         # several words, a phrase
        self.assertEqual(found("tea cup"), [])
        self.assertEqual(found("خواب است، قهوه"), ["I want", "My cat"])             # Persian comma
        self.assertEqual(found(" , "), [])
        self.assertEqual(len(found("")), 5)
        _, r = self.call("practice/queue", "POST", {"words": "cat", "preview": True}, db="Word")
        self.assertEqual((r["total"], r["sample"][0]["norwegian"]), (1, "My cat sleeps."))
        self.call("dbs", "POST", {"name": "Zh", "target": "zh-CN", "translation": ""})     # no spaces between words, no translation
        self.call("sentences", "POST", {"norwegian": "我喜欢咖啡。", "english": "coffee"}, db="Zh")
        for words, n in (("咖啡", 1), ("茶", 0), ("coffee", 0)):
            self.assertEqual(self.call("practice/queue", "POST", {"words": words, "preview": True}, db="Zh")[1]["total"], n)

    def test_voices(self):
        self.assertEqual(languages.voice_for("es", "finn,es-MX-DaliaNeural"), "es-MX-DaliaNeural")
        self.assertEqual(languages.voice_for("no", "finn,es-MX-DaliaNeural"), "finn")
        self.assertEqual(languages.voice_for("en", "finn"), "en-GB-SoniaNeural")
        old, tts.HAS_EDGE = tts.HAS_EDGE, True
        try:
            self.assertEqual((tts.sound_id("no", "auto", ""), tts.sound_id("en", "auto", "")), ("pernille", "edge-en"))   # old audio names
            self.assertEqual(tts.sound_id("en", "auto", "en-US-AriaNeural"), "en-US-AriaNeural")
        finally:
            tts.HAS_EDGE = old

    def test_vowel_signs_make_different_sentences(self):
        self.assertNotEqual(textutil.dup_key("कि"), textutil.dup_key("की"))
        self.assertEqual(textutil.dup_key("Jeg har en bil!"), textutil.dup_key("jeg har en bil"))

    def test_anki_deck_in_another_language(self):
        self.make("Arab", "ar", "en", "Arabic,English\nأين المحطة؟,Where is the station?\n")
        r = self.call("sentences", db="Arab")[1]["rows"][0]
        with database.session("Arab") as con:
            tts.store(con, tts.audio_name(r["norwegian"], "ar", "google"), "tts", clip(50))
        self.call("anki/build", "POST", {"name": "Arabic", "deck_id": "1733111222444", "types": list(anki.TYPE_KEYS), "engine": "google",
                                         "all_matching": True, "formats": ["apkg", "html"]}, db="Arab")
        s = self.wait("anki/status")
        self.assertEqual((s["error"], s["notes"], s["cards"]), ("", 1, 4))
        with tempfile.TemporaryDirectory() as tmp:
            with urllib.request.urlopen(self.base + "/api/anki/file?db=Arab&kind=apkg") as f:
                (Path(tmp) / "d.apkg").write_bytes(f.read())
            with zipfile.ZipFile(str(Path(tmp) / "d.apkg")) as z:
                z.extract("collection.anki2", tmp)
            con = sqlite3.connect(str(Path(tmp) / "collection.anki2"))
            model = json.loads(con.execute("SELECT models FROM col").fetchone()[0])
            flds, tags = con.execute("SELECT flds, tags FROM notes").fetchone()
            con.close()
        self.assertEqual(list(model), [str(anki.LAB_MODEL_ID)])
        v = dict(zip(anki.LAB_FIELDS, flds.split("\x1f")))
        self.assertEqual((v["Sentence"], v["Translation"], v["Language"], v["LanguageCode"]), ("أين المحطة؟", "Where is the station?", "Arabic", "ar-SA"))
        self.assertIn("sentence_lab", tags)
        # cards made in one language keep it
        self.assertEqual(self.call("dbs/languages", "POST", {"name": "Arab", "target": "fa", "translation": "en"})[0], 409)

    def test_the_norwegian_note_type_never_changes(self):
        self.assertEqual((anki.MODEL_ID, anki.MODEL_NAME, anki.NORSK.tag), (1733000000001, "Norsk Trainer", "norsk_trainer"))
        self.assertIs(anki.note_type(("no", "en")), anki.NORSK)
        self.assertEqual(anki.FIELDS[:4], ["Norwegian", "English", "Audio", "EnglishAudio"])

    def test_mp3_drill(self):
        self.make("Drill", "es", "en", "Spanish,English\nHola.,Hello.\nAdiós.,Bye.\nSin audio.,No audio.\n")
        with database.session("Drill") as con:
            for lang, texts in (("es", ("Hola.", "Adiós.")), ("en", ("Hello.", "Bye."))):
                for t in texts:
                    tts.store(con, tts.audio_name(t, lang, "google"), "tts", b"ID3\3\0\0\0\0\0\0" + clip(50))
        body = {"all_matching": True, "engine": "google", "style": "repeat", "repeats": 2, "pause": 1, "translation": "after"}
        p = self.call("drill/plan", "POST", body, db="Drill")[1]
        self.assertEqual((p["sentences"], p["missing"]), (3, 2))
        old = tts._make
        tts._make = lambda *a: (_ for _ in ()).throw(RuntimeError("offline"))
        try:
            self.call("drill/start", "POST", body, db="Drill")
            s = self.wait("drill/status")
        finally:
            tts._make = old
        self.assertEqual((s["error"], s["sentences"], s["failed"]), ("", 2, 1))
        with urllib.request.urlopen(self.base + "/api/drill/file?kind=mp3") as f:
            data = f.read()
        frames, fmt = drill.mp3_frames(data)
        self.assertEqual(fmt, (24000, 1))
        self.assertEqual(sum(1 for x in frames if x == FRAME), 2 * 3 * 50)        # two sentences: twice the text, once the translation
        self.assertEqual(int(len(frames) * drill.FRAME_SEC), s["seconds"])
        with urllib.request.urlopen(self.base + "/api/drill/file?kind=lrc") as f:
            self.assertIn("[00:00.60]Hola. / Hello.", f.read().decode("utf-8"))

    def test_drill_styles(self):
        o = {"style": "recall", "translation": "before", "repeats": 1, "pause": 1.5, "slow": False}
        self.assertEqual([k for k, _ in drill.script(o, 2)], ["trans", "pause", "text", "pause"])
        self.assertAlmostEqual(drill.script(o, 2)[1][1], 3.4)
        o.update(style="listen", translation="after", repeats=2)
        self.assertEqual([k for k, _ in drill.script(o, 2)], ["text", "pause", "text", "pause", "trans", "pause"])
