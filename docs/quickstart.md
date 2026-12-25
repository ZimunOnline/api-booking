# Quickstart

```bash
export ZIMUN_CLIENT_ID=...
export ZIMUN_CLIENT_SECRET=...
API=https://api.zimun.online/api/v1

TOKEN=$(curl -s -u "$ZIMUN_CLIENT_ID:$ZIMUN_CLIENT_SECRET" \
  -d grant_type=client_credentials https://api.zimun.online/oauth/token | jq -r .access_token)
AUTH="Authorization: Bearer $TOKEN"

curl -s -H "$AUTH" "$API/locations?page_size=50"
curl -s -H "$AUTH" "$API/services?page_size=50"
curl -s -H "$AUTH" "$API/availability?service_id=SERVICE_ID&date=YYYY-MM-DD"
```

Hold and confirm:

```bash
curl -s -X POST -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"service_id":"SERVICE_ID","appointment_time":"YYYY-MM-DDT09:00:00Z"}' \
  "$API/appointments/hold"

curl -s -X POST -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"hold_id":"HOLD_ID","contact_name":"Dana Lee","contact_email":"dana@example.com"}' \
  "$API/appointments/confirm"
```

Keep the `booking_id` from the confirm answer: reschedule and cancel use it.

```bash
curl -s -X POST -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"booking_id":"BOOKING_ID","start_time":"YYYY-MM-DDT10:00:00Z"}' \
  "$API/appointments/reschedule"

curl -s -X POST -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"booking_id":"BOOKING_ID"}' "$API/appointments/cancel"
```

`DELETE /holds/{hold_id}` releases a hold you will not confirm. It answers `204`, also when repeated for the same hold.

## Idempotency

`hold`, `confirm`, `reschedule`, `cancel` and the two series endpoints accept an idempotency key as an `Idempotency-Key` HTTP header or query parameter; the header wins if both are sent. The key is scoped to your API client, the method and the path, and kept for 24 hours. Repeating a request with the same key and body returns the first answer; the same key with a different body is refused with 409.

## Pagination

List endpoints take `page_size` (1 to 200) and `page_token` and return `items` and `next_page_token`.

Times in requests and responses are ISO 8601 date-times. Slots from `/availability` come in UTC (`+00:00`); convert to the location's `timezone` for display.
