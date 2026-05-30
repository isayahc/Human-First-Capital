from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceMix(BaseModel):
    news: bool = True
    public_military: bool = True
    city_contracts: bool = True
    federal_contracts: bool = True


class AnalysisRequest(BaseModel):
    sectors: list[str] = Field(
        default_factory=lambda: [
            "defense logistics",
            "dual-use energy storage",
            "critical minerals",
        ]
    )
    geographies: list[str] = Field(default_factory=lambda: ["United States"])
    keywords: list[str] = Field(
        default_factory=lambda: [
            "procurement",
            "munitions",
            "grid resilience",
            "battery supply chain",
        ]
    )
    horizon: Literal["30d", "90d", "12m"] = "90d"
    live_scrape: bool = True
    source_mix: SourceMix = Field(default_factory=SourceMix)
    notes: str | None = None


class StartupScoutRequest(BaseModel):
    thesis: str = (
        "Find startups from TechCrunch and Y Combinator that can plausibly "
        "produce venture-scale returns in supply chain, procurement, defense, "
        "robotics, industrial AI, and government funding workflows."
    )
    sources: list[str] = Field(default_factory=lambda: ["TechCrunch", "Y Combinator"])
    themes: list[str] = Field(
        default_factory=lambda: [
            "AI procurement",
            "defense technology",
            "robotics",
            "industrial supply chain",
            "government funding",
        ]
    )
    stage_focus: Literal["seed", "series_a", "growth", "any"] = "any"
    discovery_mode: Literal["undervalued", "balanced", "momentum"] = "undervalued"
    max_targets: int = Field(default=12, ge=3, le=30)
    live_scrape: bool = True
    notes: str | None = None


class ThesisWatchRequest(BaseModel):
    name: str = "Defense Autonomy And Industrial AI Watch"
    thesis: str = (
        "Passively watch for underpriced startups, founders, buyers, policy shifts, "
        "and procurement signals in defense autonomy, industrial AI, procurement, "
        "robotics, energy resilience, and supply-chain infrastructure."
    )
    themes: list[str] = Field(
        default_factory=lambda: [
            "defense autonomy",
            "AI procurement",
            "industrial supply chain",
            "robotics",
            "energy storage",
        ]
    )
    geographies: list[str] = Field(default_factory=lambda: ["United States"])
    policy_states: list[str] = Field(
        default_factory=lambda: [
            "California",
            "Texas",
            "Colorado",
            "New York",
            "Massachusetts",
            "Virginia",
            "Georgia",
        ]
    )
    discovery_mode: Literal["undervalued", "balanced", "momentum"] = "undervalued"
    cadence: Literal["daily", "weekly", "manual"] = "daily"
    alert_threshold: int = Field(default=70, ge=0, le=100)
    active: bool = True
    live_scrape: bool = True
    notes: str | None = None


class ThesisWatchRecord(BaseModel):
    id: str
    created_at: datetime
    updated_at: datetime
    name: str
    active: bool
    cadence: str
    config: dict[str, Any]
    last_run_at: datetime | None = None
    last_analysis_id: str | None = None


class AlertRecord(BaseModel):
    id: str
    watch_id: str | None = None
    analysis_id: str | None = None
    created_at: datetime
    updated_at: datetime
    severity: Literal["critical", "high", "medium", "low"]
    status: Literal["open", "snoozed", "done"]
    category: str
    entity_name: str
    title: str
    summary: str
    why: str
    score: int
    fingerprint: str
    evidence: list[str] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)


class AlertStatusRequest(BaseModel):
    status: Literal["open", "snoozed", "done"]


class SourceEventRecord(BaseModel):
    id: str
    watch_id: str | None = None
    analysis_id: str | None = None
    created_at: datetime
    occurred_at: datetime
    event_type: str
    source: str
    source_url: str | None = None
    title: str
    summary: str
    score: int
    fingerprint: str
    entities: list[dict[str, Any]] = Field(default_factory=list)
    relationships: list[dict[str, Any]] = Field(default_factory=list)
    interpretation: dict[str, Any] = Field(default_factory=dict)
    evidence: list[str] = Field(default_factory=list)


