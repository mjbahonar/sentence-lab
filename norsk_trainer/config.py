"""Paths and constants. Everything that might need tuning lives here."""
import os
from pathlib import Path

VERSION = "1.3.1"
HOST = "127.0.0.1"          # only this computer can open the app
DEFAULT_PORT = 8765         # first port to try; the next free one is used if it is busy

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
# Set the environment variable NORSK_DATA_DIR to keep your data somewhere else.
DATA_DIR = Path(os.environ.get("NORSK_DATA_DIR") or PROJECT_ROOT / "norsk_data").resolve()
DB_DIR = DATA_DIR / "databases"
AUDIO_DIR = DATA_DIR / "audio"              # only read once: older versions kept audio here (now inside each database)
RECORDINGS_DIR = DATA_DIR / "recordings"   # real recordings imported with sentences (Subtitle Studio packages)
BACKUP_DIR = DATA_DIR / "backups"
BACKUP_KEEP = 14            # daily backups kept per database
STATIC_DIR = PACKAGE_DIR / "web" / "static"

# Spaced repetition (Leitner boxes): days until the next review for boxes 0..6.
INTERVALS = [0, 1, 3, 7, 14, 30, 60]
MASTERED_BOX = 5

MAX_BODY = 40 * 1024 * 1024   # largest upload accepted (bytes)
MAX_TTS_CHARS = 400

EDGE_VOICES = {"pernille": "nb-NO-PernilleNeural", "finn": "nb-NO-FinnNeural", "iselin": "nb-NO-IselinNeural"}
EDGE_EN = "en-GB-SoniaNeural"


def ensure_dirs():
    DB_DIR.mkdir(parents=True, exist_ok=True)
