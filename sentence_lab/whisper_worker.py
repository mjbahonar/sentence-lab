"""Whisper in its own process: `python whisper_worker.py '<json>'`. Started by speech.py, never imported by the app.

It runs with whichever Python has faster-whisper, so it imports nothing from this package (Python 3.8+).
Answers are lines that start with '@@' and hold JSON; everything else it prints is only a log.

  {"model": folder}             stay with the model loaded: one JSON question per line on stdin, one answer each
  {"get": name, "to": folder}   download a model into the folder
"""
import json
import os
import re
import sys

FULL, SHORT = 3000, 1000              # frames of 10 ms


def emit(**kw):
    print("@@" + json.dumps(kw), flush=True)


def short_window():
    """Whisper always works through 30 s, also for a sentence of 2 s. Returns a dict whose "n" sets the window
    instead: 10 s takes a quarter of the time. (Below 10 s it starts to repeat itself.)"""
    import faster_whisper.transcribe as ft
    window = {"n": FULL}
    original = getattr(ft, "pad_or_trim", None)
    if original:                      # a version without it is only slower
        ft.pad_or_trim = lambda array, length=FULL, **kw: original(array, min(length, window["n"]), **kw)
    return window


def repeats(text):
    """True for "a b a b": Whisper went round in circles (or the speaker said it twice)."""
    w = re.findall(r"\w+", text.lower())
    return any(len(w) >= 2 * k and w == (w[:k] * (len(w) // k + 1))[:len(w)] for k in range(1, len(w) // 2 + 1))


def serve(folder):
    """A question is {pcm, lang, digits}: pcm = base64 of 16 kHz mono int16. The answer is {text} or {error}.
    The expected sentence is never given to Whisper: it would then "hear" it."""
    import base64
    import numpy as np
    from faster_whisper import WhisperModel
    model = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=max(1, (os.cpu_count() or 2) - 1))
    window, numerals = short_window(), None
    emit(ready=True)
    for line in sys.stdin:
        try:
            q = json.loads(line)
            if q["lang"] not in model.supported_languages:
                emit(error="Whisper does not know this language.")
                continue
            audio = np.frombuffer(base64.b64decode(q["pcm"]), np.int16).astype(np.float32) / 32768.0
            audio = np.concatenate([np.zeros(4000, np.float32), audio, np.zeros(8000, np.float32)])   # else the last word is often cut
            skip = [-1]
            if not q.get("digits"):                    # "four", not "4", as in the sentence
                if numerals is None:
                    tok = model.hf_tokenizer
                    numerals = [i for i in range(tok.token_to_id("<|endoftext|>")) if re.search(r"[0-9%$]", tok.decode([i]))]
                skip = skip + numerals

            def hear():
                segments, _ = model.transcribe(audio, language=q["lang"], beam_size=5, temperature=0.0, condition_on_previous_text=False,
                                               without_timestamps=True, suppress_tokens=skip, max_new_tokens=200)
                return " ".join(s.text.strip() for s in segments)

            window["n"] = min(FULL, max(SHORT, len(audio) // 160 + 200))
            text = hear()
            for n in (1500, FULL):                     # a larger window decides
                if repeats(text) and window["n"] < n:
                    window["n"] = n
                    text = hear()
            emit(text=text)
        except Exception as e:
            emit(error="%s: %s" % (type(e).__name__, e))


def main():
    a = json.loads(sys.argv[1])
    try:
        if a.get("get"):
            from faster_whisper import download_model
            download_model(a["get"], output_dir=a["to"])
            emit(ready=True)
        else:
            serve(a["model"])
    except Exception as e:             # speech.py shows it
        emit(error="%s: %s" % (type(e).__name__, e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
