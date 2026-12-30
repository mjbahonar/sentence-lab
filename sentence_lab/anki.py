"""Anki export: turn sentences into a ready-to-import .apkg deck (Anki desktop 2.1+, AnkiDroid, AnkiMobile).

Standard library only. The package is a zip with a small SQLite collection ("collection.anki2"),
a "media" index and the audio files. Every sentence becomes one note; the four templates of its note
type are the four card types, and the user picks which of them are created.

There are two note types (`NoteType`): NORSK for databases with Norwegian and English, unchanged since the
first version so that decks made with it keep working, and LAB for every other pair of languages.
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

from . import languages, tts
from .config import DATA_DIR
from .database import anki_db
from .errors import ApiError

EXPORT_DIR = DATA_DIR / "exports"
MODEL_ID = 1733000000001            # fixed, so exporting again updates the same note type in Anki
MODEL_NAME = "Norsk Trainer"        # the first name of the app: decks in Anki depend on it, so it stays
LAB_MODEL_ID = 1733000000003        # (...002 is the word deck, words_anki.py)
LAB_MODEL_NAME = "Sentence Lab"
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
# The same for LAB. Language names and codes are fields, so one note type serves every language.
LAB_FIELDS = ["Sentence", "Translation", "Audio", "TranslationAudio", "Topics", "Level", "Notes", "Footer", "FooterFront",
              "Listen", "Translate", "Dictation", "Read", "Language", "LanguageCode", "TranslationCode"]
LAB_CARD_TYPES = [
    ("listen", "Listen", ["Listen", "Audio"]),
    ("translate", "Translate", ["Translate", "Translation"]),
    ("dictation", "Dictation", ["Dictation", "Audio"]),
    ("read", "Read", ["Read", "Translation"]),
]


# ---------------------------------------------------------------- card design
# A centred card with a coloured frame. The upper part (.top + .q) is filled with the colour of the card
# type and holds the question; it is the same on both sides. The answer (.a) comes under it on white.
# Norwegian is set in a serif, everything else in the system sans, so the two languages never mix.
META = ('{{#Notes}}<div class="notes">{{Notes}}</div>{{/Notes}}'
        '<div class="meta">{{#Topics}}<span>{{Topics}}</span>{{/Topics}}{{#Level}}<span>Level {{Level}}</span>{{/Level}}</div>')


_ICON = '<svg class="kic" viewBox="0 0 24 24" aria-hidden="true">%s</svg>'
ICONS = {k: _ICON % v for k, v in {
    "listen": '<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/>',
    "translate": '<path d="M21 12a8.5 8.5 0 0 1-12.3 7.6L3 21l1.6-5A8.5 8.5 0 1 1 21 12z"/>',
    "dictation": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    "read": '<path d="M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2z"/><path d="M22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7z"/>'}.items()}


def _panel(kind, label, inner):
    return '<div class="nt t-%s"><div class="top"><span class="kind">%s%s</span></div>%s</div>' % (kind, ICONS[kind], label, inner)


def _q(inner, prompt=""):
    return '<div class="q">%s%s</div>' % (inner, '<div class="prompt">%s</div>' % prompt if prompt else "")


def _a(inner):
    return '<div class="a" id="answer">%s</div>' % inner


def _line(text, audio=""):
    """Text with a small play button under it."""
    return text + ('{{#%s}}<div class="say">{{%s}}</div>{{/%s}}' % (audio, audio, audio) if audio else "")


FOOT = '{{#Footer}}<div class="foot">{{Footer}}</div>{{/Footer}}'


def _templates(text, trans, text_attr, trans_attr, language, meta):
    """The front and back of the four card types. text / trans: field names; *_attr: attributes of their elements."""
    NO = '<div class="no"%s>{{%s}}</div>' % (text_attr, text)
    STAGE = '<div class="stage">{{Audio}}</div>'
    META = meta

    def tr(cls):
        return "{{#%s}}%s{{/%s}}" % (trans, _line('<div class="%s"%s>{{%s}}</div>' % (cls, trans_attr, trans), trans + "Audio"), trans)
    EN, ASK = tr("en"), '<div class="ask"%s>{{%s}}</div>' % (trans_attr, trans)
    TYPE = '<div class="type">{{type:%s}}</div>' % text
    faces = {
        "listen": (_panel("listen", "Listen", _q(STAGE, "What does it mean?")),
                   _panel("listen", "Listen", _q(STAGE) + _a(NO + EN + META))),
        "translate": (_panel("translate", "Translate", _q(ASK, "Say it in " + language)),
                      _panel("translate", "Translate", _q(ASK) + _a(_line(NO, "Audio") + META))),
        "dictation": (_panel("dictation", "Dictation", _q(STAGE + TYPE, "Type what you hear")),
                      _panel("dictation", "Dictation", _q(STAGE) + _a(TYPE + EN + META))),
        "read": (_panel("read", "Read", _q(_line(NO), "What does it mean?")),
                 _panel("read", "Read", _q(_line(NO, "Audio")) + _a(tr("en lead") + META))),
    }
    end = len("</div>")
    return {k: (f[:-end] + "{{#FooterFront}}" + FOOT + "{{/FooterFront}}</div>", b[:-end] + FOOT + "</div>")
            for k, (f, b) in faces.items()}


TEMPLATES = _templates("Norwegian", "English", ' lang="nb"', "", "Norwegian", META)
LAB_TEMPLATES = _templates("Sentence", "Translation", ' lang="{{LanguageCode}}" dir="auto"', ' lang="{{TranslationCode}}" dir="auto"',
                           "{{Language}}", META.replace('class="notes"', 'class="notes" dir="auto"'))

CSS = """
.card{
  --bg:#f1f4f6; --panel:#ffffff; --ink:#1f2f39; --muted:#586a75; --line:#dfe6ea; --soft:#eef2f5; --on:#ffffff;
  --listen:#14618f; --listen-bg:#e2f0fa; --listen-edge:#9ecbe6;
  --translate:#b3423d; --translate-bg:#fce9e6; --translate-edge:#eeb5ae;
  --dictation:#94600c; --dictation-bg:#fdf0d5; --dictation-edge:#ebca86;
  --read:#1f7757; --read-bg:#dff4ea; --read-edge:#98d3b9;
  --good:#1f7757; --good-bg:#dff4ea; --bad:#b3423d; --bad-bg:#fbe3e0;
  --serif:"Iowan Old Style","Charter","Source Serif 4",Georgia,"Noto Serif",serif;
  margin:0; min-height:100vh; padding:clamp(14px,5vh,48px) 14px 24px; box-sizing:border-box; background:var(--bg); color:var(--ink);
  text-align:center; font-size:18px; line-height:1.5; -webkit-font-smoothing:antialiased; -webkit-text-size-adjust:100%;
  font-family:"Segoe UI Variable Text","Segoe UI",-apple-system,BlinkMacSystemFont,system-ui,Roboto,"Helvetica Neue",sans-serif;
}
.card.nightMode,.nightMode .card,.card.night_mode,.night_mode .card{
  --bg:#12191e; --panel:#1b252c; --ink:#e6edf1; --muted:#9db0bb; --line:#2f3d46; --soft:#25323a; --on:#10191f;
  --listen:#86c6ec; --listen-bg:#173448; --listen-edge:#336787;
  --translate:#f3a39b; --translate-bg:#452724; --translate-edge:#8a4f49;
  --dictation:#f0c476; --dictation-bg:#40311a; --dictation-edge:#836635;
  --read:#85d3b0; --read-bg:#193a2e; --read-edge:#387a60;
  --good:#85d3b0; --good-bg:#1c4233; --bad:#f3a39b; --bad-bg:#502c29;
}
.nt{--tone:var(--listen); --tint:var(--listen-bg); --edge:var(--listen-edge); max-width:600px; margin:0 auto; overflow:hidden;
  border:2px solid var(--edge); border-radius:22px; background:var(--panel)}
