"""Check my words (Shadowing): what a speech model hears in a short recording. Optional, like edge-tts.

Two kinds of models: Whisper (whisper_worker.py) and TinyASR (tiny_worker.py). Both workers speak the same way.

The app itself never imports faster-whisper. One `whisper_worker.py` process, run by a Python that has the
package, is kept with its model loaded, because loading takes 10 to 30 seconds. It ends when the app ends
(its stdin closes) or after IDLE seconds without work, to give the memory back.
Recordings go through here in memory only; nothing is written to disk.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

from . import settings
from .config import MODELS_DIR, PACKAGE_DIR
from .errors import ApiError
from .languages import BY_CODE
from .tiny_worker import FILES, PACKS

IDLE = 900
MAX_PCM = 4 * 1024 * 1024                               # base64 of about 95 seconds
BEST = ("large-v3-turbo", "small", "medium", "large-v3", "base", "tiny")     # the first one that is there is the default
MADE_FOR = (("nb-whisper-", "no"),)                     # (start of the name, language): models that are good at one language only
WHISPER_CODE = {"zh-CN": "zh", "zh-TW": "zh", "fil": "tl", "jv": "jw"}       # other languages have the same code
WORKER = PACKAGE_DIR / "whisper_worker.py"
TINY = "tinyasr"                                        # the folder of TinyASR in folder(); it runs with the Python of the app and its package wasmtime
TINY_WORKER = PACKAGE_DIR / "tiny_worker.py"
KNOWS = {TINY: tuple(PACKS)}                            # models that cannot be used for any other language
_NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}
_LOCK = threading.Lock()
_NOW = {}                                               # "p": the running worker, "model": its name, "timer": the idle timer
_PY = {}                                                # "path": the Python that has faster-whisper


def folder():
    """The folder chosen in Settings, else models/ of the app."""
    own = settings.get("models_folder")
    return Path(own) if own and os.path.isdir(own) else MODELS_DIR


def models():
    """Names of the folders in folder() that hold a model, best first."""
    have = [p.parent.name for p in folder().glob("*/model.bin") if p.parent.name != TINY]
    tiny = [TINY] if all((folder() / TINY / f).is_file() for f in FILES) else []
    return sorted(have, key=lambda n: (BEST.index(n) if n in BEST else len(BEST), n)) + tiny


def has_tiny():
    """The package that runs TinyASR is there."""
    return bool(importlib.util.find_spec("wasmtime"))


def usable(lang=None):
    """The models that can be used now (for this language)."""
    whisper, tiny = bool(python()), has_tiny()
    return [m for m in models() if (tiny if m == TINY else whisper) and (lang is None or lang in KNOWS.get(m, (lang,)))]


def made_for(model):
    return next((lang for start, lang in MADE_FOR if model.startswith(start)), None)


def default(lang):
    """The model for a language when nobody chose one: a model made for it, else the best general one.
    TinyASR only when there is no other: it hears an accent less well."""
    have = usable(lang or None)
    for fits in (lang, None):
        for m in have:
            if made_for(m) == fits and m != TINY:
                return m
    return (have[-1] if TINY in have and lang else have[0]) if have else ""


def autos():
    """The automatic model of each language; "" = every other language."""
    return dict({"": default("")}, **{lang: default(lang) for lang in PACKS})


def _pythons():
    if settings.get("whisper_python"):                  # chosen in Settings
        yield settings.get("whisper_python")
    yield sys.executable
    if os.name == "nt" and shutil.which("py"):
        try:
            out = subprocess.run(["py", "-0p"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, **_NO_WINDOW).stdout
            for m in re.finditer(r"([A-Za-z]:\\[^\r\n*]*?python\.exe)", out.decode("utf-8", "replace")):
                yield m.group(1).strip()
        except (OSError, subprocess.SubprocessError):
            pass
    for name in ("python3", "python"):
        p = shutil.which(name)
        if p and "WindowsApps" not in p:
            yield p


def has_whisper(path):
    code = "import importlib.util as u,sys;sys.exit(0 if u.find_spec('faster_whisper') else 3)"
    try:
        return subprocess.run([path, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, **_NO_WINDOW).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def python():
    """A Python on this computer that has faster-whisper, or None."""
    if not _PY.get("path"):                             # a miss is looked up again: it may be installed meanwhile
        tried = set()
        for p in _pythons():
            key = os.path.normcase(os.path.abspath(p))
            if key in tried or not os.path.isfile(p):
                continue
            tried.add(key)
            if has_whisper(p):
                _PY["path"] = p
                break
    return _PY.get("path")


def status():
    """What is there and what is missing; the browser shows how to get the rest."""
    return {"package": bool(python()) or has_tiny(), "models": usable(), "python": sys.executable, "folder": str(folder()),
            "knows": {m: list(langs) for m, langs in KNOWS.items()},
            "auto": autos()}


def _need(model, lang):
    have = usable(lang or None)
    if not have:
        if not python() and not has_tiny():
            raise ApiError(503, "This needs a free package for speech recognition. Install it in Settings > Programs and folders.")
        raise ApiError(503, "There is no speech model %s yet. Download one in Settings > Programs and folders." % ("for this language" if usable() else "that can be used"))
    return model if model in have else default(lang)


def _start(args, tiny=False, **kw):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", HF_HUB_DISABLE_SYMLINKS_WARNING="1",
               HF_HUB_DISABLE_XET="1")                  # the plain downloader writes the file bit by bit: extras.py shows its size as the progress
    return subprocess.Popen([sys.executable if tiny else python(), "-u", str(TINY_WORKER if tiny else WORKER), json.dumps(args)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            universal_newlines=True, encoding="utf-8", errors="replace", env=env, **kw)


def _read(p):
    """The next answer of the worker; other output (warnings) is skipped."""
    last = ""
    for line in p.stdout:
        if line.startswith("@@"):
            return json.loads(line[2:])
        last = line.strip() or last
    return {"error": last or "Speech recognition stopped."}


def _stop():
    p = _NOW.pop("p", None)
    if p:
        p.kill()
        p.wait()
        p.stdin.close()
        p.stdout.close()


@contextmanager
def closed():
    """No worker while pip replaces its files: Windows cannot change files that are in use."""
    with _LOCK:
        _stop()
        _NOW["closed"] = True
    try:
        yield
    finally:
        _NOW.pop("closed", None)


def _worker(model):
    if _NOW.get("closed"):
        raise ApiError(503, "Speech recognition is being updated. Try again when that is done.")
    p = _NOW.get("p")
    if p and p.poll() is None and _NOW.get("model") == model:
        return p
    _stop()
    p = _start({"model": str(folder() / model)}, model == TINY, stderr=subprocess.STDOUT, **_NO_WINDOW)
    _NOW.update(p=p, model=model)
    first = _read(p)
    if not first.get("ready"):
        _stop()
        raise ApiError(503, "Speech recognition did not start: %s" % first.get("error"))
    return p


def _idle():
    if _LOCK.acquire(False):                            # busy: the timer is set again after the work
        try:
            _stop()
        finally:
            _LOCK.release()


def _timer():
    if _NOW.get("timer"):
        _NOW["timer"].cancel()
    t = _NOW["timer"] = threading.Timer(IDLE, _idle)
    t.daemon = True
    t.start()


def warm(model, lang=""):
    """Load the model in the background; a problem shows when something is checked."""
    model = _need(model, lang)

    def run():
        with _LOCK:
            try:
                _worker(model)
                _timer()
            except (ApiError, OSError, ValueError):
                pass
    threading.Thread(target=run, daemon=True).start()
    return {"model": model, "models": usable(lang or None)}


def check(model, pcm, lang, digits=False):
    """What the model hears in `pcm` (base64 of 16 kHz mono 16-bit samples), spoken in the language `lang`."""
    if not isinstance(pcm, str) or not pcm or len(pcm) > MAX_PCM or lang not in BY_CODE:
        raise ApiError(400, "The recording is empty or too long.")
    model = _need(model, lang)
    with _LOCK:
        try:
            p = _worker(model)
            p.stdin.write(json.dumps({"pcm": pcm, "lang": WHISPER_CODE.get(lang, lang), "digits": bool(digits)}) + "\n")
            p.stdin.flush()
            answer = _read(p)
        except (OSError, ValueError) as e:
            _stop()
            raise ApiError(503, "Speech recognition stopped (%s)." % e)
        _timer()
    if "text" not in answer:
        raise ApiError(503, answer.get("error") or "Speech recognition gave no answer.")
    return {"text": answer["text"], "model": model}


def download(name, **kw):
    """Start downloading a model into folder(); _read() waits for the end."""
    if name == TINY:
        return _start({"get": name, "to": str(folder() / name)}, True, **kw)
    return _start({"get": "NbAiLab/" + name if made_for(name) == "no" else name, "to": str(folder() / name)}, **kw)


def get_model(name):
    """python run.py --get-model small: download a model into models/ (the progress shows in the terminal)."""
    if not re.match(r"^[\w.-]+$", name) or name.startswith("."):
        return "This is not the name of a model: %s" % name
    if name == TINY and not has_tiny():
        return "wasmtime is not installed. Run this first:\n  %s -m pip install wasmtime" % sys.executable
    if name != TINY and not python():
        return "faster-whisper is not installed. Run this first:\n  %s -m pip install faster-whisper" % sys.executable
    print("Downloading the model %s into %s ..." % (name, folder() / name), flush=True)
    p = download(name)
    answer = _read(p)
    p.communicate()
    if not answer.get("ready"):
        return "The model could not be downloaded: %s" % answer.get("error")
    print("Done. Start the app and turn on Check my words in Shadowing. Settings has a default model for each language.")
    return None
