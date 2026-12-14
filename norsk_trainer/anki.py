"""Anki export: turn sentences into a ready-to-import .apkg deck (Anki desktop 2.1+, AnkiDroid, AnkiMobile).

Standard library only. The package is a zip with a small SQLite collection ("collection.anki2"),
a "media" index and the audio files. Every sentence becomes one note of the "Norsk Trainer" note
type; its four templates are the four card types, and the user picks which of them are created.
"""
import base64
import hashlib
import html
import io
import json
import random
import re
import sqlite3
import tempfile
import threading
import time
import zipfile
from pathlib import Path

from . import tts
from .config import DATA_DIR
from .errors import ApiError

EXPORT_DIR = DATA_DIR / "exports"
MODEL_ID = 1733000000001            # fixed, so exporting again updates the same note type in Anki
MODEL_NAME = "Norsk Trainer"
MAX_DECK_ID = 2 ** 53 - 1           # largest number a browser can handle exactly

FIELDS = ["Norwegian", "English", "Audio", "EnglishAudio", "Topics", "Level", "Notes", "Footer", "FooterFront",
          "Listen", "Translate", "Dictation", "Read"]
# Card types in template order. "needs" = fields that must be filled for the card to exist.
CARD_TYPES = [
    ("listen", "Listen", ["Listen", "Audio"]),
    ("translate", "Translate", ["Translate", "English"]),
    ("dictation", "Dictation", ["Dictation", "Audio"]),
    ("read", "Read", ["Read", "Norwegian"]),
]
TYPE_KEYS = [k for k, _, _ in CARD_TYPES]


# ---------------------------------------------------------------- card design
def _meta():
    return ('<div class="meta">{{#Level}}<span>Level {{Level}}</span>{{/Level}}'
            '{{#Topics}}<span>{{Topics}}</span>{{/Topics}}</div>'
            '{{#Notes}}<div class="notes">{{Notes}}</div>{{/Notes}}')


def _panel(kind, label, inner):
    return ('<div class="nt t-%s"><div class="kind"><i></i>%s</div>%s</div>' % (kind, label, inner))


EN_AUDIO = '{{#EnglishAudio}}<div class="en-audio">{{EnglishAudio}}</div>{{/EnglishAudio}}'
EN_BLOCK = '{{#English}}<div class="sep"></div><div class="en">{{English}}</div>%s{{/English}}' % EN_AUDIO

TEMPLATES = {
    "listen": (
        _panel("listen", "Listen", '<div class="stage">{{Audio}}</div><div class="prompt">What does it mean?</div>'),
        _panel("listen", "Listen", '<div class="stage sm">{{Audio}}</div><div class="no">{{Norwegian}}</div>'
               + EN_BLOCK + _meta())),
    "translate": (
        _panel("translate", "Translate", '<div class="en big">{{English}}</div><div class="prompt">Say it in Norwegian</div>'),
        _panel("translate", "Translate", '<div class="en">{{English}}</div><div class="sep"></div>'
               '<div class="no">{{Norwegian}}</div>{{#Audio}}<div class="stage sm">{{Audio}}</div>{{/Audio}}' + _meta())),
    "dictation": (
        _panel("dictation", "Dictation", '<div class="stage">{{Audio}}</div><div class="prompt">Type what you hear</div>'
               '<div class="type">{{type:Norwegian}}</div>'),
        _panel("dictation", "Dictation", '<div class="stage sm">{{Audio}}</div><div class="type">{{type:Norwegian}}</div>'
               + EN_BLOCK + _meta())),
    "read": (
        _panel("read", "Read", '<div class="no">{{Norwegian}}</div><div class="prompt">What does it mean?</div>'),
        _panel("read", "Read", '<div class="no">{{Norwegian}}</div>{{#Audio}}<div class="stage sm">{{Audio}}</div>{{/Audio}}'
               + EN_BLOCK + _meta())),
}

INFO_ICON = ('<svg class="foot-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/>'
             '<line x1="12" y1="11" x2="12" y2="16.5"/><circle cx="12" cy="7.6" r=".6"/></svg>')
FOOT = '{{#Footer}}<div class="foot">%s<div class="foot-tx">{{Footer}}</div></div>{{/Footer}}' % INFO_ICON
TEMPLATES = {k: (f[:-len("</div>")] + "{{#FooterFront}}" + FOOT + "{{/FooterFront}}</div>", b[:-len("</div>")] + FOOT + "</div>")
             for k, (f, b) in TEMPLATES.items()}

