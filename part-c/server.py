"""server.py: Zero-dependency web server for Daily Brew Support Order Tool (Part C)."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import db

BASE_DIR = Path(__file__).resolve().parent
STATIC_INDEX = BASE_DIR / "static" / "index.html"


class SupportHandler(BaseHTTPRequestHandler):
    conn = None

    def _send_json(self, status_code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html_bytes):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html_bytes)))
        self.end_headers()
        self.wfile.write(html_bytes)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(STATIC_INDEX.read_bytes())
            return
        if parsed.path == "/api/search":
            qs = parse_qs(parsed.query)
            q = qs.get("q", [""])[0]
            self._send_json(200, db.search_orders(self.conn, q))
            return
        if parsed.path == "/api/tickets":
            self._send_json(200, {"tickets": db.get_open_tickets(self.conn)})
            return
        if parsed.path == "/api/flags":
            self._send_json(200, db.get_flags(self.conn))
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/tickets/") and parsed.path.endswith("/reply"):
            parts = parsed.path.strip("/").split("/")
            if len(parts) == 4:
                ticket_id = parts[2]
                length = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(length).decode("utf-8") if length else "{}"
                data = json.loads(raw)
                reply_text = (data.get("reply") or "").strip()
                if not reply_text:
                    self._send_json(400, {"error": "Reply text cannot be empty"})
                    return
                ok = db.resolve_ticket(self.conn, ticket_id, reply_text)
                if ok:
                    self._send_json(200, {"status": "resolved", "ticket_id": ticket_id})
                else:
                    self._send_json(404, {"error": f"Ticket {ticket_id} not found"})
                return
        self._send_json(404, {"error": "Not found"})

    def log_message(self, format, *args):
        # Keep console output clean
        pass


def run_server(port=8000):
    conn = db.get_connection()
    db.init_db(conn)
    SupportHandler.conn = conn
    server = ThreadingHTTPServer(("127.0.0.1", port), SupportHandler)
    print(f"Daily Brew Support Tool running at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    run_server(int(os.environ.get("PORT", 8000)))
