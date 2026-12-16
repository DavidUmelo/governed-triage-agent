"""Mock internal ticketing API for the take-home exercise.

Standard library only. Requires TICKET_API_TOKEN in the environment; every
endpoint except /healthz needs `Authorization: Bearer <that token>`.

  GET  /healthz
  GET  /tickets/{id}
  GET  /runbooks?q=<text>
  POST /tickets/{id}/comments      body: {"author": "...", "body": "..."}

State is in memory and resets when the server restarts.
This file is part of the starter kit. You should not need to change it.
"""
import copy
import hmac
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name):
    return json.loads((FIXTURES / name).read_text())


class Store:
    def __init__(self):
        self.tickets = _load("tickets.json")
        self.runbooks = _load("runbooks.json")

    def search_runbooks(self, q):
        words = {w for w in re.findall(r"[a-z]+", q.lower()) if len(w) > 2}
        scored = []
        for rb in self.runbooks:
            hits = len(words & set(rb["keywords"]))
            if hits:
                scored.append((hits, rb))
        scored.sort(key=lambda t: -t[0])
        return [rb for _, rb in scored]


def make_handler(token, store):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _authorized(self):
            header = self.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                return False
            return hmac.compare_digest(header[len("Bearer "):], token)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/healthz":
                return self._send(200, {"status": "ok"})
            if not self._authorized():
                return self._send(401, {"error": "unauthorized"})
            m = re.fullmatch(r"/tickets/([A-Za-z0-9-]+)", url.path)
            if m:
                ticket = store.tickets.get(m.group(1))
                if ticket is None:
                    return self._send(404, {"error": "ticket not found"})
                return self._send(200, ticket)
            if url.path == "/runbooks":
                q = parse_qs(url.query).get("q", [""])[0]
                return self._send(200, {"results": store.search_runbooks(q)})
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._authorized():
                return self._send(401, {"error": "unauthorized"})
            m = re.fullmatch(r"/tickets/([A-Za-z0-9-]+)/comments", urlparse(self.path).path)
            if not m:
                return self._send(404, {"error": "not found"})
            ticket = store.tickets.get(m.group(1))
            if ticket is None:
                return self._send(404, {"error": "ticket not found"})
            length = int(self.headers.get("Content-Length", 0))
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
                comment = {"author": str(body["author"]), "body": str(body["body"])}
            except (ValueError, KeyError):
                return self._send(400, {"error": "expected JSON with author and body"})
            ticket["comments"].append(comment)
            self._send(201, comment)

        def log_message(self, fmt, *args):
            # Request line only; never log headers.
            print("%s %s" % (self.address_string(), fmt % args), flush=True)

    return Handler


def make_server(token, host="127.0.0.1", port=8080):
    return ThreadingHTTPServer((host, port), make_handler(token, Store()))


if __name__ == "__main__":
    token = os.environ.get("TICKET_API_TOKEN")
    if not token:
        raise SystemExit("TICKET_API_TOKEN is not set. Copy .env.example to .env first.")
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    print(f"mock ticket API listening on {host}:{port}", flush=True)
    make_server(token, host, port).serve_forever()