CSS = """
.card{
  --bg:#eef2f6; --bg2:#e3ebf2; --panel:#ffffff; --ink:#0e2433; --muted:#5a7080; --line:#dde5ec; --soft:#f1f5f8;
  --listen:#12507f; --translate:#b8312f; --dictation:#b77a16; --read:#2e8b6a;
  --good:#2e8b6a; --good-bg:#e1f2ea; --bad:#b8312f; --bad-bg:#f9e6e5;
  --shadow:0 1px 2px rgba(14,36,51,.05),0 18px 40px -18px rgba(14,36,51,.28);
  margin:0; min-height:100vh; padding:clamp(14px,4vw,40px) 14px; box-sizing:border-box;
  background:radial-gradient(1200px 500px at 50% -10%,var(--bg2),var(--bg));
  color:var(--ink); text-align:center; font-size:18px; line-height:1.5;
  font-family:"Segoe UI Variable Text","Segoe UI",-apple-system,BlinkMacSystemFont,system-ui,Roboto,"Helvetica Neue",sans-serif;
  -webkit-font-smoothing:antialiased;
}
.card.nightMode,.nightMode .card,.card.night_mode,.night_mode .card{
  --bg:#0b141c; --bg2:#13212d; --panel:#13202b; --ink:#e8f0f6; --muted:#8ea6b8; --line:#243746; --soft:#1a2a38;
  --listen:#6bb7e6; --translate:#ef8a86; --dictation:#efb458; --read:#58c79e;
  --good:#58c79e; --good-bg:#16342b; --bad:#ef8a86; --bad-bg:#3a1f21;
  --shadow:0 1px 2px rgba(0,0,0,.3),0 18px 40px -18px rgba(0,0,0,.7);
}
.nt{--tone:var(--listen); position:relative; max-width:620px; margin:0 auto; padding:30px clamp(18px,5vw,34px) 26px;
  background:var(--panel); border:1px solid var(--line); border-radius:28px; box-shadow:var(--shadow); overflow:hidden}
.nt::before{content:""; position:absolute; inset:0 0 auto 0; height:4px; background:var(--tone); opacity:.9}
.t-translate{--tone:var(--translate)} .t-dictation{--tone:var(--dictation)} .t-read{--tone:var(--read)}
.kind{display:inline-flex; align-items:center; gap:8px; padding:5px 12px 5px 10px; border-radius:99px; background:var(--soft);
  color:var(--tone); font-size:12px; font-weight:700; letter-spacing:.12em; text-transform:uppercase}
.kind i{width:8px; height:8px; border-radius:50%; background:var(--tone)}
.no{margin:22px 0 4px; font-size:clamp(25px,6vw,33px); font-weight:650; line-height:1.3; letter-spacing:-.01em}
.en{margin:6px 0; font-size:19px; color:var(--muted)}
.en.big{margin:24px 0 6px; font-size:clamp(23px,5.5vw,30px); font-weight:600; color:var(--ink); line-height:1.3}
.prompt{margin-top:14px; font-size:14px; color:var(--muted); letter-spacing:.02em}
.sep{width:44px; height:3px; margin:18px auto 14px; border-radius:3px; background:var(--line)}
.stage{margin:26px 0 6px}
.stage.sm{margin:14px 0 2px}
.en-audio{margin-top:2px}
.replay-button,.soundLink{display:inline-flex; text-decoration:none; transition:transform .15s ease}
.replay-button:hover{transform:scale(1.06)}
.replay-button:active{transform:scale(.96)}
.replay-button svg{width:46px; height:46px}
.stage .replay-button svg{width:92px; height:92px; filter:drop-shadow(0 10px 18px rgba(0,0,0,.18))}
.stage.sm .replay-button svg{width:54px; height:54px; filter:none}
.en-audio .replay-button svg{width:38px; height:38px}
.replay-button svg circle{fill:var(--tone); stroke:none}
.replay-button svg path{fill:#fff; stroke:none}
.nightMode .replay-button svg path,.night_mode .replay-button svg path{fill:var(--panel)}
.en-audio .replay-button svg circle{fill:var(--soft); stroke:var(--line); stroke-width:2}
.en-audio .replay-button svg path{fill:var(--muted)!important}
.type{margin:18px 0 0}
#typeans,input.typeans{width:100%; box-sizing:border-box; padding:14px 16px; border:1.5px solid var(--line); border-radius:16px;
  background:var(--soft); color:var(--ink); font:inherit; font-size:20px; text-align:center; outline:none}
#typeans:focus,input.typeans:focus{border-color:var(--tone); box-shadow:0 0 0 4px color-mix(in srgb,var(--tone) 18%,transparent)}
code#typeans,code.typeans{display:block; padding:14px 16px; border-radius:16px; background:var(--soft); font-family:inherit;
  font-size:19px; line-height:1.6; white-space:pre-wrap; word-break:break-word}
.typeGood{color:var(--good); background:var(--good-bg); border-radius:4px}
.typeBad{color:var(--bad); background:var(--bad-bg); border-radius:4px; text-decoration:line-through}
.typeMissed{color:var(--muted); background:var(--soft); border-radius:4px; text-decoration:underline dotted}
.meta{display:flex; justify-content:center; flex-wrap:wrap; gap:6px; margin-top:22px}
.meta:empty{display:none}
.meta span{padding:3px 11px; border-radius:99px; background:var(--soft); color:var(--muted); font-size:12.5px}
.notes{margin-top:12px; font-size:14px; color:var(--muted); font-style:italic}
.foot{display:flex; align-items:flex-start; gap:11px; width:fit-content; max-width:100%; box-sizing:border-box; margin:24px auto 0;
  padding:12px 16px 12px 13px; border-radius:16px; text-align:left; font-size:14px; line-height:1.65; color:var(--ink);
  background:linear-gradient(135deg,color-mix(in srgb,var(--tone) 10%,var(--panel)),color-mix(in srgb,var(--tone) 4%,var(--panel)));
  border:1px solid color-mix(in srgb,var(--tone) 22%,var(--line))}
.foot-ic{flex:none; width:20px; height:20px; margin-top:2px; fill:none; stroke:var(--tone); stroke-width:2; stroke-linecap:round}
.foot-ic circle:last-child{fill:var(--tone)}
.foot-tx{min-width:0; overflow-wrap:break-word}
.foot a{display:inline; padding:1px 8px; border-radius:99px; font-weight:600; line-height:1.9;
  -webkit-box-decoration-break:clone; box-decoration-break:clone;
  color:var(--tone); text-decoration:none; background:color-mix(in srgb,var(--tone) 13%,transparent); transition:background .15s}
.foot a::after{content:"\\00a0\\2197"; font-size:.85em; opacity:.8}
.foot a:hover{background:color-mix(in srgb,var(--tone) 22%,transparent)}
@media (max-width:480px){.card{font-size:17px} .nt{border-radius:22px} .stage .replay-button svg{width:80px; height:80px}}
""".strip()

