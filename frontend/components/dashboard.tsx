"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Newspaper,
  BarChart3,
  Bell,
  Bot,
  BriefcaseBusiness,
  Building2,
  CheckCircle2,
  Clock3,
  Database,
  ExternalLink,
  FileText,
  Gavel,
  GitBranch,
  History,
  Loader2,
  Play,
  Radar,
  RefreshCw,
  Search,
  Send,
  Shield,
  Target,
  TrendingUp,
  XCircle
} from "lucide-react";

import {
  AnalysisRecord,
  AnalysisRequest,
  ArticleRecord,
  AlertRecord,
  ChatMessage,
  ChatToolCall,
  ContractRecord,
  DashboardPayload,
  DecisionBrief,
  DecisionRecord,
  JobRecord,
  LiveIngestRequest,
  PersonToMessage,
  PolicySignal,
  SandboxDashboardSpec,
  SandboxDashboardWidget,
  SectorScore,
  SignalRecord,
  SourceEventRecord,
  SourceType,
  StartupScoutRequest,
  StartupTarget,
  SupplySourceType,
  ThesisWatchRequest,
  askCopilot,
  createAnalysisJob,
  createDecision,
  createLiveIngestJob,
  createThesisWatch,
  createStartupScoutJob,
  getAnalysis,
  getDashboard,
  getJob,
  runThesisWatch,
  updateAlertStatus
} from "@/lib/api";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";

type FormState = {
  sectors: string;
  geographies: string;
  keywords: string;
  horizon: AnalysisRequest["horizon"];
  live_scrape: boolean;
  notes: string;
  source_mix: Record<SupplySourceType, boolean>;
};

type ScoutFormState = {
  thesis: string;
  themes: string;
  stage_focus: StartupScoutRequest["stage_focus"];
  discovery_mode: StartupScoutRequest["discovery_mode"];
  max_targets: number;
  live_scrape: boolean;
  notes: string;
};

type LiveIngestFormState = {
  categories: LiveIngestRequest["categories"];
  countries: string[];
  keywords: string;
  max_articles: number;
  live_scrape: boolean;
  notes: string;
};

type WatchFormState = {
  name: string;
  thesis: string;
  themes: string;
  policy_states: string;
  discovery_mode: ThesisWatchRequest["discovery_mode"];
  cadence: ThesisWatchRequest["cadence"];
  alert_threshold: number;
  live_scrape: boolean;
  notes: string;
};

const defaultForm: FormState = {
  sectors: "defense logistics, dual-use energy storage, critical minerals",
  geographies: "United States",
  keywords: "procurement, munitions, grid resilience, battery supply chain",
  horizon: "90d",
  live_scrape: true,
  notes: "Prioritize VC-relevant demand pull, supply constraints, procurement velocity, and startup exposure.",
  source_mix: {
    news: true,
    public_military: true,
    city_contracts: true,
    federal_contracts: true
  }
};

const defaultScoutForm: ScoutFormState = {
  thesis:
    "Find startups from TechCrunch and Y Combinator that can plausibly produce venture-scale returns in supply chain, procurement, defense, robotics, industrial AI, and government funding workflows.",
  themes:
    "AI procurement, defense technology, robotics, industrial supply chain, government funding",
  stage_focus: "any",
  discovery_mode: "undervalued",
  max_targets: 12,
  live_scrape: true,
  notes:
    "Prioritize pre-seed or no-funding teams with customer/prototype evidence, technical wedges, and pricing gaps before they become obvious."
};

const defaultLiveIngestForm: LiveIngestFormState = {
  categories: ["markets", "defense", "technology", "science"],
  countries: ["US", "CN", "GLOBAL"],
  keywords:
    "procurement, defense production, supply chain, robotics, energy storage, semiconductors",
  max_articles: 40,
  live_scrape: true,
  notes:
    "Ingest high-signal articles for procurement demand, supply bottlenecks, defense production, science breakthroughs, and investable technology shifts."
};

const defaultWatchForm: WatchFormState = {
  name: "Defense Autonomy And Industrial AI Watch",
  thesis:
    "Passively watch for underpriced startups, founders, buyers, policy shifts, and procurement signals in defense autonomy, industrial AI, procurement, robotics, energy resilience, and supply-chain infrastructure.",
  themes:
    "defense autonomy, AI procurement, industrial supply chain, robotics, energy storage",
  policy_states: "California, Texas, Colorado, New York, Massachusetts, Virginia, Georgia",
  discovery_mode: "undervalued",
  cadence: "daily",
  alert_threshold: 70,
  live_scrape: true,
  notes:
    "Only alert when the signal changes underwriting: pricing gap, founder outreach, buyer pull, policy tailwind, or policy headwind."
};

const liveCategories: LiveIngestRequest["categories"] = [
  "markets",
  "defense",
  "technology",
  "science",
  "government"
];

const liveCountries = [
  { code: "US", label: "United States" },
  { code: "CN", label: "China" },
  { code: "GLOBAL", label: "Global" }
];

const sourceLabels: Record<SourceType, string> = {
  news: "News",
  public_military: "Military",
  city_contracts: "City",
  federal_contracts: "Federal",
  techcrunch: "TechCrunch",
  yc: "YC"
};

const sourceColors: Record<SourceType, string> = {
  news: "bg-primary",
  public_military: "bg-secondary",
  city_contracts: "bg-accent",
  federal_contracts: "bg-foreground",
  techcrunch: "bg-primary",
  yc: "bg-secondary"
};

const supplySources: SupplySourceType[] = [
  "news",
  "public_military",
  "city_contracts",
  "federal_contracts"
];

const emptyDashboard: DashboardPayload = {
  latest_analysis: null,
  jobs: [],
  analyses: [],
  watches: [],
  alerts: [],
  source_events: [],
  decisions: [],
  scheduler: {
    enabled: false,
    poll_seconds: 0,
    due_interval_seconds: 0,
    last_tick_at: null,
    last_job_id: null,
    last_error: null
  },
  live_ingest_scheduler: {
    enabled: false,
    interval_seconds: 0,
    last_tick_at: null,
    last_job_id: null,
    last_error: null
  }
};

