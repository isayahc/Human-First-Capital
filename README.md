# People Discovery Intelligence

Agent-backed people discovery tool for venture investors. The backend launches AG2/Bright Data collection jobs, stores job events and completed analyses in SQLite, and turns source events into ranked people, gravity scores, dependency edges, evidence, and next actions.

The main app is the Analyst Copilot: a tool-using chatbot that can inspect the stored intelligence system, queue fresh agent jobs, and generate Claude-style HTML artifacts for discovering people of note. Companies, policies, contracts, and source events are supporting evidence. People are the primary object.

## Stack

- Frontend: Next.js, React, Tailwind, shadcn-style local UI components
- Backend: FastAPI, AG2, Bright Data MCP wrapper, SQLite
- Persistence: `data/supply_demand.sqlite3`

## Run Locally

Backend:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn backend.app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:3000` for the people discovery agent.

The legacy operational dashboard is available at `http://127.0.0.1:3000/dashboard`.

## Analyst Copilot

The copilot uses these backend tools:

- Latest and historical analyses
- Source events
- People gravity ranking and dependency mapping
- Versioned investment decisions
- Alert inbox
- Agent jobs and job events
- Thesis watches

When the user asks to refresh, run, scan, query, or ingest, the chat endpoint can queue tracked Live Ingest, Startup Scout, or Watchtower jobs. Its generated dashboards are rendered by the frontend sandbox rather than arbitrary model-written code.

The chat response includes a Claude-style artifact payload:

- `dashboard.artifact_code`: generated standalone HTML/CSS/JS
- `dashboard.artifact_kind`: currently `html`
- `dashboard.widgets`: structured backing spec and data

The frontend renders `artifact_code` in a sandboxed iframe and also exposes Code and Spec tabs.

Default artifacts now focus on:

- Who a VC should investigate first
- What each person does
- Why they have gravity
- Who or what they rely on
- What evidence supports the ranking
- What action to take next

## Live Scraping

The API uses live AG2/Bright Data collection when the credentials are present. Otherwise it falls back to deterministic demo signals while preserving the same job, event, and analysis shape.

Live Article Ingest now extracts named people when sources provide them, then stores person-to-source and person-to-organization relationships as source events. It monitors a curated source catalog across:

- Market news: Reuters, CNBC
- Defense and military: Defense.gov Contracts, Defense News, Breaking Defense, Navy, Army, Space Force
- Technology: TechCrunch, MIT Technology Review, IEEE Spectrum
- Science and public research: Phys.org, EurekAlert, NASA Technology, Department of Energy
- Government demand: SAM.gov and USAspending search targets

Sources with public RSS/Atom feeds are ingested directly; sources without reliable feeds are retained as Bright Data search/scrape targets.

Article Cluster Autopilot runs after ingestion on its own cadence. It groups stored articles and source events into live themes, attaches evidence articles, and maps each theme back to the people the VC should inspect.

Rust Action Autopilot runs over the acquired SQLite memory and proposes concrete actions: who to reach out to, which clusters to investigate, and which evidence supports the move. The backend stores those actions as analyses and turns strong person actions into versioned decisions. The frontend listens to `/api/acquisition/stream` with Server-Sent Events, so acquisition, clustering, and action updates push into the canvas instead of relying on constant polling.

Create `.env` from `.env.example`:

```bash
cp .env.example .env
```
