export type Horizon = "30d" | "90d" | "12m";
export type JobStatus = "queued" | "running" | "succeeded" | "failed";
export type SupplySourceType =
  | "news"
  | "public_military"
  | "city_contracts"
  | "federal_contracts";
export type SourceType =
  | SupplySourceType
  | "techcrunch"
  | "yc";
export type SignalType = "demand" | "supply" | "risk" | "procurement";

export type AnalysisRequest = {
  sectors: string[];
  geographies: string[];
  keywords: string[];
  horizon: Horizon;
  live_scrape: boolean;
  source_mix: Record<SupplySourceType, boolean>;
  notes?: string | null;
};

export type StartupScoutRequest = {
  thesis: string;
  sources: string[];
  themes: string[];
  stage_focus: "seed" | "series_a" | "growth" | "any";
  discovery_mode: "undervalued" | "balanced" | "momentum";
  max_targets: number;
  live_scrape: boolean;
  notes?: string | null;
};

export type ThesisWatchRequest = {
  name: string;
  thesis: string;
  themes: string[];
  geographies: string[];
  policy_states: string[];
  discovery_mode: "undervalued" | "balanced" | "momentum";
  cadence: "daily" | "weekly" | "manual";
  alert_threshold: number;
  active: boolean;
  live_scrape: boolean;
  notes?: string | null;
};

export type LiveIngestRequest = {
  categories: Array<"markets" | "defense" | "technology" | "science" | "government">;
  countries?: string[];
  keywords: string[];
  max_articles: number;
  live_scrape: boolean;
  notes?: string | null;
};

export type AgenticLoopRequest = {
  categories: Array<"markets" | "defense" | "technology" | "science" | "government">;
  countries: string[];
  max_branches: number;
  max_articles: number;
  notes?: string | null;
};

export type NetworkEcosystemRequest = {
  profile_query: string;
  linkedin_url?: string | null;
  github_url?: string | null;
  github_username?: string | null;
  github_urls?: string[];
  connections_csv?: string | null;
  goals: string[];
  location: string;
  event_budget: "scrappy" | "moderate" | "premium";
  max_connections: number;
  max_github_repos?: number;
  max_hackathon_projects?: number;
  live_enrichment: boolean;
  event_source_urls?: string[];
  event_search_terms?: string[];
  github_search_terms?: string[];
  hackathon_project_urls?: string[];
  hackathon_search_terms?: string[];
  notes?: string | null;
};

export type NetworkEcosystemConfig = NetworkEcosystemRequest;

export type AppConfigRecord<TConfig = Record<string, unknown>> = {
  key: string;
  created_at: string;
  updated_at: string;
  config: TConfig;
};

export type AgentEvent = {
  id: number;
  job_id: string;
  timestamp: string;
  agent: string;
  event_type: string;
  message: string;
  payload?: Record<string, unknown> | null;
};

export type JobRecord = {
  id: string;
  status: JobStatus;
  created_at: string;
  updated_at: string;
  request: Record<string, unknown>;
  progress: {
    stage?: string;
    percent?: number;
    agent?: string;
  };
  error?: string | null;
  analysis_id?: string | null;
  events: AgentEvent[];
};

export type ThesisWatchRecord = {
  id: string;
  created_at: string;
  updated_at: string;
  name: string;
  active: boolean;
  cadence: string;
  config: ThesisWatchRequest;
  last_run_at?: string | null;
  last_analysis_id?: string | null;
};

export type AlertRecord = {
  id: string;
  watch_id?: string | null;
  analysis_id?: string | null;
  created_at: string;
  updated_at: string;
  severity: "critical" | "high" | "medium" | "low";
  status: "open" | "snoozed" | "done";
  category: string;
  entity_name: string;
  title: string;
  summary: string;
  why: string;
  score: number;
  fingerprint: string;
  evidence: string[];
  payload: Record<string, unknown>;
};

