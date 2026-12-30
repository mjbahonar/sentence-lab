"""Everything optional that can be downloaded, or that is already on the computer and only needs its place.

Settings > Programs and folders shows status(). install() works through a queue in the background (one at a time):
a package goes through pip into the Python that runs the app, a speech model into the models folder.
On the very first start the missing packages are installed by themselves (first()).
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from importlib import invalidate_caches

from . import dictionary, drill, settings, shortcut, speech, tts
from .config import DATA_DIR
from .errors import ApiError

NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}
PACKAGES = {"edge": "edge-tts", "whisper": "faster-whisper", "ffmpeg": "imageio-ffmpeg", "tiny": "wasmtime"}       # imageio-ffmpeg brings the ffmpeg program with it
MODELS = (("tiny", 78 * 10 ** 6), ("base", 148 * 10 ** 6), ("small", 484 * 10 ** 6), ("medium", 1530 * 10 ** 6),
          ("large-v3-turbo", 1620 * 10 ** 6), ("large-v3", 3090 * 10 ** 6), ("nb-whisper-medium", 3060 * 10 ** 6),
          (speech.TINY, 114 * 10 ** 6))      # offered, with their size
_LOCK = threading.RLock()
JOB = {"items": [], "running": False}                   # an item: {id, state: waiting | running | done | failed | stopped, line, percent, error}
_NOW = {}                                               # "p": the running process


# ---------------------------------------------------------------- what is there
def _version(package):
    try:
        from importlib.metadata import version
        return version(package)
    except Exception:
        return ""


def status():
    """Without the dictionary: looking into its large files can take half a minute (GET /api/dict/status)."""
    whisper, ffmpeg, models = speech.python(), drill.find_ffmpeg(), speech.models()
    known = [n for n, _ in MODELS]
    folder = speech.folder()
    return {
        "edge": {"ok": tts.HAS_EDGE, "version": _version("edge-tts")},
        "whisper": {"ok": bool(whisper), "version": _version("faster-whisper") if whisper == sys.executable else "", "python": whisper or "",
                    "own": bool(settings.get("whisper_python"))},
        "ffmpeg": {"ok": bool(ffmpeg), "path": ffmpeg or "", "own": bool(settings.get("ffmpeg"))},
        "models": {"folder": str(folder), "own": bool(settings.get("models_folder")), "free": _free(folder),
                   "list": [{"name": n, "size": s, "ok": n in models and (n != speech.TINY or speech.has_tiny()), "path": str(folder / n)} for n, s in MODELS]
                   + [{"name": n, "size": 0, "ok": True, "path": str(folder / n)} for n in models if n not in known],
                   "auto": speech.autos(), "knows": {k: list(v) for k, v in speech.KNOWS.items()}},
        "data": str(DATA_DIR),
        "icon": shortcut.places(),
        "job": job(),
    }


def _free(folder):
    while not folder.is_dir() and folder != folder.parent:
        folder = folder.parent
    try:
        return shutil.disk_usage(str(folder)).free
    except OSError:
        return 0


# ---------------------------------------------------------------- the queue
def job():
    with _LOCK:
        return {"running": JOB["running"], "items": [dict(x) for x in JOB["items"]]}


def install(ids):
    """Add packages ("edge", "whisper", "ffmpeg", "tiny") and models ("model:small") to the queue. An installed package is updated."""
    sizes = dict(MODELS)
    for i in ids if isinstance(ids, list) and ids else [None]:
        if not isinstance(i, str) or i not in PACKAGES and i[6:] not in sizes or i not in PACKAGES and not i.startswith("model:"):
            raise ApiError(400, "Unknown download.")
    need = sum(sizes[i[6:]] for i in ids if i.startswith("model:"))
    if need and _free(speech.folder()) < need * 1.05:
        raise ApiError(400, "There is not enough free space on the disk of the models folder (%.1f GB needed)." % (need / 1e9))
    with _LOCK:
        busy = {x["id"] for x in JOB["items"] if x["state"] in ("waiting", "running")}
        ids = [i for i in dict.fromkeys(ids) if i not in busy]
        JOB["items"] = [x for x in JOB["items"] if x["id"] not in ids] + [
            {"id": i, "state": "waiting", "line": "", "percent": None, "error": ""} for i in ids]
        if ids and not JOB["running"]:
            JOB["running"] = True
            threading.Thread(target=_work, daemon=True).start()
    return job()


def cancel():
    with _LOCK:
        for x in JOB["items"]:
            if x["state"] in ("waiting", "running"):
                x["state"] = "stopped"
        p = _NOW.get("p")
        if p and p.poll() is None:
            p.kill()
    return job()


def _work():
    while True:
        with _LOCK:
            item = next((x for x in JOB["items"] if x["state"] == "waiting"), None)
            if not item:
                JOB["running"] = False
                return
            item["state"] = "running"
        try:
            (_model if item["id"].startswith("model:") else _package)(item)
            state, error = "done", ""
        except Exception as e:
            state, error = "failed", str(e) or type(e).__name__
        with _LOCK:
            if item["state"] != "stopped":
                item.update(state=state, error=error, line="", percent=None)


def _stream(cmd, item):
    """Run a program, keep its last line in item["line"], and return (exit code, all its lines)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    with _LOCK:
        if item["state"] == "stopped":
            raise RuntimeError("Stopped.")
        p = _NOW["p"] = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         universal_newlines=True, encoding="utf-8", errors="replace", env=env, **NO_WINDOW)
    lines = []
    with p.stdout:
        for line in p.stdout:
            if line.strip():
                lines.append(line.strip())
                item["line"] = line.strip()[:160]
    return p.wait(), lines