.t-translate{--tone:var(--translate); --tint:var(--translate-bg); --edge:var(--translate-edge)}
.t-dictation{--tone:var(--dictation); --tint:var(--dictation-bg); --edge:var(--dictation-edge)}
.t-read{--tone:var(--read); --tint:var(--read-bg); --edge:var(--read-edge)}
.top{padding:20px 20px 0; background:var(--tint)}
.kind{display:inline-flex; align-items:center; gap:7px; padding:5px 15px 5px 12px; border-radius:99px; background:var(--tone); color:var(--on);
  font-size:14px; font-weight:600; line-height:1.5}
.kic{width:16px; height:16px; fill:none; stroke:currentColor; stroke-width:2.2; stroke-linecap:round; stroke-linejoin:round}
.q{margin-top:-1px; padding:25px clamp(18px,5vw,36px) 30px; background:var(--tint)}
.a{padding:26px clamp(18px,5vw,36px) 24px; border-top:2px solid var(--edge)}
.no{font-family:var(--serif); font-size:clamp(27px,6.6vw,36px); font-weight:500; line-height:1.28; letter-spacing:-.008em; overflow-wrap:break-word}
.a>.no{color:var(--tone)}
.ask{font-size:clamp(23px,5.6vw,30px); font-weight:600; line-height:1.32; letter-spacing:-.01em}
.en{font-size:19.5px; line-height:1.45; color:var(--muted)}
.en.lead{font-size:clamp(21px,5vw,26px); font-weight:600; line-height:1.35; color:var(--ink)}
.no+.en,.say+.en{margin-top:12px}
.type+.en{margin-top:18px}
.prompt{margin-top:18px; font-size:15px; font-weight:600; color:var(--tone)}
.say{margin-top:12px; line-height:0}
.replay-button,.soundLink{display:inline-flex; margin:0; border-radius:50%; text-decoration:none}
.replay-button svg{display:block; width:46px; height:46px; margin:0}
.stage{line-height:0}
.stage .replay-button svg{width:96px; height:96px}
.replay-button svg circle{fill:var(--tone); stroke:none}
.replay-button svg path{fill:var(--on); stroke:none; transform:scale(.6); transform-origin:33px 32px}
.replay-button:hover{opacity:.88}
.replay-button:active{opacity:.7}
.en+.say .replay-button svg{width:38px; height:38px}
.en+.say .replay-button svg circle{fill:var(--tint)}
.en+.say .replay-button svg path{fill:var(--tone)}
.q .type{margin-top:24px}
#typeans,input.typeans{width:100%; box-sizing:border-box; padding:13px 16px; border:2px solid var(--edge); border-radius:12px;
  background:var(--panel); color:var(--ink); font-family:var(--serif)!important; font-size:22px!important; text-align:center; outline:none}