export type SignalRecord = {
  id: string;
  source_type: SourceType;
  title: string;
  source: string;
  url: string;
  published_at: string;
  geography: string;
  source_country?: string;
  source_country_code?: string;
  source_language?: string;
  translation_status?: string;
  entity: string;
  sector: string;
  signal_type: SignalType;
  impact_score: number;
  confidence: number;
  summary: string;
  evidence: string[];
};

export type SectorScore = {
  sector: string;
  demand: number;
  supply_constraint: number;
  opportunity: number;
  signal_count: number;
};

export type ContractRecord = {
  buyer: string;
  agency: string;
  title: string;
  value_band: string;
  status: string;
  due_date: string;
  place: string;
  related_sector: string;
  source_url: string;
  impact_score: number;
};

export type CompanyExposure = {
  name: string;
  role: string;
  demand_score: number;
  supply_risk: number;
  mentions: number;
  rationale: string;
};

export type Recommendation = {
  priority: "high" | "medium" | "low";
  action: string;
  why: string;
};

export type StartupTarget = {
  id: string;
  name: string;
  category: string;
  source: string;
  url: string;
  stage: string;
  location: string;
  funding_signal: string;
  traction_signal: string;
  discovery_signal: string;
  undervalued_reason: string;
  why_now: string;
  return_thesis: string;
  diligence_question: string;
  evidence: string[];
  vc_return_score: number;
  market_score: number;
  traction_score: number;
  timing_score: number;
  risk_score: number;
  pricing_gap_score: number;
  discovery_score: number;
  momentum_score: number;
  funding_maturity: string;
  people: PersonToMessage[];
};

export type PolicySignal = {
  id: string;
  state: string;
  policy_area: string;
  title: string;
  source: string;
  source_url: string;
  status: string;
  effective_date: string;
  posture: "tailwind" | "headwind" | "mixed";
  impact_score: number;
  confidence: number;
  affected_categories: string[];
  summary: string;
  opportunity: string;
  risk: string;
  evidence: string[];
};

export type PolicyImpact = {
  id: string;
  company: string;
  company_id: string;
  policy_id: string;
  policy_title: string;
  state: string;
  posture: "tailwind" | "headwind" | "mixed";
  score: number;
  summary: string;
};

export type GraphNode = {
  id: string;
  type: "company" | "person" | "buyer" | "policy" | "event";
  label: string;
  subtitle: string;
  score: number;
  url: string;
};

export type GraphEdge = {
  id: string;
  from: string;
  to: string;
  label: string;
  strength: number;
};

export type PersonToMessage = {
  id: string;
  name: string;
  role: string;
  company: string;
  company_category: string;
  linkedin_url: string;
  source_note: string;
  message_angle: string;
  priority: "high" | "medium" | "low";
  outreach_score: number;
  organization?: string;
  gravity_score?: number;
  what_they_do?: string;
  why_gravity?: string;
  underpriced_angle?: string;
  next_action?: string;
  relies_on?: Array<{
    id?: string;
    name: string;
    type: string;
    relationship: string;
    strength: number;
    why?: string;
  }>;
  evidence?: string[];
  source_event_ids?: string[];
  risk?: string;
};

export type ArticleRecord = {
  id: string;
  title: string;
  original_title?: string;
  source: string;
  source_id?: string;
  source_country?: string;
  source_country_code?: string;
  source_language?: string;
  translation_status?: string;
  translated_from?: string;
  translator?: string;
  category: string;
  url: string;
  published_at: string;
  summary: string;
  original_summary?: string;
  signal_type: "demand" | "supply" | "risk" | "procurement" | "technology";
  entities: string[];
  people?: Array<{
    name: string;
    role: string;
    organization: string;
    reason_mentioned: string;
    gravity_signal: string;
  }>;
  why_it_matters: string;
  evidence: string[];
  impact_score: number;
  confidence: number;
};

export type ArticleClusterRecord = {
  id: string;
  label: string;
  summary: string;
  score: number;
  article_count: number;
  people_count: number;
  article_ids: string[];
  people: Array<{
    id: string;
    name: string;
    role: string;
    organization: string;
    gravity: number;
    article_ids: string[];
    why: string;
  }>;
  sources: string[];
  keywords: string[];
  evidence: Array<{
    article_id: string;
    title: string;
    source: string;
    url: string;
    score: number;
    summary: string;
  }>;
  updated_at: string;
};

