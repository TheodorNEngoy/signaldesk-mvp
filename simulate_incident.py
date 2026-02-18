#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import urllib.request


def post(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    base = "http://127.0.0.1:8080"
    if len(sys.argv) > 1:
        base = sys.argv[1].rstrip("/")

    created = post(f"{base}/api/simulate", {})
    incident = created["incident"]
    incident_id = incident["id"]

    post(f"{base}/api/incidents/{incident_id}/analyze", {})
    out = post(f"{base}/api/incidents/{incident_id}/gitlab-draft", {})

    print(json.dumps(out["incident"], indent=2))


if __name__ == "__main__":
    main()
