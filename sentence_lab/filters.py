"""One WHERE-clause builder shared by the library, bulk actions, export and practice."""
import time

from .config import MASTERED_BOX
from .errors import ApiError
from .textutil import csv_list, word_list


_SAVED = "(SELECT name FROM audio)"
_NO = "(nt_rec(norwegian) IN %s OR nt_audio(norwegian,0,?,?) IN %s)" % (_SAVED, _SAVED)
_EN = "(english='' OR nt_translated()=0 OR nt_audio(english,1,?,?) IN %s)" % _SAVED
AUDIO_FILTERS = {"ready": "(%s AND %s)" % (_NO, _EN), "no_missing": "NOT " + _NO, "en_missing": "NOT " + _EN}


def build_where(p):
    """Shared filter used by the library, bulk actions, export and practice."""
    w, a = [], []
    q = (p.get("q") or "").strip()
    if q:
        w.append("(norwegian LIKE ? ESCAPE '!' OR english LIKE ? ESCAPE '!' OR tags LIKE ? ESCAPE '!')")
        like = q.replace("!", "!!").replace("%", "!%").replace("_", "!_")   # typed % and _ are plain text
        a += ["%" + like + "%"] * 3
    words = str(p.get("words") or "").strip()
    if words:                               # whole words, in the sentence, its translation or either
        if not word_list(words):
            w.append("0")
        else:
            start = 1 if p.get("word_start") in (True, 1, "1", "true") else 0
            roles = {"t": [0], "s": [1]}.get(p.get("word_in"), [0, 1])
            w.append("(" + " OR ".join("nt_word(%s,%d,?,?)" % (("norwegian", "english")[r], r) for r in roles) + ")")
            a += [words, start] * len(roles)
    try:
        if p.get("lmin") not in (None, ""):
            w.append("level>=?"); a.append(int(p["lmin"]))
        if p.get("lmax") not in (None, ""):
            w.append("level<=?"); a.append(int(p["lmax"]))
    except ValueError:
        raise ApiError(400, "Level must be a number")
    tags = csv_list(p.get("tags"))
    if tags:
        joiner = " AND " if p.get("tag_mode") == "all" else " OR "
        w.append("(" + joiner.join(["(',' || tags || ',') LIKE ?"] * len(tags)) + ")")
        a += ["%," + t.lower() + ",%" for t in tags]
    st = p.get("status")
    simple = {"new": "attempts=0", "practiced": "attempts>0", "missed": "last_result=0",
              "learning": "attempts>0 AND box<%d" % MASTERED_BOX, "mastered": "box>=%d" % MASTERED_BOX,
              "starred": "starred=1"}
    if st in simple:
        w.append("(" + simple[st] + ")")
    elif st == "due":
        w.append("(attempts>0 AND due_at<=?)"); a.append(int(time.time()))
    if p.get("anki_deck") and p.get("anki_in") in ("yes", "no"):
        neg = "" if p["anki_in"] == "yes" else "NOT "
        if p["anki_deck"] == "any":
            w.append("id %sIN (SELECT sentence_id FROM anki_items)" % neg)
        else:
            try:
                deck = int(p["anki_deck"])
            except ValueError:
                raise ApiError(400, "Bad deck number")
            w.append("id %sIN (SELECT sentence_id FROM anki_items WHERE deck_id=?)" % neg)
            a.append(deck)
    if p.get("audio") in AUDIO_FILTERS:     # nt_audio / nt_rec are SQL functions added by database.connect
        w.append(AUDIO_FILTERS[p["audio"]])
        a += [p.get("engine") or "auto", p.get("voice") or "pernille"] * AUDIO_FILTERS[p["audio"]].count("nt_audio")
    ids = csv_list(p.get("ids"))
    if p.get("ids") is not None and not ids:
        w.append("0")   # an explicit but empty selection matches nothing
    elif ids:
        try:
            w.append("id IN (" + ",".join(str(int(i)) for i in ids) + ")")
        except ValueError:
            raise ApiError(400, "Bad id list")
    return ((" WHERE " + " AND ".join(w)) if w else ""), a
