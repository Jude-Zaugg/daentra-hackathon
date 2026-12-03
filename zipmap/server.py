#!/usr/bin/env python3
"""San Francisco zip code 3D map: a tiny local web server.

    python3 zipmap/server.py        then open http://127.0.0.1:8767

Serves the page in zipmap/web and hands the browser the Cesium ion token from zipmap/.env
(CESIUM_ION_TOKEN=...). The token is only given to pages on this computer. Standard library only.
"""
import json
import os
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("ZIPMAP_PORT", "8767"))
HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
ENV = os.path.join(HERE, ".env")


def token():
    try:
        with open(ENV, encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("CESIUM_ION_TOKEN="):
                    return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WEB, **kw)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/api/token":
            host = (self.headers.get("Host") or "").split(":")[0]
            origin = self.headers.get("Origin")
            local = host in ("127.0.0.1", "localhost") and (
                not origin or re.match(r"^http://(127\.0\.0\.1|localhost):%d$" % PORT, origin))
            body = json.dumps({"token": token()} if local else {"error": "local only"}).encode()
            self.send_response(200 if local else 403)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()


if __name__ == "__main__":
    print(f"San Francisco zip map: http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
