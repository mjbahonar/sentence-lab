"""App-wide settings kept on the server (one JSON file in the data folder).

The browser's preferences (theme, voice, last database, ...) are kept here too, under "ui": a browser
keeps its own storage per port, and the app may start on another port next time.
"""
import json
import threading

from .config import DATA_DIR
from .errors import ApiError

FILE = DATA_DIR / "settings.json"
_LOCK = threading.RLock()
UI_KEYS = ("prefs", "db", "folds", "ankiDeck", "wdeck")


def load():
    with _LOCK:     # Windows cannot replace a file while it is being read
        try:
            with open(str(FILE), encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}


def ui():
    d = get("ui")
    return d if isinstance(d, dict) else {}


def put_ui(values):
    """Save browser preferences: {key: value}, only the known keys."""
    values = {k: v for k, v in values.items() if k in UI_KEYS} if isinstance(values, dict) else {}
    if len(json.dumps(values)) > 200000:
        raise ApiError(400, "Too much data")
    with _LOCK:
        put("ui", dict(ui(), **values))
    return {"ok": True}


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
