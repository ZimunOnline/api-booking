"""Client for the booking part of the Zimun API. Server-side use only: it holds a client secret."""
from __future__ import annotations

import base64
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Iterator

__all__ = ["ZimunClient", "ZimunError"]


class ZimunError(Exception):
    """A request the API refused. `status` is the HTTP status, `code` the API's error code if any."""

    def __init__(self, status: int, detail: Any, code: str | None = None):
        super().__init__(f"{status}: {detail}")
        self.status, self.detail, self.code = status, detail, code


class ZimunClient:
    def __init__(self, client_id: str, client_secret: str, base_url: str = "https://api.zimun.online",
                 scope: str | None = None, timeout: float = 30.0):
        self._basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
        self._base, self._scope, self._timeout = base_url.rstrip("/"), scope, timeout
        self._token, self._expires = None, 0.0
        self._lock = threading.Lock()

    # catalogue
    def organization(self) -> dict:
        return self._call("GET", "/organizations/me")

    def services(self) -> Iterator[dict]:
        return self._pages("/services")

    def locations(self) -> Iterator[dict]:
        return self._pages("/locations")

    def availability(self, service_id: str, date: str, location_id: str | None = None,
                     max_slots: int | None = None) -> dict:
        return self._call("GET", "/availability",
                          query={"service_id": service_id, "date": date, "location_id": location_id,
                                 "max_slots": max_slots})

    # booking
    def hold(self, service_id: str, appointment_time: str, location_id: str | None = None,
             idempotency_key: str | None = None) -> dict:
        return self._write("/appointments/hold", {"service_id": service_id, "appointment_time": appointment_time,
                                                  "location_id": location_id}, idempotency_key)

    def release_hold(self, hold_id: str) -> None:
        self._call("DELETE", f"/holds/{urllib.parse.quote(hold_id, safe='')}")

    def confirm(self, hold_id: str, contact_email: str, contact_name: str | None = None,
                contact_phone_number: str | None = None, idempotency_key: str | None = None) -> dict:
        return self._write("/appointments/confirm",
                           {"hold_id": hold_id, "contact_email": contact_email, "contact_name": contact_name,
                            "contact_phone_number": contact_phone_number}, idempotency_key)

    def reschedule(self, booking_id: str, start_time: str, idempotency_key: str | None = None) -> dict:
        return self._write("/appointments/reschedule", {"booking_id": booking_id, "start_time": start_time},
                           idempotency_key)

    def cancel(self, booking_id: str, idempotency_key: str | None = None) -> dict:
        return self._write("/appointments/cancel", {"booking_id": booking_id}, idempotency_key)

    # plumbing
    def _pages(self, path: str) -> Iterator[dict]:
        token = None
        while True:
            page = self._call("GET", path, query={"page_size": 200, "page_token": token})
            yield from page["items"]
            token = page.get("next_page_token")
            if not token:
                return

    def _write(self, path: str, body: dict, idempotency_key: str | None) -> dict:
        body = {k: v for k, v in body.items() if v is not None}
        return self._call("POST", path, body=body, key=idempotency_key or str(uuid.uuid4()))

    def _access_token(self) -> str:
        with self._lock:
            return self._fresh_token()

    def _fresh_token(self) -> str:
        if self._token is None or time.monotonic() >= self._expires:
            form = {"grant_type": "client_credentials"}
            if self._scope:
                form["scope"] = self._scope
            answer = self._send("POST", "/oauth/token", urllib.parse.urlencode(form).encode(),
                                {"Authorization": f"Basic {self._basic}",
                                 "Content-Type": "application/x-www-form-urlencoded"})
            self._token = answer["access_token"]
            self._expires = time.monotonic() + answer["expires_in"] - 60
        return self._token

    def _call(self, method: str, path: str, query: dict | None = None, body: dict | None = None,
              key: str | None = None) -> Any:
        url = "/api/v1" + path
        if query:
            url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v is not None})
        data = None if body is None else json.dumps(body).encode()
        renewed = waited = False
        while True:
            token = self._access_token()
            headers = {"Authorization": f"Bearer {token}"}
            if data is not None:
                headers["Content-Type"] = "application/json"
            if key:
                headers["Idempotency-Key"] = key
            try:
                return self._send(method, url, data, headers)
            except ZimunError as error:
                if error.status == 401 and not renewed:
                    renewed = True
                    if self._token == token:
                        self._token = None
                elif error.status == 503 and key and not waited:
                    waited = True
                    time.sleep(1)  # the API asks for a retry; the same key makes it safe
                else:
                    raise

    def _send(self, method: str, path: str, data: bytes | None, headers: dict) -> Any:
        request = urllib.request.Request(self._base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            try:
                payload = json.loads(error.read())
            except ValueError:
                payload = {}
            raise ZimunError(error.code, payload.get("detail") or payload.get("error_description")
                             or payload.get("error") or error.reason,
                             payload.get("code") or payload.get("error")) from None
        return json.loads(raw) if raw else None
