#!/usr/bin/env python3
"""Rebuild openapi/booking.yaml from the live spec (booking paths only)."""
import json, pathlib, re, urllib.request
import yaml  # pip install pyyaml

KEEP = ["organizations/me", "services", "locations", "availability",
        "appointments/hold", "appointments/confirm", "appointments/series/hold",
        "appointments/series/confirm", "appointments/reschedule", "appointments/cancel",
        "holds/{hold_id}"]
live = json.load(urllib.request.urlopen("https://api.zimun.online/openapi.json", timeout=30))
missing = [k for k in KEEP if f"/api/v1/{k}" not in live["paths"]]
if missing:
    raise SystemExit(f"paths missing from the live spec: {missing}")
paths = {f"/api/v1/{k}": live["paths"][f"/api/v1/{k}"] for k in KEEP}
used = set(re.findall(r"#/components/schemas/([\w.\-]+)", json.dumps(paths)))
while True:
    more = {m for k in used for m in re.findall(r"#/components/schemas/([\w.\-]+)",
            json.dumps(live["components"]["schemas"].get(k, {})))} - used
    if not more:
        break
    used |= more
out = {"openapi": live["openapi"],
       "info": {"title": "Zimun Booking API", "version": live["info"]["version"],
                "description": "Booking subset of the Zimun public API (https://api.zimun.online/openapi.json)."},
       "servers": [{"url": "https://api.zimun.online"}], "paths": paths,
       "components": {"schemas": {k: v for k, v in live["components"]["schemas"].items() if k in used}}}
ss = live["components"].get("securitySchemes")
if ss:
    ss = json.loads(json.dumps(ss))
    cc = ss["oauth_client_credentials"]["flows"]["clientCredentials"]
    cc["scopes"] = {k: v for k, v in cc["scopes"].items() if not k.startswith("manage")}
    out["components"]["securitySchemes"] = ss
yaml.safe_dump(out, open(pathlib.Path(__file__).resolve().parent.parent / "openapi" / "booking.yaml", "w"), sort_keys=False, allow_unicode=True, width=110)