LATEX_PRE = ("\\documentclass[12pt]{article}\n\\special{papersize=3in,5in}\n\\usepackage[utf8]{inputenc}\n"
             "\\usepackage{amssymb,amsmath}\n\\pagestyle{empty}\n\\setlength{\\parindent}{0in}\n\\begin{document}\n")

SCHEMA = """
CREATE TABLE col (id integer primary key, crt integer not null, mod integer not null, scm integer not null,
  ver integer not null, dty integer not null, usn integer not null, ls integer not null, conf text not null,
  models text not null, decks text not null, dconf text not null, tags text not null);
CREATE TABLE notes (id integer primary key, guid text not null, mid integer not null, mod integer not null,
  usn integer not null, tags text not null, flds text not null, sfld integer not null, csum integer not null,
  flags integer not null, data text not null);
CREATE TABLE cards (id integer primary key, nid integer not null, did integer not null, ord integer not null,
  mod integer not null, usn integer not null, type integer not null, queue integer not null, due integer not null,
  ivl integer not null, factor integer not null, reps integer not null, lapses integer not null, left integer not null,
  odue integer not null, odid integer not null, flags integer not null, data text not null);
CREATE TABLE revlog (id integer primary key, cid integer not null, usn integer not null, ease integer not null,
  ivl integer not null, lastIvl integer not null, factor integer not null, time integer not null, type integer not null);
CREATE TABLE graves (usn integer not null, oid integer not null, type integer not null);
CREATE INDEX ix_notes_usn on notes (usn);
CREATE INDEX ix_cards_usn on cards (usn);
CREATE INDEX ix_revlog_usn on revlog (usn);
CREATE INDEX ix_cards_nid on cards (nid);
CREATE INDEX ix_cards_sched on cards (did, queue, due);
CREATE INDEX ix_revlog_cid on revlog (cid);
CREATE INDEX ix_notes_csum on notes (csum);
"""


# ---------------------------------------------------------------- options
def clean_name(name):
    """Deck name; "::" makes sub-decks (for example "Norsk::A1")."""
    parts = [" ".join(p.split()) for p in str(name or "").split("::")]
    return "::".join(p for p in parts if p)[:150]




