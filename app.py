#!/usr/bin/env python3
"""Scam-or-Sleigh: a personal offer-vetting agent living on a Fly Sprite.

Stdlib only, so it runs anywhere Python 3.10+ does. The deterministic
gate engine decides; a model reached through a Sprites connector
explains. Memory (owner rules + ledger) persists on the Sprite disk.
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import connector
import gates
import store

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(ROOT, "static")
PORT = int(os.environ.get("PORT", "8080"))
MAX_BODY = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # keep service logs clean
        pass

    def _send(self, code, body, content_type="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            return self._send(200, store.get_state())
        if path == "/api/health":
            conn = connector.discover("openrouter")
            return self._send(200, {
                "ok": True,
                "connector": bool(conn),
                "provider": (conn or {}).get("provider"),
            })
        if path in ("/", "/index.html"):
            return self._file(os.path.join(STATIC, "index.html"), "text/html; charset=utf-8")
        if path.startswith("/static/"):
            name = os.path.basename(path)
            types = {".css": "text/css", ".js": "text/javascript",
                     ".html": "text/html; charset=utf-8"}
            ext = os.path.splitext(name)[1]
            if ext in types:
                return self._file(os.path.join(STATIC, name), types[ext])
        return self._send(404, {"error": "not found"})

    def _file(self, path, content_type):
        try:
            with open(path, "rb") as fh:
                return self._send(200, fh.read(), content_type)
        except OSError:
            return self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._json_body()
        if path == "/api/vet":
            text = str(body.get("text") or "").strip()
            if not text:
                return self._send(400, {"error": "paste an offer first"})
            state = store.get_state()
            verdict = gates.analyze(text, state["profile"])
            explanation, via = connector.explain(text, verdict, state["profile"])
            title = " ".join(text.split())[:72]
            store.add_ledger({
                "title": title,
                "verdict": verdict["verdict"],
                "score": verdict["score"],
                "prize_usd": verdict["prize_usd"],
                "deadline": verdict["deadline"],
            })
            return self._send(200, {
                "verdict": verdict, "explanation": explanation, "via": via})
        if path == "/api/profile":
            profile = body.get("profile")
            if not isinstance(profile, dict):
                return self._send(400, {"error": "profile required"})
            return self._send(200, store.save_profile(profile))
        return self._send(404, {"error": "not found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Scam-or-Sleigh listening on :{PORT}", flush=True)
    server.serve_forever()
