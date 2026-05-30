"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent, ReactNode } from "react";
import {
  CalendarDays,
  CircleDollarSign,
  ExternalLink,
  Github,
  Handshake,
  Loader2,
  MessageSquareText,
  Move,
  Network,
  RefreshCw,
  Save,
  Search,
  Send,
  Settings,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trophy,
  Upload,
  UserRound,
  UsersRound,
  ZoomIn,
  ZoomOut
} from "lucide-react";

import {
  AnalysisRecord,
  DashboardPayload,
  EntityFeedbackRecord,
  EntityFeedbackSentiment,
  JobRecord,
  NetworkEcosystemConfig,
  NetworkEcosystemRequest,
  acquisitionStreamUrl,
  createNetworkEcosystemJob,
  getNetworkEcosystemDashboard,
  getNetworkEcosystemConfig,
  saveNetworkEcosystemConfig,
  saveNetworkEntityFeedback
} from "@/lib/api";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";

type EcosystemProfile = {
  profile_url?: string;
  display_name?: string;
  headline?: string;
  current_company?: string;
  location?: string;
  followers?: string;
  connections?: string;
  about?: string;
  hashtags?: string[];
  activity?: Array<Record<string, unknown>>;
};

type GithubProfile = {
  profile_url?: string;
  username?: string;
  display_name?: string;
  bio?: string;
  location?: string;
  followers?: string;
  following?: string;
  repositories_count?: string;
  stars_count?: string;
  organizations?: Array<{ name?: string; url?: string; source?: string }>;
  links?: Array<{ name?: string; label?: string; url?: string }>;
  repositories?: GithubProject[];
};

type GithubProject = {
  id: string;
  name: string;
  full_name: string;
  owner?: string;
  url?: string;
  description?: string;
  language?: string;
  stars?: string;
  forks?: string;
  watchers?: string;
  topics?: string[];
  signals?: string[];
  readme_excerpt?: string;
  evidence?: string[];
  score?: number;
};

type HackathonProject = {
  id: string;
  title: string;
  platform?: string;
  source_kind?: string;
  source_url?: string;
  summary?: string;
  tagline?: string;
  hackathon?: string;
  team_name?: string;
  makers?: Array<{ name?: string; url?: string; source?: string }>;
  github_url?: string;
  youtube_url?: string;
  demo_url?: string;
  live_url?: string;
  tech_tags?: string[];
  themes?: string[];
  score?: number;
  github_project_id?: string;
  github_repo?: GithubProject;
  evidence?: string[];
};

type EcosystemPerson = {
  id: string;
  name: string;
  role?: string;
  organization?: string;
  source?: string;
  linkedin_url?: string;
  github_url?: string;
  related_project_github_url?: string;
  profile_discovery?: {
    confidence?: number;
    linkedin_score?: number;
    github_score?: number;
    linkedin_evidence?: string;
    github_evidence?: string;
  };
  gravity?: number;
  why?: string;
};

type EcosystemOrg = {
  id: string;
  name: string;
  type?: string;
  source?: string;
  gravity?: number;
  why?: string;
  connection_count?: number;
};

type EcosystemCluster = {
  id: string;
  label: string;
  score?: number;
  summary?: string;
  keywords?: string[];
  people?: EcosystemPerson[];
  organizations?: EcosystemOrg[];
};

type EventConcept = {
  id: string;
  name: string;
  event_type?: string;
  score?: number;
  audience?: string;
  why_this_room?: string;
  format?: string;
  anchor_people?: string[];
  anchor_organizations?: string[];
  anchor_projects?: string[];
  anchor_hackathon_projects?: string[];
  sponsor_value?: string;
  run_of_show?: string[];
  first_invites?: string[];
  success_metric?: string;
  market_examples?: SourceEventBrief[];
  source_event_ids?: string[];
};

type SourceEventBrief = {
  id: string;
  title: string;
  source_url?: string;
  platform?: string;
  source_kind?: string;
  event_type?: string;
  status?: string;
  location?: string;
  presented_by?: string[];
  hosted_by?: string[];
  organizer_people?: string[];
  organizer_organizations?: string[];
  summary?: string;
  themes?: string[];
  score?: number;
  evidence?: string[];
};

type SponsorHypothesis = {
  id: string;
  name: string;
  type?: string;
  fit_score?: number;
  why_compatible?: string;
  activation?: string;
  warm_path?: string;
  first_ask?: string;
  compatible_event_ids?: string[];
};

type WarmPath = {
  id: string;
  target_name: string;
  target_type?: string;
  path?: string[];
  relationship?: string;
  strength?: number;
  ask?: string;
  why?: string;
};

type ActionPlay = {
  id: string;
  title: string;
  play_type?: string;
  priority?: "high" | "medium" | "low" | string;
  score?: number;
  target_type?: string;
  target_name: string;
  target_role?: string;
  source_event_id?: string;
  source_event_title?: string;
  source_url?: string;
  decision?: string;
  why_now?: string;
  next_action?: string;
  success_metric?: string;
  evidence?: string[];
  linked_people?: Array<{ name?: string; role?: string }>;
  linked_organizations?: string[];
  sponsor_targets?: string[];
  status?: string;
};

type EcosystemGraphNode = {
  id: string;
  type: "user" | "person" | "organization" | "theme" | "event" | "sponsor" | string;
  label: string;
  score?: number;
};

type EcosystemGraphEdge = {
  id: string;
  from: string;
  to: string;
  type?: string;
  label?: string;
  strength?: number;
};

type EcosystemData = {
  kind?: string;
  mode?: string;
  generated_at?: string;
  executive_summary?: string;
  user_profile?: EcosystemProfile;
  github_profile?: GithubProfile;
  github_projects?: GithubProject[];
  hackathon_projects?: HackathonProject[];
  network_inputs?: {
    connections_imported?: number;
    location?: string;
    event_budget?: string;
    goals?: string[];
    privacy_note?: string;
  };
  kpis?: Record<string, number>;
  network_clusters?: EcosystemCluster[];
  people?: EcosystemPerson[];
  organizations?: EcosystemOrg[];
  event_concepts?: EventConcept[];
  event_sources?: SourceEventBrief[];
  event_organizers?: Array<Record<string, unknown>>;
  sponsor_hypotheses?: SponsorHypothesis[];
  warm_paths?: WarmPath[];
  action_plays?: ActionPlay[];
  ecosystem_graph?: {
    nodes?: EcosystemGraphNode[];
    edges?: EcosystemGraphEdge[];
  };
  memory?: {
    enabled?: boolean;
    iteration?: number;
    new_nodes?: number;
    reinforced_nodes?: number;
    carried_nodes?: number;
    stale_nodes?: number;
    correction_log?: string[];
    expansion_queries?: Record<string, string[]>;
  };
  search_frontier?: {
    branch_plan?: Array<{
      mode?: string;
      target?: string;
      query?: string;
      reason?: string;
    }>;
    new_event_sources?: number;
    new_hackathon_projects?: number;
    new_github_repositories?: number;
    traversed_pages?: number;
    traversal_event_sources?: number;
    traversal_hackathon_projects?: number;
    traversal_github_repositories?: number;
  };
  hackathon_discovery?: {
    agent?: string;
    search_plan?: Array<{ mode?: string; target?: string; query?: string; reason?: string }>;
    listing_pages?: Array<{ url?: string; title?: string; project_urls?: string[] }>;
    discovered_project_urls?: string[];
    projects_added?: number;
    repos_added?: number;
    events_added?: number;
  };
  people_profile_discovery?: {
    agent?: string;
    search_plan?: Array<{ person_id?: string; name?: string; platform?: string; query?: string }>;
    matches?: Array<Record<string, unknown>>;
    people_enriched?: number;
    linkedin_matches?: number;
    github_matches?: number;
  };
  site_traversal?: {
    pages?: Array<{
      url?: string;
      title?: string;
      depth?: number;
      parsed_as?: string;
      links_followed?: Array<{ url?: string; label?: string; score?: number }>;
      evidence_excerpt?: string;
    }>;
  };
  recommended_actions?: Array<{
    priority?: string;
    action?: string;
    why?: string;
  }>;
  stored_decisions?: Array<Record<string, unknown>>;
};

type PositionedNode = EcosystemGraphNode & {
  x: number;
  y: number;
};

type GraphNodeFilter = "person" | "organization" | "github_project" | "hackathon_project" | "theme" | "source_event" | "event" | "sponsor";

type SelectedEntity =
  | { kind: "person"; item: EcosystemPerson }
  | { kind: "organization"; item: EcosystemOrg }
  | { kind: "cluster"; item: EcosystemCluster }
  | { kind: "event"; item: EventConcept }
  | { kind: "source_event"; item: SourceEventBrief }
  | { kind: "github_project"; item: GithubProject }
  | { kind: "hackathon_project"; item: HackathonProject }
  | { kind: "sponsor"; item: SponsorHypothesis }
  | { kind: "action_play"; item: ActionPlay }
  | { kind: "path"; item: WarmPath }
  | { kind: "graph"; item: EcosystemGraphNode };

type FeedbackTarget = {
  entity_id: string;
  entity_type: string;
  entity_label: string;
  source: Record<string, unknown>;
};

type FeedbackDraft = {
  sentiment: EntityFeedbackSentiment;
  note: string;
};

const emptyDashboard: DashboardPayload = {
  latest_analysis: null,
  jobs: [],
  analyses: [],
  watches: [],
  alerts: [],
  source_events: [],
  people_index: [],
  decisions: [],
  scheduler: {
    enabled: false,
    poll_seconds: 0,
    due_interval_seconds: 0,
    last_tick_at: null,
    last_job_id: null,
    last_error: null
  }
};

const defaultGoals = [
  "understand network position",
  "design high-leverage events",
  "find compatible sponsors",
  "identify warm paths"
];

const defaultEventSourceUrls: string[] = [];

const defaultEventSearchTerms = [
  'site:lu.ma "AI" upcoming "Hosted By"',
  'site:luma.com "AI" upcoming "Hosted By"',
  'site:lu.ma "AI" "Past Event" "Hosted By"',
  'site:cerebralvalley.ai/e "AI" "Upcoming"'
];

const defaultHackathonSearchTerms = [
  "site:devpost.com/software AI hackathon github youtube",
  'site:devpost.com/software "Built With" "Try it out" "github.com"',
  'site:devpost.com/hackathons AI hackathon "prizes"',
  'site:lablab.ai/ai-hackathons "Github" "Demo" AI',
  'site:lablab.ai/ai-hackathons "Upcoming AI Hackathons"',
  'site:lablab.ai/apps "Github" "Demo"',
  'site:lablab.ai/u/ "GitHub:" "Demo video:"'
];

