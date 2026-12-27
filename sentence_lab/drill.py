"""MP3 drill: one audio file for listening and repeating away from the screen (sentence, pause, repeat, translation),
and an .lrc file, so music players show the text while it plays.

The saved clips are MP3 already, so they are joined frame by frame without encoding again, and the pauses are silent
frames made here. That needs every clip in one format (24 kHz mono, what the voices give). ffmpeg is optional: with
it, real recordings in another format can be used and a slow version can be played first.
"""
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import threading
import time

from . import languages, settings, tts
from .anki import EXPORT_DIR
from .errors import ApiError

STYLES = ("repeat", "recall", "listen")
RATE = 24000
FRAME_SEC = 576 / float(RATE)
SILENT = bytes([0xFF, 0xF3, 0x14, 0xC4]) + bytes(20)       # one frame (24 ms) of silence: MPEG-2 layer III, 8 kbit/s, 24 kHz, mono
BETWEEN = 1.2                                              # seconds between two sentences
SLOW = 0.75
MAX_STREAK = 4                                             # failures in a row that mean "no internet"


# ---------------------------------------------------------------- mp3
_BITRATES = {1: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
             2: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}
_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def mp3_frames(data):
    """(frames, format) of an MP3: the audio frames as byte strings and (sample rate, channels). Tags are left out."""
    pos, out, fmt = 0, [], None
    if data[:3] == b"ID3" and len(data) > 10:
        pos = 10 + ((data[6] & 127) << 21 | (data[7] & 127) << 14 | (data[8] & 127) << 7 | data[9] & 127)
    while pos + 4 <= len(data):
        b1, b2, b3 = data[pos + 1], data[pos + 2], data[pos + 3]
        ver, br, sr = (b1 >> 3) & 3, b2 >> 4, (b2 >> 2) & 3
        if data[pos] != 0xFF or b1 & 0xE0 != 0xE0 or (b1 >> 1) & 3 != 1 or ver == 1 or br in (0, 15) or sr == 3:
            pos += 1                                        # not a layer III frame: look for the next one
            continue
        rate, mono = _RATES[ver][sr], b3 >> 6 == 3
        size = (144 if ver == 3 else 72) * _BITRATES[1 if ver == 3 else 2][br] * 1000 // rate + ((b2 >> 1) & 1)
        frame = data[pos:pos + size]
        if len(frame) < size:
            break
        pos += size
        if fmt is None:
            fmt = (rate, 1 if mono else 2)
        elif fmt != (rate, 1 if mono else 2):
            continue
        if not out and any(t in frame[:60] for t in (b"Xing", b"Info", b"VBRI")):
            continue                                        # the header with the length of the old file
        out.append(frame)
    return out, fmt