export function Dashboard() {
  const [form, setForm] = useState<FormState>(defaultForm);
  const [scoutForm, setScoutForm] = useState<ScoutFormState>(defaultScoutForm);
  const [liveForm, setLiveForm] = useState<LiveIngestFormState>(defaultLiveIngestForm);
  const [watchForm, setWatchForm] = useState<WatchFormState>(defaultWatchForm);
  const [dashboard, setDashboard] = useState<DashboardPayload>(emptyDashboard);
  const [selectedAnalysis, setSelectedAnalysis] = useState<AnalysisRecord | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isChatting, setIsChatting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [chatInput, setChatInput] = useState(
    "Generate an investment dashboard for who we should talk to next."
  );
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "I can inspect source events, decisions, alerts, jobs, analyses, and watches, then generate a sandbox dashboard from that context."
    }
  ]);
  const [chatToolCalls, setChatToolCalls] = useState<ChatToolCall[]>([]);
  const [sandboxDashboards, setSandboxDashboards] = useState<SandboxDashboardSpec[]>([]);
  const [activeSandboxId, setActiveSandboxId] = useState<string | null>(null);
  const [chatSuggestions, setChatSuggestions] = useState([
    "Build a dashboard of the best people and organizations to contact.",
    "Show me source events that changed the investment decision.",
    "Refresh live sources and summarize what changed."
  ]);

  const activeJob = useMemo(
    () => dashboard.jobs.find((job) => job.id === activeJobId) ?? null,
    [activeJobId, dashboard.jobs]
  );

  const analysis = selectedAnalysis ?? dashboard.latest_analysis;
  const data = analysis?.data;
  const activeSandbox =
    sandboxDashboards.find((item) => item.id === activeSandboxId) ??
    sandboxDashboards[0] ??
    null;

  const refresh = useCallback(async () => {
    setIsRefreshing(true);
    try {
      const payload = await getDashboard();
      setDashboard(payload);
      setSelectedAnalysis((current) => current ?? payload.latest_analysis);
      const running = payload.jobs.find(
        (job) => job.status === "queued" || job.status === "running"
      );
      setActiveJobId((current) => current ?? running?.id ?? null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load dashboard");
    } finally {
      setIsRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (!activeJobId) {
      return;
    }

    const poll = window.setInterval(async () => {
      try {
        const job = await getJob(activeJobId);
        setDashboard((current) => ({
          ...current,
          jobs: replaceJob(current.jobs, job)
        }));

        if (job.status === "succeeded" && job.analysis_id) {
          const nextAnalysis = await getAnalysis(job.analysis_id);
          setSelectedAnalysis(nextAnalysis);
          setActiveJobId(null);
          void refresh();
        }

        if (job.status === "failed") {
          setActiveJobId(null);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to poll job");
      }
    }, 1800);

    return () => window.clearInterval(poll);
  }, [activeJobId, refresh]);

  async function submitAnalysis() {
    setIsSubmitting(true);
    setError(null);
    try {
      const payload = toRequest(form);
      const job = await createAnalysisJob(payload);
      setDashboard((current) => ({
        ...current,
        jobs: replaceJob(current.jobs, job)
      }));
      setActiveJobId(job.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create job");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function submitStartupScout() {
    setIsSubmitting(true);
    setError(null);
    try {
      const job = await createStartupScoutJob(toStartupScoutRequest(scoutForm));
      setDashboard((current) => ({
        ...current,
        jobs: replaceJob(current.jobs, job)
      }));
      setActiveJobId(job.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create startup scout job");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function submitLiveIngest() {
    setIsSubmitting(true);
    setError(null);
    try {
      const job = await createLiveIngestJob(toLiveIngestRequest(liveForm));
      setDashboard((current) => ({
        ...current,
        jobs: replaceJob(current.jobs, job)
      }));
      setActiveJobId(job.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create live ingest job");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function submitWatchtower(watchId?: string) {
    setIsSubmitting(true);
    setError(null);
    try {
      const watch =
        dashboard.watches.find((item) => item.id === watchId) ??
        dashboard.watches[0] ??
        (await createThesisWatch(toThesisWatchRequest(watchForm)));
      const job = await runThesisWatch(watch.id);
      setDashboard((current) => ({
        ...current,
        watches: current.watches.some((item) => item.id === watch.id)
          ? current.watches
          : [watch, ...current.watches],
        jobs: replaceJob(current.jobs, job)
      }));
      setActiveJobId(job.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to run watchtower");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function setAlertStatus(alertId: string, status: AlertRecord["status"]) {
    try {
      const alert = await updateAlertStatus(alertId, status);
      setDashboard((current) => ({
        ...current,
        alerts: current.alerts.map((item) => (item.id === alert.id ? alert : item))
      }));
      setSelectedAnalysis((current) =>
        current
          ? {
              ...current,
              data: {
                ...current.data,
                stored_alerts: current.data.stored_alerts?.map((item) =>
                  item.id === alert.id ? alert : item
                )
              }
            }
          : current
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update alert");
    }
  }

  async function trackDecision(brief: DecisionBrief) {
    setError(null);
    try {
      const decision = await createDecision({
        entity_name: brief.entity_name,
        entity_type: brief.entity_type,
        status: brief.decision,
        conviction: brief.conviction,
        recommendation: brief.recommendation,
        thesis: brief.thesis,
        rationale: brief.rationale,
        next_action: brief.next_action,
        note: "Created from Watchtower decision brief.",
        evidence: brief.evidence,
        risks: brief.risks,
        people: brief.people,
        source: brief.source,
        analysis_id: analysis?.id ?? brief.analysis_id,
        alert_id: brief.alert_id ?? null
      });
      setDashboard((current) => ({
        ...current,
        decisions: replaceDecision(current.decisions, decision)
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to track decision");
    }
  }

  async function sendCopilotMessage(promptOverride?: string) {
    const content = (promptOverride ?? chatInput).trim();
    if (!content || isChatting) {
      return;
    }

    const userMessage: ChatMessage = { role: "user", content };
    const outbound = [...chatMessages, userMessage];
    setChatMessages(outbound);
    setChatInput("");
    setIsChatting(true);
    setError(null);

    try {
      const response = await askCopilot({
        messages: outbound,
        auto_run_tools: true
      });
      const dashboardVersion = sandboxDashboards.length + 1;
      const generatedDashboard = {
        ...response.dashboard,
        version: dashboardVersion
      };
      setChatMessages((current) => [
        ...current,
        { role: "assistant", content: response.message }
      ]);
      setChatToolCalls(response.tool_calls);
      setSandboxDashboards((current) => [generatedDashboard, ...current]);
      setActiveSandboxId(generatedDashboard.id);
      setChatSuggestions(response.suggested_prompts);

      const queuedJob = [...response.tool_calls]
        .reverse()
        .find((tool) => tool.status === "queued" && tool.job_id);
      if (queuedJob?.job_id) {
        setActiveJobId(queuedJob.job_id);
      }
      void refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to ask copilot");
      setChatMessages((current) => current.filter((message) => message !== userMessage));
    } finally {
      setIsChatting(false);
    }
  }

  return (
    <main className="min-h-screen bg-background">
      <header className="sticky top-0 z-20 border-b bg-card/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1500px] flex-col gap-3 px-4 py-4 md:flex-row md:items-center md:justify-between lg:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <Radar className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <h1 className="truncate text-xl font-semibold">
                Supply Demand Intelligence
              </h1>
              <p className="truncate text-sm text-muted-foreground">
                News, public military signals, city contracts, and federal procurement for VC decisions
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {data ? (
              <Badge variant={data.mode === "live" ? "default" : "secondary"}>
                <Database className="mr-1 h-3.5 w-3.5" />
                {data.mode}
              </Badge>
            ) : null}
            {activeJob ? <StatusBadge status={activeJob.status} /> : null}
            <Button asChild variant="outline">
              <Link href="/">
                <Bot />
                Agent
              </Link>
            </Button>
            <Button
              type="button"
              variant="outline"
              size="icon"
              title="Refresh dashboard"
              aria-label="Refresh dashboard"
              onClick={() => void refresh()}
              disabled={isRefreshing}
            >
              <RefreshCw className={cn(isRefreshing && "animate-spin")} />
            </Button>
            <Button
              type="button"
              onClick={() => void submitWatchtower()}
              disabled={isSubmitting || activeJob?.status === "running"}
            >
              {isSubmitting || activeJob?.status === "running" ? (
                <Loader2 className="animate-spin" />
              ) : (
                <Bell />
              )}
              Watchtower
            </Button>
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1500px] gap-5 px-4 py-5 lg:grid-cols-[360px_minmax(0,1fr)] lg:px-6">
        <ControlPanel
          form={form}
          setForm={setForm}
          scoutForm={scoutForm}
          setScoutForm={setScoutForm}
          liveForm={liveForm}
          setLiveForm={setLiveForm}
          watchForm={watchForm}
          setWatchForm={setWatchForm}
          onRun={submitAnalysis}
          onRunScout={submitStartupScout}
          onRunLiveIngest={submitLiveIngest}
          onRunWatchtower={submitWatchtower}
          busy={isSubmitting}
        />

        <section className="min-w-0 space-y-5">
          {error ? (
            <div className="flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span className="break-words">{error}</span>
            </div>
          ) : null}

          {activeJob ? <JobProgress job={activeJob} /> : null}

          <AnalystCopilot
            messages={chatMessages}
            input={chatInput}
            onInput={setChatInput}
            onSend={sendCopilotMessage}
            busy={isChatting}
            toolCalls={chatToolCalls}
            suggestions={chatSuggestions}
            sandbox={activeSandbox}
            dashboards={sandboxDashboards}
            onSelectSandbox={setActiveSandboxId}
          />

          {data ? (
            <>
              <KpiGrid analysis={analysis} />

              <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
                <DecisionMatrix sectors={data.sector_scores} />
                <ActionQueue analysis={analysis} />
              </div>

              <Tabs
                defaultValue={
                  data.kind === "startup_scout"
                    ? "startup-scout"
                    : data.kind === "watchtower"
                      ? "decisions"
                    : data.kind === "live_sources"
                      ? "articles"
                      : "signals"
                }
                className="min-w-0"
              >
                <TabsList className="flex h-auto flex-wrap justify-start">
                  {data.kind === "startup_scout" ? (
                    <TabsTrigger value="startup-scout">
                      <Target className="mr-2 h-4 w-4" />
                      Startup Scout
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "startup_scout" ? (
                    <TabsTrigger value="people">
                      <Building2 className="mr-2 h-4 w-4" />
                      People
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "watchtower" ? (
                    <TabsTrigger value="decisions">
                      <CheckCircle2 className="mr-2 h-4 w-4" />
                      Decisions
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "watchtower" ? (
                    <TabsTrigger value="alerts">
                      <Bell className="mr-2 h-4 w-4" />
                      Alerts
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "watchtower" ? (
                    <TabsTrigger value="source-feed">
                      <Newspaper className="mr-2 h-4 w-4" />
                      Source Feed
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "watchtower" ? (
                    <TabsTrigger value="graph">
                      <GitBranch className="mr-2 h-4 w-4" />
                      Graph
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "watchtower" ? (
                    <TabsTrigger value="policies">
                      <Gavel className="mr-2 h-4 w-4" />
                      Policies
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "watchtower" ? (
                    <TabsTrigger value="people">
                      <Building2 className="mr-2 h-4 w-4" />
                      People
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "live_sources" ? (
                    <TabsTrigger value="articles">
                      <Newspaper className="mr-2 h-4 w-4" />
                      Articles
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "live_sources" ? (
                    <TabsTrigger value="sources">
                      <Database className="mr-2 h-4 w-4" />
                      Sources
                    </TabsTrigger>
                  ) : null}
                  {data.kind === "live_sources" ? (
                    <TabsTrigger value="source-feed">
                      <Newspaper className="mr-2 h-4 w-4" />
                      Source Feed
                    </TabsTrigger>
                  ) : null}
                  <TabsTrigger value="signals">
                    <Search className="mr-2 h-4 w-4" />
                    Signals
                  </TabsTrigger>
                  <TabsTrigger value="contracts">
                    <FileText className="mr-2 h-4 w-4" />
                    Contracts
                  </TabsTrigger>
                  <TabsTrigger value="companies">
                    <BriefcaseBusiness className="mr-2 h-4 w-4" />
                    Exposure
                  </TabsTrigger>
                  <TabsTrigger value="jobs">
                    <Activity className="mr-2 h-4 w-4" />
                    Jobs
                  </TabsTrigger>
                  <TabsTrigger value="watches">
                    <Radar className="mr-2 h-4 w-4" />
                    Watches
                  </TabsTrigger>
                  <TabsTrigger value="history">
                    <History className="mr-2 h-4 w-4" />
                    History
                  </TabsTrigger>
                </TabsList>
                {data.kind === "startup_scout" ? (
                  <TabsContent value="startup-scout">
                    <StartupScoutTable targets={data.startup_targets ?? []} />
                  </TabsContent>
                ) : null}
                {data.kind === "startup_scout" ? (
                  <TabsContent value="people">
                    <PeopleToMessageTable people={data.people_to_message ?? []} />
                  </TabsContent>
                ) : null}
                {data.kind === "watchtower" ? (
                  <TabsContent value="decisions">
                    <DecisionCenter
                      briefs={data.decision_briefs ?? []}
                      decisions={dashboard.decisions}
                      scheduler={dashboard.scheduler}
                      liveScheduler={dashboard.live_ingest_scheduler}
                      onTrack={trackDecision}
                    />
                  </TabsContent>
                ) : null}
                {data.kind === "watchtower" ? (
                  <TabsContent value="alerts">
                    <AlertInbox
                      alerts={dashboard.alerts}
                      runAlerts={data.alerts ?? []}
                      onStatus={setAlertStatus}
                    />
                  </TabsContent>
                ) : null}
                {data.kind === "watchtower" ? (
                  <TabsContent value="source-feed">
                    <SourceFeedPanel
                      events={data.source_feed ?? dashboard.source_events}
                    />
                  </TabsContent>
                ) : null}
                {data.kind === "watchtower" ? (
                  <TabsContent value="graph">
                    <EntityGraphPanel graph={data.entity_graph} />
                  </TabsContent>
                ) : null}
                {data.kind === "watchtower" ? (
                  <TabsContent value="policies">
                    <PolicySignalsTable
                      policies={data.policy_signals ?? []}
                      impacts={data.policy_impacts ?? []}
                    />
                  </TabsContent>
                ) : null}
                {data.kind === "watchtower" ? (
                  <TabsContent value="people">
                    <PeopleToMessageTable people={data.people_to_message ?? []} />
                  </TabsContent>
                ) : null}
                {data.kind === "live_sources" ? (
                  <TabsContent value="articles">
                    <ArticlesTable articles={data.articles ?? []} />
                  </TabsContent>
                ) : null}
                {data.kind === "live_sources" ? (
                  <TabsContent value="sources">
                    <SourceCatalogTable sources={data.source_catalog ?? []} />
                  </TabsContent>
                ) : null}
                {data.kind === "live_sources" ? (
                  <TabsContent value="source-feed">
                    <SourceFeedPanel
                      events={data.source_events ?? data.stored_source_events ?? dashboard.source_events}
                    />
                  </TabsContent>
                ) : null}
                <TabsContent value="signals">
                  <SignalsTable signals={data.signals} />
                </TabsContent>
                <TabsContent value="contracts">
                  <ContractsTable contracts={data.contracts} />
                </TabsContent>
                <TabsContent value="companies">
                  <CompaniesTable companies={data.companies} />
                </TabsContent>
                <TabsContent value="jobs">
                  <JobsPanel jobs={dashboard.jobs} />
                </TabsContent>
                <TabsContent value="watches">
                  <ThesisWatchesPanel watches={dashboard.watches} onRun={submitWatchtower} busy={isSubmitting} />
                </TabsContent>
                <TabsContent value="history">
                  <HistoryPanel
                    analyses={dashboard.analyses}
                    selectedId={analysis?.id}
                    onSelect={setSelectedAnalysis}
                  />
                </TabsContent>
              </Tabs>
            </>
          ) : (
            <EmptyState onRun={submitAnalysis} busy={isSubmitting} />
          )}
        </section>
      </div>
    </main>
  );
}

function AnalystCopilot({
  messages,
  input,
  onInput,
  onSend,
  busy,
  toolCalls,
  suggestions,
  sandbox,
  dashboards,
  onSelectSandbox
}: {
  messages: ChatMessage[];
  input: string;
  onInput: (value: string) => void;
  onSend: (promptOverride?: string) => Promise<void>;
  busy: boolean;
  toolCalls: ChatToolCall[];
  suggestions: string[];
  sandbox: SandboxDashboardSpec | null;
  dashboards: SandboxDashboardSpec[];
  onSelectSandbox: (id: string) => void;
}) {
  return (
    <section className="grid gap-4 xl:grid-cols-[minmax(320px,420px)_minmax(0,1fr)]">
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Bot className="h-5 w-5" />
                Analyst Copilot
              </CardTitle>
              <CardDescription>Tool-backed chat over the intelligence system</CardDescription>
            </div>
            {busy ? <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" /> : null}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="max-h-[360px] space-y-3 overflow-auto pr-2">
            {messages.map((message, index) => (
              <div
                key={`${message.role}-${index}-${message.content.slice(0, 12)}`}
                className={cn(
                  "rounded-md border px-3 py-2 text-sm leading-6",
                  message.role === "assistant"
                    ? "bg-muted/60"
                    : "ml-8 border-primary/30 bg-primary/5"
                )}
              >
                <p className="mb-1 text-xs font-medium uppercase text-muted-foreground">
                  {message.role === "assistant" ? "Copilot" : "You"}
                </p>
                <p className="whitespace-pre-line">{message.content}</p>
              </div>
            ))}
          </div>

          {toolCalls.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {toolCalls.slice(0, 8).map((tool) => (
                <Badge
                  key={`${tool.name}-${tool.job_id ?? tool.analysis_id ?? tool.summary}`}
                  variant={tool.status === "queued" ? "default" : "outline"}
                  className="max-w-full"
                >
                  <span className="truncate">{tool.name}</span>
                </Badge>
              ))}
            </div>
          ) : null}

          <div className="flex flex-wrap gap-2">
            {suggestions.slice(0, 3).map((suggestion) => (
              <Button
                key={suggestion}
                type="button"
                variant="outline"
                size="sm"
                className="h-auto whitespace-normal text-left"
                onClick={() => void onSend(suggestion)}
                disabled={busy}
              >
                {suggestion}
              </Button>
            ))}
          </div>

          <div className="flex gap-2">
            <Input
              value={input}
              onChange={(event) => onInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void onSend();
                }
              }}
              placeholder="Ask for a dashboard, analysis, or fresh agent run"
            />
            <Button
              type="button"
              size="icon"
              aria-label="Send to copilot"
              onClick={() => void onSend()}
              disabled={busy || !input.trim()}
            >
              {busy ? <Loader2 className="animate-spin" /> : <Send />}
            </Button>
          </div>
        </CardContent>
      </Card>

      <SandboxDashboard
        sandbox={sandbox}
        dashboards={dashboards}
        onSelectSandbox={onSelectSandbox}
      />
    </section>
  );
}

function SandboxDashboard({
  sandbox,
  dashboards,
  onSelectSandbox
}: {
  sandbox: SandboxDashboardSpec | null;
  dashboards: SandboxDashboardSpec[];
  onSelectSandbox: (id: string) => void;
}) {
  if (!sandbox) {
    return (
      <div className="rounded-md border bg-card p-5">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-primary" />
          <h2 className="font-semibold">Sandbox</h2>
        </div>
        <p className="mt-3 text-sm text-muted-foreground">
          Generated dashboards will appear here.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="rounded-md border bg-card p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">sandbox v{sandbox.version}</Badge>
              <Badge variant="outline">{formatDateTime(sandbox.generated_at)}</Badge>
            </div>
            <h2 className="mt-3 text-xl font-semibold">{sandbox.title}</h2>
            <p className="mt-2 text-sm text-muted-foreground">{sandbox.summary}</p>
          </div>
          {dashboards.length > 1 ? (
            <div className="flex shrink-0 flex-wrap gap-2">
              {dashboards.slice(0, 4).map((item) => (
                <Button
                  key={item.id}
                  type="button"
                  variant={item.id === sandbox.id ? "default" : "outline"}
                  size="sm"
                  onClick={() => onSelectSandbox(item.id)}
                >
                  v{item.version}
                </Button>
              ))}
            </div>
          ) : null}
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        {sandbox.widgets.map((widget) => (
          <SandboxWidget key={widget.id} widget={widget} />
        ))}
      </div>
    </div>
  );
}

function SandboxWidget({ widget }: { widget: SandboxDashboardWidget }) {
  if (widget.type === "metric_grid") {
    const metrics = asRecords(widget.data.metrics);
    return (
      <Card>
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-2">
            {metrics.map((metric) => (
              <div key={String(metric.label)} className="rounded-md border p-3">
                <p className="text-sm text-muted-foreground">{String(metric.label ?? "")}</p>
                <p className="mt-2 text-3xl font-semibold">{String(metric.value ?? 0)}</p>
                {metric.description ? (
                  <p className="mt-1 text-xs text-muted-foreground">
                    {String(metric.description)}
                  </p>
                ) : null}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    );
  }

  if (widget.type === "bar_chart") {
    const items = asRecords(widget.data.items);
    const max = Math.max(1, ...items.map((item) => Number(item.value) || 0));
    return (
      <Card>
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {items.map((item) => {
              const value = Number(item.value) || 0;
              return (
                <div key={String(item.label)} className="space-y-1">
                  <div className="flex items-center justify-between gap-3 text-sm">
                    <span className="truncate font-medium">{String(item.label ?? "")}</span>
                    <span className="shrink-0 text-muted-foreground">{value}</span>
                  </div>
                  <div className="h-2 rounded-full bg-muted">
                    <div
                      className="h-2 rounded-full bg-primary"
                      style={{ width: `${Math.max(4, Math.min(100, (value / max) * 100))}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    );
  }

  if (widget.type === "source_feed") {
    return (
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <SandboxSourceFeed events={asRecords(widget.data.events)} />
        </CardContent>
      </Card>
    );
  }

  if (widget.type === "decision_list") {
    return (
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <SandboxTable rows={asRecords(widget.data.decisions)} />
        </CardContent>
      </Card>
    );
  }

  if (widget.type === "timeline") {
    return (
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <SandboxTimeline jobs={asRecords(widget.data.jobs)} />
        </CardContent>
      </Card>
    );
  }

  if (widget.type === "relationship_map") {
    return (
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <SandboxRelationships
            relationships={asRecords(widget.data.relationships)}
            edges={asRecords(widget.data.edges)}
          />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{widget.title}</CardTitle>
      </CardHeader>
      <CardContent>
        <SandboxTable
          columns={asStrings(widget.data.columns)}
          rows={asRecords(widget.data.rows)}
        />
      </CardContent>
    </Card>
  );
}

function SandboxSourceFeed({ events }: { events: Record<string, unknown>[] }) {
  return (
    <div className="space-y-3">
      {events.map((event, index) => (
        <div key={`${String(event.id ?? event.title)}-${index}`} className="rounded-md border p-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">{String(event.event_type ?? "signal").replace("_", " ")}</Badge>
            <Badge variant="secondary">{String(event.score ?? 0)}/100</Badge>
            <span className="text-xs text-muted-foreground">
              {event.occurred_at ? formatDateTime(String(event.occurred_at)) : ""}
            </span>
          </div>
          <p className="mt-2 font-medium">{String(event.title ?? "")}</p>
          <p className="mt-1 text-sm text-muted-foreground">{String(event.summary ?? "")}</p>
          {event.source ? (
            <p className="mt-2 text-xs font-medium text-muted-foreground">
              {String(event.source)}
            </p>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function SandboxTimeline({ jobs }: { jobs: Record<string, unknown>[] }) {
  const events: Record<string, unknown>[] = jobs.flatMap((job) =>
    asRecords(job.events).slice(-3).map((event) => ({
      ...event,
      job_id: job.id,
      status: job.status
    }))
  );

  return (
    <div className="space-y-3">
      {events.slice(0, 12).map((event, index) => (
        <div key={`${String(event.id ?? index)}-${String(event.job_id ?? "")}`} className="rounded-md border p-3">
          <div className="flex items-center justify-between gap-3">
            <p className="font-medium">{String(event.agent ?? "Agent")}</p>
            <Badge variant={event.status === "failed" ? "destructive" : "outline"}>
              {String(event.status ?? "event")}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{String(event.message ?? "")}</p>
        </div>
      ))}
    </div>
  );
}

function SandboxRelationships({
  relationships,
  edges
}: {
  relationships: Record<string, unknown>[];
  edges: Record<string, unknown>[];
}) {
  const rows = relationships.length > 0 ? relationships : edges;
  return <SandboxTable rows={rows.slice(0, 14)} />;
}

function SandboxTable({
  columns,
  rows
}: {
  columns?: string[];
  rows: Record<string, unknown>[];
}) {
  const resolvedColumns = columns?.length
    ? columns
    : Array.from(new Set(rows.flatMap((row) => Object.keys(row)))).slice(0, 6);

  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">No rows generated for this view.</p>;
  }

  return (
    <div className="overflow-auto">
      <Table>
        <TableHeader>
          <TableRow>
            {resolvedColumns.map((column) => (
              <TableHead key={column}>{column}</TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row, index) => (
            <TableRow key={index}>
              {resolvedColumns.map((column) => (
                <TableCell key={column} className="max-w-[360px] align-top text-sm">
                  {formatCell(row[column])}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function ControlPanel({
  form,
  setForm,
  scoutForm,
  setScoutForm,
  liveForm,
  setLiveForm,
  watchForm,
  setWatchForm,
  onRun,
  onRunScout,
  onRunLiveIngest,
  onRunWatchtower,
  busy
}: {
  form: FormState;
  setForm: React.Dispatch<React.SetStateAction<FormState>>;
  scoutForm: ScoutFormState;
  setScoutForm: React.Dispatch<React.SetStateAction<ScoutFormState>>;
  liveForm: LiveIngestFormState;
  setLiveForm: React.Dispatch<React.SetStateAction<LiveIngestFormState>>;
  watchForm: WatchFormState;
  setWatchForm: React.Dispatch<React.SetStateAction<WatchFormState>>;
  onRun: () => Promise<void>;
  onRunScout: () => Promise<void>;
  onRunLiveIngest: () => Promise<void>;
  onRunWatchtower: (watchId?: string) => Promise<void>;
  busy: boolean;
}) {
  return (
    <aside className="space-y-4 lg:sticky lg:top-[89px] lg:self-start">
      <Card>
        <CardHeader>
          <CardTitle>Passive Watchtower</CardTitle>
          <CardDescription>Persistent thesis agent, alert inbox, policy risk, and graph</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Field label="Watch Name">
            <Input
              value={watchForm.name}
              onChange={(event) =>
                setWatchForm((current) => ({ ...current, name: event.target.value }))
              }
            />
          </Field>
          <Field label="Thesis">
            <Textarea
              value={watchForm.thesis}
              onChange={(event) =>
                setWatchForm((current) => ({ ...current, thesis: event.target.value }))
              }
            />
          </Field>
          <Field label="Themes">
            <Textarea
              value={watchForm.themes}
              onChange={(event) =>
                setWatchForm((current) => ({ ...current, themes: event.target.value }))
              }
            />
          </Field>
          <Field label="Policy States">
            <Textarea
              value={watchForm.policy_states}
              onChange={(event) =>
                setWatchForm((current) => ({
                  ...current,
                  policy_states: event.target.value
                }))
              }
            />
          </Field>
          <Field label="Watch Mode">
            <div className="grid grid-cols-3 gap-1 rounded-md bg-muted p-1">
              {(["undervalued", "balanced", "momentum"] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  className={cn(
                    "h-9 rounded-sm text-xs font-medium capitalize transition-colors",
                    watchForm.discovery_mode === mode
                      ? "bg-card text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                  onClick={() =>
                    setWatchForm((current) => ({
                      ...current,
                      discovery_mode: mode
                    }))
                  }
                >
                  {mode}
                </button>
              ))}
            </div>
          </Field>
          <div className="grid grid-cols-[1fr_110px] gap-3">
            <Field label="Cadence">
              <div className="grid grid-cols-3 gap-1 rounded-md bg-muted p-1">
                {(["daily", "weekly", "manual"] as const).map((cadence) => (
                  <button
                    key={cadence}
                    type="button"
                    className={cn(
                      "h-9 rounded-sm text-xs font-medium capitalize transition-colors",
                      watchForm.cadence === cadence
                        ? "bg-card text-foreground shadow-sm"
                        : "text-muted-foreground hover:text-foreground"
                    )}
                    onClick={() =>
                      setWatchForm((current) => ({
                        ...current,
                        cadence
                      }))
                    }
                  >
                    {cadence}
                  </button>
                ))}
              </div>
            </Field>
            <Field label="Threshold">
              <Input
                type="number"
                min={0}
                max={100}
                value={watchForm.alert_threshold}
                onChange={(event) =>
                  setWatchForm((current) => ({
                    ...current,
                    alert_threshold: Number(event.target.value)
                  }))
                }
              />
            </Field>
          </div>
          <Button
            type="button"
            className="w-full"
            onClick={() => void onRunWatchtower()}
            disabled={busy}
          >
            {busy ? <Loader2 className="animate-spin" /> : <Bell />}
            Run Passive Watch
          </Button>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Startup Scout</CardTitle>
          <CardDescription>Bright Data sourcing from TechCrunch and YC</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Field label="VC Thesis">
            <Textarea
              value={scoutForm.thesis}
              onChange={(event) =>
                setScoutForm((current) => ({
                  ...current,
                  thesis: event.target.value
                }))
              }
            />
          </Field>
          <Field label="Themes">
            <Textarea
              value={scoutForm.themes}
              onChange={(event) =>
                setScoutForm((current) => ({
                  ...current,
                  themes: event.target.value
                }))
              }
            />
          </Field>
          <Field label="Discovery Mode">
            <div className="grid grid-cols-3 gap-1 rounded-md bg-muted p-1">
              {(["undervalued", "balanced", "momentum"] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  className={cn(
                    "h-9 rounded-sm text-xs font-medium capitalize transition-colors",
                    scoutForm.discovery_mode === mode
                      ? "bg-card text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                  onClick={() =>
                    setScoutForm((current) => ({
                      ...current,
                      discovery_mode: mode
                    }))
                  }
                >
                  {mode}
                </button>
              ))}
            </div>
          </Field>
          <Field label="Stage Focus">
            <div className="grid grid-cols-4 gap-1 rounded-md bg-muted p-1">
              {(["any", "seed", "series_a", "growth"] as const).map((stage) => (
                <button
                  key={stage}
                  type="button"
                  className={cn(
                    "h-9 rounded-sm text-xs font-medium transition-colors sm:text-sm",
                    scoutForm.stage_focus === stage
                      ? "bg-card text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                  onClick={() =>
                    setScoutForm((current) => ({
                      ...current,
                      stage_focus: stage
                    }))
                  }
                >
                  {stage.replace("_", " ")}
                </button>
              ))}
            </div>
          </Field>
          <label className="flex cursor-pointer items-center justify-between gap-3 rounded-md border bg-card px-3 py-2 text-sm">
            <span className="font-medium">Live Bright Data</span>
            <input
              type="checkbox"
              className="h-4 w-4 accent-primary"
              checked={scoutForm.live_scrape}
              onChange={(event) =>
                setScoutForm((current) => ({
                  ...current,
                  live_scrape: event.target.checked
                }))
              }
            />
          </label>
          <Button
            type="button"
            variant="secondary"
            className="w-full"
            onClick={() => void onRunScout()}
            disabled={busy}
          >
            {busy ? <Loader2 className="animate-spin" /> : <Target />}
            Run Startup Scout
          </Button>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Live Article Ingest</CardTitle>
          <CardDescription>News, military, technology, and science sources</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Field label="Source Categories">
            <div className="grid grid-cols-2 gap-2">
              {liveCategories.map((category) => (
                <label
                  key={category}
                  className="flex cursor-pointer items-center gap-2 rounded-md border bg-card px-3 py-2 text-sm"
                >
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-primary"
                    checked={liveForm.categories.includes(category)}
                    onChange={(event) =>
                      setLiveForm((current) => ({
                        ...current,
                        categories: event.target.checked
                          ? [...current.categories, category]
                          : current.categories.filter((item) => item !== category)
                      }))
                    }
                  />
                  <span className="min-w-0 capitalize">{category}</span>
                </label>
              ))}
            </div>
          </Field>
          <Field label="Source Countries">
            <div className="grid grid-cols-2 gap-2">
              {liveCountries.map((country) => (
                <label
                  key={country.code}
                  className="flex cursor-pointer items-center gap-2 rounded-md border bg-card px-3 py-2 text-sm"
                >
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-primary"
                    checked={liveForm.countries.includes(country.code)}
                    onChange={(event) =>
                      setLiveForm((current) => ({
                        ...current,
                        countries: event.target.checked
                          ? [...current.countries, country.code]
                          : current.countries.filter((item) => item !== country.code)
                      }))
                    }
                  />
                  <span className="min-w-0">{country.label}</span>
                </label>
              ))}
            </div>
          </Field>
          <Field label="Article Keywords">
            <Textarea
              value={liveForm.keywords}
              onChange={(event) =>
                setLiveForm((current) => ({
                  ...current,
                  keywords: event.target.value
                }))
              }
            />
          </Field>
          <label className="flex cursor-pointer items-center justify-between gap-3 rounded-md border bg-card px-3 py-2 text-sm">
            <span className="font-medium">Live feeds and Bright Data</span>
            <input
              type="checkbox"
              className="h-4 w-4 accent-primary"
              checked={liveForm.live_scrape}
              onChange={(event) =>
                setLiveForm((current) => ({
                  ...current,
                  live_scrape: event.target.checked
                }))
              }
            />
          </label>
          <Button
            type="button"
            variant="outline"
            className="w-full"
            onClick={() => void onRunLiveIngest()}
            disabled={busy || liveForm.categories.length === 0}
          >
            {busy ? <Loader2 className="animate-spin" /> : <Newspaper />}
            Ingest Live Articles
          </Button>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Analysis Scope</CardTitle>
          <CardDescription>Signals and markets to evaluate</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Field label="Sectors">
            <Textarea
              value={form.sectors}
              onChange={(event) =>
                setForm((current) => ({ ...current, sectors: event.target.value }))
              }
            />
          </Field>
          <Field label="Geographies">
            <Input
              value={form.geographies}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  geographies: event.target.value
                }))
              }
            />
          </Field>
          <Field label="Keywords">
            <Textarea
              value={form.keywords}
              onChange={(event) =>
                setForm((current) => ({ ...current, keywords: event.target.value }))
              }
            />
          </Field>
          <Field label="Horizon">
            <div className="grid grid-cols-3 gap-1 rounded-md bg-muted p-1">
              {(["30d", "90d", "12m"] as const).map((horizon) => (
                <button
                  key={horizon}
                  type="button"
                  className={cn(
                    "h-9 rounded-sm text-sm font-medium transition-colors",
                    form.horizon === horizon
                      ? "bg-card text-foreground shadow-sm"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                  onClick={() => setForm((current) => ({ ...current, horizon }))}
                >
                  {horizon}
                </button>
              ))}
            </div>
          </Field>
          <Field label="Source Mix">
            <div className="grid grid-cols-2 gap-2">
              {supplySources.map((source) => (
                <label
                  key={source}
                  className="flex cursor-pointer items-center gap-2 rounded-md border bg-card px-3 py-2 text-sm"
                >
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-primary"
                    checked={form.source_mix[source]}
                    onChange={(event) =>
                      setForm((current) => ({
                        ...current,
                        source_mix: {
                          ...current.source_mix,
                          [source]: event.target.checked
                        }
                      }))
                    }
                  />
                  <span className="min-w-0 truncate">{sourceLabels[source]}</span>
                </label>
              ))}
            </div>
          </Field>
          <label className="flex cursor-pointer items-center justify-between gap-3 rounded-md border bg-card px-3 py-2 text-sm">
            <span className="font-medium">Live scrape</span>
            <input
              type="checkbox"
              className="h-4 w-4 accent-primary"
              checked={form.live_scrape}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  live_scrape: event.target.checked
                }))
              }
            />
          </label>
          <Field label="Investor Notes">
            <Textarea
              value={form.notes}
              onChange={(event) =>
                setForm((current) => ({ ...current, notes: event.target.value }))
              }
            />
          </Field>
          <Button type="button" className="w-full" onClick={() => void onRun()} disabled={busy}>
            {busy ? <Loader2 className="animate-spin" /> : <Play />}
            Run Analysis
          </Button>
        </CardContent>
      </Card>
    </aside>
  );
}

function Field({
  label,
  children
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-2">
      <Label>{label}</Label>
      {children}
    </div>
  );
}

function JobProgress({ job }: { job: JobRecord }) {
  const percent = job.progress.percent ?? (job.status === "queued" ? 5 : 50);
  const latest = job.events.at(-1);

  return (
    <Card>
      <CardContent className="flex flex-col gap-3 p-4 md:flex-row md:items-center">
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary">
            <Loader2 className="h-4 w-4 animate-spin" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-medium">{job.progress.agent ?? job.progress.stage ?? "Agent job"}</p>
              <StatusBadge status={job.status} />
            </div>
            <p className="truncate text-sm text-muted-foreground">
              {latest?.message ?? job.id}
            </p>
          </div>
        </div>
        <div className="w-full md:w-64">
          <Progress value={percent} />
        </div>
      </CardContent>
    </Card>
  );
}

function KpiGrid({ analysis }: { analysis: AnalysisRecord | null }) {
  const data = analysis?.data;
  if (!data) {
    return null;
  }
  const isStartupScout = data.kind === "startup_scout" || data.kind === "watchtower";

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
      <MetricCard
        icon={TrendingUp}
        label={isStartupScout ? "Return" : "Demand"}
        value={data.kpis.demand_index}
        tone="primary"
      />
      <MetricCard
        icon={Shield}
        label={isStartupScout ? "Pricing Gap" : "Supply Constraint"}
        value={data.kpis.supply_constraint_index}
        tone="accent"
      />
      <MetricCard
        icon={Clock3}
        label={isStartupScout ? "Traction" : "Procurement"}
        value={data.kpis.procurement_velocity}
        tone="secondary"
      />
      <MetricCard
        icon={AlertTriangle}
        label="Risk"
        value={data.kpis.risk_score}
        tone="destructive"
      />
      <MetricCard
        icon={Target}
        label={isStartupScout ? "Discovery" : "Confidence"}
        value={data.kpis.confidence}
        tone="foreground"
        suffix={isStartupScout ? "/100" : "%"}
      />
    </div>
  );
}

function MetricCard({
  icon: Icon,
  label,
  value,
  tone,
  suffix = "/100"
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: number;
  tone: "primary" | "secondary" | "accent" | "destructive" | "foreground";
  suffix?: string;
}) {
  const toneClass = {
    primary: "text-primary bg-primary/10",
    secondary: "text-secondary-foreground bg-secondary/55",
    accent: "text-accent bg-accent/10",
    destructive: "text-destructive bg-destructive/10",
    foreground: "text-foreground bg-muted"
  }[tone];

  return (
    <Card>
      <CardContent className="p-4">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="truncate text-sm text-muted-foreground">{label}</p>
            <p className="mt-2 text-3xl font-semibold">
              {value}
              <span className="ml-1 text-sm font-medium text-muted-foreground">
                {suffix}
              </span>
            </p>
          </div>
          <div className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-md", toneClass)}>
            <Icon className="h-5 w-5" />
          </div>
        </div>
        <Progress className="mt-4" value={value} />
      </CardContent>
    </Card>
  );
}

function DecisionMatrix({ sectors }: { sectors: SectorScore[] }) {
  const points = sectors.slice(0, 8);

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-3">
          <div>
            <CardTitle>Opportunity Matrix</CardTitle>
            <CardDescription>Demand pull against supply constraint</CardDescription>
          </div>
          <Badge variant="outline">{points.length} sectors</Badge>
        </div>
      </CardHeader>
      <CardContent>
        <div className="aspect-[16/9] w-full min-h-[280px]">
          <svg viewBox="0 0 720 405" className="h-full w-full overflow-visible">
            <rect x="58" y="28" width="610" height="315" rx="8" fill="hsl(var(--muted))" opacity="0.55" />
            <path d="M58 343 H668 M58 28 V343" stroke="hsl(var(--border))" strokeWidth="2" />
            <path d="M363 28 V343 M58 186 H668" stroke="hsl(var(--border))" strokeDasharray="7 7" />
            <text x="60" y="378" fontSize="14" fill="hsl(var(--muted-foreground))">
              Lower demand
            </text>
            <text x="560" y="378" fontSize="14" fill="hsl(var(--muted-foreground))">
              Higher demand
            </text>
            <text x="16" y="326" fontSize="14" fill="hsl(var(--muted-foreground))" transform="rotate(-90 16 326)">
              Higher constraint
            </text>
            {points.map((sector, index) => {
              const x = 58 + sector.demand * 6.1;
              const y = 343 - sector.supply_constraint * 3.15;
              const radius = 9 + Math.min(18, sector.opportunity / 6);
              const fill = index % 3 === 0 ? "hsl(var(--primary))" : index % 3 === 1 ? "hsl(var(--secondary))" : "hsl(var(--accent))";
              return (
                <g key={sector.sector}>
                  <circle cx={x} cy={y} r={radius} fill={fill} opacity="0.88" />
                  <text
                    x={Math.min(x + radius + 8, 520)}
                    y={Math.max(y + 4, 42)}
                    fontSize="13"
                    fill="hsl(var(--foreground))"
                  >
                    {truncate(sector.sector, 28)}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      </CardContent>
    </Card>
  );
}

function ActionQueue({ analysis }: { analysis: AnalysisRecord | null }) {
  const data = analysis?.data;
  if (!data) {
    return null;
  }

  const counts = data.signals.reduce<Record<string, number>>((acc, signal) => {
    acc[signal.source_type] = (acc[signal.source_type] ?? 0) + 1;
    return acc;
  }, {});

  return (
    <Card>
      <CardHeader>
        <CardTitle>Decision Queue</CardTitle>
        <CardDescription>{formatDateTime(data.generated_at)}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm leading-6">{data.executive_summary}</p>
        <Separator />
        <div className="grid grid-cols-2 gap-2">
          {(Object.keys(sourceLabels) as SourceType[]).map((source) => (
            <div key={source} className="rounded-md border p-3">
              <div className="flex items-center gap-2">
                <span className={cn("h-2.5 w-2.5 rounded-full", sourceColors[source])} />
                <span className="text-sm font-medium">{sourceLabels[source]}</span>
              </div>
              <p className="mt-2 text-2xl font-semibold">{counts[source] ?? 0}</p>
            </div>
          ))}
        </div>
        <Separator />
        <div className="space-y-3">
          {data.recommended_actions.map((item) => (
            <div key={item.action} className="rounded-md border p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-medium">{item.action}</p>
                <Badge variant={item.priority === "high" ? "destructive" : "secondary"}>
                  {item.priority}
                </Badge>
              </div>
              <p className="mt-2 text-sm text-muted-foreground">{item.why}</p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function ArticlesTable({ articles }: { articles: ArticleRecord[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Live Articles</CardTitle>
        <CardDescription>{articles.length} ingested source items</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Article</TableHead>
              <TableHead>Source</TableHead>
              <TableHead>Why It Matters</TableHead>
              <TableHead className="text-right">Impact</TableHead>
              <TableHead className="text-right">Confidence</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {articles.map((article) => (
              <TableRow key={article.id}>
                <TableCell className="min-w-[340px]">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <SignalTypeBadge type={article.signal_type === "technology" ? "demand" : article.signal_type} />
                      <p className="font-medium">{article.title}</p>
                    </div>
                    <p className="text-sm text-muted-foreground">{article.summary}</p>
                    {article.url ? (
                      <a
                        href={article.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        Open article <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : null}
                  </div>
                </TableCell>
                <TableCell>
                  <div className="space-y-1">
                    <Badge variant="outline">{article.category}</Badge>
                    <p className="text-sm text-muted-foreground">{article.source}</p>
                    <p className="text-xs text-muted-foreground">{formatDateTime(article.published_at)}</p>
                  </div>
                </TableCell>
                <TableCell className="max-w-xl text-sm text-muted-foreground">
                  {article.why_it_matters}
                </TableCell>
                <TableCell className="text-right font-semibold">{article.impact_score}</TableCell>
                <TableCell className="text-right">{article.confidence}%</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function SourceCatalogTable({
  sources
}: {
  sources: NonNullable<AnalysisRecord["data"]["source_catalog"]>;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Configured Live Sources</CardTitle>
        <CardDescription>{sources.length} sources across news, defense, technology, and science</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Source</TableHead>
              <TableHead>Category</TableHead>
              <TableHead>Ingest Path</TableHead>
              <TableHead>Signal Rationale</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {sources.map((source) => (
              <TableRow key={source.id}>
                <TableCell className="min-w-[260px]">
                  <div className="space-y-1">
                    <p className="font-medium">{source.name}</p>
                    <a
                      href={source.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                    >
                      Open site <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </TableCell>
                <TableCell>
                  <Badge variant="outline">{source.category}</Badge>
                </TableCell>
                <TableCell className="min-w-[300px]">
                  <p className="text-sm text-muted-foreground">
                    {source.feed_url ? "RSS/Atom feed + Bright Data search" : "Bright Data search/scrape"}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">{source.search_query}</p>
                </TableCell>
                <TableCell className="max-w-xl text-sm text-muted-foreground">
                  {source.why}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function SignalsTable({ signals }: { signals: SignalRecord[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Structured Signals</CardTitle>
        <CardDescription>{signals.length} source-backed objects</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Signal</TableHead>
              <TableHead>Source</TableHead>
              <TableHead>Entity</TableHead>
              <TableHead className="text-right">Impact</TableHead>
              <TableHead className="text-right">Confidence</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {signals.map((signal) => (
              <TableRow key={signal.id}>
                <TableCell className="min-w-[320px]">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <SignalTypeBadge type={signal.signal_type} />
                      <span className="font-medium">{signal.title}</span>
                    </div>
                    <p className="max-w-3xl text-sm text-muted-foreground">{signal.summary}</p>
                    {signal.url ? (
                      <a
                        href={signal.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        Open source <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : null}
                  </div>
                </TableCell>
                <TableCell>
                  <div className="space-y-1">
                    <Badge variant="outline">{sourceLabels[signal.source_type]}</Badge>
                    <p className="text-sm text-muted-foreground">{signal.source}</p>
                  </div>
                </TableCell>
                <TableCell>
                  <div className="space-y-1">
                    <p className="font-medium">{signal.entity}</p>
                    <p className="text-sm text-muted-foreground">{signal.geography}</p>
                  </div>
                </TableCell>
                <TableCell className="text-right font-semibold">{signal.impact_score}</TableCell>
                <TableCell className="text-right">{signal.confidence}%</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function StartupScoutTable({ targets }: { targets: StartupTarget[] }) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>VC Startup Targets</CardTitle>
          <CardDescription>{targets.length} Bright Data-sourced companies ranked for return and pricing gap</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Startup</TableHead>
                <TableHead>Return Thesis</TableHead>
                <TableHead>Evidence</TableHead>
                <TableHead className="text-right">Score</TableHead>
                <TableHead className="text-right">Risk</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {targets.map((target) => (
                <TableRow key={target.id}>
                  <TableCell className="min-w-[260px]">
                    <div className="space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-semibold">{target.name}</p>
                        <Badge variant={target.source === "TechCrunch" ? "default" : "secondary"}>
                          {target.source}
                        </Badge>
                        <Badge variant="outline">{target.funding_maturity ?? "unknown"}</Badge>
                      </div>
                      <p className="text-sm text-muted-foreground">
                        {target.category} · {target.stage} · {target.location}
                      </p>
                      {target.url ? (
                        <a
                          href={target.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                        >
                          Open source <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="min-w-[340px]">
                    <p className="text-sm leading-6">{target.return_thesis}</p>
                    <p className="mt-2 text-sm text-muted-foreground">
                      {target.undervalued_reason || target.why_now}
                    </p>
                    <p className="mt-2 text-sm font-medium">Diligence: {target.diligence_question}</p>
                  </TableCell>
                  <TableCell className="min-w-[320px]">
                    <div className="space-y-2">
                      <p className="text-sm font-medium">
                        {target.discovery_signal || target.why_now}
                      </p>
                      <p className="text-sm text-muted-foreground">{target.funding_signal}</p>
                      <p className="text-sm text-muted-foreground">{target.traction_signal}</p>
                    </div>
                  </TableCell>
                  <TableCell className="text-right">
                    <p className="text-xl font-semibold">{target.vc_return_score}</p>
                    <p className="text-xs text-muted-foreground">
                      gap {target.pricing_gap_score ?? target.market_score}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      discovery {target.discovery_score ?? target.vc_return_score}
                    </p>
                  </TableCell>
                  <TableCell className="text-right">
                    <p className="font-medium">{target.risk_score}</p>
                    <p className="text-xs text-muted-foreground">
                      momentum {target.momentum_score ?? target.market_score}
                    </p>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}

function PeopleToMessageTable({ people }: { people: PersonToMessage[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>People To Message</CardTitle>
        <CardDescription>{people.length} public LinkedIn profiles from Bright Data sourcing</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Person</TableHead>
              <TableHead>Why Talk</TableHead>
              <TableHead>Message Angle</TableHead>
              <TableHead className="text-right">Priority</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {people.map((person) => (
              <TableRow key={person.id}>
                <TableCell className="min-w-[260px]">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-semibold">{person.name}</p>
                      <Badge variant={person.priority === "high" ? "destructive" : "secondary"}>
                        {person.priority}
                      </Badge>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      {person.role} · {person.company}
                    </p>
                    {person.linkedin_url ? (
                      <a
                        href={person.linkedin_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        LinkedIn <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : null}
                  </div>
                </TableCell>
                <TableCell className="min-w-[280px]">
                  <p className="text-sm text-muted-foreground">{person.source_note}</p>
                </TableCell>
                <TableCell className="min-w-[360px]">
                  <p className="text-sm leading-6">{person.message_angle}</p>
                </TableCell>
                <TableCell className="text-right">
                  <p className="text-xl font-semibold">{person.outreach_score}</p>
                  <p className="text-xs text-muted-foreground">outreach score</p>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function DecisionCenter({
  briefs,
  decisions,
  scheduler,
  liveScheduler,
  onTrack
}: {
  briefs: DecisionBrief[];
  decisions: DecisionRecord[];
  scheduler: DashboardPayload["scheduler"];
  liveScheduler?: DashboardPayload["live_ingest_scheduler"];
  onTrack: (brief: DecisionBrief) => Promise<void>;
}) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div>
              <CardTitle>Decision Center</CardTitle>
              <CardDescription>{briefs.length} interpreted briefs, {decisions.length} tracked decisions</CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={scheduler.enabled ? "default" : "secondary"}>
                BrightData autopilot {scheduler.enabled ? "on" : "off"}
              </Badge>
              <Badge variant="outline">poll {scheduler.poll_seconds}s</Badge>
              {liveScheduler ? (
                <Badge variant={liveScheduler.enabled ? "default" : "secondary"}>
                  source ingest {liveScheduler.enabled ? "on" : "off"}
                </Badge>
              ) : null}
              {liveScheduler ? (
                <Badge variant="outline">ingest {liveScheduler.interval_seconds}s</Badge>
              ) : null}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
            <div className="space-y-3">
              {briefs.map((brief) => {
                const tracked = decisions.find(
                  (decision) => decision.entity_name === brief.entity_name
                );
                return (
                  <div key={brief.id} className="rounded-md border p-4">
                    <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant={brief.decision === "reach_out" ? "destructive" : "secondary"}>
                            {brief.recommendation}
                          </Badge>
                          <Badge variant="outline">{brief.conviction}/100</Badge>
                        </div>
                        <h3 className="mt-3 text-lg font-semibold">{brief.entity_name}</h3>
                        <p className="mt-2 text-sm leading-6">{brief.thesis}</p>
                        <p className="mt-2 text-sm font-medium">{brief.next_action}</p>
                      </div>
                      <Button
                        type="button"
                        variant={tracked ? "outline" : "default"}
                        onClick={() => void onTrack(brief)}
                        disabled={Boolean(tracked)}
                      >
                        <CheckCircle2 />
                        {tracked ? `Tracked v${tracked.current_version}` : "Track Decision"}
                      </Button>
                    </div>
                    <div className="mt-4 grid gap-3 md:grid-cols-3">
                      <div className="rounded-md bg-muted p-3">
                        <p className="text-xs font-medium uppercase text-muted-foreground">Rationale</p>
                        <p className="mt-2 text-sm">{brief.rationale}</p>
                      </div>
                      <div className="rounded-md bg-muted p-3">
                        <p className="text-xs font-medium uppercase text-muted-foreground">Risk</p>
                        <p className="mt-2 text-sm">{brief.risks[0] ?? "No major risk flagged."}</p>
                      </div>
                      <div className="rounded-md bg-muted p-3">
                        <p className="text-xs font-medium uppercase text-muted-foreground">Who To Talk To</p>
                        <p className="mt-2 text-sm">
                          {brief.people[0]
                            ? `${brief.people[0].name}, ${brief.people[0].role}`
                            : "No person mapped yet."}
                        </p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
            <TrackedDecisionsPanel decisions={decisions} />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function TrackedDecisionsPanel({ decisions }: { decisions: DecisionRecord[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Versioned Decisions</CardTitle>
        <CardDescription>Every tracked call keeps its revision history</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="max-h-[680px] space-y-3 overflow-auto pr-2">
          {decisions.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Track a decision brief to create the first versioned investment call.
            </p>
          ) : null}
          {decisions.map((decision) => {
            const latest = decision.versions[0];
            return (
              <div key={decision.id} className="rounded-md border p-3">
                <div className="flex items-center justify-between gap-3">
                  <Badge variant={decision.status === "reach_out" ? "destructive" : "secondary"}>
                    {decision.status}
                  </Badge>
                  <span className="text-sm font-semibold">v{decision.current_version}</span>
                </div>
                <p className="mt-2 font-medium">{decision.entity_name}</p>
                <p className="mt-1 text-sm text-muted-foreground">
                  Conviction {decision.conviction}/100 · updated {formatDateTime(decision.updated_at)}
                </p>
                {latest ? (
                  <p className="mt-2 text-sm">{latest.next_action || latest.recommendation}</p>
                ) : null}
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}

function SourceFeedPanel({ events }: { events: SourceEventRecord[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Source Feed</CardTitle>
        <CardDescription>{events.length} interpreted source events with mapped entities and relationships</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {events.map((event) => (
            <div key={event.id} className="rounded-md border p-4">
              <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">{event.event_type.replace("_", " ")}</Badge>
                    <Badge variant="secondary">{event.score}/100</Badge>
                    <span className="text-xs text-muted-foreground">{formatDateTime(event.occurred_at)}</span>
                  </div>
                  <p className="mt-2 font-semibold">{event.title}</p>
                  <p className="mt-2 text-sm text-muted-foreground">{event.summary}</p>
                  <p className="mt-2 text-sm font-medium">
                    {event.interpretation.why_vc_cares}
                  </p>
                  {event.source_url ? (
                    <a
                      href={event.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                    >
                      Open source <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : null}
                </div>
                <div className="shrink-0 text-right">
                  <p className="text-xs text-muted-foreground">Relationships</p>
                  <p className="text-lg font-semibold">{event.relationships.length}</p>
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                {event.entities.slice(0, 8).map((entity) => (
                  <Badge key={`${event.id}-${entity.id}`} variant="outline">
                    {entity.type}: {entity.name}
                  </Badge>
                ))}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function AlertInbox({
  alerts,
  runAlerts,
  onStatus
}: {
  alerts: AlertRecord[];
  runAlerts: AlertRecord[];
  onStatus: (alertId: string, status: AlertRecord["status"]) => Promise<void>;
}) {
  const merged = mergeAlerts(alerts, runAlerts);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Alert Inbox</CardTitle>
        <CardDescription>{merged.length} passive watch alerts ranked by underwriting impact</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Alert</TableHead>
              <TableHead>Why It Matters</TableHead>
              <TableHead>Evidence</TableHead>
              <TableHead className="text-right">Score</TableHead>
              <TableHead className="text-right">State</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {merged.map((alert) => (
              <TableRow key={alert.id ?? alert.fingerprint}>
                <TableCell className="min-w-[300px]">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={alert.severity === "critical" || alert.severity === "high" ? "destructive" : "secondary"}>
                        {alert.severity}
                      </Badge>
                      <Badge variant="outline">{alert.category.replace("_", " ")}</Badge>
                    </div>
                    <p className="font-semibold">{alert.title}</p>
                    <p className="text-sm text-muted-foreground">{alert.entity_name}</p>
                  </div>
                </TableCell>
                <TableCell className="min-w-[360px]">
                  <p className="text-sm leading-6">{alert.summary}</p>
                  <p className="mt-2 text-sm font-medium">{alert.why}</p>
                </TableCell>
                <TableCell className="min-w-[320px]">
                  <div className="space-y-1">
                    {alert.evidence.slice(0, 3).map((item) => (
                      <p key={item} className="text-sm text-muted-foreground">
                        {item}
                      </p>
                    ))}
                  </div>
                </TableCell>
                <TableCell className="text-right">
                  <p className="text-xl font-semibold">{alert.score}</p>
                  <p className="text-xs text-muted-foreground">{alert.status}</p>
                </TableCell>
                <TableCell className="text-right">
                  {alert.id ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => void onStatus(alert.id, alert.status === "done" ? "open" : "done")}
                    >
                      {alert.status === "done" ? "Reopen" : "Done"}
                    </Button>
                  ) : (
                    <Badge variant="outline">run</Badge>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function EntityGraphPanel({
  graph
}: {
  graph: AnalysisRecord["data"]["entity_graph"];
}) {
  const nodes = graph?.nodes ?? [];
  const edges = graph?.edges ?? [];

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
      <Card>
        <CardHeader>
          <CardTitle>Founder, Buyer, Policy Graph</CardTitle>
          <CardDescription>{nodes.length} nodes connected by {edges.length} underwriting edges</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 md:grid-cols-2">
            {nodes.slice(0, 18).map((node) => (
              <div key={node.id} className="rounded-md border p-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={node.type === "policy" ? "destructive" : node.type === "person" ? "secondary" : "outline"}>
                        {node.type}
                      </Badge>
                      <p className="font-medium">{node.label}</p>
                    </div>
                    <p className="mt-1 text-sm text-muted-foreground">{node.subtitle}</p>
                    {node.url ? (
                      <a
                        href={node.url}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        Open <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : null}
                  </div>
                  <p className="shrink-0 text-lg font-semibold">{node.score}</p>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Strongest Edges</CardTitle>
          <CardDescription>What connects the underwriting case</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="max-h-[620px] space-y-3 overflow-auto pr-2">
            {edges.slice(0, 24).map((edge) => {
              const from = nodes.find((node) => node.id === edge.from);
              const to = nodes.find((node) => node.id === edge.to);
              return (
                <div key={edge.id} className="rounded-md border p-3">
                  <div className="flex items-center justify-between gap-3">
                    <Badge variant="outline">{edge.label}</Badge>
                    <span className="text-sm font-semibold">{edge.strength}</span>
                  </div>
                  <p className="mt-2 text-sm">
                    {from?.label ?? edge.from} → {to?.label ?? edge.to}
                  </p>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function PolicySignalsTable({
  policies,
  impacts
}: {
  policies: PolicySignal[];
  impacts: NonNullable<AnalysisRecord["data"]["policy_impacts"]>;
}) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>State Policy Signals</CardTitle>
          <CardDescription>{policies.length} state or multi-state policy objects</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Policy</TableHead>
                <TableHead>Impact</TableHead>
                <TableHead>Opportunity / Risk</TableHead>
                <TableHead className="text-right">Score</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {policies.map((policy) => (
                <TableRow key={policy.id}>
                  <TableCell className="min-w-[300px]">
                    <div className="space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={policy.posture === "headwind" ? "destructive" : policy.posture === "tailwind" ? "default" : "secondary"}>
                          {policy.posture}
                        </Badge>
                        <Badge variant="outline">{policy.state}</Badge>
                      </div>
                      <p className="font-semibold">{policy.title}</p>
                      <p className="text-sm text-muted-foreground">
                        {policy.policy_area} · {policy.status} · {formatDate(policy.effective_date)}
                      </p>
                      <a
                        href={policy.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        Open source <ExternalLink className="h-3 w-3" />
                      </a>
                    </div>
                  </TableCell>
                  <TableCell className="max-w-md text-sm text-muted-foreground">
                    {policy.summary}
                  </TableCell>
                  <TableCell className="min-w-[360px]">
                    <p className="text-sm">{policy.opportunity}</p>
                    <p className="mt-2 text-sm text-muted-foreground">{policy.risk}</p>
                  </TableCell>
                  <TableCell className="text-right">
                    <p className="text-xl font-semibold">{policy.impact_score}</p>
                    <p className="text-xs text-muted-foreground">{policy.confidence}% confidence</p>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Policy To Company Impacts</CardTitle>
          <CardDescription>{impacts.length} company-level policy edges</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {impacts.map((impact) => (
              <div key={impact.id} className="rounded-md border p-3">
                <div className="flex items-center justify-between gap-3">
                  <Badge variant={impact.posture === "headwind" ? "destructive" : "secondary"}>
                    {impact.state}
                  </Badge>
                  <span className="text-sm font-semibold">{impact.score}</span>
                </div>
                <p className="mt-2 font-medium">{impact.company}</p>
                <p className="mt-1 text-sm text-muted-foreground">{impact.policy_title}</p>
                <p className="mt-2 text-sm">{impact.summary}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function ThesisWatchesPanel({
  watches,
  onRun,
  busy
}: {
  watches: DashboardPayload["watches"];
  onRun: (watchId?: string) => Promise<void>;
  busy: boolean;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Persistent Thesis Watches</CardTitle>
        <CardDescription>{watches.length} passive agents with saved thesis state</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {watches.map((watch) => (
            <div key={watch.id} className="rounded-md border p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold">{watch.name}</p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {watch.config.discovery_mode} · {watch.cadence} · threshold {watch.config.alert_threshold}
                  </p>
                </div>
                <StatusDot active={watch.active} />
              </div>
              <p className="mt-3 line-clamp-3 text-sm text-muted-foreground">
                {watch.config.thesis}
              </p>
              <p className="mt-3 text-xs text-muted-foreground">
                Last run: {watch.last_run_at ? formatDateTime(watch.last_run_at) : "Never"}
              </p>
              <Button
                type="button"
                className="mt-4 w-full"
                variant="outline"
                onClick={() => void onRun(watch.id)}
                disabled={busy}
              >
                {busy ? <Loader2 className="animate-spin" /> : <Bell />}
                Run Watch
              </Button>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function ContractsTable({ contracts }: { contracts: ContractRecord[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Contract Watchlist</CardTitle>
        <CardDescription>{contracts.length} procurement objects</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Opportunity</TableHead>
              <TableHead>Buyer</TableHead>
              <TableHead>Value</TableHead>
              <TableHead>Due</TableHead>
              <TableHead className="text-right">Impact</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {contracts.map((contract) => (
              <TableRow key={`${contract.title}-${contract.buyer}`}>
                <TableCell className="min-w-[320px]">
                  <p className="font-medium">{contract.title}</p>
                  <p className="text-sm text-muted-foreground">{contract.related_sector}</p>
                </TableCell>
                <TableCell>
                  <p className="font-medium">{contract.buyer}</p>
                  <p className="text-sm text-muted-foreground">{contract.agency}</p>
                </TableCell>
                <TableCell>{contract.value_band}</TableCell>
                <TableCell>{formatDate(contract.due_date)}</TableCell>
                <TableCell className="text-right font-semibold">{contract.impact_score}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function CompaniesTable({
  companies
}: {
  companies: AnalysisRecord["data"]["companies"];
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Company And Buyer Exposure</CardTitle>
        <CardDescription>{companies.length} diligence targets</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Role</TableHead>
              <TableHead className="text-right">Demand</TableHead>
              <TableHead className="text-right">Risk</TableHead>
              <TableHead>Rationale</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {companies.map((company) => (
              <TableRow key={company.name}>
                <TableCell className="font-medium">{company.name}</TableCell>
                <TableCell>{company.role}</TableCell>
                <TableCell className="text-right font-semibold">{company.demand_score}</TableCell>
                <TableCell className="text-right">{company.supply_risk}</TableCell>
                <TableCell className="max-w-xl text-sm text-muted-foreground">
                  {company.rationale}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function JobsPanel({ jobs }: { jobs: JobRecord[] }) {
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
      <Card>
        <CardHeader>
          <CardTitle>Agent Jobs</CardTitle>
          <CardDescription>{jobs.length} tracked runs</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Job</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Stage</TableHead>
                <TableHead>Updated</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {jobs.map((job) => (
                <TableRow key={job.id}>
                  <TableCell className="font-mono text-xs">{job.id}</TableCell>
                  <TableCell>
                    <StatusBadge status={job.status} />
                  </TableCell>
                  <TableCell>{job.progress.stage ?? "queued"}</TableCell>
                  <TableCell>{formatDateTime(job.updated_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Latest Agent Events</CardTitle>
          <CardDescription>Collector and synthesis activity</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="max-h-[430px] space-y-3 overflow-auto pr-2">
            {jobs.flatMap((job) => job.events.slice(-4)).slice(-14).reverse().map((event) => (
              <div key={event.id} className="rounded-md border p-3">
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-sm font-medium">{event.agent}</p>
                  <span className="shrink-0 text-xs text-muted-foreground">
                    {formatDateTime(event.timestamp)}
                  </span>
                </div>
                <p className="mt-1 text-sm text-muted-foreground">{event.message}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function HistoryPanel({
  analyses,
  selectedId,
  onSelect
}: {
  analyses: AnalysisRecord[];
  selectedId?: string;
  onSelect: (analysis: AnalysisRecord) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Past Analyses</CardTitle>
        <CardDescription>{analyses.length} stored intelligence objects</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {analyses.map((analysis) => (
            <button
              key={analysis.id}
              type="button"
              onClick={() => onSelect(analysis)}
              className={cn(
                "rounded-md border bg-card p-4 text-left transition-colors hover:bg-muted/60",
                selectedId === analysis.id && "border-primary ring-2 ring-primary/20"
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <p className="min-w-0 truncate font-medium">{analysis.title}</p>
                <Badge variant={analysis.data.mode === "live" ? "default" : "secondary"}>
                  {analysis.data.mode}
                </Badge>
              </div>
              <p className="mt-2 line-clamp-3 text-sm text-muted-foreground">
                {analysis.summary}
              </p>
              <p className="mt-3 text-xs text-muted-foreground">
                {formatDateTime(analysis.created_at)}
              </p>
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function EmptyState({ onRun, busy }: { onRun: () => Promise<void>; busy: boolean }) {
  return (
    <Card>
      <CardContent className="flex min-h-[520px] flex-col items-center justify-center p-8 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-md bg-primary/10 text-primary">
          <BarChart3 className="h-7 w-7" />
        </div>
        <h2 className="mt-5 text-2xl font-semibold">No analysis yet</h2>
        <p className="mt-2 max-w-xl text-sm leading-6 text-muted-foreground">
          Launch an agent run to create the first supply and demand intelligence object.
        </p>
        <Button type="button" className="mt-5" onClick={() => void onRun()} disabled={busy}>
          {busy ? <Loader2 className="animate-spin" /> : <Play />}
          Run Analysis
        </Button>
      </CardContent>
    </Card>
  );
}

function SignalTypeBadge({ type }: { type: SignalRecord["signal_type"] }) {
  const variant =
    type === "risk" ? "destructive" : type === "procurement" ? "secondary" : "outline";
  return <Badge variant={variant}>{type}</Badge>;
}

function StatusBadge({ status }: { status: JobRecord["status"] }) {
  const icon = {
    queued: Clock3,
    running: Loader2,
    succeeded: CheckCircle2,
    failed: XCircle
  }[status];
  const Icon = icon;
  const variant =
    status === "failed" ? "destructive" : status === "succeeded" ? "default" : "outline";

  return (
    <Badge variant={variant} className="gap-1">
      <Icon className={cn("h-3.5 w-3.5", status === "running" && "animate-spin")} />
      {status}
    </Badge>
  );
}

function StatusDot({ active }: { active: boolean }) {
  return (
    <span
      className={cn(
        "mt-1 h-2.5 w-2.5 shrink-0 rounded-full",
        active ? "bg-primary" : "bg-muted-foreground"
      )}
    />
  );
}

function toRequest(form: FormState): AnalysisRequest {
  return {
    sectors: splitList(form.sectors),
    geographies: splitList(form.geographies),
    keywords: splitList(form.keywords),
    horizon: form.horizon,
    live_scrape: form.live_scrape,
    source_mix: form.source_mix,
    notes: form.notes.trim() || null
  };
}

function toStartupScoutRequest(form: ScoutFormState): StartupScoutRequest {
  return {
    thesis: form.thesis.trim(),
    sources: ["TechCrunch", "Y Combinator"],
    themes: splitList(form.themes),
    stage_focus: form.stage_focus,
    discovery_mode: form.discovery_mode,
    max_targets: form.max_targets,
    live_scrape: form.live_scrape,
    notes: form.notes.trim() || null
  };
}

function toThesisWatchRequest(form: WatchFormState): ThesisWatchRequest {
  return {
    name: form.name.trim(),
    thesis: form.thesis.trim(),
    themes: splitList(form.themes),
    geographies: ["United States"],
    policy_states: splitList(form.policy_states),
    discovery_mode: form.discovery_mode,
    cadence: form.cadence,
    alert_threshold: Math.max(0, Math.min(100, form.alert_threshold)),
    active: true,
    live_scrape: form.live_scrape,
    notes: form.notes.trim() || null
  };
}

function toLiveIngestRequest(form: LiveIngestFormState): LiveIngestRequest {
  return {
    categories: form.categories,
    countries: form.countries,
    keywords: splitList(form.keywords),
    max_articles: form.max_articles,
    live_scrape: form.live_scrape,
    notes: form.notes.trim() || null
  };
}

function splitList(value: string) {
  return value
    .split(/[,;\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function replaceJob(jobs: JobRecord[], job: JobRecord) {
  const without = jobs.filter((item) => item.id !== job.id);
  return [job, ...without].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );
}

function replaceDecision(decisions: DecisionRecord[], decision: DecisionRecord) {
  const without = decisions.filter((item) => item.id !== decision.id);
  return [decision, ...without].sort(
    (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  );
}

function mergeAlerts(stored: AlertRecord[], runAlerts: AlertRecord[]) {
  const byFingerprint = new Map<string, AlertRecord>();
  for (const alert of [...runAlerts, ...stored]) {
    const key = alert.fingerprint || alert.id;
    const existing = byFingerprint.get(key);
    if (!existing || alert.status !== "open") {
      byFingerprint.set(key, alert);
    }
  }
  return Array.from(byFingerprint.values()).sort((a, b) => b.score - a.score);
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    year: "numeric"
  }).format(new Date(value));
}

function formatDateTime(value: string) {
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(new Date(value));
}

function truncate(value: string, max: number) {
  if (value.length <= max) {
    return value;
  }
  return `${value.slice(0, max - 1)}...`;
}

function asRecords(value: unknown): Record<string, unknown>[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.filter(
    (item): item is Record<string, unknown> =>
      typeof item === "object" && item !== null && !Array.isArray(item)
  );
}

function asStrings(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.map((item) => String(item)).filter(Boolean);
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined) {
    return "";
  }
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return String(value);
  }
  if (Array.isArray(value)) {
    return value.map((item) => formatCell(item)).filter(Boolean).join(", ");
  }
  if (typeof value === "object") {
    const record = value as Record<string, unknown>;
    return Object.entries(record)
      .slice(0, 4)
      .map(([key, item]) => `${key}: ${formatCell(item)}`)
      .join("; ");
  }
  return String(value);
}
