"""Launch with Python 3.10+; no third-party packages or API keys."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from urllib.parse import urlparse
import argparse
import json
import secrets
from engine import Call, SCENARIOS

HERE = Path(__file__).resolve().parent
CALLS = {}
LOCK = RLock()

class Handler(BaseHTTPRequestHandler):
    def send_data(self, code, body, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def reply(self, code, data):
        self.send_data(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/scenarios":
            return self.reply(200, SCENARIOS)
        assets = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
        if path in assets:
            filename, mime = assets[path]
            return self.send_data(200, (HERE / filename).read_bytes(), mime + "; charset=utf-8")
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        try:
            # Local-only demonstration; do not accept cross-origin browser requests.
            origin = self.headers.get("Origin")
            if origin and origin != "http://" + self.headers.get("Host", ""):
                return self.reply(403, {"error": "Invalid origin"})
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Invalid request.")
            with LOCK:
                if self.path == "/api/start":
                    if len(CALLS) >= 128:
                        CALLS.pop(next(iter(CALLS)))
                    token = secrets.token_urlsafe(24)
                    call = Call()
                    CALLS[token] = call
                    return self.reply(200, {"session": token, **call.view()})
                if self.path == "/api/action":
                    call = CALLS.get(str(data.get("session", "")))
                    if not call:
                        return self.reply(404, {"error": "Start a new call."})
                    return self.reply(200, call.action(data.get("action"), data))
            self.reply(404, {"error": "Not found"})
        except (ValueError, TypeError, KeyError) as exc:
            self.reply(400, {"error": str(exc)})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RideNest local tool walkthrough")
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"RideNest: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
