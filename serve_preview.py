#!/usr/bin/env python3
"""
Lekki lokalny serwer podglądu dla folderu dist/ (czysty stdlib Pythona, zero zależności).
Użycie:
  python serve_preview.py
  python serve_preview.py --port 8090
"""

import argparse
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(BASE_DIR, "dist")


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith("/kupony/"):
            self.send_header("Cache-Control", "public, max-age=3600")
        else:
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser(description="Lokalny serwer podglądu dist/")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--dir", default=DIST_DIR)
    args = ap.parse_args()

    if not os.path.exists(os.path.join(args.dir, "index.html")):
        print(f"Brak {args.dir}/index.html — uruchom najpierw: python build_dashboard.py (lub --demo)")
        raise SystemExit(1)

    handler = partial(NoCacheHandler, directory=args.dir)
    srv = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Podgląd gotowy: http://{args.host}:{args.port} (folder: {args.dir})")
    print("Naciśnij Ctrl+C, aby zatrzymać.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


if __name__ == "__main__":
    main()
