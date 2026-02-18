# SignalDesk MVP Architecture

```mermaid
flowchart LR
  A[Alert Event] --> B[Ingestion API /api/events]
  B --> C[Incident Store]
  C --> D[Analysis Engine]
  D --> E[Hypotheses + Remediation + Rollback]
  E --> F[GitLab Artifact Drafts]
  F --> G[Operator UI]
```

## Components
- `server.py`: API + static UI server.
- `analysis.py`: deterministic triage and action planning.
- `providers.py`: optional LLM summary enrichment (Gemini/OpenAI).
- `static/`: demo UI for incident workflow.
