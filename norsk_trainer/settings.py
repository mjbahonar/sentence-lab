"""App-wide settings kept on the server (one JSON file in the data folder).

Browser preferences (theme, voice, ...) stay in the browser; only things the server needs live here.
"""
import json
import threading

from .config import DATA_DIR

FILE = DATA_DIR / "settings.json"
_LOCK = threading.Lock()


def load():
    try:
        with open(str(FILE), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def get(key, default=None):
    return load().get(key, default)


def put(key, value):
    with _LOCK:
        d = load()
        d[key] = value
        FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        with open(str(tmp), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        tmp.replace(FILE)
