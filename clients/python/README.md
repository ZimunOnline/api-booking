# Zimun booking client for Python

**Server-side only:** the client secret must never reach a browser or a mobile app.

## Install

```bash
pip install ./clients/python
```

## Use

```python
import os
from zimun_booking import ZimunClient

z = ZimunClient(os.environ["ZIMUN_CLIENT_ID"], os.environ["ZIMUN_CLIENT_SECRET"])
slot = z.availability("SERVICE_ID", "YYYY-MM-DD")["slots"][0]
held = z.hold("SERVICE_ID", slot["start_time"])
booked = z.confirm(held["hold_id"], "dana@example.com")
z.cancel(booked["booking_id"])
```

`smoke.py` checks your credentials against your own organization: it holds a slot and releases it. Tests: `python3 -m unittest` with the [fake server](../README.md#tests).

## For AI assistants

Keep the credentials in server environment variables and call this client from server code only. Do not invent customer email addresses, confirm the slot with the person before `confirm`, and show them the returned `notice`.
