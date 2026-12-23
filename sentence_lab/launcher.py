"""Start-up: find a free port, run the server, check it answers, open the browser."""
import argparse
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

from . import database, speech, tts
from .config import DATA_DIR, DB_DIR, DEFAULT_PORT, HOST, ensure_dirs
from .tts import HAS_EDGE
from .web import routes  # noqa: F401  (registers the API routes)
from .web.handler import Handler, Server


def port_is_free(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((HOST, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def find_free_port(start, tries=100):
    return next((p for p in range(start, start + tries) if port_is_free(p)), None)


def wait_until_reachable(url, seconds=4):
    for _ in range(int(seconds * 10)):
        try:
            urllib.request.urlopen(url + "api/ping", timeout=1).read()
            return True
        except Exception:
            time.sleep(0.1)
    return False


def backup_loop():
    while True:
        try:
            for p in DB_DIR.glob("*.db"):     # audio of the old audio/ and recordings/ folders -> databases (once)
                n = tts.migrate_folder(p.stem)
                if n:
                    print("Moved %d audio files into the database %s" % (n, p.stem))
            database.backup_all()
        except Exception as e:  # never stop the app because of a backup problem
            print("Backup failed: %s" % e)
        time.sleep(3600)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sentence Lab - learn any language with sentences, in your browser")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help="first port to try (default %(default)s)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser automatically")
    ap.add_argument("--get-model", metavar="NAME", help="download a Whisper model for Check my words (small, large-v3-turbo) and stop")
    args = ap.parse_args(argv)
    if args.get_model:
        sys.exit(speech.get_model(args.get_model))
    ensure_dirs()

    port = find_free_port(args.port)
    if port is None:
        sys.exit("No free port found between %d and %d." % (args.port, args.port + 99))
    print("Port %d is free." % port if port == args.port else "Port %d is busy, using port %d instead." % (args.port, port))

    threading.Thread(target=backup_loop, daemon=True).start()
    httpd = Server((HOST, port), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = "http://%s:%d/" % (HOST, port)
    if not wait_until_reachable(url):
        sys.exit("The server did not start correctly.")
    print("Sentence Lab is running at %s" % url)
    print("Data folder: %s (daily backups in its backups folder)" % DATA_DIR)
    print("Voices: %s" % ("Edge neural voices + Google" if HAS_EDGE else "Google Translate (pip install edge-tts for more voices)"))
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nBye!")
        httpd.shutdown()