const graphWidth = 1200;
const graphHeight = 760;
const maxRenderedGraphEdges = 420;
const showEventSources = false;
const typeOrder = ["user", "person", "organization", "github_project", "hackathon_project", "theme", "event", "sponsor", "source_event"];
const defaultGraphFilters: GraphNodeFilter[] = [
  "person",
  "organization",
  "github_project",
  "hackathon_project",
  "theme",
  "event",
  "sponsor"
];

function linesToText(values?: string[]) {
  return (values ?? []).join("\n");
}

function textToLines(value: string) {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function boundedNumber(value: number, fallback: number, min: number, max: number) {
  if (!Number.isFinite(value)) {
    return fallback;
  }
  return Math.max(min, Math.min(max, Math.round(value)));
}

function stableCoordinate(value: number) {
  return Math.round(value * 1000) / 1000;
}

function coordinateValue(value: number) {
  return stableCoordinate(value).toFixed(3);
}

function pixelValue(value: number) {
  return `${coordinateValue(value)}px`;
}

function isPanIgnoredTarget(target: EventTarget | null) {
  return target instanceof Element && Boolean(target.closest("button,a,input,textarea,select,[data-pan-ignore='true']"));
}

type NetworkEcosystemWorkspaceProps = {
  initialDashboard?: DashboardPayload | null;
};

export function NetworkEcosystemWorkspace({ initialDashboard = null }: NetworkEcosystemWorkspaceProps) {
  const initialSyncedAt =
    initialDashboard?.latest_network_ecosystem?.created_at ??
    initialDashboard?.latest_analysis?.created_at ??
    null;
  const [dashboard, setDashboard] = useState<DashboardPayload>(() => initialDashboard ?? emptyDashboard);
  const [profileQuery, setProfileQuery] = useState("isayahc");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [githubUsername, setGithubUsername] = useState("isayahc");
  const [githubUrl, setGithubUrl] = useState("");
  const [connectionsCsv, setConnectionsCsv] = useState("");
  const [goalsText, setGoalsText] = useState(linesToText(defaultGoals));
  const [location, setLocation] = useState("New York City");
  const [eventBudget, setEventBudget] = useState<NetworkEcosystemRequest["event_budget"]>("scrappy");
  const [maxConnections, setMaxConnections] = useState(250);
  const [maxGithubRepos, setMaxGithubRepos] = useState(6);
  const [maxHackathonProjects, setMaxHackathonProjects] = useState(18);
  const [liveEnrichment, setLiveEnrichment] = useState(true);
  const [eventSourceUrlsText, setEventSourceUrlsText] = useState(linesToText(defaultEventSourceUrls));
  const [eventSearchTermsText, setEventSearchTermsText] = useState(linesToText(defaultEventSearchTerms));
  const [githubSearchTermsText, setGithubSearchTermsText] = useState("");
  const [hackathonProjectUrlsText, setHackathonProjectUrlsText] = useState("");
  const [hackathonSearchTermsText, setHackathonSearchTermsText] = useState(linesToText(defaultHackathonSearchTerms));
  const [notes, setNotes] = useState("Find where this network can create investable rooms, sponsor demand, and warm paths.");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [manualSelection, setManualSelection] = useState<SelectedEntity | null>(null);
  const [loading, setLoading] = useState(!initialDashboard?.latest_network_ecosystem);
  const [configLoading, setConfigLoading] = useState(true);
  const [configSaving, setConfigSaving] = useState(false);
  const [configSavedAt, setConfigSavedAt] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(initialSyncedAt);
  const [zoom, setZoom] = useState(1);
  const [graphQuery, setGraphQuery] = useState("");
  const [visibleGraphTypes, setVisibleGraphTypes] = useState<GraphNodeFilter[]>(defaultGraphFilters);
  const [feedbackDraft, setFeedbackDraft] = useState<FeedbackDraft>({ sentiment: "neutral", note: "" });
  const [feedbackSaving, setFeedbackSaving] = useState(false);
  const [feedbackSavedAt, setFeedbackSavedAt] = useState<string | null>(null);
  const inFlight = useRef(false);
  const graphViewportRef = useRef<HTMLDivElement | null>(null);
  const panState = useRef<{
    pointerId: number;
    startX: number;
    startY: number;
    scrollLeft: number;
    scrollTop: number;
  } | null>(null);
  const centeredGraphId = useRef<string | null>(null);
  const [isPanning, setIsPanning] = useState(false);

  const latestNetwork =
    dashboard.latest_network_ecosystem ??
    dashboard.analyses.find((analysis) => analysis.data?.kind === "network_ecosystem") ??
    null;
  const data = (latestNetwork?.data ?? null) as EcosystemData | null;
  const activeJob = useMemo(() => {
    return dashboard.jobs.find((job) => {
      return job.request?.kind === "network_ecosystem" && ["queued", "running"].includes(job.status);
    });
  }, [dashboard.jobs]);

  const applyNetworkConfig = useCallback((config: NetworkEcosystemConfig) => {
    setProfileQuery(config.profile_query || "isayahc");
    setLinkedinUrl(config.linkedin_url ?? "");
    setGithubUsername(config.github_username ?? "");
    setGithubUrl(config.github_url ?? "");
    setConnectionsCsv(config.connections_csv ?? "");
    setGoalsText(linesToText(config.goals?.length ? config.goals : defaultGoals));
    setLocation(config.location || "New York City");
    setEventBudget(config.event_budget ?? "scrappy");
    setMaxConnections(config.max_connections ?? 250);
    setMaxGithubRepos(config.max_github_repos ?? 6);
    setMaxHackathonProjects(config.max_hackathon_projects ?? 18);
    setLiveEnrichment(config.live_enrichment ?? true);
    setEventSourceUrlsText(linesToText(config.event_source_urls?.length ? config.event_source_urls : defaultEventSourceUrls));
    setEventSearchTermsText(linesToText(config.event_search_terms?.length ? config.event_search_terms : defaultEventSearchTerms));
    setGithubSearchTermsText(linesToText(config.github_search_terms ?? []));
    setHackathonProjectUrlsText(linesToText(config.hackathon_project_urls ?? []));
    setHackathonSearchTermsText(linesToText(config.hackathon_search_terms?.length ? config.hackathon_search_terms : defaultHackathonSearchTerms));
    setNotes(config.notes ?? "Find where this network can create investable rooms, sponsor demand, and warm paths.");
  }, []);

  const buildNetworkConfig = useCallback((): NetworkEcosystemConfig => {
    const cleanProfile = profileQuery.trim() || "isayahc";
    const cleanGithubUsername = githubUsername.trim().replace(/^@/, "");
    const fallbackGithubUsername = cleanProfile.replace(/^@/, "");
    const githubSearchTerms = textToLines(githubSearchTermsText);
    return {
      profile_query: cleanProfile,
      linkedin_url: linkedinUrl.trim() || null,
      github_username: cleanGithubUsername || fallbackGithubUsername || null,
      github_url: githubUrl.trim() || null,
      github_urls: githubUrl.trim() ? [githubUrl.trim()] : [],
      connections_csv: connectionsCsv.trim() || null,
      goals: textToLines(goalsText).length ? textToLines(goalsText) : defaultGoals,
      location: location.trim() || "New York City",
      event_budget: eventBudget,
      max_connections: boundedNumber(maxConnections, 250, 0, 3000),
      max_github_repos: boundedNumber(maxGithubRepos, 6, 0, 20),
      max_hackathon_projects: boundedNumber(maxHackathonProjects, 18, 0, 60),
      live_enrichment: liveEnrichment,
      event_source_urls: showEventSources ? textToLines(eventSourceUrlsText) : [],
      event_search_terms: textToLines(eventSearchTermsText),
      github_search_terms: githubSearchTerms.length
        ? githubSearchTerms
        : [
            `site:github.com "${cleanProfile}" GitHub`,
            `site:github.com/${cleanGithubUsername || fallbackGithubUsername || "isayahc"} repositories`
          ],
      hackathon_project_urls: textToLines(hackathonProjectUrlsText),
      hackathon_search_terms: textToLines(hackathonSearchTermsText),
      notes: notes.trim() || null
    };
  }, [
    connectionsCsv,
    eventBudget,
    eventSearchTermsText,
    eventSourceUrlsText,
    githubSearchTermsText,
    githubUrl,
    githubUsername,
    goalsText,
    hackathonProjectUrlsText,
    hackathonSearchTermsText,
    linkedinUrl,
    liveEnrichment,
    location,
    maxConnections,
    maxGithubRepos,
    maxHackathonProjects,
    notes,
    profileQuery
  ]);

  const loadNetworkConfig = useCallback(async () => {
    setConfigLoading(true);
    try {
      const record = await getNetworkEcosystemConfig();
      applyNetworkConfig(record.config);
      setConfigSavedAt(record.updated_at);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load saved config");
    } finally {
      setConfigLoading(false);
    }
  }, [applyNetworkConfig]);

  const saveCurrentConfig = async () => {
    setConfigSaving(true);
    setError(null);
    try {
      const record = await saveNetworkEcosystemConfig(buildNetworkConfig());
      applyNetworkConfig(record.config);
      setConfigSavedAt(record.updated_at);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save config");
    } finally {
      setConfigSaving(false);
    }
  };

  const loadDashboard = useCallback(async (manual = false) => {
    if (inFlight.current) {
      return;
    }
    inFlight.current = true;
    if (manual) {
      setRefreshing(true);
    }
    try {
      const payload = await getNetworkEcosystemDashboard();
      setDashboard(payload);
      setLastSyncedAt(new Date().toISOString());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load network ecosystem");
    } finally {
      setLoading(false);
      setRefreshing(false);
      inFlight.current = false;
    }
  }, []);

  useEffect(() => {
    void loadNetworkConfig();
  }, [loadNetworkConfig]);

  useEffect(() => {
    void loadDashboard(false);
    const stream = new EventSource(acquisitionStreamUrl());
    stream.addEventListener("dashboard", (event) => {
      try {
        const payload = JSON.parse(event.data) as { dashboard?: DashboardPayload };
        if (payload.dashboard) {
          setDashboard(payload.dashboard);
          setLastSyncedAt(new Date().toISOString());
          setLoading(false);
          setError(null);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to read live stream");
      }
    });
    stream.addEventListener("dashboard_changed", () => {
      void loadDashboard(false);
    });
    stream.onerror = () => {
      window.setTimeout(() => void loadDashboard(false), 4000);
    };
    const fallback = window.setInterval(() => void loadDashboard(false), 10000);
    return () => {
      stream.close();
      window.clearInterval(fallback);
    };
  }, [loadDashboard]);

  useEffect(() => {
    setRunning(Boolean(activeJob));
  }, [activeJob]);

  const activeSourceEventIds = useMemo(() => {
    return new Set((data?.event_sources ?? []).filter((event) => !isPastSourceEvent(event)).map((event) => event.id));
  }, [data]);

  const filteredGraph = useMemo(() => {
    const nodes = data?.ecosystem_graph?.nodes ?? [];
    const edges = data?.ecosystem_graph?.edges ?? [];
    const visible = new Set(visibleGraphTypes);
    const query = graphQuery.trim().toLowerCase();
    const filteredNodes = nodes.filter((node) => {
      if (node.type === "user") {
        return true;
      }
      if (node.type === "source_event" && !showEventSources) {
        return false;
      }
      if (node.type === "source_event" && !activeSourceEventIds.has(node.id)) {
        return false;
      }
      if (!visible.has(node.type as GraphNodeFilter)) {
        return false;
      }
      if (!query) {
        return true;
      }
      return `${node.label} ${node.type}`.toLowerCase().includes(query);
    });
    const visibleIds = new Set(filteredNodes.map((node) => node.id));
    return {
      nodes: filteredNodes,
      edges: edges.filter((edge) => visibleIds.has(edge.from) && visibleIds.has(edge.to))
    };
  }, [activeSourceEventIds, data, graphQuery, visibleGraphTypes]);

  const positionedGraph = useMemo(() => {
    return positionGraph(filteredGraph.nodes, filteredGraph.edges);
  }, [filteredGraph]);
  const renderedGraphWidth = stableCoordinate(graphWidth * zoom);
  const renderedGraphHeight = stableCoordinate(graphHeight * zoom);

  const centerGraphView = useCallback(
    (behavior: ScrollBehavior = "smooth") => {
      const viewport = graphViewportRef.current;
      if (!viewport) {
        return;
      }
      const anchor = positionedGraph.nodes.find((node) => node.type === "user") ?? positionedGraph.nodes[0];
      const targetX = (anchor?.x ?? graphWidth / 2) * zoom;
      const targetY = (anchor?.y ?? graphHeight / 2) * zoom;
      viewport.scrollTo({
        left: Math.max(0, targetX - viewport.clientWidth / 2),
        top: Math.max(0, targetY - viewport.clientHeight / 2),
        behavior
      });
    },
    [positionedGraph.nodes, zoom]
  );

  useEffect(() => {
    if (loading || !latestNetwork?.id || centeredGraphId.current === latestNetwork.id) {
      return;
    }
    centeredGraphId.current = latestNetwork.id;
    window.requestAnimationFrame(() => centerGraphView("auto"));
  }, [centerGraphView, latestNetwork?.id, loading]);

  const handleGraphPointerDown = useCallback((event: ReactPointerEvent<HTMLDivElement>) => {
    if (event.button !== 0 || isPanIgnoredTarget(event.target)) {
      return;
    }
    const viewport = graphViewportRef.current;
    if (!viewport) {
      return;
    }
    panState.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      scrollLeft: viewport.scrollLeft,
      scrollTop: viewport.scrollTop
    };
    viewport.setPointerCapture(event.pointerId);
    setIsPanning(true);
    event.preventDefault();
  }, []);

  const handleGraphPointerMove = useCallback((event: ReactPointerEvent<HTMLDivElement>) => {
    const viewport = graphViewportRef.current;
    const pan = panState.current;
    if (!viewport || !pan || pan.pointerId !== event.pointerId) {
      return;
    }
    viewport.scrollLeft = pan.scrollLeft - (event.clientX - pan.startX);
    viewport.scrollTop = pan.scrollTop - (event.clientY - pan.startY);
    event.preventDefault();
  }, []);

  const endGraphPan = useCallback((event: ReactPointerEvent<HTMLDivElement>) => {
    const viewport = graphViewportRef.current;
    const pan = panState.current;
    if (viewport && pan?.pointerId === event.pointerId && viewport.hasPointerCapture(event.pointerId)) {
      viewport.releasePointerCapture(event.pointerId);
    }
    if (pan?.pointerId === event.pointerId) {
      panState.current = null;
      setIsPanning(false);
    }
  }, []);

  const selected = useMemo<SelectedEntity | null>(() => {
    if (manualSelection) {
      return manualSelection;
    }
    if (!selectedId || !data) {
      return null;
    }
    return entityFromId(selectedId, data);
  }, [data, manualSelection, selectedId]);
  const feedbackTarget = useMemo(() => feedbackTargetFromSelection(selected), [selected]);
  const feedbackByEntity = useMemo(() => {
    return new Map((dashboard.entity_feedback ?? []).map((item) => [item.entity_id, item]));
  }, [dashboard.entity_feedback]);
  const selectedFeedback = feedbackTarget ? feedbackByEntity.get(feedbackTarget.entity_id) ?? null : null;

  useEffect(() => {
    setFeedbackDraft({
      sentiment: selectedFeedback?.sentiment ?? "neutral",
      note: selectedFeedback?.note ?? ""
    });
    setFeedbackSavedAt(selectedFeedback?.updated_at ?? null);
  }, [feedbackTarget?.entity_id, selectedFeedback?.note, selectedFeedback?.sentiment, selectedFeedback?.updated_at]);

  const submitFeedback = useCallback(
    async (sentiment?: EntityFeedbackSentiment) => {
      if (!feedbackTarget) {
        return;
      }
      const nextSentiment = sentiment ?? feedbackDraft.sentiment;
      const draft = {
        sentiment: nextSentiment,
        note: feedbackDraft.note
      };
      setFeedbackDraft(draft);
      setFeedbackSaving(true);
      setError(null);
      try {
        const saved = await saveNetworkEntityFeedback({
          canvas_id: "network_ecosystem",
          entity_id: feedbackTarget.entity_id,
          entity_type: feedbackTarget.entity_type,
          entity_label: feedbackTarget.entity_label,
          sentiment: nextSentiment,
          note: draft.note,
          analysis_id: latestNetwork?.id ?? null,
          source: feedbackTarget.source
        });
        setDashboard((current) => {
          const nextFeedback = [
            saved,
            ...(current.entity_feedback ?? []).filter((item) => item.entity_id !== saved.entity_id)
          ];
          return { ...current, entity_feedback: nextFeedback };
        });
        setFeedbackSavedAt(saved.updated_at);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to save feedback");
      } finally {
        setFeedbackSaving(false);
      }
    },
    [feedbackDraft.note, feedbackDraft.sentiment, feedbackTarget, latestNetwork?.id]
  );

  const runNetworkAgent = async () => {
    setRunning(true);
    setError(null);
    try {
      const config = buildNetworkConfig();
      const record = await saveNetworkEcosystemConfig(config);
      applyNetworkConfig(record.config);
      setConfigSavedAt(record.updated_at);
      await createNetworkEcosystemJob(config);
      await loadDashboard(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to start network ecosystem agent");
      setRunning(false);
    }
  };

  const profile = data?.user_profile;
  const githubProfile = data?.github_profile;
  const githubProjects = data?.github_projects ?? githubProfile?.repositories ?? [];
  const hackathonProjects = data?.hackathon_projects ?? [];
  const people = data?.people ?? [];
  const organizations = data?.organizations ?? [];
  const clusters = data?.network_clusters ?? [];
  const events = data?.event_concepts ?? [];
  const allSourceEvents = data?.event_sources ?? [];
  const sourceEvents = allSourceEvents.filter((event) => !isPastSourceEvent(event));
  const hiddenPastEventCount = allSourceEvents.length - sourceEvents.length;
  const sponsors = data?.sponsor_hypotheses ?? [];
  const warmPaths = data?.warm_paths ?? [];
  const visibleTypeSet = new Set(visibleGraphTypes);
  const graphFilterStats: Array<{ type: GraphNodeFilter; label: string; count: number }> = [
    { type: "person", label: "people", count: people.length },
    { type: "organization", label: "organizations", count: organizations.length },
    { type: "github_project", label: "GitHub projects", count: githubProjects.length },
    { type: "hackathon_project", label: "hackathon projects", count: hackathonProjects.length },
    { type: "theme", label: "clusters", count: clusters.length },
    { type: "event", label: "event concepts", count: events.length },
    { type: "sponsor", label: "sponsor hypotheses", count: sponsors.length }
  ];
  if (showEventSources) {
    graphFilterStats.splice(5, 0, { type: "source_event", label: "event sources", count: sourceEvents.length });
  }

  const toggleGraphFilter = (type: GraphNodeFilter) => {
    setVisibleGraphTypes((current) => {
      if (current.includes(type)) {
        return current.filter((item) => item !== type);
      }
      return [...current, type];
    });
  };

  return (
    <main className="min-h-screen bg-[#f7f5ee] text-[#22251f]">
      <div className="flex min-h-screen flex-col">
        <header className="border-b border-[#d8d3c4] bg-[#fbfaf5]/95 px-5 py-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded border border-[#cfc8b9] bg-white">
                <Network className="h-5 w-5 text-[#0f766e]" />
              </div>
              <div>
                <h1 className="text-lg font-semibold">Network Ecosystem Agent</h1>
                <div className="flex flex-wrap items-center gap-2 text-xs text-[#697269]">
                  <span>{statusLabel(activeJob, latestNetwork)}</span>
                  {lastSyncedAt ? <span>{formatTime(lastSyncedAt)}</span> : null}
                  {data?.network_inputs?.connections_imported ? (
                    <span>{data.network_inputs.connections_imported} imported connections</span>
                  ) : null}
                  {data?.memory?.iteration ? (
                    <span>
                      memory loop {data.memory.iteration} · {data.memory.reinforced_nodes ?? 0} reinforced · {data.memory.carried_nodes ?? 0} carried
                    </span>
                  ) : null}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => void loadDashboard(true)}
                disabled={refreshing}
              >
                {refreshing ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RefreshCw className="mr-2 h-4 w-4" />}
                Sync
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link href="/articles">Articles</Link>
              </Button>
              <Button size="sm" onClick={runNetworkAgent} disabled={running}>
                {running ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Send className="mr-2 h-4 w-4" />}
                Run Agent
              </Button>
            </div>
          </div>
        </header>

        <div className="grid flex-1 grid-cols-1 overflow-hidden xl:grid-cols-[360px_minmax(0,1fr)_390px]">
          <aside className="border-b border-[#d8d3c4] bg-[#fbfaf5] p-4 xl:border-b-0 xl:border-r">
            <Tabs defaultValue="profile" className="space-y-4">
              <TabsList className="grid w-full grid-cols-2 bg-[#ede9dc]">
                <TabsTrigger value="profile">Profile</TabsTrigger>
                <TabsTrigger value="config">Config</TabsTrigger>
              </TabsList>

              <TabsContent value="profile" className="mt-0 space-y-4">
                <section className="space-y-3 rounded border border-[#d8d3c4] bg-white p-4">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Subject</h2>
                    <div className="flex items-center gap-2">
                      <Badge className="bg-[#0f766e]">LinkedIn</Badge>
                      <Badge className="bg-[#24292f]">GitHub</Badge>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => void saveCurrentConfig()}
                        disabled={configLoading || configSaving}
                      >
                        {configSaving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
                        Save
                      </Button>
                    </div>
                  </div>
                  <div className="rounded border border-[#ded8ca] bg-[#fbfaf5] px-3 py-2 text-xs text-[#697269]">
                    {configLoading ? "Loading saved profile" : configSavedAt ? `Saved ${formatTime(configSavedAt)}` : "Profile not saved yet"}
                  </div>
                  <label className="block text-xs font-medium uppercase tracking-wide text-[#697269]">
                    Public profile
                  </label>
                  <Input
                    value={profileQuery}
                    onChange={(event) => setProfileQuery(event.target.value)}
                    placeholder="isayahc or Isayah Culbertson"
                  />
                  <label className="block text-xs font-medium uppercase tracking-wide text-[#697269]">
                    Profile URL
                  </label>
                  <Input
                    value={linkedinUrl}
                    onChange={(event) => setLinkedinUrl(event.target.value)}
                    placeholder="https://www.linkedin.com/in/..."
                  />
                  <label className="block text-xs font-medium uppercase tracking-wide text-[#697269]">
                    GitHub username
                  </label>
                  <Input
                    value={githubUsername}
                    onChange={(event) => setGithubUsername(event.target.value)}
                    placeholder="isayahc"
                  />
                  <label className="block text-xs font-medium uppercase tracking-wide text-[#697269]">
                    GitHub profile or repo URL
                  </label>
                  <Input
                    value={githubUrl}
                    onChange={(event) => setGithubUrl(event.target.value)}
                    placeholder="https://github.com/..."
                  />
                  <label className="block text-xs font-medium uppercase tracking-wide text-[#697269]">
                    Location
                  </label>
                  <Input value={location} onChange={(event) => setLocation(event.target.value)} />
                  <div className="grid grid-cols-3 gap-2">
                    {(["scrappy", "moderate", "premium"] as const).map((budget) => (
                      <Button
                        key={budget}
                        type="button"
                        variant={eventBudget === budget ? "default" : "outline"}
                        size="sm"
                        onClick={() => setEventBudget(budget)}
                        className="capitalize"
                      >
                        {budget}
                      </Button>
                    ))}
                  </div>
                </section>

                <section className="space-y-3 rounded border border-[#d8d3c4] bg-white p-4">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Network Import</h2>
                    <Upload className="h-4 w-4 text-[#697269]" />
                  </div>
                  <Textarea
                    value={connectionsCsv}
                    onChange={(event) => setConnectionsCsv(event.target.value)}
                    placeholder="First Name,Last Name,Company,Position,URL,Connected On"
                    className="min-h-[150px] font-mono text-xs"
                  />
                  <Textarea
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                    className="min-h-[80px]"
                  />
                </section>
              </TabsContent>

              <TabsContent value="config" className="mt-0 space-y-4">
                <section className="space-y-4 rounded border border-[#d8d3c4] bg-white p-4">
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2">
                      <Settings className="h-4 w-4 text-[#0f766e]" />
                      <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Config</h2>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => void saveCurrentConfig()}
                      disabled={configLoading || configSaving}
                    >
                      {configSaving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
                      Save
                    </Button>
                  </div>

                  <div className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-xs text-[#697269]">
                    {configLoading ? "Loading saved settings" : configSavedAt ? `Saved ${formatTime(configSavedAt)}` : "No saved settings yet"}
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <label className="space-y-1">
                      <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Connections</span>
                      <Input
                        type="number"
                        min={0}
                        max={3000}
                        value={maxConnections}
                        onChange={(event) => setMaxConnections(Number(event.target.value))}
                      />
                    </label>
                    <label className="space-y-1">
                      <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">GitHub repos</span>
                      <Input
                        type="number"
                        min={0}
                        max={20}
                        value={maxGithubRepos}
                        onChange={(event) => setMaxGithubRepos(Number(event.target.value))}
                      />
                    </label>
                  </div>

                  <label className="space-y-1">
                    <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Hackathon projects</span>
                      <Input
                        type="number"
                        min={0}
                        max={60}
                        value={maxHackathonProjects}
                        onChange={(event) => setMaxHackathonProjects(Number(event.target.value))}
                      />
                  </label>

                  <div className="space-y-2">
                    <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Live enrichment</span>
                    <div className="grid grid-cols-2 gap-2">
                      <Button
                        type="button"
                        variant={liveEnrichment ? "default" : "outline"}
                        size="sm"
                        onClick={() => setLiveEnrichment(true)}
                      >
                        On
                      </Button>
                      <Button
                        type="button"
                        variant={!liveEnrichment ? "default" : "outline"}
                        size="sm"
                        onClick={() => setLiveEnrichment(false)}
                      >
                        Off
                      </Button>
                    </div>
                  </div>

                  <label className="space-y-1">
                    <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Agent goals</span>
                    <Textarea
                      value={goalsText}
                      onChange={(event) => setGoalsText(event.target.value)}
                      className="min-h-[110px] font-mono text-xs"
                    />
                  </label>

                  {showEventSources ? (
                    <label className="space-y-1">
                      <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Event source URLs</span>
                      <Textarea
                        value={eventSourceUrlsText}
                        onChange={(event) => setEventSourceUrlsText(event.target.value)}
                        className="min-h-[110px] font-mono text-xs"
                      />
                    </label>
                  ) : null}

                  <label className="space-y-1">
                    <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Event searches</span>
                    <Textarea
                      value={eventSearchTermsText}
                      onChange={(event) => setEventSearchTermsText(event.target.value)}
                      className="min-h-[110px] font-mono text-xs"
                    />
                  </label>

                  <label className="space-y-1">
                    <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">GitHub searches</span>
                    <Textarea
                      value={githubSearchTermsText}
                      onChange={(event) => setGithubSearchTermsText(event.target.value)}
                      placeholder='site:github.com "founder name" robotics'
                      className="min-h-[90px] font-mono text-xs"
                    />
                  </label>

                  <label className="space-y-1">
                    <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Hackathon project URLs</span>
                    <Textarea
                      value={hackathonProjectUrlsText}
                      onChange={(event) => setHackathonProjectUrlsText(event.target.value)}
                      placeholder="https://devpost.com/software/..."
                      className="min-h-[90px] font-mono text-xs"
                    />
                  </label>

                  <label className="space-y-1">
                    <span className="block text-xs font-medium uppercase tracking-wide text-[#697269]">Hackathon searches</span>
                    <Textarea
                      value={hackathonSearchTermsText}
                      onChange={(event) => setHackathonSearchTermsText(event.target.value)}
                      className="min-h-[110px] font-mono text-xs"
                    />
                  </label>
                </section>
              </TabsContent>
            </Tabs>

            <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
              <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-[#566159]">Current Person</h2>
              {profile ? (
                <div className="space-y-3">
                  <div>
                    <div className="text-xl font-semibold">{profile.display_name || "Unknown person"}</div>
                    <div className="text-sm text-[#697269]">{profile.headline || profile.current_company || "Public profile parsed"}</div>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-sm">
                    <Metric label="Followers" value={profile.followers || "unknown"} />
                    <Metric label="Connections" value={profile.connections || "unknown"} />
                    <Metric label="GitHub repos" value={githubProfile?.repositories_count || String(githubProjects.length || 0)} />
                    <Metric label="GitHub stars" value={githubProfile?.stars_count || "unknown"} />
                    <Metric label="Hackathon projects" value={String(hackathonProjects.length)} />
                    <Metric label="People" value={String(people.length)} />
                    <Metric label="Orgs" value={String(organizations.length)} />
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    {profile.profile_url ? (
                      <a
                        href={profile.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-sm font-medium text-[#0f766e]"
                      >
                        LinkedIn <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    ) : null}
                    {githubProfile?.profile_url ? (
                      <a
                        href={githubProfile.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-sm font-medium text-[#24292f]"
                      >
                        GitHub <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    ) : null}
                  </div>
                </div>
              ) : (
                <EmptyPanel icon={<UserRound className="h-5 w-5" />} text="No network run yet." />
              )}
            </section>

            {data?.memory ? (
              <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Memory Loop</h2>
                  <Badge variant="outline">#{data.memory.iteration ?? 1}</Badge>
                </div>
                <div className="grid grid-cols-2 gap-2 text-sm">
                  <Metric label="New" value={String(data.memory.new_nodes ?? 0)} />
                  <Metric label="Reinforced" value={String(data.memory.reinforced_nodes ?? 0)} />
                  <Metric label="Carried" value={String(data.memory.carried_nodes ?? 0)} />
                  <Metric label="Stale" value={String(data.memory.stale_nodes ?? 0)} />
                </div>
                <div className="mt-3 space-y-2">
                  {(data.memory.correction_log ?? []).slice(0, 3).map((line) => (
                    <div key={line} className="rounded border border-[#ded8ca] bg-[#fbfaf5] px-3 py-2 text-xs text-[#697269]">
                      {line}
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            {data?.search_frontier?.branch_plan?.length ? (
              <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Search Frontier</h2>
                  <Badge variant="outline">{data.search_frontier.branch_plan.length}</Badge>
                </div>
                <div className="mb-3 grid grid-cols-4 gap-2 text-sm">
                  <Metric label="Events" value={String(data.search_frontier.new_event_sources ?? 0)} />
                  <Metric label="Projects" value={String(data.search_frontier.new_hackathon_projects ?? 0)} />
                  <Metric label="Repos" value={String(data.search_frontier.new_github_repositories ?? 0)} />
                  <Metric label="Traversed" value={String(data.search_frontier.traversed_pages ?? 0)} />
                </div>
                {data.hackathon_discovery ? (
                  <div className="mb-3 grid grid-cols-3 gap-2 text-sm">
                    <Metric label="Hack Q" value={String(data.hackathon_discovery.search_plan?.length ?? 0)} />
                    <Metric label="Listings" value={String(data.hackathon_discovery.listing_pages?.length ?? 0)} />
                    <Metric label="Hack adds" value={String(data.hackathon_discovery.projects_added ?? 0)} />
                  </div>
                ) : null}
                {data.people_profile_discovery ? (
                  <div className="mb-3 grid grid-cols-3 gap-2 text-sm">
                    <Metric label="Profile Q" value={String(data.people_profile_discovery.search_plan?.length ?? 0)} />
                    <Metric label="LinkedIn" value={String(data.people_profile_discovery.linkedin_matches ?? 0)} />
                    <Metric label="GitHub" value={String(data.people_profile_discovery.github_matches ?? 0)} />
                  </div>
                ) : null}
                <div className="space-y-2">
                  {data.search_frontier.branch_plan.slice(0, 4).map((branch) => (
                    <div key={`${branch.mode}-${branch.target}-${branch.query}`} className="rounded border border-[#ded8ca] bg-[#fbfaf5] px-3 py-2">
                      <div className="text-xs font-semibold uppercase tracking-wide text-[#0f766e]">
                        {branch.mode?.replaceAll("_", " ") || "branch"} · {branch.target}
                      </div>
                      <div className="mt-1 break-words font-mono text-xs text-[#4f5a52]">{branch.query}</div>
                    </div>
                  ))}
                </div>
                {data.site_traversal?.pages?.length ? (
                  <div className="mt-3 space-y-2">
                    {data.site_traversal.pages.slice(0, 3).map((page) => (
                      <div key={page.url} className="rounded border border-[#ded8ca] bg-white px-3 py-2">
                        <div className="text-xs font-semibold text-[#22251f]">{page.title || page.url}</div>
                        <div className="mt-1 text-xs text-[#697269]">
                          depth {page.depth ?? 0} · {page.parsed_as || "context"} · {page.links_followed?.length ?? 0} links followed
                        </div>
                      </div>
                    ))}
                  </div>
                ) : null}
                {data.hackathon_discovery?.listing_pages?.length ? (
                  <div className="mt-3 space-y-2">
                    {data.hackathon_discovery.listing_pages.slice(0, 3).map((page) => (
                      <div key={page.url} className="rounded border border-[#ded8ca] bg-[#fff7ed] px-3 py-2">
                        <div className="text-xs font-semibold text-[#c2410c]">{page.title || page.url}</div>
                        <div className="mt-1 text-xs text-[#697269]">
                          {page.project_urls?.length ?? 0} project links discovered
                        </div>
                      </div>
                    ))}
                  </div>
                ) : null}
              </section>
            ) : null}

            {error ? (
              <div className="mt-4 rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            ) : null}
          </aside>

          <section className="flex min-h-[720px] flex-col overflow-hidden border-b border-[#d8d3c4] bg-[#f7f5ee] xl:border-b-0 xl:border-r">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#d8d3c4] bg-[#fbfaf5] px-4 py-3">
              <div className="min-w-0 flex-1 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  {graphFilterStats.map((filter) => {
                    const active = visibleTypeSet.has(filter.type);
                    return (
                      <button
                        key={filter.type}
                        type="button"
                        onClick={() => toggleGraphFilter(filter.type)}
                        className={cn(
                          "rounded border px-3 py-1 text-sm font-medium transition",
                          active
                            ? "border-[#0f766e] bg-[#e8f3ef] text-[#0f766e]"
                            : "border-[#d8d3c4] bg-white text-[#697269] opacity-70"
                        )}
                      >
                        {filter.count} {filter.label}
                      </button>
                    );
                  })}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="relative w-full max-w-sm">
                    <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#697269]" />
                    <Input
                      value={graphQuery}
                      onChange={(event) => setGraphQuery(event.target.value)}
                      placeholder="Filter nodes by name or type"
                      className="h-8 pl-8"
                    />
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setVisibleGraphTypes(defaultGraphFilters);
                      setGraphQuery("");
                    }}
                  >
                    Reset
                  </Button>
                  <span className="text-xs text-[#697269]">
                    Showing {Math.max(0, positionedGraph.nodes.length - 1)} nodes
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => centerGraphView("smooth")}
                  title="Center canvas view"
                  aria-label="Center canvas view"
                >
                  <Move className="h-4 w-4" />
                </Button>
                <Button variant="outline" size="sm" onClick={() => setZoom((value) => Math.max(0.7, value - 0.1))}>
                  <ZoomOut className="h-4 w-4" />
                </Button>
                <span className="w-12 text-center text-sm tabular-nums">{Math.round(zoom * 100)}%</span>
                <Button variant="outline" size="sm" onClick={() => setZoom((value) => Math.min(1.6, value + 0.1))}>
                  <ZoomIn className="h-4 w-4" />
                </Button>
              </div>
            </div>

            <div
              ref={graphViewportRef}
              className={cn("relative flex-1 overflow-auto", isPanning ? "cursor-grabbing select-none" : "cursor-grab")}
              onPointerDown={handleGraphPointerDown}
              onPointerMove={handleGraphPointerMove}
              onPointerUp={endGraphPan}
              onPointerCancel={endGraphPan}
            >
              {loading ? (
                <div className="flex h-full items-center justify-center text-[#697269]">
                  <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                  Loading
                </div>
              ) : positionedGraph.nodes.length ? (
                <div className="relative" style={{ width: pixelValue(renderedGraphWidth), height: pixelValue(renderedGraphHeight) }}>
                  <div
                    className="relative origin-top-left"
                    style={{ width: pixelValue(graphWidth), height: pixelValue(graphHeight), transform: `scale(${coordinateValue(zoom)})` }}
                  >
                    <svg className="absolute inset-0 h-full w-full" viewBox={`0 0 ${graphWidth} ${graphHeight}`}>
                      <defs>
                        <marker id="network-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
                          <path d="M 0 0 L 10 5 L 0 10 z" fill="#8d9489" />
                        </marker>
                      </defs>
                      {positionedGraph.edges.map((edge) => {
                        const from = positionedGraph.byId.get(edge.from);
                        const to = positionedGraph.byId.get(edge.to);
                        if (!from || !to) {
                          return null;
                        }
                        return (
                          <line
                            key={edge.id}
                            x1={coordinateValue(from.x)}
                            y1={coordinateValue(from.y)}
                            x2={coordinateValue(to.x)}
                            y2={coordinateValue(to.y)}
                            stroke={edgeStroke(edge.type)}
                            strokeWidth={Math.max(1, Math.min(4, (edge.strength ?? 45) / 25))}
                            strokeOpacity={selectedId && selectedId !== edge.from && selectedId !== edge.to ? 0.18 : 0.62}
                            strokeDasharray={edge.type === "sponsors" ? "8 8" : undefined}
                            markerEnd="url(#network-arrow)"
                          />
                        );
                      })}
                    </svg>
                    {positionedGraph.nodes.map((node) => {
                      const selectedNode = selectedId === node.id;
                      return (
                        <button
                          key={node.id}
                          type="button"
                          onClick={() => {
                            setSelectedId(node.id);
                            setManualSelection(null);
                          }}
                          className={cn(
                            "absolute flex -translate-x-1/2 -translate-y-1/2 cursor-pointer items-center gap-2 rounded border bg-white px-3 py-2 text-left shadow-sm transition",
                            node.type === "user" && "border-[#0f766e] bg-[#e8f3ef]",
                            node.type === "person" && "border-[#bfc8b8]",
                            node.type === "github_project" && "border-[#24292f] bg-[#f6f8fa]",
                            node.type === "hackathon_project" && "border-[#c2410c] bg-[#fff7ed]",
                            node.type === "event" && "border-[#a5b4fc] bg-[#eef2ff]",
                            node.type === "source_event" && "border-[#93c5fd] bg-[#eff6ff]",
                            node.type === "sponsor" && "border-[#f0c36d] bg-[#fff8e8]",
                            node.type === "theme" && "border-[#6ee7b7] bg-[#ecfdf5]",
                            node.type === "organization" && "border-[#c7c0b0] bg-[#fbfaf5]",
                            selectedNode && "z-20 ring-2 ring-[#0f766e]",
                            selectedId && !selectedNode && "opacity-70"
                          )}
                          style={{ left: pixelValue(node.x), top: pixelValue(node.y), maxWidth: pixelValue(node.type === "person" ? 210 : 260) }}
                        >
                          <NodeIcon type={node.type} />
                          <span className="min-w-0">
                            <span className="block truncate text-sm font-semibold">{node.label}</span>
                            <span className="block text-xs text-[#697269]">{node.type} · {node.score ?? 0}/100</span>
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <div className="flex h-full items-center justify-center p-8">
                  <div className="max-w-md rounded border border-[#d8d3c4] bg-white p-5 text-center">
                    <Network className="mx-auto mb-3 h-7 w-7 text-[#0f766e]" />
                    <h2 className="text-lg font-semibold">No ecosystem map yet</h2>
                    <p className="mt-2 text-sm text-[#697269]">
                      Run the agent after setting a public profile or importing a connection export.
                    </p>
                  </div>
                </div>
              )}
            </div>
          </section>

          <aside className="overflow-y-auto bg-[#fbfaf5] p-4">
            <section className="rounded border border-[#d8d3c4] bg-white p-4">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Selection</h2>
                {selected ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setSelectedId(null);
                      setManualSelection(null);
                    }}
                  >
                    Clear
                  </Button>
                ) : null}
              </div>
              <SelectionDetails
                selected={selected}
                sourceEvents={sourceEvents}
                onSelectSourceEvent={(event) => {
                  setSelectedId(event.id);
                  setManualSelection({ kind: "source_event", item: event });
                }}
              />
              <EntityFeedbackPanel
                target={feedbackTarget}
                draft={feedbackDraft}
                savedFeedback={selectedFeedback}
                saving={feedbackSaving}
                savedAt={feedbackSavedAt}
                onDraftChange={setFeedbackDraft}
                onSubmit={submitFeedback}
              />
            </section>

            <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
              <div className="mb-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Github className="h-4 w-4 text-[#24292f]" />
                  <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Builder Proof</h2>
                </div>
                {githubProjects.length ? <Badge variant="outline">{githubProjects.length}</Badge> : null}
              </div>
              <div className="space-y-3">
                {githubProjects.slice(0, 6).map((project) => (
                  <button
                    key={project.id}
                    type="button"
                    className="group w-full rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-left shadow-sm transition hover:border-[#24292f] hover:bg-white hover:shadow"
                    onClick={() => {
                      setSelectedId(project.id);
                      setManualSelection({ kind: "github_project", item: project });
                    }}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="font-semibold group-hover:text-[#24292f]">{project.full_name}</div>
                      <Badge variant="outline">{project.score ?? 0}/100</Badge>
                    </div>
                    <div className="mt-1 text-xs uppercase tracking-wide text-[#697269]">
                      {[project.language, project.stars ? `${project.stars} stars` : null, project.forks ? `${project.forks} forks` : null]
                        .filter(Boolean)
                        .join(" · ")}
                    </div>
                    <p className="mt-2 line-clamp-2 text-sm text-[#697269]">{project.description || project.signals?.join(", ")}</p>
                    <div className="mt-3 text-xs font-semibold text-[#24292f]">Inspect repository</div>
                  </button>
                ))}
                {!githubProjects.length ? <EmptyPanel icon={<Github className="h-5 w-5" />} text="No public GitHub projects mapped yet." /> : null}
              </div>
            </section>

            <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
              <div className="mb-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Trophy className="h-4 w-4 text-[#c2410c]" />
                  <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Hackathon Radar</h2>
                </div>
                {hackathonProjects.length ? <Badge variant="outline">{hackathonProjects.length}</Badge> : null}
              </div>
              <div className="space-y-3">
                {hackathonProjects.slice(0, 6).map((project) => (
                  <button
                    key={project.id}
                    type="button"
                    className="group w-full rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-left shadow-sm transition hover:border-[#c2410c] hover:bg-white hover:shadow"
                    onClick={() => {
                      setSelectedId(project.id);
                      setManualSelection({ kind: "hackathon_project", item: project });
                    }}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="font-semibold group-hover:text-[#c2410c]">{project.title}</div>
                      <Badge variant="outline">{project.score ?? 0}/100</Badge>
                    </div>
                    <div className="mt-1 text-xs uppercase tracking-wide text-[#697269]">
                      {[project.platform, project.hackathon, project.github_url ? "repo" : null, project.youtube_url ? "video" : null]
                        .filter(Boolean)
                        .join(" · ")}
                    </div>
                    <p className="mt-2 line-clamp-2 text-sm text-[#697269]">{project.summary || project.tagline || project.themes?.join(", ")}</p>
                    <div className="mt-3 text-xs font-semibold text-[#c2410c]">Inspect project</div>
                  </button>
                ))}
                {!hackathonProjects.length ? <EmptyPanel icon={<Trophy className="h-5 w-5" />} text="No Devpost or lablab.ai projects mapped yet." /> : null}
              </div>
            </section>

            <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
              <div className="mb-3 flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#0f766e]" />
                <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Next Moves</h2>
              </div>
              <div className="space-y-3">
                {(data?.recommended_actions ?? []).slice(0, 3).map((action, index) => (
                  <div key={`${action.action}-${index}`} className="rounded border border-[#ded8ca] p-3">
                    <div className="text-sm font-semibold">{action.action}</div>
                    <p className="mt-1 text-sm text-[#697269]">{action.why}</p>
                  </div>
                ))}
                {!data?.recommended_actions?.length ? (
                  <EmptyPanel icon={<Sparkles className="h-5 w-5" />} text="Run output will land here." />
                ) : null}
              </div>
            </section>

            {showEventSources ? (
              <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
                <div className="mb-3 flex items-center gap-2">
                  <CalendarDays className="h-4 w-4 text-[#0f766e]" />
                  <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Event Sources</h2>
                  {hiddenPastEventCount > 0 ? (
                    <Badge variant="outline">{hiddenPastEventCount} past hidden</Badge>
                  ) : null}
                </div>
                <div className="space-y-3">
                  {sourceEvents.slice(0, 6).map((event) => (
                    <button
                      key={event.id}
                      type="button"
                      className="group w-full rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-left shadow-sm transition hover:border-[#0f766e] hover:bg-white hover:shadow"
                      onClick={() => {
                        setSelectedId(event.id);
                        setManualSelection({ kind: "source_event", item: event });
                      }}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="font-semibold group-hover:text-[#0f766e]">{event.title}</div>
                        <Badge variant="outline">{event.score ?? 0}/100</Badge>
                      </div>
                      <div className="mt-1 text-xs uppercase tracking-wide text-[#697269]">
                        {[event.platform, event.source_kind, event.event_type].filter(Boolean).join(" · ")}
                      </div>
                      <p className="mt-2 line-clamp-2 text-sm text-[#697269]">
                        {[...(event.organizer_people ?? []), ...(event.organizer_organizations ?? [])].slice(0, 5).join(" · ") || event.summary}
                      </p>
                      <div className="mt-3 flex items-center gap-1 text-xs font-semibold text-[#0f766e]">
                        Inspect event <ExternalLink className="h-3 w-3" />
                      </div>
                    </button>
                  ))}
                  {!sourceEvents.length ? <EmptyPanel icon={<CalendarDays className="h-5 w-5" />} text="No active event sources." /> : null}
                </div>
              </section>
            ) : null}

            <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
              <div className="mb-3 flex items-center gap-2">
                <CalendarDays className="h-4 w-4 text-[#0f766e]" />
                <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Event Concepts</h2>
              </div>
              <div className="space-y-3">
                {events.slice(0, 5).map((event) => (
                  <button
                    key={event.id}
                    type="button"
                    className="group w-full rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-left shadow-sm transition hover:border-[#0f766e] hover:bg-white hover:shadow"
                    onClick={() => {
                      setSelectedId(event.id);
                      setManualSelection({ kind: "event", item: event });
                    }}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="font-semibold group-hover:text-[#0f766e]">{event.name}</div>
                      <Badge variant="outline">{event.score ?? 0}/100</Badge>
                    </div>
                    <div className="mt-1 text-xs uppercase tracking-wide text-[#697269]">{event.event_type}</div>
                    <p className="mt-2 line-clamp-2 text-sm text-[#697269]">{event.why_this_room}</p>
                    <div className="mt-3 flex flex-wrap items-center gap-2 text-xs font-semibold text-[#0f766e]">
                      <span>Inspect concept</span>
                      {event.market_examples?.length ? (
                        <span className="rounded border border-[#bcd7d3] px-1.5 py-0.5 text-[#566159]">
                          {event.market_examples.length} market examples
                        </span>
                      ) : null}
                    </div>
                  </button>
                ))}
                {!events.length ? <EmptyPanel icon={<CalendarDays className="h-5 w-5" />} text="No event concepts yet." /> : null}
              </div>
            </section>

            <section className="mt-4 rounded border border-[#d8d3c4] bg-white p-4">
              <div className="mb-3 flex items-center gap-2">
                <Handshake className="h-4 w-4 text-[#0f766e]" />
                <h2 className="text-sm font-semibold uppercase tracking-wide text-[#566159]">Sponsors</h2>
              </div>
              <div className="space-y-3">
                {sponsors.slice(0, 6).map((sponsor) => (
                  <button
                    key={sponsor.id}
                    type="button"
                    className="w-full rounded border border-[#ded8ca] p-3 text-left hover:border-[#0f766e]"
                    onClick={() => {
                      setSelectedId(sponsor.id);
                      setManualSelection({ kind: "sponsor", item: sponsor });
                    }}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="font-semibold">{sponsor.name}</div>
                      <Badge variant="outline">{sponsor.fit_score ?? 0}/100</Badge>
                    </div>
                    <div className="mt-1 text-xs uppercase tracking-wide text-[#697269]">{sponsor.type}</div>
                    <p className="mt-2 line-clamp-2 text-sm text-[#697269]">{sponsor.activation}</p>
                  </button>
                ))}
                {!sponsors.length ? <EmptyPanel icon={<Handshake className="h-5 w-5" />} text="No sponsor hypotheses yet." /> : null}
              </div>
            </section>
          </aside>
        </div>

        <section className="grid gap-4 border-t border-[#d8d3c4] bg-[#f1eee5] p-4 lg:grid-cols-3">
          <Panel title="People Gravity" icon={<UsersRound className="h-4 w-4" />}>
            <div className="space-y-2">
              {people.slice(0, 8).map((person) => (
                <button
                  key={person.id}
                  type="button"
                  className="w-full rounded border border-[#ded8ca] bg-white p-3 text-left hover:border-[#0f766e]"
                  onClick={() => {
                    setSelectedId(person.id);
                    setManualSelection({ kind: "person", item: person });
                  }}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="font-semibold">{person.name}</div>
                      <div className="text-sm text-[#697269]">{[person.role, person.organization].filter(Boolean).join(" | ")}</div>
                    </div>
                    <Badge variant="outline">{person.gravity ?? 0}/100</Badge>
                  </div>
                </button>
              ))}
              {!people.length ? <EmptyPanel icon={<UserRound className="h-5 w-5" />} text="No people mapped yet." /> : null}
            </div>
          </Panel>

          <Panel title="Network Clusters" icon={<Network className="h-4 w-4" />}>
            <div className="space-y-2">
              {clusters.slice(0, 6).map((cluster) => (
                <button
                  key={cluster.id}
                  type="button"
                  className="w-full rounded border border-[#ded8ca] bg-white p-3 text-left hover:border-[#0f766e]"
                  onClick={() => {
                    setSelectedId(cluster.id);
                    setManualSelection({ kind: "cluster", item: cluster });
                  }}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="font-semibold">{cluster.label}</div>
                    <Badge variant="outline">{cluster.score ?? 0}/100</Badge>
                  </div>
                  <p className="mt-1 line-clamp-2 text-sm text-[#697269]">{cluster.summary}</p>
                </button>
              ))}
              {!clusters.length ? <EmptyPanel icon={<Network className="h-5 w-5" />} text="No clusters yet." /> : null}
            </div>
          </Panel>

          <Panel title="Warm Paths" icon={<CircleDollarSign className="h-4 w-4" />}>
            <div className="space-y-2">
              {warmPaths.slice(0, 8).map((path) => (
                <button
                  key={path.id}
                  type="button"
                  className="w-full rounded border border-[#ded8ca] bg-white p-3 text-left hover:border-[#0f766e]"
                  onClick={() => {
                    setSelectedId(null);
                    setManualSelection({ kind: "path", item: path });
                  }}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="font-semibold">{path.target_name}</div>
                    <Badge variant="outline">{path.strength ?? 0}/100</Badge>
                  </div>
                  <div className="mt-1 text-sm text-[#697269]">{path.path?.join(" -> ")}</div>
                </button>
              ))}
              {!warmPaths.length ? <EmptyPanel icon={<CircleDollarSign className="h-5 w-5" />} text="No warm paths yet." /> : null}
            </div>
          </Panel>
        </section>

      </div>
    </main>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-2">
      <div className="text-[10px] font-semibold uppercase tracking-wide text-[#697269]">{label}</div>
      <div className="mt-1 truncate font-mono text-sm">{value}</div>
    </div>
  );
}

function Panel({ title, icon, children }: { title: string; icon: ReactNode; children: ReactNode }) {
  return (
    <section className="rounded border border-[#d8d3c4] bg-[#fbfaf5] p-4">
      <div className="mb-3 flex items-center gap-2 text-[#566159]">
        {icon}
        <h2 className="text-sm font-semibold uppercase tracking-wide">{title}</h2>
      </div>
      {children}
    </section>
  );
}

function EmptyPanel({ icon, text }: { icon: ReactNode; text: string }) {
  return (
    <div className="flex items-center gap-2 rounded border border-dashed border-[#d8d3c4] bg-[#fbfaf5] p-3 text-sm text-[#697269]">
      {icon}
      {text}
    </div>
  );
}

function DetailBlock({ title, text, mono = false }: { title: string; text?: string; mono?: boolean }) {
  if (!text) {
    return null;
  }
  return (
    <div>
      <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-[#697269]">{title}</div>
      <div className={cn("rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-sm leading-6 text-[#566159]", mono && "font-mono text-xs")}>
        {text}
      </div>
    </div>
  );
}

function EntityFeedbackPanel({
  target,
  draft,
  savedFeedback,
  saving,
  savedAt,
  onDraftChange,
  onSubmit
}: {
  target: FeedbackTarget | null;
  draft: FeedbackDraft;
  savedFeedback: EntityFeedbackRecord | null;
  saving: boolean;
  savedAt: string | null;
  onDraftChange: (draft: FeedbackDraft) => void;
  onSubmit: (sentiment?: EntityFeedbackSentiment) => void | Promise<void>;
}) {
  if (!target) {
    return null;
  }
  const sentimentOptions: Array<{
    value: EntityFeedbackSentiment;
    label: string;
    icon: ReactNode;
  }> = [
    { value: "up", label: "Up", icon: <ThumbsUp className="h-4 w-4" /> },
    { value: "down", label: "Down", icon: <ThumbsDown className="h-4 w-4" /> },
    { value: "neutral", label: "Note", icon: <MessageSquareText className="h-4 w-4" /> }
  ];
  return (
    <div className="mt-4 border-t border-[#ded8ca] pt-4">
      <div className="mb-2 flex items-center justify-between gap-3">
        <div className="text-xs font-semibold uppercase tracking-wide text-[#697269]">Feedback</div>
        {savedFeedback ? (
          <Badge variant="outline">{savedFeedback.sentiment}</Badge>
        ) : null}
      </div>
      <div className="grid grid-cols-3 gap-2">
        {sentimentOptions.map((option) => (
          <Button
            key={option.value}
            type="button"
            size="sm"
            variant={draft.sentiment === option.value ? "default" : "outline"}
            className="gap-2"
            disabled={saving}
            onClick={() => void onSubmit(option.value)}
          >
            {option.icon}
            {option.label}
          </Button>
        ))}
      </div>
      <Textarea
        value={draft.note}
        onChange={(event) => onDraftChange({ ...draft, note: event.target.value })}
        placeholder="Add search guidance for this entity"
        className="mt-3 min-h-[86px] text-sm"
      />
      <div className="mt-3 flex items-center justify-between gap-3">
        <div className="text-xs text-[#697269]">
          {savedAt ? `Saved ${formatTime(savedAt)}` : "Not saved yet"}
        </div>
        <Button type="button" size="sm" disabled={saving} onClick={() => void onSubmit()}>
          {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
          Save
        </Button>
      </div>
    </div>
  );
}

function SelectionDetails({
  selected,
  sourceEvents,
  onSelectSourceEvent
}: {
  selected: SelectedEntity | null;
  sourceEvents: SourceEventBrief[];
  onSelectSourceEvent: (event: SourceEventBrief) => void;
}) {
  if (!selected) {
    return <EmptyPanel icon={<Network className="h-5 w-5" />} text="Select a person, event, sponsor, cluster, or path." />;
  }

  if (selected.kind === "person") {
    const person = selected.item;
    return (
      <div className="space-y-3">
        <div>
          <Badge className="mb-2 bg-[#0f766e]">person</Badge>
          <h3 className="text-xl font-semibold">{person.name}</h3>
          <p className="text-sm text-[#697269]">{[person.role, person.organization].filter(Boolean).join(" | ")}</p>
        </div>
        <p className="text-sm leading-6 text-[#566159]">{person.why}</p>
        {person.linkedin_url ? (
          <a href={person.linkedin_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#0f766e]">
            LinkedIn <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : null}
        {person.github_url ? (
          <a href={person.github_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#24292f]">
            GitHub <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : null}
        {person.related_project_github_url ? (
          <a href={person.related_project_github_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#566159]">
            Project repo <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : null}
        {person.profile_discovery?.confidence ? (
          <div className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-sm text-[#566159]">
            Public profile match confidence {person.profile_discovery.confidence}/100
          </div>
        ) : null}
      </div>
    );
  }

  if (selected.kind === "organization") {
    const org = selected.item;
    return (
      <div className="space-y-3">
        <Badge className="bg-[#0f766e]">organization</Badge>
        <h3 className="text-xl font-semibold">{org.name}</h3>
        <p className="text-sm text-[#697269]">{org.type}</p>
        <p className="text-sm leading-6 text-[#566159]">{org.why}</p>
      </div>
    );
  }

  if (selected.kind === "cluster") {
    const cluster = selected.item;
    return (
      <div className="space-y-3">
        <Badge className="bg-[#0f766e]">cluster</Badge>
        <h3 className="text-xl font-semibold">{cluster.label}</h3>
        <p className="text-sm leading-6 text-[#566159]">{cluster.summary}</p>
        <TagList values={cluster.keywords ?? []} />
      </div>
    );
  }

  if (selected.kind === "event") {
    const event = selected.item;
    return (
      <div className="space-y-3">
        <Badge className="bg-[#0f766e]">event</Badge>
        <h3 className="text-xl font-semibold">{event.name}</h3>
        <p className="text-sm text-[#697269]">{event.event_type} · {event.score ?? 0}/100</p>
        <p className="text-sm leading-6 text-[#566159]">{event.why_this_room}</p>
        <p className="text-sm leading-6 text-[#566159]">{event.format}</p>
        <TagList values={event.anchor_people ?? []} />
        <TagList values={event.anchor_projects ?? []} />
        <TagList values={event.anchor_hackathon_projects ?? []} />
        {event.market_examples?.length ? (
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wide text-[#697269]">Market examples</div>
            {event.market_examples.slice(0, 4).map((example) => {
              const sourceEvent = sourceEvents.find((item) => item.id === example.id) ?? example;
              return (
                <button
                  key={example.id}
                  type="button"
                  className="group w-full rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-left text-sm shadow-sm transition hover:border-[#0f766e] hover:bg-white"
                  onClick={() => onSelectSourceEvent(sourceEvent)}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="font-semibold group-hover:text-[#0f766e]">{example.title}</div>
                    {sourceEvent.score ? <Badge variant="outline">{sourceEvent.score}/100</Badge> : null}
                  </div>
                  <div className="mt-1 text-[#697269]">
                    {[example.platform, sourceEvent.event_type, sourceEvent.location].filter(Boolean).join(" · ")}
                  </div>
                  <div className="mt-2 flex items-center gap-1 text-xs font-semibold text-[#0f766e]">
                    Open event card <ExternalLink className="h-3 w-3" />
                  </div>
                </button>
              );
            })}
          </div>
        ) : null}
      </div>
    );
  }

  if (selected.kind === "source_event") {
    const event = selected.item;
    const organizers = [...(event.organizer_people ?? []), ...(event.organizer_organizations ?? [])];
    return (
      <div className="space-y-3">
        <Badge className="bg-[#0f766e]">event source</Badge>
        <h3 className="text-xl font-semibold">{event.title}</h3>
        <p className="text-sm text-[#697269]">
          {[event.platform, event.source_kind, event.event_type, event.location].filter(Boolean).join(" · ")}
        </p>
        <p className="text-sm leading-6 text-[#566159]">{event.summary}</p>
        <TagList values={organizers} />
        {event.source_url ? (
          <a href={event.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#0f766e]">
            Source <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : null}
      </div>
    );
  }

  if (selected.kind === "github_project") {
    const project = selected.item;
    return (
      <div className="space-y-4">
        <div>
          <Badge className="mb-2 bg-[#24292f]">GitHub project</Badge>
          <h3 className="text-xl font-semibold">{project.full_name}</h3>
          <p className="text-sm text-[#697269]">
            {[project.language, project.stars ? `${project.stars} stars` : null, project.forks ? `${project.forks} forks` : null, project.score ? `${project.score}/100` : null]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <p className="text-sm leading-6 text-[#566159]">{project.description}</p>
        <TagList values={project.signals ?? []} />
        <DetailBlock title="README signal" text={project.readme_excerpt} />
        {project.evidence?.length ? (
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wide text-[#697269]">Evidence</div>
            {project.evidence.slice(0, 4).map((item, index) => (
              <div key={`${item}-${index}`} className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-sm text-[#566159]">
                {item}
              </div>
            ))}
          </div>
        ) : null}
        {project.url ? (
          <a href={project.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#24292f]">
            Repository <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : null}
      </div>
    );
  }

  if (selected.kind === "hackathon_project") {
    const project = selected.item;
    const makers = (project.makers ?? []).map((maker) => maker.name ?? "").filter(Boolean);
    return (
      <div className="space-y-4">
        <div>
          <Badge className="mb-2 bg-[#c2410c]">hackathon project</Badge>
          <h3 className="text-xl font-semibold">{project.title}</h3>
          <p className="text-sm text-[#697269]">
            {[project.platform, project.hackathon, project.score ? `${project.score}/100` : null]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
        <p className="text-sm leading-6 text-[#566159]">{project.summary || project.tagline}</p>
        <TagList values={project.themes ?? []} />
        <TagList values={project.tech_tags ?? []} />
        {makers.length ? (
          <div>
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-[#697269]">Makers</div>
            <TagList values={makers} />
          </div>
        ) : null}
        <div className="flex flex-wrap gap-3">
          {project.github_url ? (
            <a href={project.github_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#24292f]">
              Repository <ExternalLink className="h-3.5 w-3.5" />
            </a>
          ) : null}
          {project.youtube_url ? (
            <a href={project.youtube_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#c2410c]">
              YouTube demo <ExternalLink className="h-3.5 w-3.5" />
            </a>
          ) : null}
          {project.live_url ? (
            <a href={project.live_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#0f766e]">
              Live app <ExternalLink className="h-3.5 w-3.5" />
            </a>
          ) : null}
          {project.source_url ? (
            <a href={project.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#566159]">
              Source <ExternalLink className="h-3.5 w-3.5" />
            </a>
          ) : null}
        </div>
        {project.evidence?.length ? (
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wide text-[#697269]">Evidence</div>
            {project.evidence.slice(0, 5).map((item, index) => (
              <div key={`${item}-${index}`} className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-sm text-[#566159]">
                {item}
              </div>
            ))}
          </div>
        ) : null}
      </div>
    );
  }

  if (selected.kind === "action_play") {
    const play = selected.item;
    return (
      <div className="space-y-4">
        <div>
          <Badge className="mb-2 bg-[#0f766e]">action play</Badge>
          <h3 className="text-xl font-semibold">{play.title}</h3>
          <p className="text-sm text-[#697269]">
            {[play.priority, play.play_type?.replaceAll("_", " "), play.score ? `${play.score}/100` : null]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>

        <div className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3">
          <div className="text-xs font-semibold uppercase tracking-wide text-[#697269]">Target</div>
          <div className="mt-1 font-semibold">{play.target_name}</div>
          <div className="text-sm text-[#697269]">{[play.target_type, play.target_role].filter(Boolean).join(" · ")}</div>
        </div>

        <DetailBlock title="Decision" text={play.decision} />
        <DetailBlock title="Why now" text={play.why_now} />
        <DetailBlock title="Next action" text={play.next_action} />
        <DetailBlock title="Success metric" text={play.success_metric} />

        {play.sponsor_targets?.length ? (
          <div>
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-[#697269]">Sponsor targets</div>
            <TagList values={play.sponsor_targets} />
          </div>
        ) : null}

        {play.evidence?.length ? (
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wide text-[#697269]">Evidence</div>
            {play.evidence.slice(0, 4).map((item, index) => (
              <div key={`${item}-${index}`} className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-sm text-[#566159]">
                {item}
              </div>
            ))}
          </div>
        ) : null}

        {play.source_url ? (
          <a href={play.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm font-medium text-[#0f766e]">
            Source <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : null}
      </div>
    );
  }

  if (selected.kind === "sponsor") {
    const sponsor = selected.item;
    return (
      <div className="space-y-3">
        <Badge className="bg-[#0f766e]">sponsor</Badge>
        <h3 className="text-xl font-semibold">{sponsor.name}</h3>
        <p className="text-sm text-[#697269]">{sponsor.type} · {sponsor.fit_score ?? 0}/100</p>
        <p className="text-sm leading-6 text-[#566159]">{sponsor.why_compatible}</p>
        <p className="text-sm leading-6 text-[#566159]">{sponsor.first_ask}</p>
        <div className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-sm text-[#566159]">{sponsor.warm_path}</div>
      </div>
    );
  }

  if (selected.kind === "path") {
    const path = selected.item;
    return (
      <div className="space-y-3">
        <Badge className="bg-[#0f766e]">warm path</Badge>
        <h3 className="text-xl font-semibold">{path.target_name}</h3>
        <p className="text-sm text-[#697269]">{path.relationship} · {path.strength ?? 0}/100</p>
        <div className="rounded border border-[#ded8ca] bg-[#fbfaf5] p-3 text-sm text-[#566159]">{path.path?.join(" -> ")}</div>
        <p className="text-sm leading-6 text-[#566159]">{path.ask}</p>
      </div>
    );
  }

  return (
    <div>
      <Badge className="mb-2 bg-[#0f766e]">{selected.item.type}</Badge>
      <h3 className="text-xl font-semibold">{selected.item.label}</h3>
    </div>
  );
}

function TagList({ values }: { values: string[] }) {
  if (!values.length) {
    return null;
  }
  return (
    <div className="flex flex-wrap gap-2">
      {values.slice(0, 10).map((value) => (
        <Badge key={value} variant="outline">
          {value}
        </Badge>
      ))}
    </div>
  );
}

function NodeIcon({ type }: { type: string }) {
  const className = "h-4 w-4 shrink-0";
  if (type === "person" || type === "user") {
    return <UserRound className={className} />;
  }
  if (type === "github_project") {
    return <Github className={className} />;
  }
  if (type === "hackathon_project") {
    return <Trophy className={className} />;
  }
  if (type === "event" || type === "source_event") {
    return <CalendarDays className={className} />;
  }
  if (type === "sponsor") {
    return <Handshake className={className} />;
  }
  if (type === "organization") {
    return <UsersRound className={className} />;
  }
  return <Network className={className} />;
}

function positionGraph(nodes: EcosystemGraphNode[], edges: EcosystemGraphEdge[]) {
  const quotas: Record<string, number> = {
    user: 1,
    person: 70,
    organization: 28,
    github_project: 20,
    hackathon_project: 48,
    theme: 8,
    source_event: 22,
    event: 8,
    sponsor: 12
  };
  const cappedNodes = typeOrder.flatMap((type) =>
    [...nodes]
      .filter((node) => node.type === type)
      .sort((a, b) => (b.score ?? 0) - (a.score ?? 0))
      .slice(0, quotas[type] ?? 10)
  );
  const buckets = new Map<string, EcosystemGraphNode[]>();
  for (const node of cappedNodes) {
    const type = node.type || "other";
    buckets.set(type, [...(buckets.get(type) ?? []), node]);
  }

  const positioned: PositionedNode[] = [];
  const addRing = (type: string, centerX: number, centerY: number, radiusX: number, radiusY: number, start = 0) => {
    const bucket = buckets.get(type) ?? [];
    bucket.forEach((node, index) => {
      const angle = start + (Math.PI * 2 * index) / Math.max(1, bucket.length);
      positioned.push({
        ...node,
        x: stableCoordinate(centerX + Math.cos(angle) * radiusX),
        y: stableCoordinate(centerY + Math.sin(angle) * radiusY)
      });
    });
  };

  const user = (buckets.get("user") ?? [])[0];
  if (user) {
    positioned.push({ ...user, x: stableCoordinate(600), y: stableCoordinate(380) });
  }
  addRing("person", 600, 380, 320, 270, -Math.PI / 2);
  addRing("organization", 260, 390, 150, 260, Math.PI / 3);
  addRing("github_project", 445, 600, 220, 100, Math.PI / 4);
  addRing("hackathon_project", 730, 610, 250, 110, -Math.PI / 4);
  addRing("theme", 600, 190, 300, 90, Math.PI);
  addRing("source_event", 880, 385, 210, 260, -Math.PI / 3);
  addRing("event", 940, 270, 130, 170, -Math.PI / 5);
  addRing("sponsor", 930, 550, 170, 140, Math.PI / 2);

  const known = new Set(positioned.map((node) => node.id));
  const filteredEdges = edges.filter((edge) => known.has(edge.from) && known.has(edge.to));
  const cappedEdges = [...filteredEdges]
    .sort((a, b) => edgePriority(b) - edgePriority(a))
    .slice(0, maxRenderedGraphEdges);
  return { nodes: positioned, edges: cappedEdges, byId: new Map(positioned.map((node) => [node.id, node])) };
}

function edgePriority(edge: EcosystemGraphEdge) {
  const typeBoosts: Record<string, number> = {
    warm_path: 70,
    project_maker: 64,
    co_builder: 56,
    organizer: 52,
    project_repo: 48,
    builder_proof: 44,
    theme_person: 36,
    same_organization: 28,
    shared_theme: 24
  };
  const userBoost = edge.from === "user" || edge.to === "user" ? 90 : 0;
  return userBoost + (typeBoosts[edge.type ?? ""] ?? 0) + (edge.strength ?? 45);
}

function edgeStroke(type?: string) {
  if (type === "sponsors") {
    return "#c0842f";
  }
  if (type === "theme_person" || type === "theme_org") {
    return "#0f766e";
  }
  if (type === "builder_proof" || type === "repo_owner" || type === "theme_project") {
    return "#24292f";
  }
  if (type === "hackathon_signal" || type === "project_repo" || type === "project_maker" || type === "project_org" || type === "theme_hackathon_project") {
    return "#c2410c";
  }
  if (type === "can_host") {
    return "#6366f1";
  }
  if (type === "organizer" || type === "presented_by") {
    return "#2563eb";
  }
  if (type === "market_example") {
    return "#7c3aed";
  }
  return "#8d9489";
}

function entityFromId(id: string, data: EcosystemData): SelectedEntity | null {
  const person = data.people?.find((item) => item.id === id);
  if (person) {
    return { kind: "person", item: person };
  }
  const organization = data.organizations?.find((item) => item.id === id);
  if (organization) {
    return { kind: "organization", item: organization };
  }
  const githubProject = data.github_projects?.find((item) => item.id === id) ?? data.github_profile?.repositories?.find((item) => item.id === id);
  if (githubProject) {
    return { kind: "github_project", item: githubProject };
  }
  const hackathonProject = data.hackathon_projects?.find((item) => item.id === id);
  if (hackathonProject) {
    return { kind: "hackathon_project", item: hackathonProject };
  }
  const cluster = data.network_clusters?.find((item) => item.id === id);
  if (cluster) {
    return { kind: "cluster", item: cluster };
  }
  const event = data.event_concepts?.find((item) => item.id === id);
  if (event) {
    return { kind: "event", item: event };
  }
  const sourceEvent = data.event_sources?.find((item) => item.id === id);
  if (sourceEvent) {
    return { kind: "source_event", item: sourceEvent };
  }
  const sponsor = data.sponsor_hypotheses?.find((item) => item.id === id);
  if (sponsor) {
    return { kind: "sponsor", item: sponsor };
  }
  const graphNode = data.ecosystem_graph?.nodes?.find((item) => item.id === id);
  return graphNode ? { kind: "graph", item: graphNode } : null;
}

function feedbackTargetFromSelection(selected: SelectedEntity | null): FeedbackTarget | null {
  if (!selected) {
    return null;
  }
  if (selected.kind === "person") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "person",
      entity_label: item.name,
      source: {
        kind: selected.kind,
        role: item.role,
        organization: item.organization,
        linkedin_url: item.linkedin_url,
        github_url: item.github_url
      }
    };
  }
  if (selected.kind === "organization") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "organization",
      entity_label: item.name,
      source: { kind: selected.kind, type: item.type }
    };
  }
  if (selected.kind === "cluster") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "theme",
      entity_label: item.label,
      source: { kind: selected.kind, keywords: item.keywords ?? [] }
    };
  }
  if (selected.kind === "event") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "event",
      entity_label: item.name,
      source: { kind: selected.kind, event_type: item.event_type, anchor_people: item.anchor_people ?? [] }
    };
  }
  if (selected.kind === "source_event") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "source_event",
      entity_label: item.title,
      source: { kind: selected.kind, source_url: item.source_url, platform: item.platform }
    };
  }
  if (selected.kind === "github_project") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "github_project",
      entity_label: item.full_name,
      source: { kind: selected.kind, url: item.url, language: item.language, topics: item.topics ?? [] }
    };
  }
  if (selected.kind === "hackathon_project") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "hackathon_project",
      entity_label: item.title,
      source: { kind: selected.kind, source_url: item.source_url, github_url: item.github_url, platform: item.platform }
    };
  }
  if (selected.kind === "sponsor") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "sponsor",
      entity_label: item.name,
      source: { kind: selected.kind, type: item.type, compatible_event_ids: item.compatible_event_ids ?? [] }
    };
  }
  if (selected.kind === "action_play") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "action_play",
      entity_label: item.title,
      source: { kind: selected.kind, target_name: item.target_name, play_type: item.play_type }
    };
  }
  if (selected.kind === "path") {
    const item = selected.item;
    return {
      entity_id: item.id,
      entity_type: "warm_path",
      entity_label: item.target_name,
      source: { kind: selected.kind, target_type: item.target_type, relationship: item.relationship }
    };
  }
  return {
    entity_id: selected.item.id,
    entity_type: selected.item.type,
    entity_label: selected.item.label,
    source: { kind: selected.kind }
  };
}

function isPastSourceEvent(event: SourceEventBrief) {
  const status = `${event.status ?? ""}`.toLowerCase();
  if (status.includes("past")) {
    return true;
  }
  if (status.includes("ended") || status.includes("closed")) {
    return true;
  }
  return false;
}

function statusLabel(activeJob: JobRecord | undefined, latest: AnalysisRecord | null | undefined) {
  if (activeJob) {
    const stage = typeof activeJob.progress?.stage === "string" ? activeJob.progress.stage : "running";
    return `${stage.replaceAll("_", " ")} · ${activeJob.progress?.percent ?? 0}%`;
  }
  if (latest) {
    return `latest run ${formatTime(latest.created_at)}`;
  }
  return "ready";
}

function formatTime(value: string) {
  try {
    return new Intl.DateTimeFormat("en-US", {
      hour: "numeric",
      minute: "2-digit",
      timeZone: "UTC"
    }).format(new Date(value));
  } catch {
    return value;
  }
}
