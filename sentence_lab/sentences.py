"""Sentences: listing, editing, bulk actions, tags and export."""
import csv
import datetime
import io
import json
import time

from . import languages
from .database import row_dict
from .errors import ApiError
from .filters import build_where
from .textutil import clamp_level, dup_key, norm_tags
from .tts import audio_flags, names

SORTS = {"id": "id", "norwegian": "norwegian COLLATE NOCASE", "english": "english COLLATE NOCASE", "level": "level",
         "attempts": "attempts", "box": "box", "created": "created_at", "last_at": "COALESCE(last_at,0)",
         "due_at": "COALESCE(due_at,0)",
         "accuracy": "(CASE WHEN attempts=0 THEN -1 ELSE 1.0*correct/attempts END)"}


def status_counts(con, params):
    """How many sentences each status has, with the other filters applied."""
    parts, args = [], []
    for st in ("new", "learning", "mastered", "due", "missed", "starred"):
        cond, a = build_where({"status": st})
        parts.append("COALESCE(SUM(%s),0) AS %s" % (cond.replace(" WHERE ", "", 1), '"%s"' % st))
        args += a
    where, wargs = build_where({k: v for k, v in params.items() if k != "status"})
    return dict(con.execute("SELECT COUNT(*) AS total, %s FROM sentences%s" % (", ".join(parts), where), args + wargs).fetchone())


def decks_of(con, ids):
    """{sentence id: [{id, name, at}]}: the Anki decks each sentence was put into."""
    out = {}
    if ids:
        for r in con.execute("SELECT i.sentence_id, i.exported_at, d.id, d.name FROM anki_items i JOIN anki_decks d ON d.id=i.deck_id "
                             "WHERE i.sentence_id IN (%s) ORDER BY d.name COLLATE NOCASE" % ",".join("?" * len(ids)), ids):
            out.setdefault(r["sentence_id"], []).append({"id": str(r["id"]), "name": r["name"], "at": r["exported_at"]})
    return out


