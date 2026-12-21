import re

from ... import dictionary, words, words_anki
from ..router import Raw, route


@route("GET", r"/api/dict/status")
def dict_status(req):
    return dictionary.status()


@route("POST", r"/api/dict/folder")
def dict_folder(req):
    return dictionary.set_folder(req.json().get("folder"))


@route("GET", r"/api/dict/word")
def dict_word(req):
    with req.session() as con:
        return words.word_card(con, req.q.get("w") or "")


@route("GET", r"/api/dict/sound")
def dict_sound(req):
    data = dictionary.sound(req.q.get("f") or "", req.q.get("e") or "", req.q.get("n") or "")
    return Raw(data, "audio/mpeg", cache="public, max-age=86400")


@route("POST", r"/api/words/marks")
def marks(req):
    with req.session() as con:
        return {"marks": words.marks(con, req.json().get("forms"))}


@route("POST", r"/api/words/set")
def set_words(req):
    b = req.json()
    with req.session() as con:
        return words.set_words(con, b.get("items") or [], b.get("status") or None)


@route("POST", r"/api/words/choose")
def choose(req):
    b = req.json()
    with req.session() as con:
        return words.choose(con, b.get("form"), b.get("key"))


@route("GET", r"/api/words")
def saved(req):
    with req.session() as con:
        return words.saved(con)


@route("GET", r"/api/words/vocab")
def vocab(req):
    with req.session() as con:
        return words.vocab(con)


@route("POST", r"/api/words/iplus")
def iplus(req):
    b = req.json()
    with req.session() as con:
        return words.iplus(con, b.get("max_new", 1), b.get("min_new"))


@route("GET", r"/api/words/missing")
def missing(req):
    with req.session() as con:
        text = words.missing_text(con)
    return Raw(text.encode("utf-8"), "text/plain; charset=utf-8", filename="words-not-in-dictionary.txt")


@route("POST", r"/api/words/anki")
def words_deck(req):
    opts = words_anki.parse_options(req.json())
    opts["db"] = req.q.get("db")
    with req.session() as con:
        data, notes, cards = words_anki.build(con, opts)
    name = re.sub(r"[^\w\- ]+", "_", opts["name"].replace("::", " - ")).strip() or "words"
    return Raw(data, "application/octet-stream", filename=name + ".apkg")
