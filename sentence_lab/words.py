"""My words: which dictionary words the learner is learning or already knows (stored in each database),
and the vocabulary of the database's sentences.

A saved word keeps a copy of its meaning and all its written forms (`word_forms`), so marks in
sentences work even when the dictionary is not connected.
"""
import collections
import time

from . import dictionary as dic
from .errors import ApiError

STATUSES = ("learning", "known")


def _txt(v, n=400):
    return str(v or "").strip()[:n]


def marks(con, forms):
    """{form: status} for the written forms of saved words."""
    forms = [f for f in dict.fromkeys(dic.normalize(f) for f in forms or []) if f][:3000]
    out = {}
    for i in range(0, len(forms), 400):
        chunk = forms[i:i + 400]
        q = ("SELECT f.form, w.status FROM word_forms f JOIN words w ON w.key=f.key WHERE f.form IN (%s)"
             % ",".join("?" * len(chunk)))
        for form, st in con.execute(q, chunk):
            if out.get(form) != "learning":        # a form of two words: "learning" wins, it needs attention
                out[form] = st
    choice = dict(con.execute("SELECT form, key FROM word_choice"))
    for form in [f for f in forms if f in choice]:
        r = con.execute("SELECT status FROM words WHERE key=?", (choice[form],)).fetchone()
        if r:
            out[form] = r[0]
        else:
            out.pop(form, None)
    return out


def statuses(con, keys):
    keys = list(keys)
    if not keys:
        return {}
    q = "SELECT key, status FROM words WHERE key IN (%s)" % ",".join("?" * len(keys))
    return dict(con.execute(q, keys))


def set_words(con, items, status):
    """Save (or with status None / '' remove) words. items: [{key, headword, ids, gloss_en, gloss_fa, cls_en, article}]."""
    if status and status not in STATUSES:
        raise ApiError(400, "Unknown word status.")
    now = int(time.time())
    done = 0
    for it in items or []:
        key = dic.normalize(it.get("key") or "")
        if not key:
            continue
        if not status:
            con.execute("DELETE FROM words WHERE key=?", (key,))
            con.execute("DELETE FROM word_forms WHERE key=?", (key,))
            done += 1
            continue
        con.execute("INSERT INTO words(key,headword,status,gloss_en,gloss_fa,cls_en,article,added_at,changed_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET status=excluded.status, "
                    "changed_at=excluded.changed_at, headword=excluded.headword, "
                    "gloss_en=CASE WHEN excluded.gloss_en<>'' THEN excluded.gloss_en ELSE words.gloss_en END, "
                    "gloss_fa=CASE WHEN excluded.gloss_fa<>'' THEN excluded.gloss_fa ELSE words.gloss_fa END, "
                    "cls_en=CASE WHEN excluded.cls_en<>'' THEN excluded.cls_en ELSE words.cls_en END, "
                    "article=CASE WHEN excluded.article<>'' THEN excluded.article ELSE words.article END",
                    (key, _txt(it.get("headword"), 120) or key, status, _txt(it.get("gloss_en")), _txt(it.get("gloss_fa")),
                     _txt(it.get("cls_en"), 60), _txt(it.get("article"), 10), now, now))
        forms = {key} | {dic.normalize(f) for f in it.get("forms") or []}
        ids = [str(i) for i in it.get("ids") or []][:40]
        if ids and dic.files():
            try:
                forms |= dic.forms_of(ids)
            except ApiError:
                pass               # dictionary busy: the forms the page sent are enough for now
        con.executemany("INSERT OR IGNORE INTO word_forms(form,key) VALUES(?,?)", [(f, key) for f in forms if f])
        done += 1
    return {"changed": done}


def choose(con, form, key):
    form, key = dic.normalize(form), dic.normalize(key)
    if not form:
        raise ApiError(400, "No word given.")
    if key:
        con.execute("INSERT INTO word_choice(form,key) VALUES(?,?) ON CONFLICT(form) DO UPDATE SET key=excluded.key", (form, key))
    else:
        con.execute("DELETE FROM word_choice WHERE form=?", (form,))
    return {"ok": True}


def saved(con):
    return {"words": [dict(r) for r in con.execute("SELECT * FROM words ORDER BY changed_at DESC")]}


