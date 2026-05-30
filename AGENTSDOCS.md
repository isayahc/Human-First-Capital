# Agentic Topology

This document is the map of the agent system in this repository. The product is a people-first discovery and decision system for investors: it gathers live public data, turns it into entities and relationships, lets the user steer the search with feedback, and preserves canvas state and decisions as versioned memory.

## Runtime Surfaces

- Frontend app: `frontend/app/page.tsx` renders `NetworkEcosystemWorkspace` as the main experience.
- Legacy dashboard: `frontend/app/dashboard/page.tsx` renders the operational dashboard.
- Backend API: `backend/app/main.py` is the FastAPI orchestrator.
- Storage: `backend/app/storage.py` owns SQLite tables and row mapping.
- Database: `data/supply_demand.sqlite3`.
- Live update stream: `GET /api/acquisition/stream` streams dashboard snapshots through Server-Sent Events.
- Bright Data wrapper: `backend/app/services/brightdata_mcp.py`.
- Root AG2 demo scripts: `ag2_brightdata_agent.py`, `alt_data.py`, and related sample scripts are standalone experiments, not the main product runtime.

## High-Level Loop

```text
User config + selected entity feedback
        |
        v
FastAPI job endpoint
        |
        v
Agent run with BrightData/search/scrape tools
        |
        v
Structured analysis + entity graph + decisions + canvas snapshot
        |
        v
SQLite memory
        |
        v
Frontend canvas + feedback controls + SSE refresh
        |
        v
Next run branches from memory and feedback
```

## Backend Orchestrator

`backend/app/main.py` constructs the long-lived agent instances and starts scheduler loops on API startup.

Primary objects:

- `storage = Storage()`
- `agent = SupplyDemandAgent(storage)`
- `startup_scout_agent = StartupScoutAgent(storage)`
- `live_ingest_agent = LiveArticleIngestAgent(storage)`
- `watchtower_agent = WatchtowerAgent(storage)`
- `copilot_agent = AnalystCopilotAgent(storage)`
- `article_cluster_agent = ArticleClusterAgent(storage)`
- `rust_action_agent = RustActionAgent(storage)`
- `agentic_loop_agent = AgenticLoopAgent(storage, live_ingest_agent)`
- `network_ecosystem_agent = NetworkEcosystemAgent(storage)`
- `data_acquisition_service = DataAcquisitionService(lambda: dashboard_payload())`

Important endpoints:

- `POST /api/network/ecosystem/run`: queue a people/network ecosystem job.
- `GET /api/network/ecosystem/dashboard`: network-only dashboard payload.
- `GET /api/network/ecosystem/canvas-entities/latest`: latest serialized canvas graph.
- `GET /api/network/ecosystem/canvas-entities/versions`: canvas graph version history.
- `GET /api/network/ecosystem/feedback`: list user feedback signals.
- `POST /api/network/ecosystem/feedback`: save upvote/downvote/note for an entity.
- `GET /api/config/network-ecosystem`: load saved user settings.
- `PUT /api/config/network-ecosystem`: persist saved user settings.
- `GET /api/acquisition/stream`: SSE stream used by the frontend.
- `POST /api/intelligence/chat`: analyst copilot with tool usage and artifact generation.

## Agent Graph

### Network Ecosystem Agent

File: `backend/app/agents/network_ecosystem.py`

Role: the primary product agent. It builds a people-first ecosystem map around a subject, using LinkedIn/GitHub/event/hackathon/public web signals.

Inputs:

- `NetworkEcosystemRequest`
- saved config from `app_config`
- previous `network_ecosystem` analysis
- `entity_feedback` records
- optional user-provided LinkedIn connection CSV

Internal phases:

1. Load previous network memory.
2. Convert memory plus user feedback into search expansion terms.
3. Scrape/search public LinkedIn profile metadata.
4. Scrape/search public GitHub profile and repo metadata.
5. Search and parse hackathon projects from Devpost/lablab.ai.
6. Search future-first event sources while keeping past events as lower-priority context.
7. Run contextual same-run branching from discovered people, orgs, projects, and themes.
8. Traverse high-value pages linked from already acquired evidence.
9. Enrich discovered people with public LinkedIn/GitHub candidate matches.
10. Synthesize people, organizations, projects, events, sponsors, warm paths, and graph edges.
11. Persist decision drafts.
12. Serialize and version the canvas entities.
13. Mark the job complete and expose the analysis through dashboard payloads.