export type ArticleClusterSchedulerState = {
  enabled: boolean;
  interval_seconds: number;
  last_tick_at?: string | null;
  last_job_id?: string | null;
  last_error?: string | null;
};

export type RustActionRecord = {
  id: string;
  action_type: "reach_out" | "investigate_person" | "investigate_cluster" | "watch_cluster" | "refresh_acquisition";
  priority: "high" | "medium" | "low";
  target_type: "person" | "cluster" | "system";
  target_name: string;
  score: number;
  rationale: string;
  next_action: string;
  evidence: Array<{
    title: string;
    source: string;
    url: string;
    score: number;
    summary: string;
  }>;
  related_people: Array<{
    id: string;
    name: string;
    role: string;
    organization: string;
    gravity: number;
  }>;
  source_analysis_ids: string[];
  cluster_id?: string | null;
};

export type SchedulerState = {
  enabled: boolean;
  interval_seconds: number;
  last_tick_at?: string | null;
  last_job_id?: string | null;
  last_error?: string | null;
};

export type SourceEventRecord = {
  id: string;
  watch_id?: string | null;
  analysis_id?: string | null;
  created_at: string;
  occurred_at: string;
  event_type: string;
  source: string;
  source_url?: string | null;
  title: string;
  summary: string;
  score: number;
  fingerprint: string;
  entities: Array<{
    id: string;
    type: string;
    name: string;
    role?: string;
  }>;
  relationships: Array<{
    from_id: string;
    to_id: string;
    type: string;
    label: string;
    strength: number;
  }>;
  interpretation: {
    decision_relevance?: string;
    why_vc_cares?: string;
    next_question?: string;
    confidence?: number;
    source_country?: string;
    source_country_code?: string;
    source_language?: string;
    translation_status?: string;
    translated_from?: string;
    translator?: string;
    original_title?: string;
    original_summary?: string;
  };
  evidence: string[];
};

export type PeopleIndexRecord = {
  id: string;
  name: string;
  role: string;
  organization: string;
  gravity: number;
  why: string;
  next_action: string;
  source_count: number;
  article_ids: string[];
  evidence: string[];
};

export type DecisionBrief = {
  id: string;
  analysis_id: string;
  alert_id?: string | null;
  entity_name: string;
  entity_type: string;
  decision: "reach_out" | "investigating" | "watching" | "passed" | "invested";
  conviction: number;
  recommendation: string;
  thesis: string;
  rationale: string;
  next_action: string;
  evidence: string[];
  risks: string[];
  people: PersonToMessage[];
  source: Record<string, unknown>;
};

export type DecisionVersionRecord = {
  id: number;
  decision_id: string;
  version_number: number;
  created_at: string;
  status: string;
  conviction: number;
  recommendation: string;
  thesis: string;
  rationale: string;
  next_action: string;
  note?: string | null;
  evidence: string[];
  risks: string[];
  people: PersonToMessage[];
  source: Record<string, unknown>;
};

export type DecisionRecord = {
  id: string;
  entity_name: string;
  entity_type: string;
  status: string;
  conviction: number;
  created_at: string;
  updated_at: string;
  current_version: number;
  latest_analysis_id?: string | null;
  latest_alert_id?: string | null;
  versions: DecisionVersionRecord[];
};

export type DecisionCreateRequest = {
  entity_name: string;
  entity_type: string;
  status: DecisionBrief["decision"];
  conviction: number;
  recommendation: string;
  thesis: string;
  rationale: string;
  next_action: string;
  note?: string | null;
  evidence: string[];
  risks: string[];
  people: PersonToMessage[];
  source: Record<string, unknown>;
  analysis_id?: string | null;
  alert_id?: string | null;
};

export type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

