"""Serve the local demo only. Default access is limited to this host."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse

ROOT = Path(__file__).resolve().parent


class Demo(BaseHTTPRequestHandler):
    def respond(self, body=False):
        if self.path.split("?", 1)[0] not in ["/", "/index.html"]:
            self.send_error(404)
            return
        page = ROOT / "index.html"
        if not page.exists():
            self.send_error(404, "Build stage 09 in the private workspace first.")
            return
        payload = page.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        if body:
            self.wfile.write(payload)

    def do_HEAD(self):
        self.respond()

    def do_GET(self):
        self.respond(True)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AQUA-I 로컬 시연")
    parser.add_argument("--port", type=int, default=8194)
    opt = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", opt.port), Demo) as server:
        print("http://127.0.0.1:" + str(server.server_port) + "/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
