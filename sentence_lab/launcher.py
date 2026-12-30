"""Start-up: find a free port, run the server, check it answers, open the browser."""
import argparse
import json
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

from . import database, shortcut, speech, tts
from .config import DATA_DIR, DB_DIR, DEFAULT_PORT, HOST, VERSION, ensure_dirs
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


def running_url(port):
    """The address of this app when it already runs there with the same data and version, else None."""
    url = "http://%s:%d/" % (HOST, port)
    try:
        with urllib.request.urlopen(url + "api/info", timeout=2) as r:
            info = json.loads(r.read().decode("utf-8"))
        return url if info.get("data_dir") == str(DATA_DIR) and info.get("version") == VERSION else None
    except Exception:                       # another program uses the port
        return None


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
    for out in (sys.stdout, sys.stderr):          # a folder name in another alphabet must not stop the start
        if hasattr(out, "reconfigure"):
            out.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description="Sentence Lab - learn any language with sentences, in your browser")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help="first port to try (default %(default)s)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser automatically")
    ap.add_argument("--get-model", metavar="NAME", help="download a speech model for Check my words (small, large-v3-turbo, nb-whisper-medium for Norwegian, tinyasr) and stop")
    ap.add_argument("--shortcut", action="store_true", help="Windows: put Sentence Lab with its icon in the Start menu and stop")
    args = ap.parse_args(argv)
    if args.shortcut:
        sys.exit(shortcut.main())
    if args.get_model:
        sys.exit(speech.get_model(args.get_model))
    ensure_dirs()

    if not args.no_browser and not port_is_free(args.port):     # started a second time: show the one that runs
        url = running_url(args.port)
        if url:
            print("Sentence Lab is already running at %s" % url)
            webbrowser.open(url)
            return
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
    print("Voices: %s" % ("Edge neural voices + Google" if tts.HAS_EDGE else "Google Translate (more voices: Settings > Programs and folders)"))
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nBye!")
        httpd.shutdown()