export type ChatToolCall = {
  name: string;
  status: "used" | "queued" | "skipped" | "failed";
  summary: string;
  job_id?: string | null;
  analysis_id?: string | null;
  payload: Record<string, unknown>;
};

export type SandboxDashboardWidget = {
  id: string;
  type:
    | "metric_grid"
    | "bar_chart"
    | "table"
    | "source_feed"
    | "decision_list"
    | "timeline"
    | "relationship_map";
  title: string;
  description?: string | null;
  data: Record<string, unknown>;
};

export type SandboxDashboardSpec = {
  id: string;
  title: string;
  summary: string;
  generated_at: string;
  version: number;
  artifact_kind: "html";
  artifact_code: string;
  codegen_status: "generated" | "not_configured" | "failed";
  codegen_model?: string | null;
  codegen_error?: string | null;
  widgets: SandboxDashboardWidget[];
};

export type ChatRequest = {
  messages: ChatMessage[];
  auto_run_tools?: boolean;
  sandbox_hint?: string | null;
};

export type ChatResponse = {
  message: string;
  tool_calls: ChatToolCall[];
  dashboard: SandboxDashboardSpec;
  suggested_prompts: string[];
};

export type SourceCatalogEntry = {
  id: string;
  name: string;
  category: string;
  url: string;
  feed_url: string;
  search_query: string;
  why: string;
  country_code?: string;
  country_name?: string;
  language?: string;
  translation_required?: boolean;
};

export type AnalysisData = {
  kind?:
    | "supply_demand"
    | "startup_scout"
    | "live_sources"
    | "watchtower"
    | "article_clusters"
    | "rust_actions"
    | "agentic_loop"
    | "network_ecosystem";
  mode:
    | "live"
    | "demo"
    | "brightdata_seeded"
    | "live_feeds"
    | "source_catalog_seeded"
    | "passive_seeded"
    | "scheduled"
    | "action_agent"
    | "branching_research"
    | "linkedin_public_network";
  generated_at: string;
  executive_summary: string;
  kpis: {
    demand_index: number;
    supply_constraint_index: number;
    procurement_velocity: number;
    risk_score: number;
    confidence: number;
    signal_count: number;
  };
  thesis: string[];
  sector_scores: SectorScore[];
  signals: SignalRecord[];
  contracts: ContractRecord[];
  companies: CompanyExposure[];
  recommended_actions: Recommendation[];
  startup_targets?: StartupTarget[];
  people_to_message?: PersonToMessage[];
  articles?: ArticleRecord[];
  source_catalog?: SourceCatalogEntry[];
  alerts?: AlertRecord[];
  stored_alerts?: AlertRecord[];
  source_feed?: SourceEventRecord[];
  source_events?: SourceEventRecord[];
  stored_source_events?: SourceEventRecord[];
  decision_briefs?: DecisionBrief[];
  people_intelligence?: PersonToMessage[];
  policy_signals?: PolicySignal[];
  policy_impacts?: PolicyImpact[];
  clusters?: ArticleClusterRecord[];
  cluster_edges?: Array<{
    cluster_id: string;
    article_id: string;
    strength: number;
    matched_terms: string[];
  }>;
  people_rankings?: Array<Record<string, unknown>>;
  articles_clustered?: number;
  people_seen?: number;
  actions?: RustActionRecord[];
  people_actions?: RustActionRecord[];
  cluster_actions?: RustActionRecord[];
  frontier?: Record<string, unknown>;
  branch_queries?: Array<Record<string, unknown>>;
  metrics?: Record<string, unknown>;
  entity_graph?: {
    nodes: GraphNode[];
    edges: GraphEdge[];
  };
  user_profile?: Record<string, unknown>;
  network_inputs?: Record<string, unknown>;
  network_clusters?: Array<Record<string, unknown>>;
  event_sources?: Array<Record<string, unknown>>;
  event_organizers?: Array<Record<string, unknown>>;
  action_plays?: Array<Record<string, unknown>>;
  people?: Array<Record<string, unknown>>;
  organizations?: Array<Record<string, unknown>>;
  event_concepts?: Array<Record<string, unknown>>;
  sponsor_hypotheses?: Array<Record<string, unknown>>;
  warm_paths?: Array<Record<string, unknown>>;
  ecosystem_graph?: {
    nodes: Array<Record<string, unknown>>;
    edges: Array<Record<string, unknown>>;
  };
  stored_decisions?: Array<Record<string, unknown>>;
  canvas_entities_version?: Record<string, unknown>;
};

