from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class Hypothesis:
    title: str
    confidence: float
    evidence: List[str]


def _severity(value: float, threshold: float) -> str:
    if threshold <= 0:
        return "medium"
    ratio = value / threshold
    if ratio >= 2.0:
        return "critical"
    if ratio >= 1.4:
        return "high"
    if ratio >= 1.1:
        return "medium"
    return "low"


def _root_cause_candidates(service: str, metric: str, message: str, deploy_sha: str) -> List[Hypothesis]:
    service_l = (service or "").lower()
    metric_l = (metric or "").lower()
    msg_l = (message or "").lower()

    candidates: List[Hypothesis] = []

    if deploy_sha:
        candidates.append(
            Hypothesis(
                title="Recent deployment regression",
                confidence=0.73,
                evidence=[
                    "Deploy SHA present in incident event",
                    "Incident starts shortly after a deployment",
                ],
            )
        )

    if "latency" in metric_l or "timeout" in msg_l:
        candidates.append(
            Hypothesis(
                title="Database query path degradation",
                confidence=0.68,
                evidence=[
                    "Latency or timeout signal detected",
                    "Pattern often correlates with slow query plans or lock contention",
                ],
            )
        )

    if "error" in metric_l or "5xx" in msg_l:
        candidates.append(
            Hypothesis(
                title="Upstream dependency failure",
                confidence=0.64,
                evidence=[
                    "Error-rate symptom suggests cascading dependency issue",
                    "5xx patterns often originate from upstream availability",
                ],
            )
        )

    if "queue" in service_l or "worker" in service_l:
        candidates.append(
            Hypothesis(
                title="Worker saturation and retry storm",
                confidence=0.61,
                evidence=[
                    "Service role indicates queue/worker behavior",
                    "Retry amplification commonly drives latency and errors",
                ],
            )
        )

    if not candidates:
        candidates.append(
            Hypothesis(
                title="Configuration drift or capacity exhaustion",
                confidence=0.55,
                evidence=[
                    "No high-confidence signature found",
                    "Generic incident pattern points to config or scaling mismatch",
                ],
            )
        )

    candidates.sort(key=lambda h: h.confidence, reverse=True)
    return candidates[:3]


def _remediation_steps(service: str, severity: str, top_hypothesis: str) -> List[str]:
    steps = [
        "Confirm blast radius by checking impacted endpoints and regions.",
        "Compare current behavior against last known good deployment and config.",
        "Apply smallest reversible change first and monitor key metrics for 10 minutes.",
        "Prepare rollback path before pushing additional changes.",
    ]

    if "deployment" in top_hypothesis.lower():
        steps.insert(1, "Rollback to previous stable artifact and verify error and latency recovery.")

    if severity in {"high", "critical"}:
        steps.insert(0, "Declare incident channel and assign commander, operator, and comms owner.")

    if service:
        steps.append(f"Add targeted instrumentation for service '{service}' to reduce next-incident triage time.")

    return steps


def _rollback_steps(service: str) -> List[str]:
    return [
        "Revert to the previous stable release artifact.",
        "Restore prior configuration snapshot for impacted service.",
        "Drain risky traffic path and re-enable via canary after stabilization.",
        f"Run smoke checks for '{service or 'core service'}' and dependent paths before closing incident.",
    ]


def build_analysis(incident: Dict[str, Any]) -> Dict[str, Any]:
    event = incident.get("event", {})

    service = str(event.get("service", "api"))
    metric = str(event.get("metric", "latency_ms"))
    message = str(event.get("message", ""))
    deploy_sha = str(event.get("deploy_sha", ""))

    value = float(event.get("value", 0))
    threshold = float(event.get("threshold", 1))

    severity = _severity(value, threshold)
    hypotheses = _root_cause_candidates(service, metric, message, deploy_sha)

    top = hypotheses[0]

    summary = (
        f"{service} is showing {severity} incident conditions on {metric}. "
        f"Top likely cause: {top.title}. Immediate focus is safe mitigation, then verified rollback readiness."
    )

    analysis = {
        "severity": severity,
        "summary": summary,
        "impact": {
            "service": service,
            "metric": metric,
            "observed_value": value,
            "threshold": threshold,
            "status": "degraded" if severity in {"medium", "high", "critical"} else "stable",
        },
        "hypotheses": [
            {
                "title": h.title,
                "confidence": round(h.confidence, 2),
                "evidence": h.evidence,
            }
            for h in hypotheses
        ],
        "remediation_steps": _remediation_steps(service, severity, top.title),
        "rollback_steps": _rollback_steps(service),
    }

    return analysis


def build_gitlab_artifacts(incident: Dict[str, Any], analysis: Dict[str, Any]) -> Dict[str, str]:
    incident_id = incident.get("id", "unknown")
    service = analysis.get("impact", {}).get("service", "service")
    severity = analysis.get("severity", "medium").upper()
    top = analysis.get("hypotheses", [{}])[0].get("title", "Unknown root cause")

    issue_title = f"[{severity}] Incident {incident_id}: {service} degradation"
    issue_body = (
        f"## Incident Summary\n"
        f"{analysis.get('summary', '')}\n\n"
        f"## Top Hypothesis\n"
        f"- {top}\n\n"
        f"## Remediation Steps\n"
        + "\n".join(f"- {s}" for s in analysis.get("remediation_steps", []))
        + "\n\n## Rollback Plan\n"
        + "\n".join(f"- {s}" for s in analysis.get("rollback_steps", []))
        + "\n\n## Source Incident\n"
        + f"- Internal Incident ID: {incident_id}\n"
    )

    mr_title = f"fix({service}): mitigate incident {incident_id}"
    mr_body = (
        "## Why\n"
        f"Mitigate production incident {incident_id} with highest-confidence remediation path.\n\n"
        "## Proposed Changes\n"
        "- [ ] Apply focused mitigation change\n"
        "- [ ] Add guardrail/feature flag where needed\n"
        "- [ ] Add instrumentation for regression detection\n\n"
        "## Validation\n"
        "- [ ] Smoke tests pass\n"
        "- [ ] Error-rate and latency return to baseline\n"
        "- [ ] Rollback validated\n"
    )

    return {
        "issue_title": issue_title,
        "issue_body": issue_body,
        "mr_title": mr_title,
        "mr_body": mr_body,
    }