SUBDECKS = ("none", "topic", "level")
FORMATS = ("apkg", "html")


def parse_options(b, db=""):
    name = clean_name(b.get("name"))
    if not name:
        raise ApiError(400, "Give the deck a name.")
    try:
        deck_id = int(str(b.get("deck_id")).strip())
    except (TypeError, ValueError):
        raise ApiError(400, "The deck number must be a whole number.")
    if not 2 <= deck_id <= MAX_DECK_ID:
        raise ApiError(400, "The deck number must be between 2 and %d." % MAX_DECK_ID)
    types = [k for k in TYPE_KEYS if k in (b.get("types") or [])]
    if not types:
        raise ApiError(400, "Choose at least one card type.")
    formats = [f for f in FORMATS if f in (b.get("formats") or ["apkg"])]
    if not formats:
        raise ApiError(400, "Choose at least one file: Anki deck or HTML page.")
    return {"name": name, "deck_id": deck_id, "types": types, "db": db or "", "formats": formats,
            "order": "random" if b.get("order") == "random" else "sequential",
            "subdecks": b.get("subdecks") if b.get("subdecks") in SUBDECKS else "none",
            "en_audio": bool(b.get("en_audio")),
            "footer": str(b.get("footer") or "").strip()[:2000], "footer_front": bool(b.get("footer_front")),
            "engine": b.get("engine") or "auto", "voice": b.get("voice") or "pernille"}


def settings_of(opts):
    """The part of the options that is remembered with a saved deck."""
    return {k: opts[k] for k in ("types", "order", "subdecks", "en_audio", "formats", "footer", "footer_front")}