def _package(item, id_=""):
    id_ = id_ or item["id"]
    if id_ in ("whisper", "tiny"):
        with speech.closed():
            return _pip(item, id_)
    return _pip(item, id_)


def _pip(item, id_):
    name, py = PACKAGES[id_], sys.executable
    if id_ == "whisper":
        py = speech.python() or py                      # an update goes where the package is
    cmd = [py, "-m", "pip", "install", "--upgrade", "--no-input", "--disable-pip-version-check", name]
    code, lines = _stream(cmd, item)
    if code and any("No module named pip" in x for x in lines):
        _stream([py, "-m", "ensurepip", "--user"], item)
        code, lines = _stream(cmd, item)
    if code:
        if any("externally-managed-environment" in x for x in lines):
            raise RuntimeError("This Python belongs to the system and takes no packages. Make an own one for the app "
                               "(python3 -m venv .venv) and start run.py with it.")
        raise RuntimeError(next((x for x in reversed(lines) if x.upper().startswith("ERROR")), lines[-1] if lines else "pip did not work."))
    _see_new_packages()
    if id_ == "edge":
        tts.load_edge()
    elif id_ == "whisper":
        speech._PY.clear()


def _see_new_packages():
    """pip may have made the user's package folder just now; Python looks for it only when it starts."""
    import site
    try:
        folder = site.getusersitepackages()
        if site.ENABLE_USER_SITE is not False and os.path.isdir(folder) and folder not in sys.path:
            site.addsitedir(folder)
    except Exception:
        pass
    invalidate_caches()