export type AnalysisRecord = {
  id: string;
  job_id: string;
  created_at: string;
  title: string;
  summary: string;
  request: Record<string, unknown>;
  data: AnalysisData;
};

export type CanvasEntityVersionRecord = {
  id: string;
  canvas_id: string;
  version_number: number;
  created_at: string;
  analysis_id?: string | null;
  job_id?: string | null;
  kind: string;
  entity_count: number;
  edge_count: number;
  checksum: string;
  metadata: Record<string, unknown>;
  entities: Array<Record<string, unknown>>;
  edges: Array<Record<string, unknown>>;
};

export type EntityFeedbackSentiment = "up" | "down" | "neutral";

export type EntityFeedbackRequest = {
  canvas_id?: string;
  entity_id: string;
  entity_type: string;
  entity_label: string;
  sentiment: EntityFeedbackSentiment;
  note?: string;
  analysis_id?: string | null;
  source?: Record<string, unknown>;
};

export type EntityFeedbackRecord = {
  id: string;
  canvas_id: string;
  entity_id: string;
  entity_type: string;
  entity_label: string;
  sentiment: EntityFeedbackSentiment;
  note: string;
  created_at: string;
  updated_at: string;
  analysis_id?: string | null;
  source: Record<string, unknown>;
};

export type DashboardPayload = {
  latest_analysis: AnalysisRecord | null;
  jobs: JobRecord[];
  analyses: AnalysisRecord[];
  watches: ThesisWatchRecord[];
  alerts: AlertRecord[];
  source_events: SourceEventRecord[];
  people_index?: PeopleIndexRecord[];
  decisions: DecisionRecord[];
  scheduler: {
    enabled: boolean;
    poll_seconds: number;
    due_interval_seconds: number;
    last_tick_at?: string | null;
    last_job_id?: string | null;
    last_error?: string | null;
  };
  live_ingest_scheduler?: {
    enabled: boolean;
    interval_seconds: number;
    last_tick_at?: string | null;
    last_job_id?: string | null;
    last_error?: string | null;
  };
  article_cluster_scheduler?: ArticleClusterSchedulerState;
  article_clusters?: AnalysisRecord | null;
  rust_action_scheduler?: SchedulerState;
  latest_actions?: AnalysisRecord | null;
  agentic_loop_scheduler?: SchedulerState;
  network_ecosystem_scheduler?: SchedulerState;
  latest_agentic_loop?: AnalysisRecord | null;
  latest_network_ecosystem?: AnalysisRecord | null;
  latest_canvas_entities?: CanvasEntityVersionRecord | null;
  canvas_entity_versions?: CanvasEntityVersionRecord[];
  entity_feedback?: EntityFeedbackRecord[];
  app_config?: {
    network_ecosystem?: AppConfigRecord<NetworkEcosystemConfig>;
  };
  acquisition?: {
    live_ingest?: SchedulerState;
    article_cluster?: SchedulerState;
    watchtower?: Record<string, unknown>;
    rust_action?: SchedulerState;
    agentic_loop?: SchedulerState;
    network_ecosystem?: SchedulerState;
  };
};

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...(init?.headers ?? {})
    },
    cache: "no-store"
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed with ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export function getDashboard() {
  return apiFetch<DashboardPayload>("/api/intelligence/dashboard");
}

export function getNetworkEcosystemDashboard() {
  return apiFetch<DashboardPayload>("/api/network/ecosystem/dashboard");
}

export function getLatestNetworkCanvasEntities(includePayload = true) {
  const query = includePayload ? "?include_payload=true" : "?include_payload=false";
  return apiFetch<CanvasEntityVersionRecord | null>(`/api/network/ecosystem/canvas-entities/latest${query}`);
}

