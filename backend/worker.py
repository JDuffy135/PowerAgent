"""Internal readiness listener until background workflows are introduced."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from readiness import ready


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
    with ThreadingHTTPServer(("0.0.0.0", 8001), Handler) as server:
        server.serve_forever()