# ---------------------------------------------------------------- saved decks (stored in each database)
def list_decks(con):
    rows = con.execute("SELECT d.*, (SELECT COUNT(*) FROM anki_items i WHERE i.deck_id=d.id) AS items "
                       "FROM anki_decks d ORDER BY COALESCE(d.last_export, d.created_at) DESC, d.id DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["id"] = str(d["id"])      # deck numbers can be larger than JavaScript handles in JSON numbers comfortably
        try:
            d["settings"] = json.loads(d["settings"] or "{}")
        except ValueError:
            d["settings"] = {}
        out.append(d)
    return {"decks": out}


def save_deck(con, opts, create=False):
    """Create or update a saved deck. With create=True an existing deck number is refused instead of overwritten."""
    if create and con.execute("SELECT 1 FROM anki_decks WHERE id=?", (opts["deck_id"],)).fetchone():
        raise ApiError(409, "A deck with the number %s already exists. Choose another number." % opts["deck_id"])
    clash = con.execute("SELECT id FROM anki_decks WHERE lower(name)=lower(?) AND id<>?", (opts["name"], opts["deck_id"])).fetchone()
    if clash:
        raise ApiError(409, "Another deck is already called “%s”. Anki joins decks with the same name, "
                            "so choose another name." % opts["name"])
    con.execute("INSERT INTO anki_decks(id,name,settings,created_at) VALUES(?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name, settings=excluded.settings",
                (opts["deck_id"], opts["name"], json.dumps(settings_of(opts)), int(time.time())))
    return {"id": str(opts["deck_id"])}


def delete_deck(con, deck_id):
    con.execute("DELETE FROM anki_items WHERE deck_id=?", (deck_id,))
    con.execute("DELETE FROM anki_decks WHERE id=?", (deck_id,))
    return {"ok": True}


def deck_items(con, deck_id):
    return {"ids": [r[0] for r in con.execute("SELECT sentence_id FROM anki_items WHERE deck_id=?", (deck_id,))]}


def record_export(con, deck_id, ids, cards):
    now = int(time.time())
    con.execute("UPDATE anki_decks SET last_export=?, exports=exports+1, last_cards=? WHERE id=?", (now, cards, deck_id))
    con.executemany("INSERT INTO anki_items(deck_id,sentence_id,exported_at) VALUES(?,?,?) "
                    "ON CONFLICT(deck_id,sentence_id) DO UPDATE SET exported_at=excluded.exported_at",
                    [(deck_id, i, now) for i in ids])


# ---------------------------------------------------------------- shared helpers
def _strip_html(s):
    return html.unescape(re.sub(r"<[^>]*>", "", s))


def _csum(s):
    return int(hashlib.sha1(_strip_html(s).encode("utf-8")).hexdigest()[:8], 16)


def _anki_tag(t):
    return re.sub(r"\s+", "_", t.strip())


def _tags(r):
    return r["tags"] if isinstance(r["tags"], list) else [t for t in (r["tags"] or "").split(",") if t]


def group_of(r, how):
    """Sub-deck name of a sentence ("" = the main deck)."""
    if how == "topic":
        t = _tags(r)
        return clean_name(t[0].replace("::", " ")) if t else "No topic"
    if how == "level":
        return "Level %s" % (r.get("level") or 1)
    return ""


LINK_RE = re.compile(r"\[([^\]\n]{1,200})\]\(\s*((?:https?://|mailto:)[^\s)]+)\s*\)"
                     r"|((?:https?://|www\.)[^\s<>\"']+)")


def footer_html(text):
    """Footer text as safe HTML: [label](https://...) and plain web addresses become links, new lines are kept."""
    out, pos = [], 0
    text = text.strip()
    for m in LINK_RE.finditer(text):
        out.append(html.escape(text[pos:m.start()], quote=False))
        if m.group(1):
            label, url, tail = m.group(1), m.group(2), ""
        else:
            url = m.group(3)
            tail = re.search(r"[.,;:!?]*$", url).group(0)
            url = url[:len(url) - len(tail)] if tail else url
            label = re.sub(r"^https?://", "", url).rstrip("/")
        href = url if not url.startswith("www.") else "https://" + url
        out.append('<a href="%s" target="_blank" rel="noopener">%s</a>%s' % (html.escape(href), html.escape(label, quote=False), html.escape(tail, quote=False)))
        pos = m.end()
    out.append(html.escape(text[pos:], quote=False))
    return "".join(out).replace("\r\n", "\n").replace("\n", "<br>")


def note_values(r, opts, sound):
    """Field values of one sentence. sound(lang, text) gives what goes in an audio field."""
    tags = _tags(r)
    nor, eng = (r["norwegian"] or "").strip(), (r["english"] or "").strip()
    vals = {"Norwegian": html.escape(nor, quote=False), "English": html.escape(eng, quote=False),
            "Audio": sound("no", nor) if nor else "",
            "EnglishAudio": sound("en", eng) if (eng and opts.get("en_audio")) else "",
            "Topics": html.escape(" · ".join(tags), quote=False), "Level": str(r.get("level") or ""),
            "Notes": html.escape((r.get("notes") or "").strip(), quote=False)}
    vals["Footer"] = footer_html(opts.get("footer") or "")
    vals["FooterFront"] = "1" if vals["Footer"] and opts.get("footer_front") else ""
    for k, label, _ in CARD_TYPES:
        vals[label] = "1" if k in opts["types"] else ""
    return vals


def card_kinds(vals):
    """(ord, key) of the cards this note makes."""
    return [(o, k) for o, (k, _, needs) in enumerate(CARD_TYPES) if all(vals[n] for n in needs)]


def _model(deck_id, now):
    tmpls = [{"name": label, "ord": i, "qfmt": "{{#%s}}{{#%s}}%s{{/%s}}{{/%s}}" % (needs[0], needs[1], TEMPLATES[k][0], needs[1], needs[0]),
              "afmt": TEMPLATES[k][1], "did": None, "bqfmt": "", "bafmt": ""}
             for i, (k, label, needs) in enumerate(CARD_TYPES)]
    flds = [{"name": f, "ord": i, "sticky": False, "rtl": False, "font": "Arial", "size": 20, "media": []}
            for i, f in enumerate(FIELDS)]
    req = [[i, "all", [FIELDS.index(n) for n in needs]] for i, (_, _, needs) in enumerate(CARD_TYPES)]
    return {"id": MODEL_ID, "name": MODEL_NAME, "type": 0, "mod": now, "usn": -1, "sortf": 0, "did": deck_id,
            "tmpls": tmpls, "flds": flds, "css": CSS, "latexPre": LATEX_PRE, "latexPost": "\\end{document}",
            "latexsvg": False, "req": req, "tags": [], "vers": []}


def _deck(did, name, now, desc=""):
    return {"id": did, "name": name, "mod": now, "usn": -1, "lrnToday": [0, 0], "revToday": [0, 0],
            "newToday": [0, 0], "timeToday": [0, 0], "collapsed": False, "browserCollapsed": False,
            "desc": desc, "dyn": 0, "conf": 1, "extendNew": 0, "extendRev": 0}


def _sub_id(did, name):
    return int(hashlib.sha1(("sub|%s|%s" % (did, name)).encode("utf-8")).hexdigest()[:13], 16) % (MAX_DECK_ID - 2) + 2


DCONF = {"1": {"id": 1, "name": "Default", "mod": 0, "usn": 0, "maxTaken": 60, "autoplay": True, "timer": 0,
               "replayq": True, "dyn": False,
               "new": {"bury": False, "delays": [1, 10], "initialFactor": 2500, "ints": [1, 4, 0], "order": 1,
                       "perDay": 20, "separate": True},
               "lapse": {"delays": [10], "leechAction": 1, "leechFails": 8, "minInt": 1, "mult": 0},
               "rev": {"bury": False, "ease4": 1.3, "fuzz": 0.05, "ivlFct": 1, "maxIvl": 36500, "minSpace": 1,
                       "perDay": 200, "hardFactor": 1.2}}}


# ---------------------------------------------------------------- .apkg
def build_apkg(rows, opts, media):
    """rows: dicts with id, norwegian, english, tags (list or comma text), level, notes.
    media: {(lang, text): Path or None} of saved audio. Returns (apkg bytes, notes, cards)."""
    now, ms = int(time.time()), int(time.time() * 1000)
    did = opts["deck_id"]
    files = {}                       # media name in Anki -> mp3 bytes

    def sound(lang, text):
        p = media.get((lang, text))
        if not p:
            return ""
        name = "nt-" + p.name
        files[name] = p.read_bytes()
        return "[sound:%s]" % name

    decks = {opts["name"]: did}      # full deck name -> id
    notes, cards = [], []
    for i, r in enumerate(rows):
        vals = note_values(r, opts, sound)
        nid = ms + i
        guid = "nt" + hashlib.sha1(("%s|%s|%s" % (did, opts.get("db", ""), r["id"])).encode("utf-8")).hexdigest()[:18]
        tags = _tags(r)
        anki_tags = " ".join(["norsk_trainer"] + [_anki_tag(t) for t in tags] + (["level_%s" % r["level"]] if r.get("level") else []))
        notes.append((nid, guid, MODEL_ID, now, -1, " %s " % anki_tags, "\x1f".join(vals[f] for f in FIELDS),
                      vals["Norwegian"], _csum(vals["Norwegian"]), 0, ""))
        g = group_of(r, opts.get("subdecks"))
        full = opts["name"] + "::" + g if g else opts["name"]
        decks.setdefault(full, _sub_id(did, full))
        for o, _ in card_kinds(vals):
            cards.append([nid, o, decks[full]])
    if not cards:
        raise ApiError(400, "No cards could be made. Listen and Dictation cards need audio, Translate cards need English.")
    if opts.get("order") == "random":
        random.shuffle(cards)
    card_rows = [(ms + len(notes) + j, nid, d, o, now, -1, 0, 0, j + 1, 0, 0, 0, 0, 0, 0, 0, 0, "")
                 for j, (nid, o, d) in enumerate(cards)]

    for full in list(decks):          # parents of "A::B::C"
        parts = full.split("::")
        for depth in range(1, len(parts)):
            decks.setdefault("::".join(parts[:depth]), _sub_id(did, "::".join(parts[:depth])))
    desc = "Made with Norsk Trainer. %d sentences, %d cards." % (len(notes), len(cards))
    deck_json = {"1": _deck(1, "Default", now)}
    for full, i in decks.items():
        deck_json[str(i)] = _deck(i, full, now, desc if i == did else "")
    conf = {"nextPos": len(cards) + 1, "estTimes": True, "activeDecks": [did], "sortType": "noteFld", "timeLim": 0,
            "sortBackwards": False, "addToCur": True, "curDeck": did, "newBury": True, "newSpread": 0,
            "dueCounts": True, "curModel": MODEL_ID, "collapseTime": 1200}

    return write_apkg({str(MODEL_ID): _model(did, now)}, deck_json, conf, notes, card_rows, files), len(notes), len(cards)


def write_apkg(models, deck_json, conf, notes, card_rows, files):
    """The .apkg bytes: a legacy (schema 11) collection with these note types, decks, notes and cards.
    files: {media name: Path or bytes}."""
    now, ms = int(time.time()), int(time.time() * 1000)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "collection.anki2"
        con = sqlite3.connect(str(path))
        try:
            con.executescript(SCHEMA)
            con.execute("INSERT INTO col VALUES (1,?,?,?,11,0,0,0,?,?,?,?,?)",
                        (now - now % 86400, ms, ms, json.dumps(conf), json.dumps(models),
                         json.dumps(deck_json), json.dumps(DCONF), "{}"))
            con.executemany("INSERT INTO notes VALUES (?,?,?,?,?,?,?,?,?,?,?)", notes)
            con.executemany("INSERT INTO cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", card_rows)
            con.commit()
        finally:
            con.close()
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(str(path), "collection.anki2")
            index = {}
            for n, (name, data) in enumerate(sorted(files.items())):
                index[str(n)] = name
                if isinstance(data, (bytes, bytearray)):
                    z.writestr(str(n), bytes(data), compress_type=zipfile.ZIP_STORED)
                else:
                    z.write(str(data), str(n), compress_type=zipfile.ZIP_STORED)
            z.writestr("media", json.dumps(index))
        return out.getvalue()


# ---------------------------------------------------------------- HTML page (all cards in one file)
PLAY_SVG = ('<svg class="playImage" viewBox="0 0 64 64"><circle cx="32" cy="32" r="29"/>'
            '<path d="M56.502,32.301l-37.502,20.101l0.329,-40.804l37.173,20.703Z"/></svg>')


def render_template(tmpl, vals, back):
    """The small part of Anki's template language the cards use: {{#F}}..{{/F}}, {{F}} and {{type:F}}."""
    prev = None
    while prev != tmpl:
        prev = tmpl
        tmpl = re.sub(r"\{\{#(\w+)\}\}(.*?)\{\{/\1\}\}", lambda m: m.group(2) if vals.get(m.group(1)) else "", tmpl, flags=re.S)
    tmpl = re.sub(r"\{\{type:(\w+)\}\}", lambda m: (
        '<code class="typeans" data-exp="%s"></code>' % html.escape(_strip_html(vals.get(m.group(1), "")))
        if back else '<input class="typeans" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Type here">'),
        tmpl)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: vals.get(m.group(1), ""), tmpl)


