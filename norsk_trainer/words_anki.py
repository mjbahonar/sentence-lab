"""Anki deck of My words: one note per word, with the recorded pronunciation, meaning (English and,
if wanted, Persian), word forms and an example sentence from the learner's own sentences.

Its own note type ("Norsk Trainer Words", WORDS_MODEL_ID). As with the sentence note type, WORD_FIELDS
is a public contract: only append fields, never rename, remove or reorder them.
"""
import hashlib
import html
import random
import time

from . import anki, dictionary as dic, tts, words as W
from .errors import ApiError

WORDS_MODEL_ID = 1733000000002
WORDS_MODEL_NAME = "Norsk Trainer Words"
WORD_FIELDS = ["Word", "Article", "Class", "Pronunciation", "Meaning", "Persian", "WordAudio", "Forms",
               "Example", "ExampleEnglish", "ExampleAudio", "Footer", "Recognize", "Produce"]
WORD_TYPES = [("recognize", "Recognize", ["Recognize", "Word"]), ("produce", "Produce", ["Produce", "Meaning"])]

_HEAD = ('<div class="w-head">{{#Article}}<span class="w-art">{{Article}}</span> {{/Article}}<span class="w-word">{{Word}}</span></div>'
         '{{#Pronunciation}}<div class="w-pron">{{Pronunciation}}</div>{{/Pronunciation}}')
_CLASS = '{{#Class}}<div class="meta"><span>{{Class}}</span></div>{{/Class}}'
_MEANING = ('<div class="en big">{{Meaning}}</div>'
            '{{#Persian}}<div class="w-fa" dir="rtl" lang="fa">{{Persian}}</div>{{/Persian}}')
_BACK = ('<div class="sep"></div>' + _MEANING +
         '{{#Forms}}<div class="w-forms">{{Forms}}</div>{{/Forms}}'
         '{{#Example}}<div class="w-ex"><div class="w-ex-no">{{Example}}</div>'
         '{{#ExampleEnglish}}<div class="w-ex-en">{{ExampleEnglish}}</div>{{/ExampleEnglish}}'
         '{{#ExampleAudio}}<div class="en-audio">{{ExampleAudio}}</div>{{/ExampleAudio}}</div>{{/Example}}' + anki.FOOT)
WORD_TEMPLATES = {
    "recognize": (
        anki._panel("read", "Word", _HEAD + '{{#WordAudio}}<div class="stage sm">{{WordAudio}}</div>{{/WordAudio}}'
                    + _CLASS + '<div class="prompt">What does it mean?</div>'),
        anki._panel("read", "Word", _HEAD + '{{#WordAudio}}<div class="stage sm">{{WordAudio}}</div>{{/WordAudio}}'
                    + _CLASS + _BACK)),
    "produce": (
        anki._panel("translate", "Say it", _MEANING + _CLASS + '<div class="prompt">Say it in Norwegian</div>'),
        anki._panel("translate", "Say it", _MEANING + _CLASS + '<div class="sep"></div>' + _HEAD
                    + '{{#WordAudio}}<div class="stage sm">{{WordAudio}}</div>{{/WordAudio}}'
                    + _BACK.replace('<div class="sep"></div>' + _MEANING, ''))),
}
WORD_CSS = anki.CSS + """
.w-head{margin:22px 0 2px; font-size:clamp(30px,8vw,42px); font-weight:700; letter-spacing:-.015em; line-height:1.2}
.w-art{font-weight:500; color:var(--muted)}
.w-pron{color:var(--muted); font-size:15px}
.w-fa{margin:2px 0 6px; font-size:21px; font-family:Vazirmatn,Tahoma,"Segoe UI",sans-serif}
.w-forms{display:inline-block; margin:14px auto 0; padding:6px 14px; border-radius:12px; background:var(--soft);
  color:var(--muted); font-size:15px}
.w-ex{margin:20px auto 0; max-width:520px; padding:12px 16px; border-radius:16px; border:1px solid var(--line); text-align:left}
.w-ex-no{font-size:18px; font-weight:600}
.w-ex-en{color:var(--muted); font-size:15px}
.w-ex b{color:var(--tone)}
.w-ex .en-audio{text-align:right}
"""


