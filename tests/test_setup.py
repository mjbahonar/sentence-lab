"""Programs and folders: the download queue and the places chosen in Settings. pip and Whisper are small fakes, nothing is downloaded."""
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

from harness import _TMP, AppCase
from sentence_lab import config, drill, extras, settings, shortcut, speech, tts

FAKE = '''import json, os, sys
a = json.loads(sys.argv[1])
os.makedirs(a["to"], exist_ok=True)
open(os.path.join(a["to"], "model.bin"), "wb").write(b"x" * 100)
print("@@" + json.dumps({"ready": True} if "small" in a["to"] else {"error": "no internet"}), flush=True)
'''


class SetupTest(AppCase):
    def setUp(self):
        self.root = Path(_TMP.name) / "setup"
        self.root.mkdir()
        (self.root / "fake.py").write_text(FAKE, encoding="utf-8")
        extras.JOB.update(items=[], running=False)
        self.patches = [mock.patch.object(speech, "MODELS_DIR", self.root / "models"), mock.patch.object(speech, "WORKER", self.root / "fake.py"),
                        mock.patch.object(speech, "python", lambda: sys.executable)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        extras.cancel()
        extras.wait()
        for p in self.patches:
            p.stop()
        for k in ("models_folder", "ffmpeg", "whisper_python", "setup_done"):
            settings.put(k, "")
        shutil.rmtree(str(self.root))

    def post(self, route, **body):
        return self.call("setup/" + route, "POST", body)

    def states(self):
        return {x["id"]: (x["state"], x["error"]) for x in extras.wait()["items"]}

    def test_status_names_everything(self):
        st, d = self.call("setup")
        self.assertEqual(st, 200)
        self.assertEqual(set(d), {"edge", "whisper", "ffmpeg", "models", "data", "icon", "job"})
        self.assertEqual([m["name"] for m in d["models"]["list"]], ["tiny", "base", "small", "medium", "large-v3-turbo", "large-v3", "nb-whisper-medium", "tinyasr"])
        self.assertEqual(d["data"], str(config.DATA_DIR))

    def test_packages(self):
        seen = []

        def stream(cmd, item):
            seen.append(cmd)
            return (1, ["ERROR: no internet"]) if cmd[-1] == "faster-whisper" else (0, ["ok"])
        with mock.patch.object(extras, "_stream", stream):
            self.assertEqual(self.post("install", items=["edge", "whisper", "ffmpeg", "edge"])[0], 200)
            self.assertEqual(self.states(), {"edge": ("done", ""), "whisper": ("failed", "ERROR: no internet"), "ffmpeg": ("done", "")})
        self.assertEqual([c[-1] for c in seen], ["edge-tts", "faster-whisper", "imageio-ffmpeg"])
        self.assertEqual(seen[0][:4], [sys.executable, "-m", "pip", "install"])
        for bad in ([], None, ["x"], ["model:../x"], [5], ["edge", "numpy"]):
            self.assertEqual(self.post("install", items=bad)[0], 400)

    def test_models(self):
        self.post("install", items=["model:small", "model:large-v3-turbo"])
        self.assertEqual(self.states(), {"model:small": ("done", ""), "model:large-v3-turbo": ("failed", "no internet")})
        self.assertIn("small", speech.models())
        with mock.patch.object(extras, "_free", lambda f: 10 ** 9):
            st, r = self.post("install", items=["model:nb-whisper-medium"])
        self.assertEqual(st, 400)
        self.assertIn("free space", r["error"])

    def test_tinyasr(self):
        seen = []
        with mock.patch.object(extras, "_stream", lambda cmd, item: seen.append(cmd[-1]) or (0, [])), \
                mock.patch.object(speech, "TINY_WORKER", speech.WORKER), mock.patch.object(speech, "has_tiny", lambda: False):
            self.post("install", items=["model:tinyasr"])
            self.assertEqual(self.states(), {"model:tinyasr": ("failed", "no internet")})
        self.assertEqual(seen, ["wasmtime"])            # one button: also the package that runs it

    def test_stop(self):
        real = extras._stream
        with mock.patch.object(extras, "_stream", lambda cmd, item: real([sys.executable, "-c", "import time;print('x',flush=True);time.sleep(30)"], item)):
            self.post("install", items=["edge", "ffmpeg"])
            self.assertEqual([x["state"] for x in self.post("cancel")[1]["items"]], ["stopped", "stopped"])
            self.assertEqual({s for s, _ in self.states().values()}, {"stopped"})
        self.assertFalse(extras.JOB["running"])

    def test_first_start_only_once(self):
        with mock.patch.object(extras, "_stream", lambda cmd, item: (0, [])), mock.patch.object(tts, "HAS_EDGE", False):
            self.assertEqual(self.post("first")[1], {"show": True})
            self.assertIn("edge", self.states())
            extras.JOB["items"] = []
            self.assertEqual(self.post("first")[1], {"show": False})
            self.assertEqual(self.states(), {})

    def test_places(self):
        there = self.root / "elsewhere"
        (there / "small").mkdir(parents=True)
        (there / "small" / "model.bin").write_bytes(b"x")
        self.assertEqual(self.post("path", key="models", path=str(there / "small"))[1]["models"]["folder"], str(there))     # one model: its parent
        self.assertEqual(speech.models(), ["small"])
        self.assertEqual(self.post("path", key="models", path="")[1]["models"]["folder"], str(self.root / "models"))
        for key, path in (("models", "/no/such"), ("ffmpeg", str(there)), ("ffmpeg", sys.executable), ("whisper", str(there)), ("dict", str(there)), ("x", "")):
            self.assertEqual(self.post("path", key=key, path=path)[0], 400, (key, path))
        fake = self.root / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        fake.write_bytes(b"x")
        with mock.patch.object(extras, "_output", lambda cmd: "ffmpeg version 7"):
            self.assertEqual(self.post("path", key="ffmpeg", path=str(self.root))[0], 200)                                  # its folder is enough
        self.assertEqual(drill.find_ffmpeg(), str(fake))
        with mock.patch.object(speech, "has_whisper", lambda p: True):
            self.assertEqual(self.post("path", key="whisper", path=sys.executable)[0], 200)
        self.assertEqual(settings.get("whisper_python"), sys.executable)

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_icon(self):
        with mock.patch.object(shortcut, "folders", lambda: {"menu": self.root, "desktop": self.root / "none"}):
            self.assertEqual(self.post("icon", place="menu", on=True)[1]["icon"], {"menu": True, "desktop": False})
            self.assertTrue((self.root / shortcut.NAME).is_file())
            self.assertEqual(self.post("icon", place="menu", on=False)[1]["icon"], {"menu": False, "desktop": False})
            self.assertEqual(self.post("icon", place="x", on=True)[0], 400)
        self.assertEqual(set(shortcut.folders()), {"menu", "desktop"})


if __name__ == "__main__":
    unittest.main()