def html_cards(rows, opts, audio_key):
    """Card faces for the HTML page. audio_key(lang, text) -> key in the audio map, or None."""
    def sound(lang, text):
        k = audio_key(lang, text)
        return '<a class="replay-button soundLink" href="#" data-a="%s">%s</a>' % (k, PLAY_SVG) if k else ""
    cards = []
    for i, r in enumerate(rows):
        vals = note_values(r, opts, sound)
        g = group_of(r, opts.get("subdecks"))
        for _, k in card_kinds(vals):
            cards.append({"t": k, "s": i, "g": g, "f": render_template(TEMPLATES[k][0], vals, False),
                          "b": render_template(TEMPLATES[k][1], vals, True),
                          "q": "%s %s" % (_strip_html(vals["Norwegian"]), _strip_html(vals["English"]))})
    if opts.get("order") == "random":
        random.shuffle(cards)
    return cards


def build_html(rows, opts, audio_src, embed=False, theme="auto"):
    """One self-contained page with every card. audio_src: {(lang, text): src}. Returns (html text, cards)."""
    keys = {}

    def audio_key(lang, text):
        src = audio_src.get((lang, text))
        if not src:
            return None
        return keys.setdefault(src, "a%d" % len(keys))
    cards = html_cards(rows, opts, audio_key)
    if not cards:
        raise ApiError(400, "No cards could be made. Listen and Dictation cards need audio, Translate cards need English.")
    from .anki_html import PAGE
    data = {"name": opts["name"], "cards": cards, "audio": {k: src for src, k in keys.items()}, "embed": embed, "theme": theme,
            "types": [[k, label] for k, label, _ in CARD_TYPES if any(c["t"] == k for c in cards)],
            "made": time.strftime("%Y-%m-%d"), "sentences": len(rows)}
    page = (PAGE.replace("__TITLE__", html.escape(opts["name"])).replace("__CSS__", CSS)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    return page, len(cards)


def data_uri(p):
    return "data:audio/mpeg;base64," + base64.b64encode(p.read_bytes()).decode("ascii")


# ---------------------------------------------------------------- background job
JOB = {"running": False, "cancel": False, "phase": "", "done": 0, "total": 0, "failed": 0, "message": "",
       "error": "", "ready": [], "filename": "", "notes": 0, "cards": 0, "audio": 0, "html_cards": 0,
       "downloaded": 0, "missing": 0, "missing_examples": []}
_GUARD = threading.Lock()


def _audio(text, lang, opts, state, tries=2):
    """Saved audio (tts.Clip) for this text, downloaded when missing. None when it cannot be made."""
    p = tts.load(opts["db"], text, lang, opts["engine"], opts["voice"])
    if p:
        return p
    if state["offline"]:
        return None
    for attempt in range(tries):
        try:
            data = tts.synth(opts["db"], text, lang, opts["engine"], opts["voice"])
            state["streak"] = 0
            JOB["downloaded"] += 1
            time.sleep(0.2)
            return tts.Clip(tts.audio_name(text, lang, opts["engine"], opts["voice"]), data)
        except Exception as e:
            JOB["message"] = str(getattr(e, "msg", e))[:200]
            if attempt + 1 < tries:
                time.sleep(1.0)
    JOB["failed"] += 1
    state["streak"] += 1
    if state["streak"] >= 8:
        state["offline"] = True
        JOB["message"] = "Audio could not be downloaded (8 failures in a row). Check your internet connection. " + JOB["message"]
    return None


def _save(name, data):
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = EXPORT_DIR / (name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(EXPORT_DIR / name)


def _run(rows, opts):
    from .database import session
    try:
        media, state = {}, {"streak": 0, "offline": False}
        for r in rows:
            if JOB["cancel"]:
                JOB["error"] = "Cancelled"
                return
            wanted = [("no", (r["norwegian"] or "").strip())]
            if opts["en_audio"]:
                wanted.append(("en", (r["english"] or "").strip()))
            for lang, text in wanted:
                if text and (lang, text) not in media:
                    media[(lang, text)] = _audio(text, lang, opts, state)
            JOB["done"] += 1
        missing = [k for k, v in media.items() if not v]
        if missing and not state["offline"] and not JOB["cancel"]:      # second chance after a short pause
            JOB["phase"] = "retry"
            time.sleep(2)
            JOB["failed"] = 0
            for k in missing:
                media[k] = _audio(k[1], k[0], opts, state, tries=3)
        no_audio = [r["norwegian"] for r in rows if not media.get(("no", (r["norwegian"] or "").strip()))]
        JOB["missing"], JOB["missing_examples"] = len(no_audio), no_audio[:5]
        JOB["phase"] = "pack"
        safe = re.sub(r'[\\/:*?"<>|]+', "-", opts["name"].replace("::", " - ")).strip(" .-") or "deck"
        ready, cards = [], 0
        if "apkg" in opts["formats"]:
            data, n_notes, cards = build_apkg(rows, opts, media)
            _save("deck.apkg", data)
            ready.append("apkg")
        if "html" in opts["formats"]:
            page, n_html = build_html(rows, opts, {k: data_uri(p) for k, p in media.items() if p})
            _save("deck.html", page.encode("utf-8"))
            ready.append("html")
            JOB["html_cards"] = n_html
            cards = cards or n_html
        if opts.get("db"):
            with session(opts["db"]) as con:
                record_export(con, opts["deck_id"], [r["id"] for r in rows], cards)
        JOB.update(ready=ready, filename=safe, notes=len(rows), cards=cards, audio=sum(1 for v in media.values() if v))
    except ApiError as e:
        JOB["error"] = e.msg
    except Exception as e:  # pragma: no cover - unexpected
        JOB["error"] = "%s: %s" % (type(e).__name__, e)
    finally:
        JOB["running"] = False
        JOB["phase"] = "done"


def start(rows, opts):
    if not rows:
        raise ApiError(400, "No sentences selected.")
    with _GUARD:
        if JOB["running"]:
            raise ApiError(409, "A deck is already being built.")
        JOB.update(running=True, cancel=False, phase="audio", done=0, total=len(rows), failed=0, message="",
                   error="", ready=[], filename="", notes=0, cards=0, audio=0, html_cards=0,
                   downloaded=0, missing=0, missing_examples=[])
    threading.Thread(target=_run, args=(rows, opts), daemon=True).start()
    return {"total": len(rows)}


def status():
    d = dict(JOB)
    d["missing_examples"] = list(JOB["missing_examples"])
    return d


def missing_audio(rows, opts):
    """How many sentences (and English texts, when wanted) have no saved audio yet."""
    from .database import session
    with session(opts["db"]) as con:
        have = tts.names(con)
    no = sum(1 for r in rows if r["norwegian"] and not tts.has(have, r["norwegian"].strip(), "no", opts["engine"], opts["voice"]))
    en = sum(1 for r in rows if opts["en_audio"] and (r["english"] or "").strip()
             and not tts.has(have, r["english"].strip(), "en", opts["engine"], opts["voice"]))
    return no, en


def cancel():
    JOB["cancel"] = True


def result(kind):
    kind = "html" if kind == "html" else "apkg"
    p = EXPORT_DIR / ("deck." + kind)
    if JOB["running"] or kind not in JOB["ready"] or not p.exists():
        raise ApiError(404, "No file is ready. Build the deck first.")
    return p.read_bytes(), JOB["filename"] + "." + kind