def _length_frame(sizes):
    """The first frame of the file, with its length and a seek table (players need it when the bit rate changes)."""
    head = bytes([0xFF, 0xF3, 0x64, 0xC4])                  # 48 kbit/s: 144 bytes
    total = 144 + sum(sizes)
    toc, done, i, n = [], 144, 0, max(1, len(sizes))
    for p in range(100):
        while i < p * n // 100:
            done += sizes[i]
            i += 1
        toc.append(min(255, done * 256 // total))
    body = b"\0" * 9 + b"Xing" + struct.pack(">III", 7, len(sizes), total) + bytes(toc)
    return (head + body).ljust(144, b"\0")


def _id3(title, text, lang):
    def frame(key, data):
        return key + struct.pack(">IH", len(data), 0) + data

    def utf16(s):
        return s.encode("utf-16")                           # with a byte order mark
    body = (frame(b"TIT2", b"\1" + utf16(title)) + frame(b"TALB", b"\1" + utf16("Sentence Lab")) + frame(b"TCON", b"\1" + utf16("Speech"))
            + frame(b"USLT", b"\1" + lang + utf16("") + b"\0\0" + utf16(text)))
    n = len(body)
    return b"ID3\3\0\0" + bytes([n >> 21 & 127, n >> 14 & 127, n >> 7 & 127, n & 127]) + body


def find_ffmpeg():
    """The one chosen in Settings, else the one of the system, else the one in the package imageio-ffmpeg; None = none."""
    own = settings.get("ffmpeg")
    found = own if own and os.path.isfile(own) else shutil.which("ffmpeg")
    if not found:
        try:
            import imageio_ffmpeg
            found = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            found = None
    return found


def _convert(data, tempo=1.0):
    """A clip in the format of the drill, slower when tempo < 1 (needs ffmpeg)."""
    cmd = [find_ffmpeg(), "-hide_banner", "-loglevel", "error", "-i", "pipe:0", "-vn", "-ac", "1", "-ar", str(RATE)]
    if tempo != 1.0:
        cmd += ["-filter:a", "atempo=%s" % tempo]
    cmd += ["-c:a", "libmp3lame", "-b:a", "64k", "-reservoir", "0", "-write_xing", "0", "-id3v2_version", "0", "-f", "mp3", "pipe:1"]
    r = subprocess.run(cmd, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
                       creationflags=0x08000000 if sys.platform == "win32" else 0)
    if r.returncode:
        raise ApiError(500, "ffmpeg could not convert a recording.")
    return r.stdout


# ---------------------------------------------------------------- options
def parse_options(b, db):
    langs = languages.of_db(db)

    def num(key, default, lo, hi, kind=float):
        try:
            return max(lo, min(hi, kind(b.get(key, default))))
        except (TypeError, ValueError):
            return default
    style = b.get("style") if b.get("style") in STYLES else "repeat"
    if style == "recall" and not langs[1]:
        raise ApiError(400, "This database has no translations, so there is nothing to answer.")
    trans = b.get("translation") if b.get("translation") in ("before", "after", "none") and langs[1] else "none"
    return {"db": db, "langs": langs, "style": style, "translation": "before" if style == "recall" else trans,
            "repeats": num("repeats", 2, 1, 5, int), "pause": num("pause", 1.5, .5, 4), "slow": bool(b.get("slow")) and bool(find_ffmpeg()),
            "order": b.get("order") if b.get("order") in ("list", "random", "level") else "list", "limit": num("limit", 0, 0, 100000, int),
            "engine": b.get("engine") or "auto", "voice": b.get("voice") or ""}


def choose(rows, o):
    """The sentences of the drill, in order."""
    rows = [r for r in rows if (r["norwegian"] or "").strip() and (o["style"] != "recall" or (r["english"] or "").strip())]
    if o["order"] == "random":
        random.shuffle(rows)
    elif o["order"] == "level":
        rows.sort(key=lambda r: (r.get("level") or 1, r["id"]))
    return rows[:o["limit"]] if o["limit"] else rows


def script(o, sec, translated=True):
    """What is played for one sentence, as a list of ("text" | "slow" | "trans", None) and ("pause", seconds).
    sec: how long the sentence takes; the learner gets `pause` times as long to say it."""
    say = ("pause", sec * o["pause"] + .4)
    first = [("slow", None), say] if o["slow"] else []
    trans = [("trans", None)] if translated and o["translation"] != "none" else []
    if o["style"] == "recall":
        out = trans + [say] + first + [("text", None), say] * o["repeats"]
    elif o["style"] == "listen":
        out = first[:1] + ([("pause", .7)] if first else [])
        for i in range(o["repeats"]):
            out += ([("pause", .7)] if i else []) + [("text", None)]
        out = trans + [("pause", .7)] + out if o["translation"] == "before" and trans else out + [("pause", .7)] * bool(trans) + trans
    else:
        out = first + [("text", None), say] * o["repeats"]
        out = trans + [("pause", .6)] + out if o["translation"] == "before" and trans else out + trans
    if out[-1][0] == "pause":
        out = out[:-1] + [("pause", max(out[-1][1], BETWEEN))]
    else:
        out.append(("pause", BETWEEN))
    return out


def plan(con, rows, o):
    """What the drill will be, before it is made: sentences, audio files still to make, and about how long it takes."""
    sizes = {r[0]: r[1] for r in con.execute("SELECT name, length(data) FROM audio WHERE kind='tts'")}
    have, (lang, trans) = tts.names(con), o["langs"]
    rows, missing, total = choose(rows, o), set(), 0.0

    def seconds(text, code):
        if not tts.has(have, text, code, o["engine"], o["voice"]):
            missing.add((code, text))
        n = sizes.get(tts.audio_name(text, code, o["engine"], o["voice"]))
        return n / 6000.0 if n else (len(text) / 14.0 if languages.BY_CODE[code][0] not in languages.NO_SPACES else len(text) / 4.0) + .8
    for r in rows:
        text, tr = r["norwegian"].strip(), (r["english"] or "").strip() if trans and o["translation"] != "none" else ""
        sec = seconds(text, lang)
        tsec = seconds(tr, trans) if tr else 0
        total += sum({"text": sec, "slow": sec / SLOW, "trans": tsec, "pause": p}[k] for k, p in script(o, sec, bool(tr)))
    return {"sentences": len(rows), "missing": len(missing), "seconds": int(total), "ffmpeg": bool(find_ffmpeg())}


# ---------------------------------------------------------------- the job
_GUARD = threading.Lock()
JOB = {"running": False, "cancel": False, "phase": "", "done": 0, "total": 0, "failed": 0, "error": "", "ready": False,
       "filename": "", "sentences": 0, "seconds": 0, "size": 0, "replaced": 0}


def _clip(text, lang, o, state):
    """The frames of a text, or None when its audio cannot be made."""
    data = None
    for attempt in range(2):
        try:
            data = tts.synth(o["db"], text, lang, o["engine"], o["voice"])
            state["streak"] = 0
            break
        except Exception as e:
            state["message"] = str(getattr(e, "msg", e))[:200]
            if attempt or state["streak"]:
                state["streak"] += 1
                break
            time.sleep(1)
    if not data:
        return None
    frames, fmt = mp3_frames(data)
    if fmt != (RATE, 1):
        if find_ffmpeg():
            frames, fmt = mp3_frames(_convert(data))
        else:                                               # a real recording that cannot be converted: use the voice
            data = tts.synth_voice(o["db"], text, lang, o["engine"], o["voice"])
            frames, fmt = mp3_frames(data)
            JOB["replaced"] += 1
    if not frames or fmt != (RATE, 1):
        return None
    return frames


def _stamp(sec):
    return "[%02d:%05.2f]" % divmod(int(sec * 100) / 100.0, 60)


def _run(rows, o, title):
    try:
        state, (lang, trans), clips = {"streak": 0, "message": ""}, o["langs"], {}
        out, sizes, lrc, used = [], [], [], 0

        def put(frames):
            out.extend(frames)
            sizes.extend(len(f) for f in frames)

        def get(text, code, slow=False):
            k = (code, text, slow)
            if k not in clips:
                f = _clip(text, code, o, state) if not slow else mp3_frames(_convert(b"".join(clips[(code, text, False)]), SLOW))[0]
                clips[k] = f
            return clips[k]
        put([SILENT] * int(.6 / FRAME_SEC))
        for r in rows:
            if JOB["cancel"]:
                JOB["error"] = "Cancelled"
                return
            text, tr = r["norwegian"].strip(), (r["english"] or "").strip() if trans and o["translation"] != "none" else ""
            main = get(text, lang)
            other = get(tr, trans) if main and tr else None
            if state["streak"] >= MAX_STREAK:
                raise ApiError(502, "The audio could not be made: " + (state["message"] or "check your internet connection."))
            if not main or (o["style"] == "recall" and not other):
                JOB["failed"] += 1
            else:
                lrc.append((len(sizes) * FRAME_SEC, text + (" / " + tr if tr else "")))
                for kind, sec in script(o, len(main) * FRAME_SEC, bool(other)):
                    put([SILENT] * int(round(sec / FRAME_SEC)) if kind == "pause" else
                        main if kind == "text" else other if kind == "trans" else get(text, lang, True))
                used += 1
            JOB["done"] += 1
        if not used:
            raise ApiError(502, "No sentence has audio. " + state["message"])
        JOB["phase"] = "pack"
        lrc = [(s, t.replace("\n", " ")) for s, t in lrc]
        text = "\n".join(t for _, t in lrc)
        data = _id3(title, text, b"und") + _length_frame(sizes) + b"".join(out)
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        (EXPORT_DIR / "drill.mp3").write_bytes(data)
        (EXPORT_DIR / "drill.lrc").write_bytes(("\n".join(["[ti:%s]" % title, "[by:Sentence Lab]"] + [_stamp(s) + t for s, t in lrc]) + "\n").encode("utf-8"))
        JOB.update(ready=True, filename=re.sub(r'[\\/:*?"<>|]+', "-", title).strip(" .-") or "drill", sentences=used,
                   seconds=int(len(sizes) * FRAME_SEC), size=len(data))
    except ApiError as e:
        JOB["error"] = e.msg
    except Exception as e:
        JOB["error"] = "%s: %s" % (type(e).__name__, e)
    finally:
        JOB.update(running=False, phase="done")


def start(rows, o):
    rows = choose(rows, o)
    if not rows:
        raise ApiError(400, "There are no sentences for this drill.")
    with _GUARD:
        if JOB["running"]:
            raise ApiError(409, "A drill is already being made.")
        JOB.update(running=True, cancel=False, phase="audio", done=0, total=len(rows), failed=0, error="", ready=False, filename="",
                   sentences=0, seconds=0, size=0, replaced=0)
    threading.Thread(target=_run, args=(rows, o, "%s drill %s" % (o["db"], time.strftime("%Y-%m-%d"))), daemon=True).start()
    return {"total": len(rows)}


def status():
    return dict(JOB)


def cancel():
    JOB["cancel"] = True


def result(kind):
    kind = "lrc" if kind == "lrc" else "mp3"
    p = EXPORT_DIR / ("drill." + kind)
    if JOB["running"] or not JOB["ready"] or not p.exists():
        raise ApiError(404, "No file is ready. Make the drill first.")
    return p.read_bytes(), JOB["filename"] + "." + kind
