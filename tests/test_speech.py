"""Check my words: the process around Whisper, with a small fake program in its place."""
import sys
import unittest
from pathlib import Path

from harness import _TMP, AppCase
from sentence_lab import config, speech, whisper_worker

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
        self.assertEqual(self.call("speech")[1]["auto"], {"": "large-v3-turbo", "no": "nb-whisper-medium"})
        self.assertEqual(say("die")[0], 503)
        self.assertEqual(say()[0], 200)                 # starts again after a crash
        st, r = say(model="broken")
        self.assertEqual(st, 503)
        self.assertIn("no such model", r["error"])
        for bad in ({"pcm": ""}, {"pcm": 5}, {"lang": "xx"}, {"pcm": "A" * (speech.MAX_PCM + 1)}):
            self.assertEqual(say(**bad)[0], 400)

    def test_worker_helpers(self):
        self.assertTrue(whisper_worker.repeats("Is it? Is it?"))
        self.assertFalse(whisper_worker.repeats("Is it here?"))
        self.assertIn("models/", (config.PROJECT_ROOT / ".gitignore").read_text())      # never in git
        self.assertIn("not the name", speech.get_model("../x"))


if __name__ == "__main__":
    unittest.main()
