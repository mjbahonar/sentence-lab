"""TinyASR in its own process: `python tiny_worker.py '<json>'`. Started by speech.py, never imported by the app.

TinyASR (https://github.com/dkaraush/tinyasr, by Telegram, Apache-2.0) is a small speech recogniser. Its engine is a
WebAssembly file, run by the package wasmtime, so it can reach nothing but its own memory. Imports nothing from this package.
Answers are lines that start with '@@' and hold JSON, as in whisper_worker.py.

  {"model": folder}             one JSON question per line on stdin, one answer each
  {"get": name, "to": folder}   download the files that are missing in the folder
"""
import array
import base64
import gzip
import hashlib
import json
import os
import re
import struct
import sys
import time

HF = "https://huggingface.co/TelegramMessenger/TinyASR/resolve/0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239/models/"
GIT = "https://raw.githubusercontent.com/dkaraush/tinyasr/c2e03f26442ab2e4b9e14c3919a85eede2f86d84/"
ENGINE, VAD, LID = "tinyasr-relaxed.wasm", "silero_vad.onnx.gz", "tinylid.bin.gz"
PACKS = {"no": ("nl-sv-no-da-is-af.tzf.gz", "no-Bokm\u00e5l"), "en": ("en-ru-uk.tzf.gz", "en"), "fa": ("fa.tzf.gz", "fa")}   # language: file, its code there
FILES = {                                               # name: (address, sha256)
    ENGINE: (GIT + "web/" + ENGINE, "02f5b68c069a71596817992adfdfeb1657e979b39fdb9463c48ecbef7acf1e1d"),
    VAD: (HF + VAD, "4f4fd094f7d05a852d037c5c190c91fd2c0b87047f4f788da63ad7322e7fbc13"),
    LID: (HF + LID, "40237963d6012b31ac8a62a3efe887f0a1a1a07ed6dd99bf0b3e48b739029876"),
    "nl-sv-no-da-is-af.tzf.gz": (HF + "nl-sv-no-da-is-af.tzf.gz", "f3953e13b986071c11fc333ae6d9ca973fc0a67e9364fb5203e4ac7082e8d234"),
    "en-ru-uk.tzf.gz": (HF + "en-ru-uk.tzf.gz", "5215d4e6c90b9c119f1267862d83833ba5b6ea9c28c5df4ebefe4265e26f2f53"),
    "fa.tzf.gz": (HF + "fa.tzf.gz", "88dce8f9af55e337f325834222808017fe5764a35e5a8ac52375b4779808e71f"),
}
RATE = 16000
LEAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tiny_no.pcm.gz")
NOT_NORWEGIAN = LEAD[:-7] + ".json"                      # {"pieces": ..., "words": ...}


def emit(**kw):
    print("@@" + json.dumps(kw), flush=True)


