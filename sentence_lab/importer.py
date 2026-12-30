"""Reading Excel/CSV files and importing their rows into a database.

The .xlsx reader only uses the standard library (an .xlsx file is a zip of XML files).
A Sub Studio package is a .zip with one .csv (Sentence, Translation, Tags, Level, Audio) and the
audio clips it names; on import each clip becomes the sentence's recording (tts.save_recording).
"""
import csv
import io
import itertools
import locale
import re
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile

from . import languages, tts
from .errors import ApiError
from .textutil import clamp_level, dup_key, norm_tags

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _rich(el):
    """The text of a cell. <rPh> (how to read Japanese characters) is not part of it."""
    return "".join(t.text or "" for x in el for t in ([x] if x.tag == NS + "t" else x.findall(NS + "t") if x.tag == NS + "r" else []))


def read_xlsx(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(NS + "si"):
            shared.append(_rich(si))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    sheets = {}
    for sh in wb.iter(NS + "sheet"):
        target = rels.get(sh.get(RNS + "id"), "")
        path = target.lstrip("/") if target.startswith("/") else "xl/" + target
        rows = []
        for row in ET.fromstring(z.read(path)).iter(NS + "row"):
            cells, at = {}, -1
            for c in row.findall(NS + "c"):
                t, v = c.get("t"), c.find(NS + "v")
                if t == "s" and v is not None:
                    val = shared[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(_rich(x) for x in c.findall(NS + "is"))
                elif v is not None:
                    val = v.text or ""
                    if t not in ("str", "e", "b"):
                        try:
                            f = float(val)
                            val = str(int(f)) if f.is_integer() else val
                        except ValueError:
                            pass
                else:
                    val = ""
                at = _col(c.get("r")) if c.get("r") else at + 1      # some programs leave the address out
                cells[at] = val
            if cells:
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
        sheets[sh.get("name")] = rows
    return sheets


def read_package(data):
    """(zip, csv member) of a Sub Studio package, else None (an .xlsx is a zip too, but has no .csv)."""
    if data[:2] != b"PK":
        return None
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
    except (zipfile.BadZipFile, OSError):
        return None
    if "[Content_Types].xml" in names:
        return None
    csvs = sorted(n for n in names if n.lower().endswith((".csv", ".tsv")) and "/" not in n)
    return (z, csvs[0]) if csvs else None


def _decode(data):
    """The text of a CSV or text file. Excel saves "CSV" in the old code page of Windows and "Unicode text" as UTF-16."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        page = locale.getpreferredencoding(False)
        return data.decode("cp1252" if page.lower().replace("-", "") in ("utf8", "ascii", "usascii", "ansi_x3.41968") else page, errors="replace")


def _plain(text):
    """A .txt with one sentence per line: no tabs, and not the same number of separators in every line ("Hi, you." is one sentence)."""
    lines = [x for x in text.splitlines() if x.strip()][:50]
    if "\t" in text or not lines:
        return False
    for sep in (";", ","):
        n = {len(re.findall(sep + r"(?=\S)", x)) for x in lines}
        if len(n) == 1 and n != {0}:
            return False
    return True


def _text_rows(text):
    """The separator is the one that gives the most rows the same number of columns; then the one with the fewest
    spaces after it (", " is mostly a comma in a sentence)."""
    def fits(sep):
        try:
            widths = [len(r) for r in itertools.islice(csv.reader(io.StringIO(text), delimiter=sep), 50) if r]
        except csv.Error:
            return 0, 0
        width = max(widths, key=widths.count, default=1)
        return widths.count(width) if width > 1 else 0, len(re.findall(sep + r"(?=\S)", text[:20000]))
    delim = max([",", ";", "\t"], key=fits)
    return [r for r in csv.reader(io.StringIO(text), delimiter=delim)]


def parse_table(filename, data, sheet=None):
    try:
        pkg = read_package(data)
        if pkg:
            rows = _text_rows(_decode(pkg[0].read(pkg[1])))
            names, sheet = ["Package"], "Package"
        elif filename.lower().endswith((".xlsx", ".xlsm")) or data[:2] == b"PK":
            sheets = read_xlsx(data)
            names = list(sheets)
            if not names:
                raise ValueError("no sheets found")
            sheet = sheet if sheet in sheets else names[0]
            rows = sheets[sheet]
        else:
            text = _decode(data)
            rows = [[x] for x in text.splitlines()] if filename.lower().endswith(".txt") and _plain(text) else _text_rows(text)
            names, sheet = ["Text file"], "Text file"
    except ApiError:
        raise
    except Exception as e:
        raise ApiError(400, "Could not read this file (%s). Use .xlsx, .csv or a Sub Studio .zip." % e)
    rows = [[str(c).strip() for c in r] for r in rows if any(str(c).strip() for c in r)]
    return names, sheet, rows


# column names in other words than the English and own name of a language
NAMES = {"no": ("norw", "norsk", "bokm"), "en": ("engl", "engelsk"), "fa": ("persian", "farsi", "فارسی"),
         "zh-CN": ("chinese", "mandarin", "中文"), "zh-TW": ("chinese", "mandarin", "中文")}


def _lang_names(code):
    if code in NAMES:
        return NAMES[code]
    return (languages.name(code).split(" (")[0].lower(), languages.BY_CODE[code][2].lower())


def guess_mapping(rows, has_header=None, langs=languages.DEFAULT):
    """Which column holds what, from the first row. langs: the languages of the database."""
    # a sentence is not a column name ("I love English.")
    hdr = [c.lower() if len(c) <= 40 and c[-1:] not in tuple(".!?؟。") else "" for c in rows[0]] if rows else []

    def find(*keys):
        for i, h in enumerate(hdr):
            if any(k in h for k in keys):
                return i
        return -1

    def exact(taken, *keys):
        return next((i for i, h in enumerate(hdr) if h in keys and i != taken), -1)

    first, second = find(*_lang_names(langs[0])), find(*_lang_names(langs[1])) if langs[1] else -1
    if first < 0:
        first = exact(second, "sentence", "sentences", "text", "phrase", "front")
    if second < 0 and langs[1]:
        second = exact(first, "translation", "meaning", "back")
    m = {"norwegian": first, "english": second,
         "tags": find("tag", "topic", "categor", "kategori"), "level": find("level", "nivå", "niva"),
         "audio": find("audio", "lyd", "sound")}
    guessed = first >= 0 or second >= 0 or any(h in ("tags", "level", "audio") for h in hdr)
    if guessed:                     # one of them has another name (or a package of another language): take the next free column
        for k in ("norwegian", "english") if langs[1] else ("norwegian",):
            if m[k] < 0:
                m[k] = next((i for i in range(len(hdr)) if i not in m.values()), -1)
    if has_header is None:
        has_header = guessed
    if not guessed:
        m = {"norwegian": 0, "english": 1 if len(hdr) > 1 and langs[1] else -1, "tags": -1, "level": -1, "audio": -1}
    return m, has_header


# ---- uploaded files wait in memory between the preview and the final import
_UPLOADS = {}


def stash(filename, data):
    token = uuid.uuid4().hex
    _UPLOADS[token] = {"name": filename, "data": data}
    while len(_UPLOADS) > 6:
        _UPLOADS.pop(next(iter(_UPLOADS)))
    return token


def get_upload(token):
    rec = _UPLOADS.get(token)
    if not rec:
        raise ApiError(400, "The upload expired. Please choose the file again.")
    return rec


def build_preview(token, sheet=None, has_header=None, langs=languages.DEFAULT):
    rec = get_upload(token)
    names, sheet, rows = parse_table(rec["name"], rec["data"], sheet)
    if not rows:
        raise ApiError(400, "The file looks empty.")
    mapping, has_header = guess_mapping(rows, has_header, langs)
    body = rows[1:] if has_header else rows
    pkg = read_package(rec["data"])
    audio = 0
    if pkg and mapping.get("audio", -1) >= 0:
        have = set(pkg[0].namelist())
        audio = sum(1 for r in body if mapping["audio"] < len(r) and r[mapping["audio"]].strip() in have)
    return {"audio": audio, "package": bool(pkg), "token": token, "filename": rec["name"], "sheets": names, "sheet": sheet, "has_header": has_header,
            "mapping": mapping, "ncols": max(len(r) for r in rows), "header": rows[0], "preview": body[:8],
            "total": len(body)}


def run_import(con, body):
    """Insert the rows of a stashed upload. `body` holds the user's choices from the preview screen."""
    rec = get_upload(body.get("token"))
    _, _, rows = parse_table(rec["name"], rec["data"], body.get("sheet"))
    rows = rows[1:] if body.get("has_header") else rows
    mapping = body.get("mapping") or {}
    if int(mapping.get("norwegian", -1)) < 0:
        raise ApiError(400, "Choose the column that holds the sentences.")
    mode = body.get("duplicates", "skip")  # skip | update | allow
    extra = norm_tags(body.get("extra_tags", ""))
    default_level = clamp_level(body.get("default_level", 1))

    def cell(r, i):
        i = int(i if i is not None else -1)
        return r[i].strip() if 0 <= i < len(r) else ""

    now, added, updated, skipped, empty = int(time.time()), 0, 0, 0, 0
    existing = {dup_key(r["norwegian"]): r["id"] for r in con.execute("SELECT id, norwegian FROM sentences")}
    pkg = read_package(rec["data"])
    members = set(pkg[0].namelist()) if pkg else set()
    audio = 0
    for r in rows:
        nor = cell(r, mapping.get("norwegian"))
        if not nor:
            empty += 1
            continue
        clip = cell(r, mapping.get("audio")) if pkg else ""
        if clip in members and not clip.endswith("/"):
            data = pkg[0].read(clip)
            if len(data) > 200:
                tts.save_recording(con, nor, data)   # also for duplicates: importing again adds the audio
                audio += 1
        eng = cell(r, mapping.get("english"))
        tags = norm_tags(cell(r, mapping.get("tags")))
        if extra:
            tags = norm_tags(tags + "," + extra)
        has_level = cell(r, mapping.get("level")) != ""
        level = clamp_level(cell(r, mapping.get("level")), default_level)
        key = dup_key(nor)
        if key in existing and mode != "allow":
            if mode == "update":
                con.execute("UPDATE sentences SET english=COALESCE(NULLIF(?,''),english), "
                            "tags=COALESCE(NULLIF(?,''),tags), level=CASE WHEN ? THEN ? ELSE level END WHERE id=?",
                            (eng, tags, 1 if has_level else 0, level, existing[key]))
                updated += 1
            else:
                skipped += 1
            continue
        cur = con.execute("INSERT INTO sentences(norwegian,english,tags,level,created_at) VALUES(?,?,?,?,?)",
                          (nor, eng, tags, level, now))
        existing[key] = cur.lastrowid
        added += 1
    total = con.execute("SELECT COUNT(*) FROM sentences").fetchone()[0]
    return {"added": added, "updated": updated, "skipped": skipped, "empty": empty, "total": total, "audio": audio}
