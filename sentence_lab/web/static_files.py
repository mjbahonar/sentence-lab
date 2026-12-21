"""Serves the browser app (HTML, CSS, JS) from web/static/."""
import mimetypes

from ..config import STATIC_DIR
from .router import Raw


def serve_static(path):
    """Return a Raw response for `path`, or None if it is not a static file."""
    if path in ("/", "/index.html"):
        rel = "index.html"
    elif path.startswith("/static/"):
        rel = path[len("/static/"):]
    else:
        return None
    target = (STATIC_DIR / rel).resolve()
    try:
        target.relative_to(STATIC_DIR.resolve())   # blocks ../ tricks
    except ValueError:
        return None
    if not target.is_file():
        return None
    ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype.endswith("javascript"):
        ctype += "; charset=utf-8"
    return Raw(target.read_bytes(), ctype, cache="no-cache")
