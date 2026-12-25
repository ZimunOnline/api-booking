# Zimun booking API

Client libraries and documentation for the booking part of the [Zimun](https://zimun.online) API: read a business's services, locations and free slots, hold a slot, confirm it, reschedule and cancel.

## Contents

| Path | What |
|---|---|
| [`openapi/booking.yaml`](openapi/booking.yaml) | OpenAPI 3.1 subset: catalog, availability, holds, appointments. Extracted from the full spec; see *Keeping it in sync* |
| [`docs/quickstart.md`](docs/quickstart.md) | Token, services, slots, hold, confirm, with curl |
| [`scripts/sync_openapi.py`](scripts/sync_openapi.py) | Rebuilds the OpenAPI file from the live spec |
| [`docs/reservations.md`](docs/reservations.md) | What an integration must show the customer |
| [`clients/`](clients) | Client libraries: TypeScript, Python, PHP, Rust |
| `llms.txt` | Short index for assistants |

The management endpoints (`/manage/*`) and webhooks are not part of this repository yet.

## Base URL and auth

- API: `https://api.zimun.online/api/v1`
- Token: `POST https://api.zimun.online/oauth/token`, OAuth 2.0 client credentials, HTTP Basic with your `client_id` and `client_secret`
- Scopes: each endpoint's required scope is in the OpenAPI file: `org:read` for `/organizations/me`, `/services` and `/locations`, `availability:read` for availability, `appointments:write` for holds, confirm, reschedule and cancel. Ask for only the scopes you use.

Create API credentials in **Settings → API Clients** of your Zimun account. API access is part of the **Pro** plan (and the Advanced plan).

## Booking flow

1. `GET /locations`, `GET /services` (services list their `location_ids`)
2. `GET /availability?service_id=…&date=YYYY-MM-DD` (add `location_id` when the business has several)
3. `POST /appointments/hold`
4. `POST /appointments/confirm`
5. Later: `POST /appointments/reschedule`, `POST /appointments/cancel`. Both email the customer about the change.

In availability and appointment answers, `blocking_end_time` is the end of the blocked window (start plus service duration plus pause). `end_time` carries the same value, so do not show it to the customer as the end of the appointment: the service itself ends at `start_time` plus `appointment_duration` (in appointment answers) or plus the service's `duration` (from `/services`).

Repeating plans (`POST /appointments/series/hold` and `/series/confirm`) are in preparation. The API checks whether recurring booking is active for the service and refuses with 403 when it is not; handle that refusal.

## Getting a Pro account

Pro is currently available to newly registered organisations through the introductory offer: <https://zimun.online/en/campaign/terminbuchung-drei-monate-kostenlos-ausprobieren>. Terms of the offer are on that page, not here.

## Keeping it in sync

`openapi/booking.yaml` is rebuilt from the live spec at <https://api.zimun.online/openapi.json> by `scripts/sync_openapi.py`. Re-run it after each Zimun release.

## Zimun

- Website: <https://zimun.online>
- Terms and Conditions: <https://zimun.online/en/tc>
- Privacy Policy: <https://zimun.online/en/privacy>
- Impressum (provider details): <https://zimun.online/en/impressum>

## Licence

MIT, see [`LICENSE`](LICENSE). This covers the text, the code and the OpenAPI subset in this repository, not Zimun's service, its Terms or its trademarks.
