"""Small text helpers shared by several modules."""
import re
import unicodedata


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


def csv_list(v):
    items = v.split(",") if isinstance(v, str) else (v if isinstance(v, list) else [])
    return [str(x).strip() for x in items if str(x).strip() != ""]
