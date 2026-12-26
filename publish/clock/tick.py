"""Hourly Railway cron. Send no payload and never follow a redirect."""

import json
import os
import time
from http.client import HTTPException, HTTPSConnection

HOST = "macropulse-production-ccc51b9c.up.railway.app"
token = os.environ.pop("MP_CLOCK_TOKEN")
for delay in (0, 12, 35):
    time.sleep(delay)
    connection = HTTPSConnection(HOST, timeout=40)
    try:
        connection.request(
            "POST", "/internal/collect", body=b"", headers={"X-MP-Clock": token}
        )
        r = connection.getresponse()
        if r.status == 202 and json.loads(r.read(256))["status"] in (
            "busy",
            "accepted",
        ):
            print("Collection schedule checked")
            break
        if r.status < 500:
            raise SystemExit(f"Clock refused ({r.status})")
    except (HTTPException, OSError, ValueError, KeyError):
        pass
    finally:
        connection.close()
else:
    raise SystemExit("Schedule check unavailable")