export function getNetworkCanvasEntityVersions(limit = 20, includePayload = false) {
  const params = new URLSearchParams({
    limit: String(limit),
    include_payload: String(includePayload)
  });
  return apiFetch<CanvasEntityVersionRecord[]>(`/api/network/ecosystem/canvas-entities/versions?${params.toString()}`);
}

export function getNetworkEntityFeedback(limit = 200) {
  return apiFetch<EntityFeedbackRecord[]>(`/api/network/ecosystem/feedback?limit=${limit}`);
}

export function saveNetworkEntityFeedback(payload: EntityFeedbackRequest) {
  return apiFetch<EntityFeedbackRecord>("/api/network/ecosystem/feedback", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function askCopilot(payload: ChatRequest) {
  return apiFetch<ChatResponse>("/api/intelligence/chat", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function createAnalysisJob(payload: AnalysisRequest) {
  return apiFetch<JobRecord>("/api/intelligence/jobs", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function createStartupScoutJob(payload: StartupScoutRequest) {
  return apiFetch<JobRecord>("/api/intelligence/startup-scout/jobs", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function createLiveIngestJob(payload: LiveIngestRequest) {
  return apiFetch<JobRecord>("/api/intelligence/live-ingest/jobs", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function createArticleClusterJob() {
  return apiFetch<JobRecord>("/api/intelligence/article-clusters/run", {
    method: "POST"
  });
}

export function createRustActionJob() {
  return apiFetch<JobRecord>("/api/intelligence/actions/run", {
    method: "POST"
  });
}

export function createAgenticLoopJob(payload: AgenticLoopRequest) {
  return apiFetch<JobRecord>("/api/intelligence/agentic-loop/run", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function createNetworkEcosystemJob(payload: NetworkEcosystemRequest) {
  return apiFetch<JobRecord>("/api/network/ecosystem/run", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function getNetworkEcosystemConfig() {
  return apiFetch<AppConfigRecord<NetworkEcosystemConfig>>("/api/config/network-ecosystem");
}

export function saveNetworkEcosystemConfig(payload: NetworkEcosystemConfig) {
  return apiFetch<AppConfigRecord<NetworkEcosystemConfig>>("/api/config/network-ecosystem", {
    method: "PUT",
    body: JSON.stringify(payload)
  });
}

export function acquisitionStreamUrl() {
  return `${API_BASE_URL}/api/acquisition/stream`;
}

export function createThesisWatch(payload: ThesisWatchRequest) {
  return apiFetch<ThesisWatchRecord>("/api/intelligence/thesis-watches", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function runThesisWatch(watchId: string) {
  return apiFetch<JobRecord>(`/api/intelligence/thesis-watches/${watchId}/run`, {
    method: "POST"
  });
}

export function updateAlertStatus(alertId: string, status: AlertRecord["status"]) {
  return apiFetch<AlertRecord>(`/api/intelligence/alerts/${alertId}`, {
    method: "PATCH",
    body: JSON.stringify({ status })
  });
}

export function createDecision(payload: DecisionCreateRequest) {
  return apiFetch<DecisionRecord>("/api/intelligence/decisions", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function updateDecision(decisionId: string, payload: Partial<DecisionCreateRequest>) {
  return apiFetch<DecisionRecord>(`/api/intelligence/decisions/${decisionId}`, {
    method: "PATCH",
    body: JSON.stringify(payload)
  });
}

export function getSourceEvents() {
  return apiFetch<SourceEventRecord[]>("/api/intelligence/source-events");
}

export function getSourceCatalog() {
  return apiFetch<{ sources: SourceCatalogEntry[] }>("/api/intelligence/sources");
}

export function getJob(jobId: string) {
  return apiFetch<JobRecord>(`/api/intelligence/jobs/${jobId}`);
}

export function getAnalysis(analysisId: string) {
  return apiFetch<AnalysisRecord>(`/api/intelligence/analyses/${analysisId}`);
}