def list_sentences(con, params):
    where, args = build_where(params)
    total = con.execute("SELECT COUNT(*) FROM sentences" + where, args).fetchone()[0]
    sort = SORTS.get(params.get("sort"), "id")
    direction = "DESC" if params.get("dir") == "desc" else "ASC"
    size = max(10, min(200, int(params.get("size") or 25)))
    page = max(1, int(params.get("page") or 1))
    have, langs = names(con), languages.pair(con)
    rows = con.execute("SELECT * FROM sentences%s ORDER BY %s %s, id ASC LIMIT ? OFFSET ?" % (where, sort, direction),
                       args + [size, (page - 1) * size]).fetchall()
    out = [audio_flags(row_dict(r), have, langs, params.get("engine") or "auto", params.get("voice") or "pernille") for r in rows]
    decks = decks_of(con, [d["id"] for d in out])
    for d in out:
        d["decks"] = decks.get(d["id"], [])
    res = {"total": total, "page": page, "pages": max(1, -(-total // size)), "rows": out}
    if params.get("counts") == "1":
        res["counts"] = status_counts(con, params)
    return res


def tag_counts(con):
    counts = {}
    for r in con.execute("SELECT tags FROM sentences"):
        for t in [x for x in r[0].split(",") if x]:
            counts[t] = counts.get(t, 0) + 1
    return [{"tag": k, "n": v} for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def add_sentence(con, b):
    nor, eng = (b.get("norwegian") or "").strip(), (b.get("english") or "").strip()
    if not nor:
        raise ApiError(400, "Write the sentence first.")
    key = dup_key(nor)
    for r in con.execute("SELECT norwegian FROM sentences"):
        if dup_key(r[0]) == key:
            raise ApiError(409, "This sentence is already in the database.")
    cur = con.execute("INSERT INTO sentences(norwegian,english,tags,level,starred,notes,created_at) VALUES(?,?,?,?,?,?,?)",
                      (nor, eng, norm_tags(b.get("tags")), clamp_level(b.get("level")), 1 if b.get("starred") else 0,
                       (b.get("notes") or "").strip(), int(time.time())))
    return {"id": cur.lastrowid}


def update_sentence(con, sid, b):
    sets, args = [], []
    if "norwegian" in b:
        if not str(b["norwegian"]).strip():
            raise ApiError(400, "The sentence cannot be empty.")
        old, new = con.execute("SELECT norwegian FROM sentences WHERE id=?", (sid,)).fetchone() or ("",), str(b["norwegian"]).strip()
        if old[0].strip() != new and dup_key(old[0]) == dup_key(new) != "":        # only a comma or a capital: the real recording still fits
            con.execute("INSERT OR IGNORE INTO audio SELECT nt_rec(?), kind, data, created_at FROM audio WHERE name=nt_rec(?)", (new, old[0]))
        sets.append("norwegian=?"); args.append(str(b["norwegian"]).strip())
    if "english" in b:
        sets.append("english=?"); args.append(str(b["english"]).strip())
    if "tags" in b:
        sets.append("tags=?"); args.append(norm_tags(b["tags"]))
    if "level" in b:
        sets.append("level=?"); args.append(clamp_level(b["level"]))
    if "starred" in b:
        sets.append("starred=?"); args.append(1 if b["starred"] else 0)
    if "notes" in b:
        sets.append("notes=?"); args.append(str(b["notes"]).strip())
    if sets:
        con.execute("UPDATE sentences SET %s WHERE id=?" % ",".join(sets), args + [sid])
    return {"ok": True}


def attempt_history(con, sid):
    rows = con.execute("SELECT ts, correct, mode, ms, answer FROM attempts WHERE sentence_id=? ORDER BY ts DESC LIMIT 100",
                       (sid,)).fetchall()
    return {"history": [dict(r) for r in rows]}


def select_ids(con, body):
    """Ids chosen by the user: either an explicit list or "everything matching this filter"."""
    if body.get("all_matching"):
        where, args = build_where(body.get("filter") or {})
        return [r[0] for r in con.execute("SELECT id FROM sentences" + where, args)]
    return [int(i) for i in body.get("ids", [])]


def bulk_action(con, body):
    action = body.get("action")
    ids = select_ids(con, body)
    if action == "ids":
        return {"ids": ids}
    now = int(time.time())
    for i in range(0, len(ids), 400):
        chunk = ids[i:i + 400]
        ph = ",".join("?" * len(chunk))
        if action == "delete":
            con.execute("DELETE FROM attempts WHERE sentence_id IN (%s)" % ph, chunk)
            con.execute("DELETE FROM sentences WHERE id IN (%s)" % ph, chunk)
            con.execute("DELETE FROM anki_items WHERE sentence_id IN (%s)" % ph, chunk)
        elif action == "set_level":
            con.execute("UPDATE sentences SET level=? WHERE id IN (%s)" % ph, [clamp_level(body.get("value"))] + chunk)
        elif action in ("add_tags", "remove_tags", "set_tags"):
            _change_tags(con, action, norm_tags(body.get("value")), chunk, ph)
        elif action in ("star", "unstar"):
            con.execute("UPDATE sentences SET starred=? WHERE id IN (%s)" % ph, [1 if action == "star" else 0] + chunk)
        elif action == "due_now":
            con.execute("UPDATE sentences SET due_at=? WHERE attempts>0 AND id IN (%s)" % ph, [now - 1] + chunk)
        elif action == "reset_progress":
            con.execute("DELETE FROM attempts WHERE sentence_id IN (%s)" % ph, chunk)
            con.execute("UPDATE sentences SET attempts=0, correct=0, last_result=NULL, last_at=NULL, box=0, due_at=NULL "
                        "WHERE id IN (%s)" % ph, chunk)
        else:
            raise ApiError(400, "Unknown action")
    return {"affected": len(ids)}


def _change_tags(con, action, value, chunk, ph):
    new = value.split(",") if value else []
    for r in con.execute("SELECT id, tags FROM sentences WHERE id IN (%s)" % ph, chunk).fetchall():
        cur = [t for t in r["tags"].split(",") if t]
        if action == "add_tags":
            res = cur + [t for t in new if t not in cur]
        elif action == "remove_tags":
            res = [t for t in cur if t not in new]
        else:
            res = new
        con.execute("UPDATE sentences SET tags=? WHERE id=?", (",".join(res), r["id"]))


def export_rows(con, params):
    where, args = build_where(params)
    return con.execute("SELECT * FROM sentences" + where + " ORDER BY id", args).fetchall()


def to_csv(rows, langs=languages.DEFAULT):
    """langs: the languages of the database, which name the first two columns."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([languages.name(langs[0]), languages.name(langs[1]) if langs[1] else "Translation", "Tags", "Level", "Starred", "Attempts", "Correct", "Last practised"])
    for r in rows:
        last = datetime.datetime.fromtimestamp(r["last_at"]).strftime("%Y-%m-%d %H:%M") if r["last_at"] else ""
        w.writerow([r["norwegian"], r["english"], r["tags"].replace(",", ", "), r["level"], r["starred"],
                    r["attempts"], r["correct"], last])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")  # BOM so Excel shows æøå correctly


def to_json(rows):
    return json.dumps([row_dict(r) for r in rows], ensure_ascii=False, indent=1).encode("utf-8")
