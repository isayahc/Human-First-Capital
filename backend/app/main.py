from __future__ import annotations

import asyncio
import contextlib
import os

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from backend.app.agents.agentic_loop import AgenticLoopAgent
from backend.app.agents.article_cluster import ArticleClusterAgent
from backend.app.agents.copilot import AnalystCopilotAgent
from backend.app.agents.live_ingest import LiveArticleIngestAgent
from backend.app.agents.network_ecosystem import NetworkEcosystemAgent
from backend.app.agents.rust_action import RustActionAgent
from backend.app.agents.startup_scout import StartupScoutAgent
from backend.app.agents.supply_demand import SupplyDemandAgent
from backend.app.agents.watchtower import WatchtowerAgent
from backend.app.models import (
    AgenticLoopRequest,
    AlertRecord,
    AlertStatusRequest,
    AppConfigRecord,
    AnalysisRecord,
    AnalysisRequest,
    CanvasEntityVersionRecord,
    ChatRequest,
    ChatResponse,
    DecisionCreateRequest,
    DecisionRecord,
    DecisionUpdateRequest,
    EntityFeedbackRecord,
    EntityFeedbackRequest,
    JobRecord,
    LiveIngestRequest,
    NetworkEcosystemConfig,
    NetworkEcosystemRequest,
    SourceEventRecord,
    StartupScoutRequest,
    ThesisWatchRecord,
    ThesisWatchRequest,
)
from backend.app.source_catalog import LIVE_SOURCE_CATALOG, source_catalog_for_categories
from backend.app.services.data_acquisition import DataAcquisitionService
from backend.app.storage import Storage


storage = Storage()
agent = SupplyDemandAgent(storage)
startup_scout_agent = StartupScoutAgent(storage)
live_ingest_agent = LiveArticleIngestAgent(storage)
watchtower_agent = WatchtowerAgent(storage)
copilot_agent = AnalystCopilotAgent(storage)
article_cluster_agent = ArticleClusterAgent(storage)
rust_action_agent = RustActionAgent(storage)
agentic_loop_agent = AgenticLoopAgent(storage, live_ingest_agent)
network_ecosystem_agent = NetworkEcosystemAgent(storage)
watchtower_scheduler_task: asyncio.Task[None] | None = None
live_ingest_scheduler_task: asyncio.Task[None] | None = None
article_cluster_scheduler_task: asyncio.Task[None] | None = None
rust_action_scheduler_task: asyncio.Task[None] | None = None
agentic_loop_scheduler_task: asyncio.Task[None] | None = None
network_ecosystem_scheduler_task: asyncio.Task[None] | None = None
watchtower_scheduler_state: dict[str, object] = {
    "enabled": os.getenv("WATCHTOWER_AUTOPILOT", "1") != "0",
    "poll_seconds": int(os.getenv("WATCHTOWER_POLL_SECONDS", "60")),
    "due_interval_seconds": int(os.getenv("WATCHTOWER_DUE_SECONDS", "300")),
    "last_tick_at": None,
    "last_job_id": None,
    "last_error": None,
}
live_ingest_scheduler_state: dict[str, object] = {
    "enabled": os.getenv("LIVE_INGEST_AUTOPILOT", "1") != "0",
    "interval_seconds": int(os.getenv("LIVE_INGEST_INTERVAL_SECONDS", "120")),
    "last_tick_at": None,
    "last_job_id": None,
    "last_error": None,
}
article_cluster_scheduler_state: dict[str, object] = {
    "enabled": os.getenv("ARTICLE_CLUSTER_AUTOPILOT", "1") != "0",
    "interval_seconds": int(os.getenv("ARTICLE_CLUSTER_INTERVAL_SECONDS", "180")),
    "last_tick_at": None,
    "last_job_id": None,
    "last_error": None,
}
rust_action_scheduler_state: dict[str, object] = {
    "enabled": os.getenv("RUST_ACTION_AUTOPILOT", "1") != "0",
    "interval_seconds": int(os.getenv("RUST_ACTION_INTERVAL_SECONDS", "240")),
    "last_tick_at": None,
    "last_job_id": None,
    "last_error": None,
}
agentic_loop_scheduler_state: dict[str, object] = {
    "enabled": os.getenv("AGENTIC_LOOP_AUTOPILOT", "1") != "0",
    "interval_seconds": int(os.getenv("AGENTIC_LOOP_INTERVAL_SECONDS", "300")),
    "last_tick_at": None,
    "last_job_id": None,
    "last_error": None,
}
network_ecosystem_scheduler_state: dict[str, object] = {
    "enabled": os.getenv("NETWORK_ECOSYSTEM_AUTOPILOT", "1") != "0",
    "interval_seconds": int(os.getenv("NETWORK_ECOSYSTEM_INTERVAL_SECONDS", "900")),
    "last_tick_at": None,
    "last_job_id": None,
    "last_error": None,
}
data_acquisition_service = DataAcquisitionService(lambda: dashboard_payload())

