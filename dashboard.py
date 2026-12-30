"""Serve the RepairDesk dashboard and local LangGraph API on loopback only."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agent import SLOTS, live
from demo import NAMES, TECH, batch, run

ROOT = Path(__file__).parent / "docs"
HOST = "127.0.0.1:8765"


def snapshot():
    data = batch()
    return {
        "names": NAMES,
        "tech": TECH,
        "slots": SLOTS,
        "docs": data["docs"],
        "waiting": data["waiting"],
    }


class Dashboard(BaseHTTPRequestHandler):
    def send(self, kind, body):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        files = {
            "/": "index.html",
            "/app.js": "app.js",
            "/style.css": "style.css",
            "/demo.json": "demo.json",
        }
        if self.path not in files:
            return self.send_error(404)
        file = ROOT / files[self.path]
        content = file.read_bytes()
        if self.path == "/demo.json":
            content = json.dumps(
                dict(
                    json.loads(content),
                    engine="LangGraph + model" if live else "LangGraph",
                )
            ).encode()
        self.send(
            {
                ".html": "text/html",
                ".js": "text/javascript",
                ".css": "text/css",
                ".json": "application/json",
            }[file.suffix],
            content,
        )

    def do_POST(self):
        if (
            self.path != "/call"
            or self.headers.get("Host") != HOST
            or self.headers.get("Origin") != "http://" + HOST
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            d = json.loads(self.rfile.read(size))
            i, key, reply, q, busy, original = (
                d[k] for k in ("id", "key", "reply", "question", "occupied", "original")
            )
            if (
                i not in range(1, 11)
                or key not in ["", "1", "2", "3", "7"]
                or not all(isinstance(x, str) and len(x) <= 600 for x in [reply, q])
                or not all(t in (1, 2, 3) and s in SLOTS for t, s in [original, *busy])
            ):
                raise ValueError
        except (TypeError, ValueError, KeyError):
            return self.send_error(400)
        result = run(i, (key, reply, q), busy, original=original)
        self.send("application/json", json.dumps(result).encode())


if __name__ == "__main__":
    if "--export" in sys.argv:
        if live:
            sys.exit("Export only the offline mock dataset.")
        (ROOT / "demo.json").write_text(
            json.dumps(snapshot(), ensure_ascii=False, indent=2)
        )
    else:
        print("Open http://" + HOST, flush=True)
        ThreadingHTTPServer(("127.0.0.1", 8765), Dashboard).serve_forever()