class DecisionCreateRequest(BaseModel):
    entity_name: str
    entity_type: str = "company"
    status: Literal["reach_out", "investigating", "watching", "passed", "invested"] = "investigating"
    conviction: int = Field(default=70, ge=0, le=100)
    recommendation: str
    thesis: str
    rationale: str
    next_action: str
    note: str | None = None
    evidence: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    people: list[dict[str, Any]] = Field(default_factory=list)
    source: dict[str, Any] = Field(default_factory=dict)
    analysis_id: str | None = None
    alert_id: str | None = None


class DecisionUpdateRequest(BaseModel):
    status: Literal["reach_out", "investigating", "watching", "passed", "invested"] | None = None
    conviction: int | None = Field(default=None, ge=0, le=100)
    recommendation: str = ""
    thesis: str = ""
    rationale: str = ""
    next_action: str = ""
    note: str | None = None
    evidence: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    people: list[dict[str, Any]] = Field(default_factory=list)
    source: dict[str, Any] = Field(default_factory=dict)
    analysis_id: str | None = None
    alert_id: str | None = None


class DecisionVersionRecord(BaseModel):
    id: int
    decision_id: str
    version_number: int
    created_at: datetime
    status: str
    conviction: int
    recommendation: str
    thesis: str
    rationale: str
    next_action: str
    note: str | None = None
    evidence: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    people: list[dict[str, Any]] = Field(default_factory=list)
    source: dict[str, Any] = Field(default_factory=dict)


class DecisionRecord(BaseModel):
    id: str
    entity_name: str
    entity_type: str
    status: str
    conviction: int
    created_at: datetime
    updated_at: datetime
    current_version: int
    latest_analysis_id: str | None = None
    latest_alert_id: str | None = None
    versions: list[DecisionVersionRecord] = Field(default_factory=list)


class LiveIngestRequest(BaseModel):
    categories: list[
        Literal["markets", "defense", "technology", "science", "government"]
    ] = Field(
        default_factory=lambda: ["markets", "defense", "technology", "science"]
    )
    countries: list[str] = Field(default_factory=lambda: ["US", "CN", "GLOBAL"])
    keywords: list[str] = Field(
        default_factory=lambda: [
            "procurement",
            "defense production",
            "supply chain",
            "robotics",
            "energy storage",
            "semiconductors",
        ]
    )
    max_articles: int = Field(default=40, ge=5, le=100)
    live_scrape: bool = True
    notes: str | None = None


class AgenticLoopRequest(BaseModel):
    categories: list[
        Literal["markets", "defense", "technology", "science", "government"]
    ] = Field(
        default_factory=lambda: ["markets", "defense", "technology", "science", "government"]
    )
    countries: list[str] = Field(default_factory=lambda: ["US", "CN", "GLOBAL"])
    max_branches: int = Field(default=6, ge=1, le=20)
    max_articles: int = Field(default=12, ge=0, le=60)
    notes: str | None = None


class NetworkEcosystemRequest(BaseModel):
    profile_query: str = "isayahc"
    linkedin_url: str | None = None
    github_url: str | None = None
    github_username: str | None = None
    github_urls: list[str] = Field(default_factory=list)
    connections_csv: str | None = None
    goals: list[str] = Field(
        default_factory=lambda: [
            "understand network position",
            "design high-leverage events",
            "find compatible sponsors",
            "identify warm paths",
        ]
    )
    location: str = "New York City"
    event_budget: Literal["scrappy", "moderate", "premium"] = "scrappy"
    max_connections: int = Field(default=250, ge=0, le=3000)
    max_github_repos: int = Field(default=6, ge=0, le=20)
    max_hackathon_projects: int = Field(default=18, ge=0, le=60)
    max_people_profile_searches: int = Field(default=28, ge=0, le=120)
    live_enrichment: bool = True
    event_source_urls: list[str] = Field(default_factory=list)
    event_search_terms: list[str] = Field(
        default_factory=lambda: [
            'site:lu.ma "AI" upcoming "Hosted By"',
            'site:luma.com "AI" upcoming "Hosted By"',
            'site:lu.ma "AI" "Past Event" "Hosted By"',
            'site:cerebralvalley.ai/e "AI" "Upcoming"',
        ]
    )
    github_search_terms: list[str] = Field(default_factory=list)
    hackathon_project_urls: list[str] = Field(default_factory=list)
    hackathon_search_terms: list[str] = Field(
        default_factory=lambda: [
            'site:devpost.com/software AI hackathon github youtube',
            'site:devpost.com/software "Built With" "Try it out" "github.com"',
            'site:devpost.com/hackathons AI hackathon "prizes"',
            'site:lablab.ai/ai-hackathons "Github" "Demo" AI',
            'site:lablab.ai/ai-hackathons "Upcoming AI Hackathons"',
            'site:lablab.ai/apps "Github" "Demo"',
            'site:lablab.ai/u/ "GitHub:" "Demo video:"',
        ]
    )
    notes: str | None = None


