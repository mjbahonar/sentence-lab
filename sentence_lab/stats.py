"""Numbers for the dashboard."""
import datetime
import time

from .config import MASTERED_BOX
from .database import row_dict
from . import languages, tts


def get_stats(con, engine="auto", voice="pernille"):
    now = int(time.time())

    def one(sql, *a):
        return con.execute(sql, a).fetchone()[0]

    total = one("SELECT COUNT(*) FROM sentences")
    practiced = one("SELECT COUNT(*) FROM sentences WHERE attempts>0")
    mastered = one("SELECT COUNT(*) FROM sentences WHERE box>=?", MASTERED_BOX)
    a_tot, a_ok, ms = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(correct),0), COALESCE(SUM(MIN(COALESCE(ms,0),120000)),0) FROM attempts").fetchone()
    today = datetime.date.today()
    day0 = int(time.mktime(today.timetuple()))
    t_tot, t_ok = con.execute("SELECT COUNT(*), COALESCE(SUM(correct),0) FROM attempts WHERE ts>=?", (day0,)).fetchone()
    per_day = {r[0]: (r[1], r[2]) for r in con.execute(
        "SELECT date(ts,'unixepoch','localtime'), SUM(correct), COUNT(*)-SUM(correct) FROM attempts WHERE ts>=? GROUP BY 1",
        (day0 - 29 * 86400,))}
    daily = []
    for i in range(29, -1, -1):
        d = (today - datetime.timedelta(days=i)).isoformat()
        c, w = per_day.get(d, (0, 0))
        daily.append({"date": d, "correct": c, "wrong": w})
    days = {r[0] for r in con.execute("SELECT DISTINCT date(ts,'unixepoch','localtime') FROM attempts")}
    d, streak = today, 0
    if d.isoformat() not in days:
        d -= datetime.timedelta(days=1)
    while d.isoformat() in days:
        streak += 1
        d -= datetime.timedelta(days=1)
    by_level = [dict(r) for r in con.execute(
        "SELECT level, COUNT(*) total, SUM(attempts>0) practiced, SUM(attempts) att, SUM(correct) ok, SUM(box>=%d) mastered "
        "FROM sentences GROUP BY level ORDER BY level" % MASTERED_BOX)]
    tags, audio_no, audio_en = {}, 0, 0
    have, (target, trans) = tts.names(con), languages.pair(con)
    for r in con.execute("SELECT norwegian, english, tags, attempts, correct, box FROM sentences"):
        for t in [x for x in r["tags"].split(",") if x]:
            e = tags.setdefault(t, {"tag": t, "total": 0, "att": 0, "ok": 0, "mastered": 0})
            e["total"] += 1; e["att"] += r["attempts"]; e["ok"] += r["correct"]; e["mastered"] += 1 if r["box"] >= MASTERED_BOX else 0
        audio_no += tts.has(have, r["norwegian"].strip(), target, engine, voice)
        audio_en += bool(trans and r["english"].strip()) and tts.has(have, r["english"].strip(), trans, engine, voice)
    hardest = [row_dict(r) for r in con.execute(
        "SELECT * FROM sentences WHERE attempts>=2 AND 1.0*correct/attempts<0.75 "
        "ORDER BY 1.0*correct/attempts ASC, attempts DESC LIMIT 6")]
    recent = [dict(r) for r in con.execute(
        "SELECT a.ts, a.correct, a.mode, s.norwegian FROM attempts a JOIN sentences s ON s.id=a.sentence_id "
        "ORDER BY a.ts DESC LIMIT 8")]
    by_mode = [dict(r) for r in con.execute("SELECT mode, COUNT(*) n, SUM(correct) ok FROM attempts GROUP BY mode")]
    return {"total": total, "practiced": practiced, "new": total - practiced, "mastered": mastered,
            "learning": max(0, practiced - mastered),
            "due": one("SELECT COUNT(*) FROM sentences WHERE attempts>0 AND due_at<=?", now),
            "missed": one("SELECT COUNT(*) FROM sentences WHERE last_result=0"),
            "starred": one("SELECT COUNT(*) FROM sentences WHERE starred=1"),
            "attempts": a_tot, "correct": a_ok, "minutes": round(ms / 60000, 1),
            "today": t_tot, "today_correct": t_ok, "streak": streak, "daily": daily, "by_level": by_level,
            "tags": sorted(tags.values(), key=lambda x: -x["total"]), "hardest": hardest, "recent": recent,
            "by_mode": by_mode, "audio": dict([(target, audio_no)] + ([(trans, audio_en)] if trans else []))}