def _model(item):
    name = item["id"][6:]
    to, size = speech.folder() / name, dict(MODELS)[name]
    if name == speech.TINY:
        if not speech.has_tiny():
            _package(item, "tiny")                      # one button: also what runs it
    elif not speech.python():
        raise RuntimeError("Install speech recognition first.")
    to.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        if item["state"] == "stopped":
            return
        p = _NOW["p"] = speech.download(name, stderr=subprocess.STDOUT, **NO_WINDOW)
    answer = {}
    reader = threading.Thread(target=lambda: answer.update(speech._read(p)), daemon=True)
    reader.start()
    while reader.is_alive():                            # its size on the disk is the progress
        done = 0
        for folder, _, files in os.walk(str(to)):
            for f in files:
                try:
                    done += os.path.getsize(os.path.join(folder, f))
                except OSError:
                    pass
        item.update(percent=min(99, done * 100 // size), line="")
        reader.join(1)
    p.communicate()
    if not answer.get("ready"):
        raise RuntimeError(answer.get("error") or "The download stopped.")


# ---------------------------------------------------------------- first start
def first():
    """Called by the page. Only the first time: install the packages that are missing, and show the window about it."""
    with _LOCK:
        if settings.get("setup_done"):
            return {"show": False}
        settings.put("setup_done", True)
    missing = [i for i, there in (("edge", tts.HAS_EDGE), ("whisper", speech.python()), ("ffmpeg", drill.find_ffmpeg())) if not there]
    if missing:
        install(missing)
    return {"show": bool(missing or not speech.models())}


# ---------------------------------------------------------------- places on this computer
def set_path(key, path):
    """Use what is already on this computer; an empty path = find it automatically."""
    path = str(path or "").strip().strip('"')
    full = os.path.abspath(os.path.expanduser(path)) if path else ""
    if key == "dict":
        dictionary.set_folder(path)
    elif key == "models":
        if full and not os.path.isdir(full):
            raise ApiError(400, "That folder does not exist.")
        if full and os.path.isfile(os.path.join(full, "model.bin")):        # the folder of one model
            full = os.path.dirname(full)
        with speech._LOCK:
            speech._stop()
            settings.put("models_folder", full)
    elif key == "ffmpeg":
        full = _program(full, "ffmpeg", ("", "bin"))
        if full and "ffmpeg version" not in _output([full, "-version"]):
            raise ApiError(400, "This is not a working ffmpeg.")
        settings.put("ffmpeg", full)
    elif key == "whisper":
        full = _program(full, "python", ("", "bin", "Scripts"))
        if full and not speech.has_whisper(full):
            raise ApiError(400, "This Python does not have faster-whisper.")
        settings.put("whisper_python", full)
        with speech._LOCK:
            speech._stop()
            speech._PY.clear()
    else:
        raise ApiError(400, "Unknown setting.")
    return status()


def _program(path, name, subfolders):
    """The program itself, also when its folder was given. Only a program with that name is ever started."""
    if not path:
        return ""
    names = [name + ".exe"] if os.name == "nt" else [name, name + "3"]
    if os.path.isdir(path):
        path = next((p for p in (os.path.join(path, s, n) for s in subfolders for n in names) if os.path.isfile(p)), path)
    if not os.path.isfile(path) or not re.match(name + r"[\d.]*(\.exe)?$", os.path.basename(path), re.I):
        raise ApiError(400, "There is no %s there." % name)
    return path


def _output(cmd):
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20, **NO_WINDOW)
        return r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


PICK = """
import sys, tkinter as tk
from tkinter import filedialog as f
root = tk.Tk(); root.withdraw(); root.attributes('-topmost', True)
start = sys.argv[2] or None
p = f.askopenfilename(parent=root, title=sys.argv[3], initialdir=start) if sys.argv[1] == 'file' else f.askdirectory(parent=root, title=sys.argv[3], initialdir=start)
sys.stdout.buffer.write(('@@' + (p or '')).encode('utf-8'))
"""
_PICKING = threading.Lock()


def pick(key, current):
    """The folder (or file) window of the system. Returns {"path": ""} when it was closed."""
    kind, title = {"ffmpeg": ("file", "Choose ffmpeg"), "whisper": ("file", "Choose python with faster-whisper"), "models": ("folder", "Choose the folder with the speech models"),
                   "dict": ("folder", "Choose the folder with the dictionaries")}.get(key, ("folder", "Choose a folder"))
    current = str(current or "")
    start = current if os.path.isdir(current) else os.path.dirname(current)
    if not _PICKING.acquire(False):
        raise ApiError(409, "A window is already open. Look for it behind the other windows.")
    try:
        r = subprocess.run([sys.executable, "-c", PICK, kind, start if os.path.isdir(start) else "", title], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **NO_WINDOW)
    finally:
        _PICKING.release()
    out = r.stdout.decode("utf-8", "replace")
    if "@@" not in out:
        raise ApiError(503, "The window could not be opened. Paste the path instead.")
    path = out.split("@@", 1)[1].strip()
    return {"path": os.path.normpath(path) if path else ""}


def open_data(what=""):
    """The folder of the databases, or of the speech models."""
    path = speech.folder() if what == "models" else DATA_DIR
    try:
        path.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(path))
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
    except OSError as e:
        raise ApiError(503, "The folder could not be opened: %s" % e)
    return {"ok": True}


def wait(seconds=60):
    """For tests: until the queue is empty."""
    end = time.time() + seconds
    while JOB["running"] and time.time() < end:
        time.sleep(0.05)
    return job()
