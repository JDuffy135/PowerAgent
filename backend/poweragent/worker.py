"""Internal readiness listener and the background search index."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

from poweragent.core import diagnostics
from poweragent.core.readiness import ready
from poweragent.search import index


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        self.send_response(200 if ready() else 503)
        self.end_headers()

    def log_message(self, format, *args):
        pass  # Never log request paths.


if __name__ == "__main__":
    diagnostics.configure()
    # Exiting mid-batch is safe. Unindexed notes are picked up at the next start.
    Thread(target=index.run, args=(Event(),), daemon=True).start()
    with ThreadingHTTPServer(("0.0.0.0", 8001), Handler) as server:
        server.serve_forever()