Important subagents:

- `PeopleProfileDiscoverySubagent`: given compact person records, searches public LinkedIn/GitHub profile candidates without loading the full graph into its context.
- `HackathonDiscoverySubagent`: searches and traverses Devpost/lablab.ai/Lu.ma-adjacent pages for hackathon projects, repos, videos, and event signals.

Current product choices:

- People are the primary object.
- Event sources are still usable as raw intelligence, but the visible source-event canvas layer is disabled by `EVENT_SOURCE_CANVAS_ENABLED = False`.
- Event search prioritizes future/upcoming events, registration pages, and waitlists, but can still retain past events as context.
- Feedback steers the next run: upvoted entities and note terms become branch queries; downvoted entities are avoided in memory revisit targeting.

### Analyst Copilot Agent

File: `backend/app/agents/copilot.py`

Role: chatbot and artifact generator. It reads the stored intelligence system, queues fresh jobs when needed, and returns sandboxed dashboard artifacts.

Tool surface:

- latest analyses
- jobs and agent events
- source events
- people intelligence
- decisions and decision versions
- alerts and thesis watches
- network ecosystem memory

Output shape:

- natural language response
- tool call summaries
- `SandboxDashboardSpec`
- generated standalone HTML in `dashboard.artifact_code`

### Live Article Ingest Agent

File: `backend/app/agents/live_ingest.py`

Role: gathers live articles/source pages from curated market, defense, technology, science, government, and international sources. It extracts people, organizations, source events, relationships, and evidence.

Feeds:

- `backend/app/source_catalog.py`
- Bright Data search/scrape for sources without reliable feeds
- translation support through `backend/app/services/translation.py`

### Article Cluster Agent

File: `backend/app/agents/article_cluster.py`

Role: clusters stored source events/articles into themes and maps those themes back to people/entities.

### Rust Action Agent

Python wrapper: `backend/app/agents/rust_action.py`

Rust binary: `rust-action-agent/src/main.rs`

Role: reads acquired SQLite memory and emits concrete action recommendations, especially people actions and cluster actions. Strong actions can become versioned decisions.

### Agentic Loop Agent

File: `backend/app/agents/agentic_loop.py`

Role: autonomous brancher. It reads current frontier and source memory, creates Bright Data search branches, ingests candidate intelligence objects, and stores a new analysis for the next loop.

### Watchtower Agent

File: `backend/app/agents/watchtower.py`

Role: thesis watches and alert generation. It passively monitors configured themes and emits alerts/source events.

### Startup Scout Agent

File: `backend/app/agents/startup_scout.py`

Role: older/startup-oriented scout over TechCrunch, YC, and related sources. It is less central than the network ecosystem agent but still available through the API.

### Supply Demand Agent

File: `backend/app/agents/supply_demand.py`

Role: original finance/market intelligence agent. It models supply, demand, procurement, and risk signals. It is legacy relative to the current people-first network product.

## Scheduler Topology

Schedulers are started in `backend/app/main.py` on FastAPI startup.

- `watchtower_scheduler_loop`: checks active thesis watches and queues watchtower jobs.
- `live_ingest_scheduler_loop`: periodically ingests live source data.
- `article_cluster_scheduler_loop`: periodically clusters recent source events.
- `rust_action_scheduler_loop`: periodically creates action recommendations from stored memory.
- `agentic_loop_scheduler_loop`: periodically branches from current intelligence into fresh Bright Data searches.
- `network_ecosystem_scheduler_loop`: periodically reruns the network ecosystem agent from saved config.

Each scheduler state is included in dashboard payloads:

- `watchtower_scheduler_state`
- `live_ingest_scheduler_state`
- `article_cluster_scheduler_state`
- `rust_action_scheduler_state`
- `agentic_loop_scheduler_state`
- `network_ecosystem_scheduler_state`

## Persistence Topology

All persistent memory lives in SQLite through `Storage`.

Core tables:

- `jobs`: queued/running/succeeded/failed agent jobs.
- `agent_events`: chronological job event log.
- `analyses`: completed analysis payloads.
- `thesis_watches`: saved watchtower configurations.
- `alerts`: alert inbox.
- `source_events`: article/source-derived intelligence events.
- `decisions`: current state of tracked decisions.
- `decision_versions`: version history for decisions.
- `app_config`: saved user settings, including `network_ecosystem`.
- `canvas_entity_versions`: versioned serialized canvas entities and edges.
- `entity_feedback`: per-canvas-entity upvote/downvote/note steering signals.