app = FastAPI(
    title="Supply Demand Intelligence API",
    version="0.1.0",
    description="Agent-backed VC intelligence over news, public military pages, and government contracts.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup() -> None:
    global watchtower_scheduler_task, live_ingest_scheduler_task, article_cluster_scheduler_task, rust_action_scheduler_task, agentic_loop_scheduler_task, network_ecosystem_scheduler_task
    storage.initialize()
    storage.fail_incomplete_jobs("Interrupted by API restart before the agent could finish.")
    if not storage.list_watches(limit=1):
        storage.create_watch(ThesisWatchRequest().model_dump())
    if watchtower_scheduler_state["enabled"] and watchtower_scheduler_task is None:
        watchtower_scheduler_task = asyncio.create_task(watchtower_scheduler_loop())
    if live_ingest_scheduler_state["enabled"] and live_ingest_scheduler_task is None:
        live_ingest_scheduler_task = asyncio.create_task(live_ingest_scheduler_loop())
    if article_cluster_scheduler_state["enabled"] and article_cluster_scheduler_task is None:
        article_cluster_scheduler_task = asyncio.create_task(article_cluster_scheduler_loop())
    if rust_action_scheduler_state["enabled"] and rust_action_scheduler_task is None:
        rust_action_scheduler_task = asyncio.create_task(rust_action_scheduler_loop())
    if agentic_loop_scheduler_state["enabled"] and agentic_loop_scheduler_task is None:
        agentic_loop_scheduler_task = asyncio.create_task(agentic_loop_scheduler_loop())
    if network_ecosystem_scheduler_state["enabled"] and network_ecosystem_scheduler_task is None:
        network_ecosystem_scheduler_task = asyncio.create_task(network_ecosystem_scheduler_loop())


@app.on_event("shutdown")
async def shutdown() -> None:
    global watchtower_scheduler_task, live_ingest_scheduler_task, article_cluster_scheduler_task, rust_action_scheduler_task, agentic_loop_scheduler_task, network_ecosystem_scheduler_task
    if watchtower_scheduler_task is not None:
        watchtower_scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watchtower_scheduler_task
        watchtower_scheduler_task = None
    if live_ingest_scheduler_task is not None:
        live_ingest_scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await live_ingest_scheduler_task
        live_ingest_scheduler_task = None
    if article_cluster_scheduler_task is not None:
        article_cluster_scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await article_cluster_scheduler_task
        article_cluster_scheduler_task = None
    if rust_action_scheduler_task is not None:
        rust_action_scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await rust_action_scheduler_task
        rust_action_scheduler_task = None
    if agentic_loop_scheduler_task is not None:
        agentic_loop_scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await agentic_loop_scheduler_task
        agentic_loop_scheduler_task = None
    if network_ecosystem_scheduler_task is not None:
        network_ecosystem_scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await network_ecosystem_scheduler_task
        network_ecosystem_scheduler_task = None


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/intelligence/dashboard")
def dashboard() -> dict[str, object]:
    return dashboard_payload()


@app.get("/api/network/ecosystem/dashboard")
def network_ecosystem_dashboard() -> dict[str, object]:
    return network_ecosystem_payload()


@app.get(
    "/api/network/ecosystem/canvas-entities/latest",
    response_model=CanvasEntityVersionRecord | None,
)
def latest_network_canvas_entities(
    include_payload: bool = Query(True),
) -> dict[str, object] | None:
    return storage.latest_canvas_entity_version(
        "network_ecosystem",
        include_payload=include_payload,
    )


@app.get(
    "/api/network/ecosystem/canvas-entities/versions",
    response_model=list[CanvasEntityVersionRecord],
)
def list_network_canvas_entity_versions(
    limit: int = Query(20, ge=1, le=100),
    include_payload: bool = Query(False),
) -> list[dict[str, object]]:
    return storage.list_canvas_entity_versions(
        "network_ecosystem",
        limit=limit,
        include_payload=include_payload,
    )


@app.get("/api/network/ecosystem/feedback", response_model=list[EntityFeedbackRecord])
def list_network_entity_feedback(
    limit: int = Query(200, ge=1, le=500),
) -> list[dict[str, object]]:
    return storage.list_entity_feedback("network_ecosystem", limit=limit)


@app.post("/api/network/ecosystem/feedback", response_model=EntityFeedbackRecord)
def save_network_entity_feedback(request: EntityFeedbackRequest) -> dict[str, object]:
    return storage.upsert_entity_feedback(
        canvas_id=request.canvas_id or "network_ecosystem",
        entity_id=request.entity_id,
        entity_type=request.entity_type,
        entity_label=request.entity_label,
        sentiment=request.sentiment,
        note=request.note,
        analysis_id=request.analysis_id,
        source=request.source,
    )


@app.get("/api/config/network-ecosystem", response_model=AppConfigRecord)
def get_network_ecosystem_config() -> dict[str, object]:
    return storage.get_app_config("network_ecosystem", default_network_ecosystem_config())


@app.put("/api/config/network-ecosystem", response_model=AppConfigRecord)
def save_network_ecosystem_config(request: NetworkEcosystemConfig) -> dict[str, object]:
    return storage.upsert_app_config("network_ecosystem", request.model_dump())


@app.get("/api/acquisition/stream")
async def acquisition_stream(request: Request) -> StreamingResponse:
    return StreamingResponse(
        data_acquisition_service.stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def dashboard_payload() -> dict[str, object]:
    return {
        "latest_analysis": storage.latest_analysis(),
        "jobs": storage.list_jobs(limit=12),
        "analyses": storage.list_analyses(limit=8),
        "watches": storage.list_watches(limit=12),
        "alerts": storage.list_alerts(limit=30),
        "source_events": storage.list_source_events(limit=160),
        "people_index": storage.list_people_index(limit=200),
        "decisions": storage.list_decisions(limit=30),
        "scheduler": watchtower_scheduler_state,
        "live_ingest_scheduler": live_ingest_scheduler_state,
        "article_cluster_scheduler": article_cluster_scheduler_state,
        "article_clusters": latest_article_clusters(),
        "rust_action_scheduler": rust_action_scheduler_state,
        "latest_actions": latest_rust_actions(),
        "agentic_loop_scheduler": agentic_loop_scheduler_state,
        "network_ecosystem_scheduler": network_ecosystem_scheduler_state,
        "latest_agentic_loop": latest_agentic_loop(),
        "latest_network_ecosystem": latest_network_ecosystem(),
        "latest_canvas_entities": storage.latest_canvas_entity_version(
            "network_ecosystem",
            include_payload=False,
        ),
        "canvas_entity_versions": storage.list_canvas_entity_versions(
            "network_ecosystem",
            limit=8,
            include_payload=False,
        ),
        "entity_feedback": storage.list_entity_feedback("network_ecosystem", limit=200),
        "app_config": {
            "network_ecosystem": storage.get_app_config(
                "network_ecosystem",
                default_network_ecosystem_config(),
            ),
        },
        "acquisition": {
            "live_ingest": live_ingest_scheduler_state,
            "article_cluster": article_cluster_scheduler_state,
            "watchtower": watchtower_scheduler_state,
            "rust_action": rust_action_scheduler_state,
            "agentic_loop": agentic_loop_scheduler_state,
            "network_ecosystem": network_ecosystem_scheduler_state,
        },
    }


def network_ecosystem_payload() -> dict[str, object]:
    latest_network = latest_network_ecosystem()
    jobs = [
        _slim_job(job)
        for job in storage.list_jobs(limit=40)
        if job.get("request", {}).get("kind") == "network_ecosystem"
    ][:12]
    return {
        "latest_analysis": None,
        "jobs": jobs,
        "analyses": [],
        "watches": [],
        "alerts": [],
        "source_events": [],
        "people_index": [],
        "decisions": storage.list_decisions(limit=30),
        "scheduler": watchtower_scheduler_state,
        "live_ingest_scheduler": live_ingest_scheduler_state,
        "article_cluster_scheduler": article_cluster_scheduler_state,
        "article_clusters": None,
        "rust_action_scheduler": rust_action_scheduler_state,
        "latest_actions": None,
        "agentic_loop_scheduler": agentic_loop_scheduler_state,
        "network_ecosystem_scheduler": network_ecosystem_scheduler_state,
        "latest_agentic_loop": None,
        "latest_network_ecosystem": latest_network,
        "latest_canvas_entities": storage.latest_canvas_entity_version(
            "network_ecosystem",
            include_payload=False,
        ),
        "canvas_entity_versions": storage.list_canvas_entity_versions(
            "network_ecosystem",
            limit=8,
            include_payload=False,
        ),
        "entity_feedback": storage.list_entity_feedback("network_ecosystem", limit=200),
        "app_config": {
            "network_ecosystem": storage.get_app_config(
                "network_ecosystem",
                default_network_ecosystem_config(),
            ),
        },
        "acquisition": {
            "live_ingest": live_ingest_scheduler_state,
            "article_cluster": article_cluster_scheduler_state,
            "watchtower": watchtower_scheduler_state,
            "rust_action": rust_action_scheduler_state,
            "agentic_loop": agentic_loop_scheduler_state,
            "network_ecosystem": network_ecosystem_scheduler_state,
        },
    }


def _slim_job(job: dict[str, object]) -> dict[str, object]:
    return {
        "id": job.get("id"),
        "status": job.get("status"),
        "created_at": job.get("created_at"),
        "updated_at": job.get("updated_at"),
        "request": job.get("request", {}),
        "progress": job.get("progress", {}),
        "error": job.get("error"),
        "analysis_id": job.get("analysis_id"),
        "events": [],
    }


def default_network_ecosystem_config() -> dict[str, object]:
    return NetworkEcosystemConfig().model_dump()


@app.get("/api/intelligence/sources")
def source_catalog(
    categories: list[str] | None = Query(default=None),
    countries: list[str] | None = Query(default=None),
) -> dict[str, object]:
    if categories or countries:
        selected_categories = categories or sorted(
            {str(source["category"]) for source in LIVE_SOURCE_CATALOG}
        )
        selected = source_catalog_for_categories(selected_categories, countries)
    else:
        selected = LIVE_SOURCE_CATALOG
    return {"sources": selected}


@app.post("/api/intelligence/chat", response_model=ChatResponse)
async def chat_with_copilot(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    queued_tools = _queue_chat_tools(request, background_tasks)
    return copilot_agent.run(request, queued_tools)


@app.post("/api/intelligence/jobs", response_model=JobRecord)
async def create_job(
    request: AnalysisRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    job = storage.create_job(request.model_dump())
    background_tasks.add_task(run_analysis_job, job["id"], request)
    return job


@app.post("/api/intelligence/startup-scout/jobs", response_model=JobRecord)
async def create_startup_scout_job(
    request: StartupScoutRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    job = storage.create_job({"kind": "startup_scout", **request.model_dump()})
    background_tasks.add_task(run_startup_scout_job, job["id"], request)
    return job


@app.post("/api/intelligence/live-ingest/jobs", response_model=JobRecord)
async def create_live_ingest_job(
    request: LiveIngestRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    job = storage.create_job({"kind": "live_sources", **request.model_dump()})
    background_tasks.add_task(run_live_ingest_job, job["id"], request)
    return job


@app.post("/api/intelligence/article-clusters/run", response_model=JobRecord)
async def create_article_cluster_job(background_tasks: BackgroundTasks) -> dict[str, object]:
    job = storage.create_job({"kind": "article_clusters", "manual": True})
    background_tasks.add_task(run_article_cluster_job, job["id"])
    return job


@app.post("/api/intelligence/actions/run", response_model=JobRecord)
async def create_rust_action_job(background_tasks: BackgroundTasks) -> dict[str, object]:
    job = storage.create_job({"kind": "rust_actions", "manual": True, "runtime": "rust"})
    background_tasks.add_task(run_rust_action_job, job["id"])
    return job


@app.post("/api/intelligence/agentic-loop/run", response_model=JobRecord)
async def create_agentic_loop_job(
    request: AgenticLoopRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    job = storage.create_job({"kind": "agentic_loop", "manual": True, **request.model_dump()})
    background_tasks.add_task(run_agentic_loop_job, job["id"], request)
    return job


@app.post("/api/network/ecosystem/run", response_model=JobRecord)
async def create_network_ecosystem_job(
    request: NetworkEcosystemRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    job = storage.create_job({"kind": "network_ecosystem", "manual": True, **request.model_dump()})
    background_tasks.add_task(run_network_ecosystem_job, job["id"], request)
    return job


@app.get("/api/intelligence/thesis-watches", response_model=list[ThesisWatchRecord])
def list_thesis_watches(limit: int = Query(25, ge=1, le=100)) -> list[dict[str, object]]:
    return storage.list_watches(limit=limit)


@app.post("/api/intelligence/thesis-watches", response_model=ThesisWatchRecord)
async def create_thesis_watch(request: ThesisWatchRequest) -> dict[str, object]:
    return storage.create_watch(request.model_dump())


@app.post("/api/intelligence/thesis-watches/{watch_id}/run", response_model=JobRecord)
async def run_thesis_watch(
    watch_id: str,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    watch = storage.get_watch(watch_id)
    if watch is None:
        raise HTTPException(status_code=404, detail="Thesis watch not found")
    job = storage.create_job({"kind": "watchtower", "watch_id": watch_id, **watch["config"]})
    background_tasks.add_task(run_watchtower_job, job["id"], watch)
    return job


@app.get("/api/intelligence/alerts", response_model=list[AlertRecord])
def list_alerts(
    limit: int = Query(50, ge=1, le=100),
    status: str | None = Query(default=None),
) -> list[dict[str, object]]:
    return storage.list_alerts(limit=limit, status=status)


@app.patch("/api/intelligence/alerts/{alert_id}", response_model=AlertRecord)
def update_alert(alert_id: str, request: AlertStatusRequest) -> dict[str, object]:
    alert = storage.update_alert_status(alert_id, request.status)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@app.get("/api/intelligence/source-events", response_model=list[SourceEventRecord])
def list_source_events(limit: int = Query(50, ge=1, le=100)) -> list[dict[str, object]]:
    return storage.list_source_events(limit=limit)


@app.get("/api/intelligence/decisions", response_model=list[DecisionRecord])
def list_decisions(limit: int = Query(50, ge=1, le=100)) -> list[dict[str, object]]:
    return storage.list_decisions(limit=limit)


@app.post("/api/intelligence/decisions", response_model=DecisionRecord)
def create_decision(request: DecisionCreateRequest) -> dict[str, object]:
    return storage.create_decision(request.model_dump())


@app.patch("/api/intelligence/decisions/{decision_id}", response_model=DecisionRecord)
def update_decision(
    decision_id: str,
    request: DecisionUpdateRequest,
) -> dict[str, object]:
    decision = storage.update_decision(
        decision_id,
        request.model_dump(exclude_none=True),
    )
    if decision is None:
        raise HTTPException(status_code=404, detail="Decision not found")
    return decision


@app.get("/api/intelligence/jobs", response_model=list[JobRecord])
def list_jobs(limit: int = Query(25, ge=1, le=100)) -> list[dict[str, object]]:
    return storage.list_jobs(limit=limit)


@app.get("/api/intelligence/jobs/{job_id}", response_model=JobRecord)
def get_job(job_id: str) -> dict[str, object]:
    job = storage.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/api/intelligence/analyses", response_model=list[AnalysisRecord])
def list_analyses(limit: int = Query(25, ge=1, le=100)) -> list[dict[str, object]]:
    return storage.list_analyses(limit=limit)


@app.get("/api/intelligence/analyses/{analysis_id}", response_model=AnalysisRecord)
def get_analysis(analysis_id: str) -> dict[str, object]:
    analysis = storage.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


def latest_article_clusters() -> dict[str, object] | None:
    return storage.latest_analysis_by_kind("article_clusters")


def latest_rust_actions() -> dict[str, object] | None:
    return storage.latest_analysis_by_kind("rust_actions")


def latest_agentic_loop() -> dict[str, object] | None:
    return storage.latest_analysis_by_kind("agentic_loop")


def latest_network_ecosystem() -> dict[str, object] | None:
    return storage.latest_analysis_by_kind("network_ecosystem")


def _queue_chat_tools(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
) -> list[dict[str, object]]:
    if not request.auto_run_tools:
        return []

    prompt = _latest_chat_prompt(request)
    if not _prompt_requests_fresh_work(prompt):
        return []

    queued: list[dict[str, object]] = []
    if copilot_agent.wants_live_ingest(prompt):
        live_request = LiveIngestRequest(
            categories=["markets", "defense", "technology", "science", "government"],
            countries=["US", "CN", "GLOBAL"],
            keywords=[
                "procurement",
                "defense production",
                "supply chain",
                "robotics",
                "energy storage",
                "semiconductors",
                "contract award",
                "industrial AI",
            ],
            max_articles=40,
            live_scrape=True,
            notes="Queued by analyst copilot chat.",
        )
        job = storage.create_job(
            {"kind": "live_sources", "chat_requested": True, **live_request.model_dump()}
        )
        background_tasks.add_task(run_live_ingest_job, job["id"], live_request)
        queued.append(
            {
                "name": "queue_live_ingest",
                "status": "queued",
                "summary": "Queued live source ingest from chat.",
                "job_id": job["id"],
                "analysis_id": None,
                "payload": {"categories": live_request.categories},
            }
        )

    if copilot_agent.wants_startup_scout(prompt):
        scout_request = StartupScoutRequest(
            discovery_mode="undervalued",
            live_scrape=True,
            notes="Queued by analyst copilot chat.",
        )
        job = storage.create_job(
            {"kind": "startup_scout", "chat_requested": True, **scout_request.model_dump()}
        )
        background_tasks.add_task(run_startup_scout_job, job["id"], scout_request)
        queued.append(
            {
                "name": "queue_startup_scout",
                "status": "queued",
                "summary": "Queued startup scout from chat.",
                "job_id": job["id"],
                "analysis_id": None,
                "payload": {"discovery_mode": scout_request.discovery_mode},
            }
        )

    if copilot_agent.wants_watchtower(prompt):
        watch = storage.list_watches(limit=1)
        selected_watch = watch[0] if watch else storage.create_watch(ThesisWatchRequest().model_dump())
        job = storage.create_job(
            {
                "kind": "watchtower",
                "watch_id": selected_watch["id"],
                "chat_requested": True,
                **selected_watch["config"],
            }
        )
        background_tasks.add_task(run_watchtower_job, job["id"], selected_watch)
        queued.append(
            {
                "name": "queue_watchtower",
                "status": "queued",
                "summary": "Queued Watchtower run from chat.",
                "job_id": job["id"],
                "analysis_id": None,
                "payload": {"watch_id": selected_watch["id"]},
            }
        )

    return queued


def _latest_chat_prompt(request: ChatRequest) -> str:
    for message in reversed(request.messages):
        if message.role == "user":
            return message.content
    return ""


def _prompt_requests_fresh_work(prompt: str) -> bool:
    lowered = prompt.lower()
    action_terms = [
        "refresh",
        "run",
        "rerun",
        "update",
        "ingest",
        "scrape",
        "query",
        "scan",
        "kick off",
        "launch",
    ]
    return any(term in lowered for term in action_terms)


async def run_analysis_job(job_id: str, request: AnalysisRequest) -> None:
    try:
        await _run_agent_worker(agent.run, job_id, request)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "orchestrator",
            "failed",
            "Analysis failed.",
            {"error": str(exc)},
        )


async def run_startup_scout_job(job_id: str, request: StartupScoutRequest) -> None:
    try:
        await _run_agent_worker(startup_scout_agent.run, job_id, request)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "Startup Scout",
            "failed",
            "Startup scout failed.",
            {"error": str(exc)},
        )


async def run_live_ingest_job(job_id: str, request: LiveIngestRequest) -> None:
    try:
        await _run_agent_worker(live_ingest_agent.run, job_id, request)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "Live Ingest",
            "failed",
            "Live article ingestion failed.",
            {"error": str(exc)},
        )


async def run_article_cluster_job(job_id: str) -> None:
    try:
        await article_cluster_agent.run(job_id)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "Article Cluster Agent",
            "failed",
            "Article clustering failed.",
            {"error": str(exc)},
        )


async def run_rust_action_job(job_id: str) -> None:
    try:
        await rust_action_agent.run(job_id)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "Rust Action Agent",
            "failed",
            "Rust action generation failed.",
            {"error": str(exc)},
        )


async def run_agentic_loop_job(job_id: str, request: AgenticLoopRequest) -> None:
    try:
        await _run_agent_worker(agentic_loop_agent.run, job_id, request)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "Agentic Loop",
            "failed",
            "Agentic loop failed.",
            {"error": str(exc)},
        )


async def run_network_ecosystem_job(job_id: str, request: NetworkEcosystemRequest) -> None:
    try:
        await _run_agent_worker(network_ecosystem_agent.run, job_id, request)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "Network Ecosystem",
            "failed",
            "Network ecosystem run failed.",
            {"error": str(exc)},
        )


async def run_watchtower_job(job_id: str, watch: dict[str, object]) -> None:
    try:
        await _run_agent_worker(watchtower_agent.run, job_id, watch)
    except Exception as exc:
        storage.update_job(
            job_id,
            status="failed",
            progress={"stage": "failed", "percent": 100},
            error=str(exc),
        )
        storage.add_event(
            job_id,
            "Watchtower",
            "failed",
            "Passive thesis watch failed.",
            {"error": str(exc)},
        )


async def watchtower_scheduler_loop() -> None:
    await asyncio.sleep(2)
    while True:
        try:
            watchtower_scheduler_state["last_tick_at"] = storage_time()
            due_watches = storage.list_due_watches(
                interval_seconds=int(watchtower_scheduler_state["due_interval_seconds"]),
                limit=3,
            )
            for watch in due_watches:
                job = storage.create_job(
                    {
                        "kind": "watchtower",
                        "watch_id": watch["id"],
                        "autopilot": True,
                        **watch["config"],
                    }
                )
                watchtower_scheduler_state["last_job_id"] = job["id"]
                try:
                    await _run_agent_worker(watchtower_agent.run, job["id"], watch)
                    watchtower_scheduler_state["last_error"] = None
                except Exception as exc:
                    storage.update_job(
                        job["id"],
                        status="failed",
                        progress={"stage": "failed", "percent": 100},
                        error=str(exc),
                    )
                    storage.add_event(
                        job["id"],
                        "Watchtower Scheduler",
                        "failed",
                        "Autopilot watch failed.",
                        {"error": str(exc)},
                    )
                    watchtower_scheduler_state["last_error"] = str(exc)
        except Exception as exc:
            watchtower_scheduler_state["last_error"] = str(exc)
        await asyncio.sleep(int(watchtower_scheduler_state["poll_seconds"]))


async def live_ingest_scheduler_loop() -> None:
    await asyncio.sleep(4)
    while True:
        try:
            live_ingest_scheduler_state["last_tick_at"] = storage_time()
            request = LiveIngestRequest(
                categories=["markets", "defense", "technology", "science", "government"],
                countries=["US", "CN", "GLOBAL"],
                keywords=[
                    "procurement",
                    "defense production",
                    "supply chain",
                    "robotics",
                    "energy storage",
                    "semiconductors",
                    "contract award",
                    "industrial AI",
                ],
                max_articles=40,
                live_scrape=True,
                notes=(
                    "Autopilot source-feed intake for VC demand/supply decisions. "
                    "Prioritize official defense, government, technology, and science signals."
                ),
            )
            job = storage.create_job(
                {"kind": "live_sources", "autopilot": True, **request.model_dump()}
            )
            live_ingest_scheduler_state["last_job_id"] = job["id"]
            try:
                await _run_agent_worker(live_ingest_agent.run, job["id"], request)
                live_ingest_scheduler_state["last_error"] = None
            except Exception as exc:
                storage.update_job(
                    job["id"],
                    status="failed",
                    progress={"stage": "failed", "percent": 100},
                    error=str(exc),
                )
                storage.add_event(
                    job["id"],
                    "Live Ingest Scheduler",
                    "failed",
                    "Autopilot live ingest failed.",
                    {"error": str(exc)},
                )
                live_ingest_scheduler_state["last_error"] = str(exc)
        except Exception as exc:
            live_ingest_scheduler_state["last_error"] = str(exc)
        await asyncio.sleep(int(live_ingest_scheduler_state["interval_seconds"]))


async def article_cluster_scheduler_loop() -> None:
    await asyncio.sleep(10)
    while True:
        try:
            article_cluster_scheduler_state["last_tick_at"] = storage_time()
            job = storage.create_job({"kind": "article_clusters", "autopilot": True})
            article_cluster_scheduler_state["last_job_id"] = job["id"]
            try:
                await article_cluster_agent.run(job["id"])
                article_cluster_scheduler_state["last_error"] = None
            except Exception as exc:
                storage.update_job(
                    job["id"],
                    status="failed",
                    progress={"stage": "failed", "percent": 100},
                    error=str(exc),
                )
                storage.add_event(
                    job["id"],
                    "Article Cluster Scheduler",
                    "failed",
                    "Autopilot article clustering failed.",
                    {"error": str(exc)},
                )
                article_cluster_scheduler_state["last_error"] = str(exc)
        except Exception as exc:
            article_cluster_scheduler_state["last_error"] = str(exc)
        await asyncio.sleep(int(article_cluster_scheduler_state["interval_seconds"]))


async def rust_action_scheduler_loop() -> None:
    await asyncio.sleep(18)
    while True:
        try:
            rust_action_scheduler_state["last_tick_at"] = storage_time()
            job = storage.create_job(
                {"kind": "rust_actions", "autopilot": True, "runtime": "rust"}
            )
            rust_action_scheduler_state["last_job_id"] = job["id"]
            try:
                await rust_action_agent.run(job["id"])
                rust_action_scheduler_state["last_error"] = None
            except Exception as exc:
                storage.update_job(
                    job["id"],
                    status="failed",
                    progress={"stage": "failed", "percent": 100},
                    error=str(exc),
                )
                storage.add_event(
                    job["id"],
                    "Rust Action Scheduler",
                    "failed",
                    "Autopilot Rust action agent failed.",
                    {"error": str(exc)},
                )
                rust_action_scheduler_state["last_error"] = str(exc)
        except Exception as exc:
            rust_action_scheduler_state["last_error"] = str(exc)
        await asyncio.sleep(int(rust_action_scheduler_state["interval_seconds"]))


async def agentic_loop_scheduler_loop() -> None:
    await asyncio.sleep(28)
    while True:
        try:
            if _has_active_job("agentic_loop"):
                agentic_loop_scheduler_state["last_error"] = "Waiting for active agentic loop job."
            else:
                agentic_loop_scheduler_state["last_tick_at"] = storage_time()
                request = AgenticLoopRequest(
                    max_branches=int(os.getenv("AGENTIC_LOOP_MAX_BRANCHES", "6")),
                    max_articles=int(os.getenv("AGENTIC_LOOP_MAX_ARTICLES", "12")),
                    notes=(
                        "Autopilot feedback loop: branch from current people, organizations, "
                        "clusters, and actions into new BrightData searches."
                    ),
                )
                job = storage.create_job(
                    {"kind": "agentic_loop", "autopilot": True, **request.model_dump()}
                )
                agentic_loop_scheduler_state["last_job_id"] = job["id"]
                try:
                    await _run_agent_worker(agentic_loop_agent.run, job["id"], request)
                    agentic_loop_scheduler_state["last_error"] = None
                except Exception as exc:
                    storage.update_job(
                        job["id"],
                        status="failed",
                        progress={"stage": "failed", "percent": 100},
                        error=str(exc),
                    )
                    storage.add_event(
                        job["id"],
                        "Agentic Loop Scheduler",
                        "failed",
                        "Autopilot agentic loop failed.",
                        {"error": str(exc)},
                    )
                    agentic_loop_scheduler_state["last_error"] = str(exc)
        except Exception as exc:
            agentic_loop_scheduler_state["last_error"] = str(exc)
        await asyncio.sleep(int(agentic_loop_scheduler_state["interval_seconds"]))


async def network_ecosystem_scheduler_loop() -> None:
    await asyncio.sleep(45)
    while True:
        sleep_seconds = int(network_ecosystem_scheduler_state["interval_seconds"])
        try:
            if _has_active_job("network_ecosystem"):
                network_ecosystem_scheduler_state["last_tick_at"] = storage_time()
                network_ecosystem_scheduler_state["last_error"] = None
                sleep_seconds = min(60, sleep_seconds)
            else:
                network_ecosystem_scheduler_state["last_tick_at"] = storage_time()
                record = storage.get_app_config(
                    "network_ecosystem",
                    default_network_ecosystem_config(),
                )
                config = record.get("config", {})
                request = NetworkEcosystemRequest(**config)
                job = storage.create_job(
                    {"kind": "network_ecosystem", "autopilot": True, **request.model_dump()}
                )
                network_ecosystem_scheduler_state["last_job_id"] = job["id"]
                try:
                    await _run_agent_worker(network_ecosystem_agent.run, job["id"], request)
                    network_ecosystem_scheduler_state["last_error"] = None
                except Exception as exc:
                    storage.update_job(
                        job["id"],
                        status="failed",
                        progress={"stage": "failed", "percent": 100},
                        error=str(exc),
                    )
                    storage.add_event(
                        job["id"],
                        "Network Ecosystem Scheduler",
                        "failed",
                        "Autopilot network ecosystem run failed.",
                        {"error": str(exc)},
                    )
                    network_ecosystem_scheduler_state["last_error"] = str(exc)
        except Exception as exc:
            network_ecosystem_scheduler_state["last_error"] = str(exc)
        await asyncio.sleep(sleep_seconds)


def _has_active_job(kind: str) -> bool:
    return any(
        job.get("status") in {"queued", "running"} and job.get("request", {}).get("kind") == kind
        for job in storage.list_jobs(limit=50)
    )


async def _run_agent_worker(coroutine_factory, *args):
    return await asyncio.to_thread(_run_coroutine_worker, coroutine_factory, *args)


def _run_coroutine_worker(coroutine_factory, *args):
    return asyncio.run(coroutine_factory(*args))


def storage_time() -> str:
    from backend.app.storage import iso_now

    return iso_now()
