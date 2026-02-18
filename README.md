# SignalDesk MVP

SignalDesk MVP is a runnable incident-response demo optimized for rapid hackathon submission.

It supports one shared codebase strategy across:
- Gemini Live Agent Challenge
- Amazon Nova AI Hackathon
- DigitalOcean Gradient AI Hackathon
- GitLab AI Hackathon

## Why This Repo Exists
- Build once, submit many.
- Demonstrate a real workflow: incident event -> triage -> remediation -> GitLab artifacts.
- Keep sponsor-specific adjustments in submission copy, not in separate codebases.

## Core Features
- Incident event ingestion (`POST /api/events`)
- Automated triage and root-cause hypotheses
- Remediation and rollback planning
- GitLab issue and merge request draft generation
- Optional LLM enrichment via Gemini or OpenAI keys
- Browser UI for live demo flow

## Project Structure
- `server.py`: API server + static frontend delivery
- `analysis.py`: deterministic incident analysis logic
- `providers.py`: optional external model integration
- `simulate_incident.py`: CLI demo trigger
- `static/`: web demo UI
- `docs/architecture.md`: architecture diagram
- `docs/sample_incident_output.json`: generated sample artifact

## Quick Start
```bash
cd /Users/theodornengoy/hackathons/signaldesk-mvp
python3 server.py
```

Open: `http://127.0.0.1:8080`

## Demo Script (2-3 Minutes)
1. Click `Quick Simulate`
2. Open incident card and click `Analyze`
3. Show top hypotheses and remediation/rollback steps
4. Click `Generate GitLab Draft`
5. Show generated issue + MR payload
6. Explain sponsor-specific framing for current hackathon

## Generate Sample Output For README/Submission
```bash
cd /Users/theodornengoy/hackathons/signaldesk-mvp
./scripts/demo_capture.sh
```

This writes `docs/sample_incident_output.json`.

## Record Demo Video (Local Artifact)
```bash
cd /Users/theodornengoy/hackathons/signaldesk-mvp
./scripts/record_demo_video.sh
```

This writes `docs/videos/signaldesk_demo.webm`.

## Optional LLM Integration
Use one provider at runtime.

Gemini:
```bash
export SIGNALDESK_PROVIDER=gemini
export GEMINI_API_KEY=your_key
python3 server.py
```

OpenAI:
```bash
export SIGNALDESK_PROVIDER=openai
export OPENAI_API_KEY=your_key
python3 server.py
```

## API Endpoints
- `GET /api/health`
- `GET /api/incidents`
- `POST /api/events`
- `POST /api/simulate`
- `POST /api/incidents/{id}/analyze`
- `POST /api/incidents/{id}/gitlab-draft`

## License
MIT (`LICENSE`)
