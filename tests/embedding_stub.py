"""Deterministic local embedding server for disposable search checks. No model quality is implied."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re

CONCEPTS = [r"fatigu|tired|asleep|worn out|sexy", r"shoulder|pain", r"chest pad|seat|holes", r"ugly", r"bracing|brace"]


def embed(text):
    text = text.casefold().split(": ", 1)[-1]
    values = [2.0 * bool(re.search(pattern, text)) for pattern in CONCEPTS]
    # Text without a known concept matches only the same kind of text.
    unrelated = text.startswith("quarterly")
    return [*values, float(unrelated), float(not unrelated and not any(values)), 0.3]


class Stub(BaseHTTPRequestHandler):
    def do_GET(self):
        self.reply({"cloud": {"disabled": True}})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.reply({"embeddings": [embed(text) for text in body["input"]]} if self.path == "/api/embed"
                   else {"capabilities": ["embedding"]})

    def reply(self, data):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def log_message(self, *_):
        pass


ThreadingHTTPServer(("0.0.0.0", 11434), Stub).serve_forever()