# ---------------------------------------------------------------- vocabulary of the sentences
def _sentence_forms(con):
    """[(id, norwegian, english, [(written, normalized)])] of every sentence."""
    out = []
    for r in con.execute("SELECT id, norwegian, english FROM sentences ORDER BY id"):
        out.append((r[0], r[1], r[2], [(w, dic.normalize(w)) for w in dic.words(r[1])]))
    return out


def analysis(con):
    """Vocabulary of the database: every word of every sentence mapped to its headword.

    Returns {words: {key: {...}}, unknown: {form: {...}}, sent: [(id, [unit keys])]} where a unit key is
    'w:<headword key>', 'c:<compound form>' (unknown to the dictionary, made of known parts),
    'n:<name>' or 'u:<form>' (not in the dictionary)."""
    sents = _sentence_forms(con)
    count = collections.Counter()
    upper = collections.defaultdict(lambda: True)     # always written with a capital ...
    inside = collections.defaultdict(bool)             # ... and seen inside a sentence, not only first: a name
    for _, _, _, ws in sents:
        seen = set()
        for i, (w, f) in enumerate(ws):
            if f not in seen:
                count[f] += 1
                seen.add(f)
            upper[f] = upper[f] and w[:1].isupper()
            inside[f] = inside[f] or i > 0
    first_upper = {f: upper[f] and inside[f] for f in count}
    lemmas = dic.analyse(list(count))
    choice = dict(con.execute("SELECT form, key FROM word_choice"))
    mine = {r[0]: dict(r) for r in con.execute("SELECT * FROM words")}
    mine_forms = collections.defaultdict(list)
    for form, key in con.execute("SELECT form, key FROM word_forms"):
        mine_forms[form].append(key)
    words, unknown, unit = {}, {}, {}
    for f, n in count.items():
        cands = lemmas.get(f, [])
        pick = None
        if f in choice:
            pick = next((c for c in cands if c["key"] == choice[f]), None)
            if not pick and choice[f] in mine:
                m = mine[choice[f]]
                pick = {"key": m["key"], "headword": m["headword"], "gloss_en": m["gloss_en"], "gloss_fa": m["gloss_fa"],
                        "cls_en": m["cls_en"], "article": m["article"], "ids": [], "sound": None}
        if not pick and cands:
            saved_c = [c for c in cands if c["key"] in mine]       # a word already in My words wins
            pick = saved_c[0] if saved_c else cands[0]
        if not pick and f in mine_forms:
            m = mine[mine_forms[f][0]]
            pick = {"key": m["key"], "headword": m["headword"], "gloss_en": m["gloss_en"], "gloss_fa": m["gloss_fa"],
                    "cls_en": m["cls_en"], "article": m["article"], "ids": [], "sound": None}
        if pick:
            w = words.get(pick["key"])
            if not w:
                w = words[pick["key"]] = dict(pick, forms=[], sentences=0, others=[c["headword"] for c in cands if c["key"] != pick["key"]],
                                              status=mine.get(pick["key"], {}).get("status", ""))
            w["forms"].append(f)
            unit[f] = "w:" + pick["key"]
        else:
            unknown[f] = {"form": f, "sentences": n, "name": first_upper[f], "parts": None}
            unit[f] = ("n:" if first_upper[f] else "u:") + f
    # compounds: unknown words made of words the dictionary knows (counted through their parts)
    for f, u in list(unknown.items()):
        if u["name"]:
            continue
        try:
            sp = dic.split_compound(f)
        except Exception:
            sp = None
        if sp:
            u["parts"] = sp
            unit[f] = "c:" + f
            for part in sp["parts"]:                  # the parts are words to learn too
                if part["key"] not in words:
                    m = mine.get(part["key"], {})
                    words[part["key"]] = {"key": part["key"], "headword": part["headword"], "gloss_en": part["gloss_en"],
                                          "gloss_fa": part["gloss_fa"], "cls_en": part["cls_en"], "article": part.get("article", ""),
                                          "ids": part.get("ids", []), "sound": None, "forms": [], "sentences": 0, "others": [],
                                          "status": m.get("status", "")}
    sent_units = []
    for sid, _, _, ws in sents:
        units = list(dict.fromkeys(unit[f] for _, f in ws if f in unit))
        counted = set()
        for u in units:
            keys = [u[2:]] if u.startswith("w:") else [p["key"] for p in unknown[u[2:]]["parts"]["parts"]] if u.startswith("c:") else []
            for k in keys:
                if k not in counted:
                    words[k]["sentences"] += 1
                    counted.add(k)
        sent_units.append((sid, units))
    for key, m in mine.items():                       # saved words that are not in any sentence
        if key not in words:
            words[key] = dict(m, forms=[], sentences=0, others=[], ids=[], sound=None)
    return {"words": words, "unknown": unknown, "sent": sent_units}


