"""Live check against your own organisation: reads, then holds a slot and releases it. Sends no email.

    ZIMUN_CLIENT_ID=... ZIMUN_CLIENT_SECRET=... python3 smoke.py YYYY-MM-DD
"""
import os
import sys

from zimun_booking import ZimunClient

z = ZimunClient(os.environ["ZIMUN_CLIENT_ID"], os.environ["ZIMUN_CLIENT_SECRET"])
service = next(z.services())
location = (service.get("location_ids") or [None])[0]
slot = z.availability(service["id"], sys.argv[1], location)["slots"][0]
held = z.hold(service["id"], slot["start_time"], location)
z.release_hold(held["hold_id"])
print("ok:", z.organization()["id"], service["id"], slot["start_time"], held["kind"])
