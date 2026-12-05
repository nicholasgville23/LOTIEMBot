"""
KLOT WEB_SERVER - static site generator and web server.

    python WEB_SERVER/serve.py             build, then serve on port 8080
    python WEB_SERVER/serve.py --port 80   another port
    python WEB_SERVER/serve.py --build     build the HTML files only

Every page is written as a plain .html file next to this script, so the folder
can be opened straight from disk or served by any web server. While the server
runs it rebuilds the pages on a timer (default 5 minutes) so open pages stay
current. The VTEC browser and the product pages are rendered on request, so
their links (?year=, ?phenomena=, ?id=) work while the server runs.
"""

import argparse
import http.server
import os
import socketserver
import sys
import threading
import time
import traceback
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_pages as B  # noqa: E402
import desk as D  # noqa: E402
import vtec_browser as V  # noqa: E402

PAGES = {
    "desk.html": lambda: D.desk(),
    "index.html": lambda: B.index(),
    "iembot.html": lambda: B.iembot(),
    "iem_alerts.html": lambda: B.iem_alerts(),
    "nws_alerts.html": lambda: B.nws_alerts(),
    "vtec.html": lambda: V.vtec(),
    "status.html": lambda: B.status(),
}


def build(verbose=True):
    written = []
    for name, fn in PAGES.items():
        try:
            html = fn()
            (HERE / name).write_text(html, encoding="utf-8")
            written.append((name, len(html), None))
        except Exception as exc:
            traceback.print_exc()
            written.append((name, 0, str(exc)))
    if verbose:
        for name, size, err in written:
            if err:
                print(f"  FAILED {name}: {err}")
            else:
                print(f"  wrote  {name}  ({size / 1024:.1f} KB)")
    return written


def render_dynamic(path, query):
    """Render vtec.html / product.html with their query string."""
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    if path == "/desk.html":
        return D.desk()
    if path == "/vtec.html":
        return V.vtec(q.get("year"), q.get("phenomena", ""),
                      q.get("significance", ""), q.get("eventid", ""),
                      q.get("ts", ""))
    if path == "/product.html":
        return B.product(q.get("id", ""))
    return None


def desk_json(query):
    """Live alerts + VTEC history for the desk page (GET and POST)."""
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    action, ident = q.get("action"), q.get("id", "")
    if action == "expire" and ident:
        D.expire(ident)
    elif action == "delete" and ident:
        D.delete(ident)
    elif action == "restore" and ident:
        D.restore(ident)
    return D.history_json()


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(HERE), **kwargs)

    def _json(self, payload):
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        if parsed.path == "/desk.json":
            try:
                self._json(desk_json(parsed.query))
            except Exception:
                traceback.print_exc()
                self.send_error(500)
            return
        self.send_error(405)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/desk.json":
            try:
                self._json(desk_json(parsed.query))
            except Exception:
                traceback.print_exc()
                self.send_error(500)
            return
        if parsed.path in ("/vtec.html", "/product.html", "/desk.html") and parsed.query:
            try:
                html = render_dynamic(parsed.path, parsed.query)
            except Exception:
                traceback.print_exc()
                html = None
            if html is not None:
                data = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        print(f"  {self.address_string()} - {fmt % args}")


def rebuild_loop(minutes):
    while True:
        time.sleep(max(60, minutes * 60))
        print(f"[{time.strftime('%H:%M:%S')}] rebuilding pages")
        build(verbose=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--rebuild-minutes", type=int, default=5)
    ap.add_argument("--no-rebuild", action="store_true")
    args = ap.parse_args()

    print("KLOT WEB_SERVER - building pages")
    build()
    if args.build:
        return

    if not args.no_rebuild:
        threading.Thread(target=rebuild_loop, args=(args.rebuild_minutes,),
                         daemon=True).start()

    os.chdir(HERE)
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", args.port), Handler) as httpd:
        print(f"\nServing {HERE}")
        print(f"  http://127.0.0.1:{args.port}/")
        print("  Ctrl+C to stop\n")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


if __name__ == "__main__":
    main()