Memory patterns:

- Analyses are immutable-ish snapshots; updates are used to attach generated metadata such as stored decisions and canvas versions.
- Decisions are explicitly versioned through `decision_versions`.
- Canvas graphs are explicitly versioned through `canvas_entity_versions`.
- User steering is mutable per entity through `entity_feedback`, with one current feedback record per `(canvas_id, entity_id)`.

## Canvas Entity Versioning

The canvas graph is not just a frontend render. On every successful `NetworkEcosystemAgent` run:

1. `data["ecosystem_graph"]["nodes"]` and `data["ecosystem_graph"]["edges"]` are read.
2. Each node is paired with its backing record: person, organization, GitHub project, hackathon project, theme, event, sponsor, source event, or user.
3. Incident relationships are attached to each serialized entity.
4. Edges are serialized with labels for both endpoints.
5. A SHA-256 checksum is computed over canonical JSON.
6. A new row is written to `canvas_entity_versions`.
7. A compact `canvas_entities_version` summary is attached to the analysis data.

This allows future work to diff, replay, restore, or compare canvas states over time.

## Feedback Loop

Frontend:

- The selection inspector in `frontend/components/network-ecosystem-workspace.tsx` shows thumbs up, thumbs down, neutral note, and text guidance for the selected entity.
- Saving calls `POST /api/network/ecosystem/feedback`.
- The dashboard payload includes `entity_feedback`, so the UI can show existing feedback for a selected entity.

Backend:

- Feedback is stored in `entity_feedback`.
- `NetworkEcosystemAgent._feedback_memory_signals()` reads feedback before a run.
- Upvoted entity labels become search expansion targets.
- Feedback notes are cleaned into search terms.
- Downvoted labels are removed from memory revisit targets.
- The run's `memory.feedback` field records how many feedback records were applied.

## Frontend Topology

Main files:

- `frontend/app/page.tsx`: server preloads network ecosystem dashboard.
- `frontend/components/network-ecosystem-workspace.tsx`: primary network canvas, config, feedback, and detail panels.
- `frontend/lib/api.ts`: typed API client.
- `frontend/components/article-people-canvas.tsx`: older article/person canvas.
- `frontend/components/agent-workspace.tsx`: chat/artifact workspace.
- `frontend/components/dashboard.tsx`: legacy operational dashboard.

The main canvas:

- Renders nodes from `latest_network_ecosystem.data.ecosystem_graph`.
- Supports filtering, zooming, and panning.
- Hides `source_event` nodes while `showEventSources = false`.
- Lets users select nodes/cards and attach feedback.

## Bright Data Tooling

The main backend calls Bright Data through `BrightDataMCPClient`.

Important capabilities:

- `search_engine`
- `search_engine_batch`
- `scrape_as_markdown`
- `scrape_batch`
- `discover`

The agent code should prefer Bright Data-backed search/scrape for live web acquisition. Direct sample scripts at the root are not the primary application path.

## Current System Biases And Invariants

- People are the first-class object.
- Organizations, events, GitHub repos, projects, policies, and articles are evidence around people.
- Future events should be prioritized for actionability.
- Past events are useful as proof of community gravity and organizer history.
- Canvas state must be durable and versioned.
- Decisions must be versioned.
- User sentiment must influence future search.
- Bright Data acquisition should be iterative, branching, and tracked through jobs/events.
- The frontend should listen to backend state rather than inventing intelligence locally.

## Adding A New Agent

When adding a new agent:

1. Put implementation in `backend/app/agents/<agent_name>.py`.
2. Add request/record models to `backend/app/models.py`.
3. Instantiate the agent in `backend/app/main.py`.
4. Add a job endpoint that creates a `jobs` row and background task.
5. Emit job events through `storage.add_event`.
6. Store output as an `analyses` row with `request.kind`.
7. Add scheduler state if it should run passively.
8. Expose latest output in `dashboard_payload()` or `network_ecosystem_payload()`.
9. Add frontend API types/functions in `frontend/lib/api.ts`.
10. Add UI only after the backend analysis shape is stable.

## Local Commands

Backend:

```bash
.venv/bin/uvicorn backend.app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm run dev
```

Checks:

```bash
python -m compileall backend/app
cd frontend && npm run typecheck
```