#typeans:focus,input.typeans:focus{border-color:var(--tone)}
input.typeans::placeholder{color:var(--muted); opacity:1}
code#typeans,code.typeans{font-family:var(--serif)!important; font-size:22px; display:block; padding:0; border:0; background:none; line-height:1.5; white-space:pre-wrap; overflow-wrap:break-word}
.typeGood,.typeBad,.typeMissed{padding:1px 0; border-radius:3px}
.typeGood{color:var(--good); background:var(--good-bg)}
.typeBad{color:var(--bad); background:var(--bad-bg); text-decoration:line-through; text-decoration-thickness:1px}
.typeMissed{color:var(--ink); background:var(--soft); text-decoration:underline; text-decoration-thickness:1px; text-underline-offset:4px}
.notes{margin-top:20px; padding:12px 16px; border-radius:12px; background:var(--soft); font-size:15px}
.meta{margin-top:20px; line-height:2.1}
.meta:empty{display:none}
.meta span{display:inline-block; margin:0 3px; padding:2px 12px; border-radius:99px; background:var(--tint); color:var(--tone); font-size:13px; line-height:1.7}
.foot{padding:14px clamp(18px,5vw,36px) 16px; border-top:1px solid var(--line); background:var(--soft); font-size:14px; line-height:1.6; color:var(--muted); overflow-wrap:break-word}
.foot a{color:var(--tone); font-weight:600; text-decoration:underline; text-decoration-thickness:1px; text-underline-offset:3px}
""".strip()

# Scripts that need another font or more room than the Latin serif.
LAB_CSS = CSS + """
.no,.en,.ask,.notes,.type,code#typeans,code.typeans{unicode-bidi:plaintext}
:lang(fa),:lang(ar),:lang(ur),:lang(ps),:lang(ckb){font-family:Vazirmatn,"Noto Naskh Arabic","Geeza Pro",Tahoma,"Segoe UI",sans-serif; line-height:1.75; letter-spacing:0}
:lang(he){font-family:"SBL Hebrew","Noto Sans Hebrew","Segoe UI",Arial,sans-serif; letter-spacing:0}
:lang(hi),:lang(mr),:lang(ne),:lang(bn),:lang(ta),:lang(te),:lang(th),:lang(km),:lang(my),:lang(lo){line-height:1.6; letter-spacing:0}
:lang(ja),:lang(zh),:lang(yue),:lang(ko){font-family:"Noto Sans CJK","Hiragino Sans","Microsoft YaHei","Yu Gothic","Malgun Gothic",sans-serif; letter-spacing:0}"""


class NoteType:
    """One Anki note type. `columns` maps our names of the values (note_values) to its field names."""
    def __init__(self, mid, name, fields, types, templates, css, columns, tag):
        self.id, self.name, self.fields, self.types = mid, name, fields, types
        self.templates, self.css, self.columns, self.tag = templates, css, columns, tag


NORSK = NoteType(MODEL_ID, MODEL_NAME, FIELDS, CARD_TYPES, TEMPLATES, CSS, {"text": "Norwegian", "trans": "English"}, "norsk_trainer")
LAB = NoteType(LAB_MODEL_ID, LAB_MODEL_NAME, LAB_FIELDS, LAB_CARD_TYPES, LAB_TEMPLATES, LAB_CSS, {"text": "Sentence", "trans": "Translation"}, "sentence_lab")


def note_type(langs):
    """The note type for a pair of languages (languages.pair)."""
    return NORSK if tuple(langs) == languages.DEFAULT else LAB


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




SUBDECKS = ("none", "type", "topic", "level")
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
    langs = languages.of_db(db)
    types = [k for k in TYPE_KEYS if k in (b.get("types") or [])]
    if not langs[1] and types and not set(types) & {"listen", "dictation"}:
        raise ApiError(400, "This database has no translations, so choose Listen or Dictation cards.")
    if not types:
        raise ApiError(400, "Choose at least one card type.")
    formats = [f for f in FORMATS if f in (b.get("formats") or ["apkg"])]
    if not formats:
        raise ApiError(400, "Choose at least one file: Anki deck or HTML page.")
    return {"name": name, "deck_id": deck_id, "types": types, "db": db or "", "langs": langs, "formats": formats,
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


def mark_items(con, deck, ids, present):
    """Correct the record of what is in a deck (the app cannot see changes made inside Anki).
    deck: a deck number, or "any" (only with present=False) for every deck."""
    if deck == "any" and not present:
        where, args = "", []
    else:
        try:
            num = int(str(deck))
        except ValueError:
            raise ApiError(400, "Bad deck number")
        if not con.execute("SELECT 1 FROM anki_decks WHERE id=?", (num,)).fetchone():
            raise ApiError(404, "Deck not found")
        where, args = " AND deck_id=?", [num]
    n = con.total_changes
    if present:
        con.executemany("INSERT OR IGNORE INTO anki_items(deck_id,sentence_id,exported_at) SELECT ?, id, ? FROM sentences WHERE id=?",
                        [(num, int(time.time()), i) for i in ids])
    else:
        con.executemany("DELETE FROM anki_items WHERE sentence_id=?" + where, [[i] + args for i in ids])
    return {"changed": con.total_changes - n}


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


def group_of(r, how, kind=""):
    """Sub-deck name of one card of a sentence ("" = the main deck). kind: its card type."""
    if how == "type":
        return dict((k, label) for k, label, _ in CARD_TYPES)[kind]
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
    langs = opts["langs"]
    kind = note_type(langs)
    text, trans = kind.columns["text"], kind.columns["trans"]
    nor, eng = (r["norwegian"] or "").strip(), (r["english"] or "").strip() if langs[1] else ""
    vals = {text: html.escape(nor, quote=False), trans: html.escape(eng, quote=False),
            "Audio": sound(langs[0], nor) if nor else "",
            trans + "Audio": sound(langs[1], eng) if (eng and opts.get("en_audio")) else "",
            "Topics": html.escape(" · ".join(tags), quote=False), "Level": str(r.get("level") or ""),
            "Notes": html.escape((r.get("notes") or "").strip(), quote=False)}
    vals["Footer"] = footer_html(opts.get("footer") or "")
    vals["FooterFront"] = "1" if vals["Footer"] and opts.get("footer_front") else ""
    for k, label, _ in CARD_TYPES:
        vals[label] = "1" if k in opts["types"] else ""
    if kind is LAB:
        vals.update(Language=languages.name(langs[0]), LanguageCode=languages.locale(langs[0]),
                    TranslationCode=languages.locale(langs[1]) if langs[1] else "")
    return vals


def card_kinds(vals, kind=NORSK):
    """(ord, key) of the cards this note makes."""
    return [(o, k) for o, (k, _, needs) in enumerate(kind.types) if all(vals[n] for n in needs)]


def _model(deck_id, now, kind=NORSK):
    tmpls = [{"name": label, "ord": i, "qfmt": "{{#%s}}{{#%s}}%s{{/%s}}{{/%s}}" % (needs[0], needs[1], kind.templates[k][0], needs[1], needs[0]),
              "afmt": kind.templates[k][1], "did": None, "bqfmt": "", "bafmt": ""}
             for i, (k, label, needs) in enumerate(kind.types)]
    flds = [{"name": f, "ord": i, "sticky": False, "rtl": False, "font": "Arial", "size": 20, "media": []}
            for i, f in enumerate(kind.fields)]
    req = [[i, "all", [kind.fields.index(n) for n in needs]] for i, (_, _, needs) in enumerate(kind.types)]
    return {"id": kind.id, "name": kind.name, "type": 0, "mod": now, "usn": -1, "sortf": 0, "did": deck_id,
            "tmpls": tmpls, "flds": flds, "css": kind.css, "latexPre": LATEX_PRE, "latexPost": "\\end{document}",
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


NO_CARDS = "No cards could be made. Listen and Dictation cards need audio, Translate cards need a translation."


# ---------------------------------------------------------------- .apkg
def build_apkg(rows, opts, media):
    """rows: dicts with id, norwegian, english, tags (list or comma text), level, notes.
    media: {(lang, text): Path or None} of saved audio. Returns (apkg bytes, notes, cards)."""
    now, ms = int(time.time()), int(time.time() * 1000)
    did, kind = opts["deck_id"], note_type(opts["langs"])
    text = kind.columns["text"]
    files = {}                       # media name in Anki -> mp3 bytes

    def sound(lang, text):
        p = media.get((lang, text))
        if not p:
            return ""
        name = "nt-" + p.name
        files[name] = p.read_bytes()
        return "[sound:%s]" % name

    decks = {opts["name"]: did}      # full deck name -> id
    notes, cards, home = [], [], anki_db(opts.get("db"))
    for i, r in enumerate(rows):
        vals = note_values(r, opts, sound)
        nid = ms + i
        guid = "nt" + hashlib.sha1(("%s|%s|%s" % (did, home, r["id"])).encode("utf-8")).hexdigest()[:18]
        tags = _tags(r)
        anki_tags = " ".join([kind.tag] + [_anki_tag(t) for t in tags] + (["level_%s" % r["level"]] if r.get("level") else []))
        notes.append((nid, guid, kind.id, now, -1, " %s " % anki_tags, "\x1f".join(vals[f] for f in kind.fields),
                      vals[text], _csum(vals[text]), 0, ""))
        for o, k in card_kinds(vals, kind):
            g = group_of(r, opts.get("subdecks"), k)
            full = opts["name"] + "::" + g if g else opts["name"]
            decks.setdefault(full, _sub_id(did, full))
            cards.append([nid, o, decks[full]])
    if not cards:
        raise ApiError(400, NO_CARDS)
    if opts.get("order") == "random":
        random.shuffle(cards)
    card_rows = [(ms + len(notes) + j, nid, d, o, now, -1, 0, 0, j + 1, 0, 0, 0, 0, 0, 0, 0, 0, "")
                 for j, (nid, o, d) in enumerate(cards)]

    for full in list(decks):          # parents of "A::B::C"
        parts = full.split("::")
        for depth in range(1, len(parts)):
            decks.setdefault("::".join(parts[:depth]), _sub_id(did, "::".join(parts[:depth])))
    desc = "Made with Sentence Lab. %d sentences, %d cards." % (len(notes), len(cards))
    deck_json = {"1": _deck(1, "Default", now)}
    for full, i in decks.items():
        deck_json[str(i)] = _deck(i, full, now, desc if i == did else "")
    conf = {"nextPos": len(cards) + 1, "estTimes": True, "activeDecks": [did], "sortType": "noteFld", "timeLim": 0,
            "sortBackwards": False, "addToCur": True, "curDeck": did, "newBury": True, "newSpread": 0,
            "dueCounts": True, "curModel": kind.id, "collapseTime": 1200}

    return write_apkg({str(kind.id): _model(did, now, kind)}, deck_json, conf, notes, card_rows, files), len(notes), len(cards)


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
        if back else '<input class="typeans" type="text" dir="auto" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Type here">'),
        tmpl)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: vals.get(m.group(1), ""), tmpl)


def html_cards(rows, opts, audio_key):
    """Card faces for the HTML page. audio_key(lang, text) -> key in the audio map, or None."""
    def sound(lang, text):
        k = audio_key(lang, text)
        return '<a class="replay-button soundLink" href="#" data-a="%s">%s</a>' % (k, PLAY_SVG) if k else ""
    cards, kind = [], note_type(opts["langs"])
    for i, r in enumerate(rows):
        vals = note_values(r, opts, sound)
        for _, k in card_kinds(vals, kind):
            g = group_of(r, opts.get("subdecks"), k)
            cards.append({"t": k, "s": i, "g": g, "f": render_template(kind.templates[k][0], vals, False),
                          "b": render_template(kind.templates[k][1], vals, True),
                          "q": "%s %s" % tuple(_strip_html(vals[kind.columns[c]]) for c in ("text", "trans"))})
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
        raise ApiError(400, NO_CARDS)
    from .anki_html import PAGE
    data = {"name": opts["name"], "cards": cards, "audio": {k: src for src, k in keys.items()}, "embed": embed, "theme": theme,
            "types": [[k, label] for k, label, _ in CARD_TYPES if any(c["t"] == k for c in cards)],
            "made": time.strftime("%Y-%m-%d"), "sentences": len(rows)}
    page = (PAGE.replace("__TITLE__", html.escape(opts["name"])).replace("__CSS__", note_type(opts["langs"]).css)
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
        lang, trans = opts["langs"]
        for r in rows:
            if JOB["cancel"]:
                JOB["error"] = "Cancelled"
                return
            wanted = [(lang, (r["norwegian"] or "").strip())]
            if opts["en_audio"] and trans:
                wanted.append((trans, (r["english"] or "").strip()))
            for code, text in wanted:
                if text and (code, text) not in media:
                    media[(code, text)] = _audio(text, code, opts, state)
            JOB["done"] += 1
        missing = [k for k, v in media.items() if not v]
        if missing and not state["offline"] and not JOB["cancel"]:      # second chance after a short pause
            JOB["phase"] = "retry"
            time.sleep(2)
            JOB["failed"] = 0
            for k in missing:
                media[k] = _audio(k[1], k[0], opts, state, tries=3)
        no_audio = [r["norwegian"] for r in rows if not media.get((lang, (r["norwegian"] or "").strip()))]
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
    """How many sentences (and translations, when wanted) have no saved audio yet."""
    from .database import session
    with session(opts["db"]) as con:
        have, (lang, trans) = tts.names(con), languages.pair(con)
    no = sum(1 for r in rows if r["norwegian"] and not tts.has(have, r["norwegian"].strip(), lang, opts["engine"], opts["voice"]))
    en = sum(1 for r in rows if trans and opts["en_audio"] and (r["english"] or "").strip()
             and not tts.has(have, r["english"].strip(), trans, opts["engine"], opts["voice"]))
    return no, en


def cancel():
    JOB["cancel"] = True


def result(kind):
    kind = "html" if kind == "html" else "apkg"
    p = EXPORT_DIR / ("deck." + kind)
    if JOB["running"] or kind not in JOB["ready"] or not p.exists():
        raise ApiError(404, "No file is ready. Build the deck first.")
    return p.read_bytes(), JOB["filename"] + "." + kind
