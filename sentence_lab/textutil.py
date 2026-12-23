"""Small text helpers shared by several modules."""
import re
import unicodedata
from functools import lru_cache


def norm_tags(v):
    parts = v if isinstance(v, list) else re.split(r"[,;|]", str(v or ""))
    out = []
    for p in parts:
        p = re.sub(r"[%_]", "", str(p).strip().lower())
        if p and p not in out:
            out.append(p)
    return ",".join(out)


def clamp_level(v, default=1):
    try:
        n = int(float(str(v).strip()))
    except Exception:
        return default
    return max(1, min(10, n))


def dup_key(s):
    """The sentence without case and punctuation, to find duplicates."""
    s = (s or "").lower()
    if any(unicodedata.category(c)[0] == "M" for c in s):       # vowel signs (Hindi, Thai, Arabic ...) are part of the word
        s = unicodedata.normalize("NFC", s)
        return " ".join("".join(c if c.isalnum() or unicodedata.category(c)[0] == "M" else " " for c in s).split())
    return re.sub(r"[\W_]+", " ", s, flags=re.UNICODE).strip()


_MARKS = re.compile("[\u064b-\u065f\u0670\u0640\u0591-\u05c7]")      # short vowels nobody types (Arabic, Persian, Hebrew)
_SAME = str.maketrans("\u064a\u0649\u0643\u0623\u0625\u0671", "\u06cc\u06cc\u06a9\u0627\u0627\u0627")  # Arabic and Persian letters that look alike


def norm_text(s):
    """The text to search words in: no case, punctuation or short vowels (like normTxt in lang.js)."""
    s = _MARKS.sub("", unicodedata.normalize("NFC", s or "").lower().replace("i\u0307", "i")).translate(_SAME)
    return " ".join("".join(c if c.isalnum() or unicodedata.category(c)[0] == "M" else " " for c in s).split())


def has_text(q, *texts):
    """Is q part of one of the texts? Big and small letters are the same, also Å and å (LIKE in SQLite knows only A to Z)."""
    q = unicodedata.normalize("NFC", q or "").lower()
    return any(q in unicodedata.normalize("NFC", t or "").lower() for t in texts)


@lru_cache(maxsize=64)
def word_list(words):
    """'coffee, cup of tea' -> the words and phrases to look for."""
    return tuple(dict.fromkeys(filter(None, (norm_text(w) for w in re.split("[,;\u060c\u061b\u3001\uff0c\n]", words or "")))))


def has_word(text, words, start=False, spaces=True):
    """Is one of the words in the text, as a whole word? start: longer words that begin with it count too (bil -> bilen).
    A language written without spaces has no word borders, so there any place counts."""
    t = norm_text(text)
    if not spaces:
        t = t.replace(" ", "")
        return any(w.replace(" ", "") in t for w in word_list(words))
    t = " " + t + " "
    return any((" " + w + ("" if start else " ")) in t for w in word_list(words))


def csv_list(v):
    items = v.split(",") if isinstance(v, str) else (v if isinstance(v, list) else [])
    return [str(x).strip() for x in items if str(x).strip() != ""]
