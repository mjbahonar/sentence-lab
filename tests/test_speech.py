"""Check my words: the process around Whisper and TinyASR, with a small fake program in its place."""
import gzip
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

from harness import _TMP, AppCase
from sentence_lab import config, speech, tiny_worker, whisper_worker

FAKE = '''import json, sys
def say(**kw): print("@@" + json.dumps(kw), flush=True)
model = json.loads(sys.argv[1])["model"]
if model.endswith("broken"):
    say(error="no such model"); sys.exit(1)
print("a warning"); say(ready=True)
for n, line in enumerate(sys.stdin):
    q = json.loads(line)
    if q["pcm"] == "die": sys.exit(1)
    say(text="%s %s %s %d" % (q["pcm"], q["lang"], q["digits"], n))
'''


class SpeechTest(AppCase):
    def setUp(self):
        self.old = speech.MODELS_DIR, speech.WORKER, dict(speech._PY)
        root = Path(_TMP.name) / "speech"
        root.mkdir(exist_ok=True)
        (root / "fake.py").write_text(FAKE, encoding="utf-8")
        speech.MODELS_DIR, speech.WORKER = root / "models", root / "fake.py"
        speech._PY["path"] = sys.executable

    def tearDown(self):
        speech._stop()
        if speech._NOW.get("timer"):
            speech._NOW["timer"].cancel()
        speech.MODELS_DIR, speech.WORKER = self.old[:2]
        speech._PY.clear()
        speech._PY.update(self.old[2])

    def add(self, *names):
        for n in names:
            d = speech.MODELS_DIR / n
            d.mkdir(parents=True, exist_ok=True)
            (d / "model.bin").write_bytes(b"x")

    def test_check(self):
        say = lambda pcm="AAAA", lang="no", model="", **kw: self.call("speech/check", "POST", dict(pcm=pcm, lang=lang, model=model, **kw))
        st, r = say()
        self.assertEqual(st, 503)                       # no model: says how to get one
        self.assertIn("Programs and folders", r["error"])
        self.add("small", "large-v3-turbo", "broken")
        st, r = self.call("speech")
        self.assertEqual((st, r["models"], r["package"]), (200, ["large-v3-turbo", "small", "broken"], True))
        self.assertEqual(say(), (200, {"text": "AAAA no False 0", "model": "large-v3-turbo"}))
        self.assertEqual(say("BBBB", "zh-CN", digits=True)[1]["text"], "BBBB zh True 1")        # the same process
        self.assertEqual(self.call("speech/warm", "POST", {"model": "small"})[1]["model"], "small")
        self.assertEqual(say(model="small")[1]["model"], "small")
        self.assertEqual(say(model="../../x")[1]["model"], "large-v3-turbo")                    # only folders in models/
        self.add("nb-whisper-medium")                   # made for Norwegian: the default there and nowhere else
        self.assertEqual([say(lang=x)[1]["model"] for x in ("no", "en")], ["nb-whisper-medium", "large-v3-turbo"])
        self.assertEqual(say(model="small")[1]["model"], "small")
        self.assertEqual(self.call("speech/warm", "POST", {"lang": "no"})[1]["model"], "nb-whisper-medium")
        self.assertEqual(self.call("speech")[1]["auto"], {"": "large-v3-turbo", "no": "nb-whisper-medium", "en": "large-v3-turbo", "fa": "large-v3-turbo"})
        self.assertEqual(say("die")[0], 503)
        self.assertEqual(say()[0], 200)                 # starts again after a crash
        st, r = say(model="broken")
        self.assertEqual(st, 503)
        self.assertIn("no such model", r["error"])
        for bad in ({"pcm": ""}, {"pcm": 5}, {"lang": "xx"}, {"pcm": "A" * (speech.MAX_PCM + 1)}):
            self.assertEqual(say(**bad)[0], 400)

    def test_tinyasr(self):
        say = lambda lang, model="": self.call("speech/check", "POST", dict(pcm="AAAA", lang=lang, model=model))
        self.add(speech.TINY)                           # not one of its files is there yet
        with mock.patch.object(speech, "TINY_WORKER", speech.WORKER), mock.patch.object(speech, "has_tiny", lambda: True):
            self.assertNotIn(speech.TINY, speech.models())
            for f in tiny_worker.FILES:
                (speech.MODELS_DIR / speech.TINY / f).write_bytes(b"x")
            old = {m for m in speech.models() if m != speech.TINY}
            with mock.patch.object(speech, "python", lambda: None):                     # without Whisper
                self.assertEqual(self.call("speech")[1]["models"], [speech.TINY])
                self.assertEqual([say(x)[0] for x in ("no", "en", "fa", "de")], [200, 200, 200, 503])
            self.add("small")
            self.assertEqual(say("en", speech.TINY)[1]["model"], speech.TINY)           # chosen
            self.assertNotEqual(say("en")[1]["model"], speech.TINY)                     # never by itself when there is another
            self.assertNotEqual(say("de", speech.TINY)[1]["model"], speech.TINY)        # not one of its languages
            self.assertNotIn(speech.TINY, self.call("speech/warm", "POST", {"lang": "de"})[1]["models"])
            self.assertTrue(old <= set(speech.models()))
        with mock.patch.object(speech, "has_tiny", lambda: False):
            self.assertNotIn(speech.TINY, self.call("speech")[1]["models"])
        for f in tiny_worker.FILES:
            (speech.MODELS_DIR / speech.TINY / f).unlink()

    def test_tinyasr_text(self):
        self.assertEqual(tiny_worker.spell("Han har 3 barn, 21 bøker og 100 kr.", "no"), "Han har tre barn, tjueen bøker og 100 kr.")
        self.assertEqual(tiny_worker.spell("20 years, 42! At 10:30, 3.5 or 5%", "en"), "twenty years, forty-two! At 10:30, 3.5 or 5%")
        self.assertEqual(tiny_worker.spell("ما ۲۰ سال و ۲۱ روز", "fa"), "ما بیست سال و بیست و یک روز")
        self.assertEqual(tiny_worker.join([{"text": "Hei"}, {"text": "du"}, {"text": ".", "join": True}]), "Hei du.")

    def test_lead_in(self):
        t = tiny_worker.Tiny.__new__(tiny_worker.Tiny)
        lead = len(gzip.open(tiny_worker.LEAD).read()) / 32000
        self.assertTrue(2 < lead < 5)

        def hear(pcm, lang):
            at = 0.25 + (lead if len(pcm) > 24000 + 3200 else 0)
            if at > 1:
                yield [{"text": "Hun", "start": 0.4, "end": 0.6}]
            yield [{"text": "jeg", "start": at + 0.1, "end": at + 0.2}, {"text": "har", "start": at + 0.3, "end": at + 0.4}]
        t.hear = hear
        t.norwegian = {"words": set()}
        self.assertEqual([t.short(bytes(3200), x) for x in ("no", "en")], ["Jeg har", "Jeg har"])      # the words of the lead-in are gone

    def test_no_english_in_norwegian(self):
        with open(tiny_worker.NOT_NORWEGIAN, encoding="utf-8") as f:
            wrong = json.load(f)
        self.assertTrue({"the", "are", "or", "no", "dire", "wagon", "handled"} <= set(wrong["words"]))
        self.assertFalse({"i", "to", "for", "her", "is", "under", "taxi", "jobb", "br\u00f8d"} & set(wrong["words"]))
        t = tiny_worker.Tiny.__new__(tiny_worker.Tiny)
        t.norwegian, asked = {"words": {"we", "job", "broad"}}, []
        t.forbid = lambda words: asked.append(set(words))
        self.assertEqual(t.without_english("We job til byen.", lambda: "Vi jobber til byen."), "Vi jobber til byen.")
        self.assertEqual(asked, [{"we", "job"}, set()])                 # and the next recording starts afresh
        self.assertEqual(t.without_english("De broad.", lambda: "De broad."), "De")
        self.assertEqual(t.without_english("De broad.", lambda: ""), "De")

    def test_worker_helpers(self):
        self.assertTrue(whisper_worker.repeats("Is it? Is it?"))
        self.assertFalse(whisper_worker.repeats("Is it here?"))
        self.assertIn("models/", (config.PROJECT_ROOT / ".gitignore").read_text())      # never in git
        self.assertIn("not the name", speech.get_model("../x"))


if __name__ == "__main__":
    unittest.main()
