"""Choosing sentences for a session and recording answers (spaced repetition)."""
import random
import time

from .config import INTERVALS
from .database import row_dict
from .errors import ApiError
from .filters import build_where


def build_queue(con, cfg):
    where, args = build_where(cfg)
    now = int(time.time())
    strat = cfg.get("strategy") or "smart"
    days = max(1, int(cfg.get("days") or 7))
    since = now - days * 86400
    ex = {
        "new": ("attempts=0", []),
        "missed": ("last_result=0", []),
        "never_correct": ("attempts>0 AND correct=0", []),
        "weakest": ("attempts>0", []),
        "due": ("attempts>0 AND due_at<=?", [now]),
        "stale": ("(last_at IS NULL OR last_at<?)", [since]),
        "wrong_since": ("EXISTS(SELECT 1 FROM attempts a WHERE a.sentence_id=sentences.id AND a.correct=0 AND a.ts>=?)", [since]),
        "correct_since": ("EXISTS(SELECT 1 FROM attempts a WHERE a.sentence_id=sentences.id AND a.correct=1 AND a.ts>=?)", [since]),
        "starred": ("starred=1", []),
    }
    if strat in ex:
        cond, cargs = ex[strat]
        where += (" AND " if where else " WHERE ") + "(" + cond + ")"
        args = args + cargs
    rows = [row_dict(r) for r in con.execute("SELECT * FROM sentences" + where, args)]
    rnd = random.random
    if strat == "smart":
        due = sorted([r for r in rows if r["attempts"] and (r["due_at"] or 0) <= now], key=lambda r: r["due_at"] or 0)
        new = [r for r in rows if not r["attempts"]]
        rest = [r for r in rows if r["attempts"] and (r["due_at"] or 0) > now]
        random.shuffle(new); random.shuffle(rest)
        rows = due + new + rest
    elif strat == "due":
        rows.sort(key=lambda r: r["due_at"] or 0)
    elif strat == "weakest":
        rows.sort(key=lambda r: (r["correct"] / r["attempts"], rnd()))
    elif strat == "stale":
        rows.sort(key=lambda r: (r["last_at"] or 0, rnd()))
    elif cfg.get("shuffle", True):
        random.shuffle(rows)
    else:
        rows.sort(key=lambda r: r["id"])
    total = len(rows)
    count = int(cfg.get("count") or 0)
    if count > 0:
        rows = rows[:count]
    return total, rows


def record_attempt(con, sid, ok, mode, ms, answer):
    s = con.execute("SELECT * FROM sentences WHERE id=?", (sid,)).fetchone()
    if not s:
        raise ApiError(404, "Sentence not found")
    now = int(time.time())
    if ok:
        box = min(s["box"] + 1, len(INTERVALS) - 1)
        due = now + INTERVALS[box] * 86400
    else:
        box = max(0, s["box"] - 2)
        due = now + 600
    con.execute("INSERT INTO attempts(sentence_id,ts,correct,mode,ms,answer) VALUES(?,?,?,?,?,?)",
                (sid, now, 1 if ok else 0, mode, ms, (answer or "")[:500]))
    con.execute("UPDATE sentences SET attempts=attempts+1, correct=correct+?, last_result=?, last_at=?, box=?, due_at=? WHERE id=?",
                (1 if ok else 0, 1 if ok else 0, now, box, due, sid))
    return row_dict(con.execute("SELECT * FROM sentences WHERE id=?", (sid,)).fetchone())
