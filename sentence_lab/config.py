"""Paths and constants. Everything that might need tuning lives here."""
import os
from pathlib import Path

VERSION = "2.4.2"
HOST = "127.0.0.1"          # only this computer can open the app
DEFAULT_PORT = 8765         # first port to try; the next free one is used if it is busy

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
# The data folder: the environment variable SENTENCE_LAB_DATA (or its old name NORSK_DATA_DIR), else the
# folder "norsk_data" of the time when the app was called Norsk Trainer, if it is there, else "lab_data".
_OLD_DATA = PROJECT_ROOT / "norsk_data"
DATA_DIR = Path(os.environ.get("SENTENCE_LAB_DATA") or os.environ.get("NORSK_DATA_DIR")
                or (_OLD_DATA if _OLD_DATA.is_dir() else PROJECT_ROOT / "lab_data")).resolve()
DB_DIR = DATA_DIR / "databases"
AUDIO_DIR = DATA_DIR / "audio"              # only read once: older versions kept audio here (now inside each database)
RECORDINGS_DIR = DATA_DIR / "recordings"   # real recordings imported with sentences (Sub Studio packages)
BACKUP_DIR = DATA_DIR / "backups"
BACKUP_KEEP = 14            # daily backups kept per database
# Whisper models for "Check my words", one folder each. Large, optional and never in git.
MODELS_DIR = Path(os.environ.get("SENTENCE_LAB_MODELS") or PROJECT_ROOT / "models").resolve()
STATIC_DIR = PACKAGE_DIR / "web" / "static"

# Spaced repetition (Leitner boxes): days until the next review for boxes 0..6.
INTERVALS = [0, 1, 3, 7, 14, 30, 60]
MASTERED_BOX = 5

MAX_BODY = 1024 ** 3          # largest upload accepted (bytes); a database with its audio is easily 100 MB
MAX_TTS_CHARS = 400

EDGE_EN = "en-GB-SoniaNeural"  # the only English voice of the first versions: its audio names have no voice in them


def ensure_dirs():
    DB_DIR.mkdir(parents=True, exist_ok=True)
