"""Small text helpers shared by several modules."""
import re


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
    return re.sub(r"[\W_]+", " ", (s or "").lower(), flags=re.UNICODE).strip()


def csv_list(v):
    items = v.split(",") if isinstance(v, str) else (v if isinstance(v, list) else [])
    return [str(x).strip() for x in items if str(x).strip() != ""]