def parse_options(b):
    name = anki.clean_name(b.get("name"))
    if not name:
        raise ApiError(400, "Give the deck a name.")
    types = [k for k, _, _ in WORD_TYPES if k in (b.get("types") or [])]
    if not types:
        raise ApiError(400, "Choose at least one card type.")
    which = b.get("which") if b.get("which") in ("learning", "known", "all") else "learning"
    return {"name": name, "types": types, "which": which, "persian": bool(b.get("persian")),
            "example": b.get("example", True) is not False, "order": "random" if b.get("order") == "random" else "sequential",
            "footer": str(b.get("footer") or "").strip()[:2000], "keys": [str(k) for k in b.get("keys") or []][:5000],
            "engine": b.get("engine") or "auto", "voice": b.get("voice") or "pernille"}


def deck_id(name):
    return int(hashlib.sha1(("words|" + name).encode("utf-8")).hexdigest()[:13], 16) % (anki.MAX_DECK_ID - 2) + 2


def _model(did, now):
    tmpls = [{"name": label, "ord": i, "qfmt": "{{#%s}}{{#%s}}%s{{/%s}}{{/%s}}" % (needs[0], needs[1], WORD_TEMPLATES[k][0], needs[1], needs[0]),
              "afmt": WORD_TEMPLATES[k][1], "did": None, "bqfmt": "", "bafmt": ""}
             for i, (k, label, needs) in enumerate(WORD_TYPES)]
    flds = [{"name": f, "ord": i, "sticky": False, "rtl": f == "Persian", "font": "Arial", "size": 20, "media": []}
            for i, f in enumerate(WORD_FIELDS)]
    req = [[i, "all", [WORD_FIELDS.index(n) for n in needs]] for i, (_, _, needs) in enumerate(WORD_TYPES)]
    return {"id": WORDS_MODEL_ID, "name": WORDS_MODEL_NAME, "type": 0, "mod": now, "usn": -1, "sortf": 0, "did": did,
            "tmpls": tmpls, "flds": flds, "css": WORD_CSS, "latexPre": anki.LATEX_PRE, "latexPost": "\\end{document}",
            "latexsvg": False, "req": req, "tags": [], "vers": []}


def _tts(text, opts):
    """Saved (or newly made) voice audio of a text as a tts.Clip, None when it cannot be made."""
    try:
        data = tts.synth(opts["db"], text, "no", opts["engine"], opts["voice"])
    except Exception:
        return None
    return tts.load(opts["db"], text, "no", opts["engine"], opts["voice"]) or tts.Clip(tts.audio_name(text, "no", opts["engine"], opts["voice"]), data)


def _mark(sentence, forms):
    """The sentence as HTML with the word in bold."""
    out = []
    for piece in dic.WORD_RE.split(sentence):
        out.append(html.escape(piece, quote=False))
    words = dic.WORD_RE.findall(sentence)
    res = [out[0]]
    for i, w in enumerate(words):
        e = html.escape(w, quote=False)
        res.append("<b>%s</b>" % e if dic.normalize(w) in forms else e)
        res.append(out[i + 1])
    return "".join(res)


