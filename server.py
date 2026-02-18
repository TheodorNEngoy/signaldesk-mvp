#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import pathlib
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from analysis import build_analysis, build_gitlab_artifacts
from providers import maybe_llm_summary


BASE_DIR = pathlib.Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "incidents.json"
STATIC_DIR = BASE_DIR / "static"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class IncidentStore:
    def __init__(self, data_file: pathlib.Path):
        self.data_file = data_file
        self.incidents: List[Dict[str, Any]] = []
        self.next_id = 1
        self._load()

    def _load(self) -> None:
        if not self.data_file.exists():
            self.incidents = []
            self.next_id = 1
            return

        try:
            payload = json.loads(self.data_file.read_text(encoding="utf-8"))
            self.incidents = payload.get("incidents", [])
            self.next_id = int(payload.get("next_id", 1))
        except (json.JSONDecodeError, OSError, ValueError):
            self.incidents = []
            self.next_id = 1

    def _save(self) -> None:
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "next_id": self.next_id,
            "incidents": self.incidents,
        }
        self.data_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def list_incidents(self) -> List[Dict[str, Any]]:
        return sorted(self.incidents, key=lambda x: x.get("created_at", ""), reverse=True)

    def get_incident(self, incident_id: int) -> Optional[Dict[str, Any]]:
        for item in self.incidents:
            if int(item.get("id", -1)) == incident_id:
                return item
        return None

    def create_incident(self, event: Dict[str, Any]) -> Dict[str, Any]:
        incident = {
            "id": self.next_id,
            "status": "open",
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
            "event": event,
            "timeline": [
                {
                    "ts": _now_iso(),
                    "kind": "event_received",
                    "message": event.get("message", "Event ingested"),
                }
            ],
            "analysis": None,
            "gitlab_artifacts": None,
        }
        self.next_id += 1
        self.incidents.append(incident)
        self._save()
        return incident

    def save_incident(self, incident: Dict[str, Any]) -> None:
        incident["updated_at"] = _now_iso()
        self._save()


STORE = IncidentStore(DATA_FILE)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/api/health":
            self._send_json(200, {"ok": True, "time": _now_iso()})
            return

        if parsed.path == "/api/incidents":
            self._send_json(200, {"incidents": STORE.list_incidents()})
            return

        # Serve static frontend
        if parsed.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        payload = self._read_json()

        if parsed.path == "/api/events":
            required = ["service", "metric", "value", "threshold", "message"]
            missing = [k for k in required if k not in payload]
            if missing:
                self._send_json(400, {"error": f"Missing fields: {', '.join(missing)}"})
                return

            incident = STORE.create_incident(payload)
            self._send_json(201, {"incident": incident})
            return

        if parsed.path.startswith("/api/incidents/") and parsed.path.endswith("/analyze"):
            parts = parsed.path.strip("/").split("/")
            if len(parts) != 4:
                self._send_json(404, {"error": "Not found"})
                return

            try:
                incident_id = int(parts[2])
            except ValueError:
                self._send_json(400, {"error": "Invalid incident id"})
                return

            incident = STORE.get_incident(incident_id)
            if not incident:
                self._send_json(404, {"error": "Incident not found"})
                return

            analysis = build_analysis(incident)
            prompt = (
                "Incident summary request:\n"
                + json.dumps({
                    "event": incident.get("event", {}),
                    "analysis": analysis,
                })
            )
            llm_summary = maybe_llm_summary(prompt)
            if llm_summary:
                analysis["llm_summary"] = llm_summary

            incident["analysis"] = analysis
            incident["timeline"].append(
                {
                    "ts": _now_iso(),
                    "kind": "analysis_completed",
                    "message": "Incident analysis generated",
                }
            )
            STORE.save_incident(incident)
            self._send_json(200, {"incident": incident})
            return

        if parsed.path.startswith("/api/incidents/") and parsed.path.endswith("/gitlab-draft"):
            parts = parsed.path.strip("/").split("/")
            if len(parts) != 4:
                self._send_json(404, {"error": "Not found"})
                return

            try:
                incident_id = int(parts[2])
            except ValueError:
                self._send_json(400, {"error": "Invalid incident id"})
                return

            incident = STORE.get_incident(incident_id)
            if not incident:
                self._send_json(404, {"error": "Incident not found"})
                return

            if incident.get("analysis") is None:
                incident["analysis"] = build_analysis(incident)

            artifacts = build_gitlab_artifacts(incident, incident["analysis"])
            incident["gitlab_artifacts"] = artifacts
            incident["timeline"].append(
                {
                    "ts": _now_iso(),
                    "kind": "gitlab_artifacts_generated",
                    "message": "Issue and merge request draft generated",
                }
            )
            STORE.save_incident(incident)
            self._send_json(200, {"incident": incident})
            return

        if parsed.path == "/api/simulate":
            sample = {
                "service": "payments-api",
                "metric": "p95_latency_ms",
                "value": 1820,
                "threshold": 500,
                "message": "p95 latency spike and intermittent 502 responses",
                "deploy_sha": "a9d4e2f",
                "environment": "prod",
            }
            incident = STORE.create_incident(sample)
            self._send_json(201, {"incident": incident})
            return

        self._send_json(404, {"error": "Not found"})


def run() -> None:
    host = os.getenv("SIGNALDESK_HOST", "127.0.0.1")
    port = int(os.getenv("SIGNALDESK_PORT", "8080"))

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"SignalDesk MVP running at http://{host}:{port}")
    print("Endpoints: /api/health, /api/events, /api/incidents, /api/simulate")
    server.serve_forever()


if __name__ == "__main__":
    run()