class NetworkEcosystemConfig(NetworkEcosystemRequest):
    """Saved UI settings for the network ecosystem workspace."""


class AppConfigRecord(BaseModel):
    key: str
    created_at: datetime
    updated_at: datetime
    config: dict[str, Any]


class CanvasEntityVersionRecord(BaseModel):
    id: str
    canvas_id: str
    version_number: int
    created_at: datetime
    analysis_id: str | None = None
    job_id: str | None = None
    kind: str
    entity_count: int
    edge_count: int
    checksum: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    entities: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)


class EntityFeedbackRequest(BaseModel):
    canvas_id: str = "network_ecosystem"
    entity_id: str
    entity_type: str
    entity_label: str
    sentiment: Literal["up", "down", "neutral"] = "neutral"
    note: str = ""
    analysis_id: str | None = None
    source: dict[str, Any] = Field(default_factory=dict)


class EntityFeedbackRecord(BaseModel):
    id: str
    canvas_id: str
    entity_id: str
    entity_type: str
    entity_label: str
    sentiment: Literal["up", "down", "neutral"]
    note: str = ""
    created_at: datetime
    updated_at: datetime
    analysis_id: str | None = None
    source: dict[str, Any] = Field(default_factory=dict)


class EventRecord(BaseModel):
    id: int
    job_id: str
    timestamp: datetime
    agent: str
    event_type: str
    message: str
    payload: dict[str, Any] | None = None


class JobRecord(BaseModel):
    id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    created_at: datetime
    updated_at: datetime
    request: dict[str, Any]
    progress: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    analysis_id: str | None = None
    events: list[EventRecord] = Field(default_factory=list)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list)
    auto_run_tools: bool = True
    sandbox_hint: str | None = None


class ChatToolCall(BaseModel):
    name: str
    status: Literal["used", "queued", "skipped", "failed"] = "used"
    summary: str
    job_id: str | None = None
    analysis_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class SandboxDashboardWidget(BaseModel):
    id: str
    type: Literal[
        "metric_grid",
        "bar_chart",
        "table",
        "source_feed",
        "decision_list",
        "timeline",
        "relationship_map",
    ]
    title: str
    description: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class SandboxDashboardSpec(BaseModel):
    id: str
    title: str
    summary: str
    generated_at: datetime
    version: int = 1
    artifact_kind: Literal["html"] = "html"
    artifact_code: str = ""
    codegen_status: Literal["generated", "not_configured", "failed"] = "not_configured"
    codegen_model: str | None = None
    codegen_error: str | None = None
    widgets: list[SandboxDashboardWidget] = Field(default_factory=list)


class ChatResponse(BaseModel):
    message: str
    tool_calls: list[ChatToolCall] = Field(default_factory=list)
    dashboard: SandboxDashboardSpec
    suggested_prompts: list[str] = Field(default_factory=list)


class AnalysisRecord(BaseModel):
    id: str
    job_id: str
    created_at: datetime
    title: str
    summary: str
    request: dict[str, Any]
    data: dict[str, Any]