class Tiny:
    """The engine (its C interface: include/tinyasr.h). Sound is 16 kHz mono, int16."""

    def __init__(self, folder):
        import wasmtime as w
        self.folder, self.loaded, self.lid, self.norwegian = folder, {}, None, None
        engine = w.Engine()
        self.store = w.Store(engine)
        linker = w.Linker(engine)
        linker.define_func("env", "now", w.FuncType([], [w.ValType.f64()]), time.perf_counter)
        self.x = linker.instantiate(self.store, w.Module.from_file(engine, os.path.join(folder, ENGINE))).exports(self.store)
        self.mem = self.x["memory"]
        self.err = self.call("alloc", 512)
        self.vad = self.file(VAD)

    def file(self, name):
        with gzip.open(os.path.join(self.folder, name)) as f:
            return f.read()

    def call(self, name, *args):
        r = self.x[name if name.startswith("tinylid") else "tinyasr_" + name](self.store, *args)
        return r & 0xffffffff if isinstance(r, int) else r

    def lend(self, blocks, use):
        """use(address of each block); the memory is given back afterwards."""
        at = [self.call("alloc", len(b)) for b in blocks]
        try:
            for p, b in zip(at, blocks):
                self.mem.write(self.store, b, p)
            return use(*at)
        finally:
            for p, b in zip(at, blocks):
                self.call("dealloc", p, len(b))

    def text(self, p):
        out = b""
        while True:
            part = bytes(self.mem.read(self.store, p, min(p + 4096, self.mem.data_len(self.store))))
            end = part.find(b"\0")
            if end >= 0:
                return (out + part[:end]).decode("utf-8", "replace")
            out, p = out + part, p + 4096

    def ok(self, result):
        if not result:
            raise RuntimeError(self.text(self.err) or "TinyASR did not work.")
        return result

    def model(self, lang):
        if lang not in self.loaded:
            data = self.file(PACKS[lang][0])
            self.loaded[lang] = self.lend([data, self.vad], lambda m, v: self.ok(self.call("load", m, len(data), v, len(self.vad), self.err, 512)))
            if lang == "no":
                self.only_norwegian(data)
        return self.loaded[lang]

    def only_norwegian(self, data):
        """The Norwegian model also writes English, Dutch, Swedish... Its last layer has one number for each piece of a word:
        far lower means never written. The file stays as it is, only the copies in the engine's memory change."""
        with open(NOT_NORWEGIAN, encoding="utf-8") as f:
            wrong = json.load(f)
        name = b"joiner.output_linear.bias"
        at = data.index(name) + len(name) + 2               # then: how many pieces, the numbers (at a multiple of 4)
        count = struct.unpack_from("<I", data, at)[0]
        numbers = array.array("f", data[at + 4 + -at % 4:][:4 * count])
        pieces, p = [], data.rindex(struct.pack("<I", count)) + 4
        for _ in range(count):
            size = struct.unpack_from("<H", data, p)[0]
            pieces.append(data[p + 2:p + 2 + size].decode("utf-8").lower())
            p += 2 + size
        if p != len(data):
            raise RuntimeError("The Norwegian model of TinyASR has another form than expected.")
        mine = [i for i in range(count) if not re.search("[\u00e4\u00f6\u00f0\u00fe]", pieces[i])]      # the engine leaves these out itself
        pieces, numbers = [pieces[i] for i in mine], array.array("f", [numbers[i] for i in mine])
        memory, copies = bytes(self.mem.read(self.store, 0, self.mem.data_len(self.store))), []
        p = memory.find(numbers.tobytes())
        while p >= 0:
            copies.append(p)
            p = memory.find(numbers.tobytes(), p + 4)
        if not copies:
            raise RuntimeError("TinyASR could not be kept in Norwegian.")
        off = set(wrong["pieces"])
        for i, piece in enumerate(pieces):
            if piece in off:
                numbers[i] -= 30
            elif not piece.startswith("<") and re.search("[cqwxz]", piece):     # rare in Norwegian, but: pizza, taxi, camping
                numbers[i] -= 4
        self.norwegian = {"pieces": pieces, "numbers": numbers, "copies": copies, "words": set(wrong["words"])}
        self.forbid(())

    def forbid(self, words):
        """Also not these words: none of the pieces that they can begin with."""
        n = self.norwegian
        numbers = array.array("f", n["numbers"])
        for i, piece in enumerate(n["pieces"]):
            if len(piece) > 1 and any(("\u2581" + w).startswith(piece) for w in words):
                numbers[i] -= 30
        for p in n["copies"]:
            self.mem.write(self.store, numbers.tobytes(), p)

    @staticmethod
    def floats(pcm):
        samples = array.array("h", pcm[:len(pcm) // 2 * 2])
        if sys.byteorder == "big":
            samples.byteswap()
        return array.array("f", [v / 32768.0 for v in samples]).tobytes()

    def detect(self, pcm):
        """no, en or fa; "" when nobody speaks."""
        if not self.lid:
            data = self.file(LID)
            self.lid = self.lend([data], lambda p: self.call("tinylid_load", p, len(data)))
            if not self.lid:
                raise RuntimeError("The language could not be recognised.")
            self.lend([self.vad], lambda p: self.call("tinylid_set_vad", self.lid, p, len(self.vad)))
        sound = self.floats(pcm[:60 * RATE * 2])
        found = self.lend([sound, b"no,nn,en,fa\0", bytes(36)], lambda s, c, out: self.text(out) if self.call(
            "tinylid_detect", self.lid, s, len(sound) // 4, c, out, 32, out + 32) == 1 else "")
        return "no" if found == "nn" else found

    def hear(self, pcm, lang):
        """Gives [{text, start, end, join?}, ...] piece by piece, times in seconds."""
        model = self.model(lang)
        f = self.lend([PACKS[lang][1].encode("utf-8") + b"\0"], lambda p: self.ok(self.call("file_new", model, p, 0, self.err, 512)))

        def ready():
            while True:
                p = self.call("file_next", f)
                if not p:
                    return
                words = [x for x in json.loads(self.text(p)) if x["text"].strip()]
                if words:
                    yield words
        try:
            for i in range(0, len(pcm), RATE * 10):     # 5 s
                sound = self.floats(pcm[i:i + RATE * 10])
                self.lend([sound], lambda p: self.call("file_push", f, p, len(sound) // 4))
                for words in ready():
                    yield words
            self.call("file_finish", f)
            for words in ready():
                yield words
        finally:
            self.call("file_free", f)

    def short(self, pcm, lang):
        """The text of a short recording. An accent makes the engine write English ("I am a bus" for "Jeg må bytte buss").
        Two Norwegian sentences before the recording, always the same ones, keep it in Norwegian; their words are left out.
        If there is still an English word, it listens again without that word."""
        def after(lead, cut):                           # silence at both ends, else the last word is often cut
            return join([w for words in self.hear(bytes(8000) + lead + pcm + bytes(16000), lang) for w in words if (w["start"] + w["end"]) / 2 > cut])

        def once():
            text = ""
            if lang == "no":
                with gzip.open(LEAD) as f:
                    lead = f.read()
                text = after(lead, 0.15 + len(lead) / 2.0 / RATE)
            return text or after(b"", -1)
        text = once()
        if lang == "no":
            text = self.without_english(text, once)
        return text[:1].upper() + text[1:]

    def without_english(self, text, again):
        def english(text):
            return {w for w in re.findall(r"[^\W\d_]+", text.lower()) if w in self.norwegian["words"]}
        found, best = set(), text
        try:
            for _ in range(4):
                more = english(text) - found
                if not more:
                    break
                found |= more
                self.forbid(found)
                text = again()
                best = text or best
        finally:
            if found:
                self.forbid(())
        for w in english(best):
            best = re.sub(r"(?i)\b%s\b[.,!?]*" % w, "", best)
        return " ".join(best.split())


def join(words):
    return "".join(("" if w.get("join") else " ") + w["text"] for w in words).strip()


NUMBERS = {"no": ("null en to tre fire fem seks sju \u00e5tte ni ti elleve tolv tretten fjorten femten seksten sytten atten nitten",
                  "tjue tretti f\u00f8rti femti seksti sytti \u00e5tti nitti", ""),
           "en": ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen",
                  "twenty thirty forty fifty sixty seventy eighty ninety", "-"),
           "fa": ("\u0635\u0641\u0631 \u06cc\u06a9 \u062f\u0648 \u0633\u0647 \u0686\u0647\u0627\u0631 \u067e\u0646\u062c \u0634\u0634 \u0647\u0641\u062a \u0647\u0634\u062a \u0646\u0647 "
                  "\u062f\u0647 \u06cc\u0627\u0632\u062f\u0647 \u062f\u0648\u0627\u0632\u062f\u0647 \u0633\u06cc\u0632\u062f\u0647 \u0686\u0647\u0627\u0631\u062f\u0647 "
                  "\u067e\u0627\u0646\u0632\u062f\u0647 \u0634\u0627\u0646\u0632\u062f\u0647 \u0647\u0641\u062f\u0647 \u0647\u062c\u062f\u0647 \u0646\u0648\u0632\u062f\u0647",
                  "\u0628\u06cc\u0633\u062a \u0633\u06cc \u0686\u0647\u0644 \u067e\u0646\u062c\u0627\u0647 \u0634\u0635\u062a \u0647\u0641\u062a\u0627\u062f \u0647\u0634\u062a\u0627\u062f \u0646\u0648\u062f", " \u0648 ")}


def spell(text, lang):
    """"four", not "4", as in the sentence (0 to 99). TinyASR likes to write digits."""
    small, tens, between = NUMBERS[lang]
    small, tens = small.split(), tens.split()

    def word(m):
        n = int(m.group())
        return small[n] if n < 20 else tens[n // 10 - 2] + (between + small[n % 10] if n % 10 else "")
    return re.sub(r"(?<![\w.,:])\d{1,2}(?![\w%]|[.,:]\d)", word, text)


def serve(folder):
    """A question is {pcm, lang, digits}: pcm = base64 of 16 kHz mono int16. The answer is {text} or {error}."""
    tiny = Tiny(folder)
    emit(ready=True)
    for line in sys.stdin:
        try:
            q = json.loads(line)
            if q["lang"] not in PACKS:
                emit(error="TinyASR knows only Norwegian, English and Persian here.")
                continue
            text = tiny.short(base64.b64decode(q["pcm"]), q["lang"])
            emit(text=text if q.get("digits") else spell(text, q["lang"]))
        except Exception as e:
            emit(error="%s: %s" % (type(e).__name__, e))


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def get(folder):
    from urllib.request import urlopen
    os.makedirs(folder, exist_ok=True)
    for name, (url, sha) in FILES.items():
        path = os.path.join(folder, name)
        if os.path.isfile(path) and digest(path) == sha:
            continue
        part = path + ".part"
        try:
            with urlopen(url, timeout=60) as r, open(part, "wb") as f:
                for block in iter(lambda: r.read(1 << 18), b""):
                    f.write(block)
            if digest(part) != sha:
                raise RuntimeError("The downloaded file %s is damaged. Try again." % name)
            os.replace(part, path)
        finally:
            if os.path.exists(part):
                os.remove(part)


def main():
    a = json.loads(sys.argv[1])
    try:
        if a.get("get"):
            get(a["to"])
            emit(ready=True)
        else:
            serve(a["model"])
    except Exception as e:             # speech.py shows it
        emit(error="%s: %s" % (type(e).__name__, e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