def _unit_known(u, words, unknown):
    kind, rest = u[0], u[2:]
    if kind == "w":
        return words[rest].get("status") == "known"
    if kind == "n":
        return True                                   # names do not count as new words
    if kind == "c":
        parts = unknown[rest]["parts"]["parts"]
        return all(words.get(p["key"], {}).get("status") == "known" for p in parts)
    return False


def vocab(con):
    if not dic.files():
        return {"dict": False}
    a = analysis(con)
    words, unknown = a["words"], a["unknown"]
    new_per = collections.Counter()
    for _, units in a["sent"]:
        new_per[sum(1 for u in units if not _unit_known(u, words, unknown))] += 1
    rows = sorted(words.values(), key=lambda w: (-w["sentences"], w["headword"]))
    keep = ("key", "headword", "gloss_en", "gloss_fa", "cls_en", "article", "forms", "sentences", "others", "status", "ids", "sound")
    return {"dict": True,
            "words": [{k: w.get(k) for k in keep} for w in rows],
            "unknown": sorted(unknown.values(), key=lambda u: (u["name"], -u["sentences"], u["form"])),
            "sentences": len(a["sent"]),
            "new_per_sentence": {str(k): v for k, v in sorted(new_per.items())}}


def iplus(con, max_new=1, min_new=None):
    """Ids of sentences with at most max_new (and at least min_new) words that are not known yet."""
    if not dic.files():
        raise ApiError(409, "Connect the dictionary first (Words page).")
    max_new = max(0, min(10, int(max_new)))
    min_new = max_new if min_new is None else max(0, min(max_new, int(min_new)))
    a = analysis(con)
    ids = []
    for sid, units in a["sent"]:
        n = sum(1 for u in units if not _unit_known(u, a["words"], a["unknown"]))
        if min_new <= n <= max_new:
            ids.append(sid)
    return {"ids": ids}


def missing_text(con):
    """Words of the sentences that the dictionary does not know (names and compounds left out), one per line."""
    if not dic.files():
        raise ApiError(409, "Connect the dictionary first (Words page).")
    a = analysis(con)
    rows = [u["form"] for u in sorted(a["unknown"].values(), key=lambda u: (-u["sentences"], u["form"]))
            if not u["name"] and not u["parts"]]
    return "\n".join(rows) + ("\n" if rows else "")


def sentences_with(con, forms, limit=8):
    """Sentences that contain one of these written forms."""
    forms = {dic.normalize(f) for f in forms}
    out, total = [], 0
    for sid, nor, eng, ws in _sentence_forms(con):
        if any(f in forms for _, f in ws):
            total += 1
            if len(out) < limit:
                out.append({"id": sid, "norwegian": nor, "english": eng})
    return {"rows": out, "total": total}


def word_card(con, word):
    """Everything the word card shows: dictionary answer, my status per headword, my sentences with it."""
    res = dic.lookup(word)
    st = statuses(con, [l["key"] for l in res["lemmas"]] + [p["key"] for p in ((res["compound"] or {}).get("parts") or [])])
    form = res["key"]
    ch = con.execute("SELECT key FROM word_choice WHERE form=?", (form,)).fetchone()
    res["choice"] = ch[0] if ch else ""
    if res["choice"]:
        res["lemmas"].sort(key=lambda l: l["key"] != res["choice"])
    for l in res["lemmas"]:
        l["status"] = st.get(l["key"], "")
        try:
            l["all_forms"] = sorted(dic.forms_of(l["ids"]))
        except ApiError:
            l["all_forms"] = [l["key"]]
        l["used"] = sentences_with(con, set(l["all_forms"]) | {l["key"]}, 6)
    if res["compound"]:
        for p in res["compound"]["parts"]:
            p["status"] = st.get(p["key"], "")
    if not res["lemmas"]:
        res["used"] = sentences_with(con, [form], 6)
    return res