def build(con, opts):
    q = "SELECT * FROM words" + ("" if opts["which"] == "all" else " WHERE status=?") + " ORDER BY added_at, key"
    rows = [dict(r) for r in con.execute(q, () if opts["which"] == "all" else (opts["which"],))]
    if opts["keys"]:
        keep = set(opts["keys"])
        rows = [r for r in rows if r["key"] in keep]
    if not rows:
        raise ApiError(400, "There are no words to export. Mark words as “To learn” or “Known” first.")
    now, ms = int(time.time()), int(time.time() * 1000)
    did = deck_id(opts["name"])
    files, notes, cards = {}, [], []
    connected = bool(dic.files())
    footer = anki.footer_html(opts["footer"])
    for i, r in enumerate(rows):
        lem = None
        if connected:
            try:
                lem = next((l for l in dic.lemmas_of(r["key"]) if l["key"] == r["key"]), None)
            except ApiError:
                lem = None
        forms = {f for (f,) in con.execute("SELECT form FROM word_forms WHERE key=?", (r["key"],))} | {r["key"]}
        audio = ""
        if lem and lem["sound"]:
            try:
                data = dic.sound(lem["sound"]["f"], lem["sound"]["e"], lem["sound"]["n"])
                name = "ntw-%s.mp3" % hashlib.sha1(data).hexdigest()[:16]
                files[name] = data
                audio = "[sound:%s]" % name
            except ApiError:
                pass
        if not audio:
            p = _tts(r["headword"], opts)
            if p:
                files["nt-" + p.name] = p.data
                audio = "[sound:nt-%s]" % p.name
        ex = W.sentences_with(con, forms, 1)["rows"] if opts["example"] else []
        ex_audio = ""
        if ex:
            p = _tts(ex[0]["norwegian"], opts)
            if p:
                files["nt-" + p.name] = p.data
                ex_audio = "[sound:nt-%s]" % p.name
        art = r["article"].split("/")[0] if r["article"] else ""
        vals = {"Word": html.escape(r["headword"], quote=False), "Article": html.escape(art, quote=False),
                "Class": html.escape(r["cls_en"], quote=False), "Pronunciation": html.escape(lem["pron"] if lem else "", quote=False),
                "Meaning": html.escape(r["gloss_en"] or (lem["gloss_en"] if lem else ""), quote=False),
                "Persian": html.escape(r["gloss_fa"] or (lem["gloss_fa"] if lem else ""), quote=False) if opts["persian"] else "",
                "WordAudio": audio,
                "Forms": html.escape(" · ".join(lem["form_texts"][:8]), quote=False) if lem else "",
                "Example": _mark(ex[0]["norwegian"], forms) if ex else "",
                "ExampleEnglish": html.escape(ex[0]["english"] or "", quote=False) if ex else "",
                "ExampleAudio": ex_audio, "Footer": footer,
                "Recognize": "1" if "recognize" in opts["types"] else "", "Produce": "1" if "produce" in opts["types"] else ""}
        nid = ms + i
        guid = "ntw" + hashlib.sha1(("%s|%s" % (did, r["key"])).encode("utf-8")).hexdigest()[:17]
        notes.append((nid, guid, WORDS_MODEL_ID, now, -1, " norsk_trainer words %s " % r["status"],
                      "\x1f".join(vals[f] for f in WORD_FIELDS), vals["Word"], anki._csum(vals["Word"]), 0, ""))
        for o, (k, _, needs) in enumerate(WORD_TYPES):
            if all(vals[n] for n in needs):
                cards.append([nid, o])
    if not cards:
        raise ApiError(400, "No cards could be made: the words have no meaning saved.")
    if opts["order"] == "random":
        random.shuffle(cards)
    card_rows = [(ms + len(notes) + j, nid, did, o, now, -1, 0, 0, j + 1, 0, 0, 0, 0, 0, 0, 0, 0, "")
                 for j, (nid, o) in enumerate(cards)]
    decks = {"1": anki._deck(1, "Default", now)}
    parts = opts["name"].split("::")
    for depth in range(1, len(parts)):
        sub = "::".join(parts[:depth])
        decks[str(anki._sub_id(did, sub))] = anki._deck(anki._sub_id(did, sub), sub, now)
    decks[str(did)] = anki._deck(did, opts["name"], now, "Made with Norsk Trainer. %d words, %d cards." % (len(notes), len(cards)))
    conf = {"nextPos": len(cards) + 1, "estTimes": True, "activeDecks": [did], "sortType": "noteFld", "timeLim": 0,
            "sortBackwards": False, "addToCur": True, "curDeck": did, "newBury": True, "newSpread": 0,
            "dueCounts": True, "curModel": WORDS_MODEL_ID, "collapseTime": 1200}
    data = anki.write_apkg({str(WORDS_MODEL_ID): _model(did, now)}, decks, conf, notes, card_rows, files)
    return data, len(notes), len(cards)
