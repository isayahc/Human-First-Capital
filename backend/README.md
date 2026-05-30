# People Discovery Intelligence Backend

FastAPI service for launching agent jobs, tracking agent events, and persisting completed VC intelligence analyses. The main product object is now a person profile with gravity, dependencies, evidence, and next actions.

The API now runs two passive loops by default:

- Watchtower autopilot: turns thesis watches into alerts, entity graphs, source events, decision briefs, and people intelligence.
- Live ingest autopilot: refreshes news, defense, government, technology, and science sources into the same source-event feed, including named people when available.
- Article cluster autopilot: periodically reclusters stored articles/source events into live themes and maps each theme back to people.
- Rust action autopilot: runs a Rust binary over acquired SQLite memory and turns clusters/events into outreach and investigation actions.
- Data acquisition stream: exposes acquisition state and dashboard snapshots through Server-Sent Events at `/api/acquisition/stream`.
- Analyst Copilot: uses stored analyses, jobs, source events, alerts, watches, and decisions as tools, then returns a people-first artifact spec for the frontend to render.

## Run

```bash
uvicorn backend.app.main:app --reload --port 8000
```

Live scraping uses the existing `ag2_brightdata_agent.py` helper when these are configured:

- `BRIGHTDATA_API_TOKEN` or `API_TOKEN`
- `OPENAI_API_KEY` or `OPENAI_BASE_URL`
- optional `OPENAI_MODEL`

Without those credentials the API falls back to deterministic demo signals so the dashboard remains usable.

## Autopilot Controls

```bash
WATCHTOWER_AUTOPILOT=1
WATCHTOWER_POLL_SECONDS=60
WATCHTOWER_DUE_SECONDS=300
LIVE_INGEST_AUTOPILOT=1
LIVE_INGEST_INTERVAL_SECONDS=120
ARTICLE_CLUSTER_AUTOPILOT=1
ARTICLE_CLUSTER_INTERVAL_SECONDS=180
RUST_ACTION_AUTOPILOT=1
RUST_ACTION_INTERVAL_SECONDS=240
RUST_ACTION_AGENT_TIMEOUT_SECONDS=180
RUST_ACTION_LIMIT=12
```

## Rust Action Agent

```bash
cargo run --manifest-path rust-action-agent/Cargo.toml -- --db data/supply_demand.sqlite3 --limit 12
```

The API wraps this binary with tracked jobs through:

```bash
POST /api/intelligence/actions/run
```

Decisions are persisted with append-only versions through `/api/intelligence/decisions`, so an investment call can move from `reach_out` to `investigating`, `watching`, `passed`, or `invested` without losing its prior thesis, evidence, risks, or next action.

## Copilot

```bash
POST /api/intelligence/chat
```

The copilot response includes:

- `message`: analyst narrative
- `tool_calls`: internal tools used or jobs queued, including `rank_people_by_gravity`
- `dashboard`: constrained artifact spec with widgets for people rankings, gravity, dependencies, evidence, timelines, relationship maps, and bar charts
- `suggested_prompts`: next prompts for the chat UI
