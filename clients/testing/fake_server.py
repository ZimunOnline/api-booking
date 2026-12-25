"""A small stand-in for the Zimun booking API, shared by every client's tests.

It checks what a client sends (auth, field names, idempotency header) and answers
with the shapes in openapi/booking.yaml. Usage: python3 fake_server.py [port]
"""
import base64
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

CLIENT_ID, CLIENT_SECRET = "cid_test", "secret+/=test"
NOTICE = "Terminreservierung (test)"
RESERVATION = {"kind": "reservation", "contract": "on_site", "notice": NOTICE}
SLOT = {"start_time": "2027-01-07T09:00:00+00:00", "end_time": "2027-01-07T10:00:00+00:00",
        "blocking_end_time": "2027-01-07T10:00:00+00:00"}
FIELDS = {  # path: (required, optional)
    "/appointments/hold": ({"service_id", "appointment_time"}, {"location_id"}),
    "/appointments/confirm": ({"hold_id", "contact_email"}, {"contact_name", "contact_phone_number"}),
    "/appointments/reschedule": ({"booking_id", "start_time"}, set()),
    "/appointments/cancel": ({"booking_id"}, set()),
}
tokens = {"issued": 0}
busy = set()  # idempotency keys that were already answered 503 once


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()

    def authorised(self):
        # "tok-1" is always already expired, so every client must refresh once on 401.
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer tok-") and auth != "Bearer tok-1":
            return True
        self.reply(401, {"detail": "Invalid token"})
        return False

    def do_GET(self):
        url = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if not self.authorised():
            return
        path = url.path.removeprefix("/api/v1")
        if path == "/organizations/me":
            return self.reply(200, {"id": "o_test", "name": "Test", "timezone": "Europe/Berlin"})
        if path == "/services":
            if q.get("page_token") == "next":
                return self.reply(200, {"items": [{"id": "s2", "duration": 60}], "next_page_token": None})
            return self.reply(200, {"items": [{"id": "s1", "duration": 45}], "next_page_token": "next"})
        if path == "/locations":
            return self.reply(200, {"items": [{"id": "loc_1"}], "next_page_token": None})
        if path == "/availability":
            if not q.get("service_id") or not q.get("date"):
                return self.reply(422, {"detail": [{"msg": "Field required"}]})
            return self.reply(200, {"service_id": q["service_id"], "date": q["date"], "slots": [SLOT]})
        self.reply(404, {"detail": "Not found"})

    def do_POST(self):
        raw = self.body()
        if self.path == "/oauth/token":
            want = "Basic " + base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
            if self.headers.get("Authorization") != want:
                return self.reply(401, {"error": "invalid_client", "error_description": "Bad client credentials"})
            if parse_qs(raw).get("grant_type") != ["client_credentials"]:
                return self.reply(400, {"error": "unsupported_grant_type"})
            tokens["issued"] += 1
            return self.reply(200, {"access_token": f"tok-{tokens['issued']}", "token_type": "bearer",
                                    "expires_in": 900})
        if not self.authorised():
            return
        path = urlsplit(self.path).path.removeprefix("/api/v1")
        if path not in FIELDS:
            return self.reply(404, {"detail": "Not found"})
        body = json.loads(raw)
        required, optional = FIELDS[path]
        if not required <= body.keys() or body.keys() - required - optional:
            return self.reply(422, {"detail": [{"msg": f"bad fields {sorted(body)}"}]})
        if not self.headers.get("Idempotency-Key"):
            return self.reply(400, {"detail": "test server: Idempotency-Key header expected"})
        if self.headers["Idempotency-Key"] == "conflict":
            return self.reply(409, {"detail": "Idempotency key reused with different payload",
                                    "code": "booking_conflict"})
        key = self.headers["Idempotency-Key"]
        if key.startswith("busy-") and key not in busy:
            busy.add(key)
            self.send_response(503)
            self.send_header("Retry-After", "1")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path == "/appointments/hold":
            return self.reply(201, {"hold_id": "h1", "appointment_id": "a1",
                                    "expires_at": "2027-01-01T00:10:00+00:00", **RESERVATION})
        if path == "/appointments/confirm":
            return self.reply(200, {"status": "scheduled", "appointment_id": "a1", "booking_id": "BK1",
                                    **RESERVATION})
        status = "rescheduled" if path.endswith("reschedule") else "cancelled"
        self.reply(200, {"id": "a1", "booking_id": body["booking_id"], "status": status, **SLOT})

    def do_DELETE(self):
        if self.authorised():
            self.reply(204)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 0), Handler)
    print(server.server_address[1], flush=True)
    server.serve_forever()
