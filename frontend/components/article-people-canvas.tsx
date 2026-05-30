"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type {
  PointerEvent as ReactPointerEvent,
  ReactNode,
  WheelEvent as ReactWheelEvent
} from "react";
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
  Network,
  Newspaper,
  RotateCcw,
  RefreshCw,
  UserRound,
  ZoomIn,
  ZoomOut
} from "lucide-react";

import {
  ArticleClusterRecord,
  ArticleRecord,
  DashboardPayload,
  SourceEventRecord,
  acquisitionStreamUrl,
  createAgenticLoopJob,
  createArticleClusterJob,
  createLiveIngestJob,
  createRustActionJob,
  getDashboard
} from "@/lib/api";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

type CanvasArticle = {
  id: string;
  title: string;
  originalTitle: string;
  source: string;
  sourceCountry: string;
  sourceCountryCode: string;
  sourceLanguage: string;
  translationStatus: string;
  url: string;
  summary: string;
  originalSummary: string;
  score: number;
  signalType: string;
  publishedAt: string;
  peopleIds: string[];
  organizationNames: string[];
};

type CanvasPerson = {
  id: string;
  name: string;
  role: string;
  organization: string;
  gravity: number;
  why: string;
  nextAction: string;
  sourceCount: number;
  articleIds: string[];
};

type CanvasCluster = {
  id: string;
  label: string;
  summary: string;
  score: number;
  articleCount: number;
  peopleCount: number;
  articleIds: string[];
  people: ArticleClusterRecord["people"];
  sources: string[];
  keywords: string[];
  evidence: ArticleClusterRecord["evidence"];
  updatedAt: string;
};

type CanvasData = {
  articles: CanvasArticle[];
  people: CanvasPerson[];
  clusters: CanvasCluster[];
  ingestedArticleCount: number;
  articlePeopleCount: number;
};

type GraphNode = {
  id: string;
  type: "article" | "person" | "cluster";
  label: string;
  subtitle: string;
  score: number;
  x: number;
  y: number;
  article?: CanvasArticle;
  person?: CanvasPerson;
  cluster?: CanvasCluster;
};

type GraphEdge = {
  id: string;
  from: string;
  to: string;
  strength: number;
  kind: "article_person" | "article_cluster" | "cluster_person" | "person_person";
  label?: string;
};

type GraphData = {
  nodes: GraphNode[];
  edges: GraphEdge[];
};

const STREAM_FALLBACK_INTERVAL_MS = 15000;
const MIN_CANVAS_ZOOM = 0.6;
const MAX_CANVAS_ZOOM = 3;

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
  },
  live_ingest_scheduler: {
    enabled: false,
    interval_seconds: 0,
    last_tick_at: null,
    last_job_id: null,
    last_error: null
  },
  article_cluster_scheduler: {
    enabled: false,
    interval_seconds: 0,
    last_tick_at: null,
    last_job_id: null,
    last_error: null
  },
  article_clusters: null
};

export function ArticlePeopleCanvas() {
  const [dashboard, setDashboard] = useState<DashboardPayload>(emptyDashboard);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [triggeringIngest, setTriggeringIngest] = useState(false);
  const [triggeringCluster, setTriggeringCluster] = useState(false);
  const [triggeringAction, setTriggeringAction] = useState(false);
  const [triggeringLoop, setTriggeringLoop] = useState(false);
  const [monitorCollapsed, setMonitorCollapsed] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const [lastChangeAt, setLastChangeAt] = useState<string | null>(null);
  const [pollCount, setPollCount] = useState(0);
  const [streamEventCount, setStreamEventCount] = useState(0);
  const [streamConnected, setStreamConnected] = useState(false);
  const [lastPollDurationMs, setLastPollDurationMs] = useState<number | null>(null);
  const [nextPollAt, setNextPollAt] = useState<number | null>(null);
  const [clock, setClock] = useState(Date.now());
  const requestInFlight = useRef(false);
  const lastFingerprint = useRef("");

  const acceptDashboard = useCallback((payload: DashboardPayload, durationMs: number | null) => {
    const nextFingerprint = dashboardFingerprint(payload);
    if (lastFingerprint.current && lastFingerprint.current !== nextFingerprint) {
      setLastChangeAt(new Date().toISOString());
    }
    lastFingerprint.current = nextFingerprint;
    setDashboard(payload);
    setLastSyncedAt(new Date().toISOString());
    setPollCount((count) => count + 1);
    if (durationMs !== null) {
      setLastPollDurationMs(durationMs);
    }
    setError(null);
  }, []);

  const loadDashboard = useCallback(async (manual = false) => {
    if (requestInFlight.current) {
      return;
    }
    requestInFlight.current = true;
    if (manual) {
      setRefreshing(true);
    }
    const startedAt = performance.now();
    try {
      const payload = await getDashboard();
      acceptDashboard(payload, Math.round(performance.now() - startedAt));
    } catch (err) {
      setPollCount((count) => count + 1);
      setError(err instanceof Error ? err.message : "Unable to load article canvas");
    } finally {
      setLoading(false);
      setNextPollAt(Date.now() + STREAM_FALLBACK_INTERVAL_MS);
      if (manual) {
        setRefreshing(false);
      }
      requestInFlight.current = false;
    }
  }, [acceptDashboard]);

  useEffect(() => {
    void loadDashboard(false);
    const stream = new EventSource(acquisitionStreamUrl());
    stream.onopen = () => {
      setStreamConnected(true);
      setNextPollAt(null);
    };
    stream.addEventListener("dashboard", (event) => {
      try {
        const payload = JSON.parse(event.data) as { dashboard?: DashboardPayload };
        if (payload.dashboard) {
          acceptDashboard(payload.dashboard, null);
          setLoading(false);
          setStreamEventCount((count) => count + 1);
          setNextPollAt(null);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to read acquisition stream");
      }
    });
    stream.addEventListener("dashboard_changed", () => {
      setStreamConnected(true);
      setStreamEventCount((count) => count + 1);
      setNextPollAt(null);
      void loadDashboard(false);
    });
    stream.addEventListener("heartbeat", () => {
      setStreamConnected(true);
      setStreamEventCount((count) => count + 1);
      setNextPollAt(null);
    });
    stream.onerror = () => {
      setStreamConnected(false);
      setNextPollAt(Date.now() + STREAM_FALLBACK_INTERVAL_MS);
    };
    const fallback = window.setInterval(() => {
      if (stream.readyState !== EventSource.OPEN) {
        void loadDashboard(false);
      }
    }, STREAM_FALLBACK_INTERVAL_MS);
    return () => {
      stream.close();
      window.clearInterval(fallback);
    };
  }, [loadDashboard]);

  useEffect(() => {
    const ticker = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(ticker);
  }, []);

  const canvas = useMemo(() => buildCanvasData(dashboard), [dashboard]);
  const graph = useMemo(() => buildGraphData(canvas), [canvas]);

  useEffect(() => {
    setSelectedNodeId((current) =>
      current && graph.nodes.some((node) => node.id === current) ? current : null
    );
  }, [graph.nodes]);

  const selectedNode = graph.nodes.find((node) => node.id === selectedNodeId) ?? null;
  const selectedNeighborIds = useMemo(() => {
    if (!selectedNodeId) {
      return new Set<string>();
    }
    return new Set(
      graph.edges.flatMap((edge) => {
        if (edge.from === selectedNodeId) {
          return [edge.to];
        }
        if (edge.to === selectedNodeId) {
          return [edge.from];
        }
        return [];
      })
    );
  }, [graph.edges, selectedNodeId]);

  const visibleArticleNodes = graph.nodes.filter((node) => node.type === "article").length;
  const visiblePersonNodes = graph.nodes.filter((node) => node.type === "person").length;
  const visibleClusterNodes = graph.nodes.filter((node) => node.type === "cluster").length;

  const runIngestNow = useCallback(async () => {
    setTriggeringIngest(true);
    try {
      await createLiveIngestJob({
        categories: ["markets", "defense", "technology", "science", "government"],
        countries: ["US", "CN", "GLOBAL"],
        keywords: [
          "procurement",
          "defense production",
          "supply chain",
          "robotics",
          "energy storage",
          "semiconductors",
          "contract award",
          "industrial AI"
        ],
        max_articles: 40,
        live_scrape: true,
        notes: "Manually triggered from the live Article People Canvas monitor."
      });
      setLastChangeAt(new Date().toISOString());
      await loadDashboard(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to trigger live ingest");
    } finally {
      setTriggeringIngest(false);
    }
  }, [loadDashboard]);

  const runClusterNow = useCallback(async () => {
    setTriggeringCluster(true);
    try {
      await createArticleClusterJob();
      setLastChangeAt(new Date().toISOString());
      await loadDashboard(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to trigger article clustering");
    } finally {
      setTriggeringCluster(false);
    }
  }, [loadDashboard]);

  const runActionNow = useCallback(async () => {
    setTriggeringAction(true);
    try {
      await createRustActionJob();
      setLastChangeAt(new Date().toISOString());
      await loadDashboard(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to trigger Rust action agent");
    } finally {
      setTriggeringAction(false);
    }
  }, [loadDashboard]);

  const runAgenticLoopNow = useCallback(async () => {
    setTriggeringLoop(true);
    try {
      await createAgenticLoopJob({
        categories: ["markets", "defense", "technology", "science", "government"],
        countries: ["US", "CN", "GLOBAL"],
        max_branches: 6,
        max_articles: 12,
        notes: "Manually triggered from the Article People Canvas to branch from current graph memory."
      });
      setLastChangeAt(new Date().toISOString());
      await loadDashboard(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to trigger agentic loop");
    } finally {
      setTriggeringLoop(false);
    }
  }, [loadDashboard]);

  return (
    <main className="h-screen overflow-hidden bg-[#f3f1ea] text-[#1f2421]">
      <div className="relative h-full min-h-0">
        <CanvasToolbar
          articleCount={visibleArticleNodes}
          ingestedArticleCount={canvas.ingestedArticleCount}
          peopleCount={visiblePersonNodes}
          articlePeopleCount={canvas.articlePeopleCount}
          clusterCount={visibleClusterNodes}
          actionCount={dashboard.latest_actions?.data?.actions?.length ?? 0}
          ingestEnabled={Boolean(dashboard.live_ingest_scheduler?.enabled)}
          clusteringEnabled={Boolean(dashboard.article_cluster_scheduler?.enabled)}
          actionEnabled={Boolean(dashboard.rust_action_scheduler?.enabled)}
          loopEnabled={Boolean(dashboard.agentic_loop_scheduler?.enabled)}
          lastSyncedAt={lastSyncedAt}
          lastChangeAt={lastChangeAt}
          pollIntervalMs={STREAM_FALLBACK_INTERVAL_MS}
          refreshing={refreshing}
          onRefresh={() => void loadDashboard(true)}
        />

        {error ? (
          <div className="absolute left-4 right-4 top-20 z-40 rounded-md border border-[#dfb6aa] bg-[#fff4ef] px-4 py-2 text-sm text-[#9a3d2d]">
            <span className="inline-flex items-center gap-2">
              <AlertTriangle className="h-4 w-4" />
              {error}
            </span>
          </div>
        ) : null}

        {loading ? (
          <div className="absolute inset-0 z-50 flex items-center justify-center bg-[#f3f1ea]/80">
            <div className="flex items-center gap-2 rounded-md border border-[#d8d6cb] bg-white px-4 py-3 text-sm text-[#65716a] shadow-sm">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading graph
            </div>
          </div>
        ) : null}

        <GraphSurface
          graph={graph}
          selectedNodeId={selectedNodeId}
          selectedNeighborIds={selectedNeighborIds}
          onSelect={setSelectedNodeId}
        />

        <NodeInspector
          node={selectedNode}
          graph={graph}
          canvas={canvas}
          onSelect={setSelectedNodeId}
          onClose={() => setSelectedNodeId(null)}
        />

        <LiveMonitor
          dashboard={dashboard}
          pollCount={pollCount}
          lastSyncedAt={lastSyncedAt}
          lastChangeAt={lastChangeAt}
          lastPollDurationMs={lastPollDurationMs}
          nextPollAt={nextPollAt}
          clock={clock}
          triggeringIngest={triggeringIngest}
          triggeringCluster={triggeringCluster}
          triggeringAction={triggeringAction}
          triggeringLoop={triggeringLoop}
          streamConnected={streamConnected}
          streamEventCount={streamEventCount}
          collapsed={monitorCollapsed}
          onToggleCollapsed={() => setMonitorCollapsed((value) => !value)}
          onRunIngest={() => void runIngestNow()}
          onRunCluster={() => void runClusterNow()}
          onRunAction={() => void runActionNow()}
          onRunLoop={() => void runAgenticLoopNow()}
        />
      </div>
    </main>
  );
}

function CanvasToolbar({
  articleCount,
  ingestedArticleCount,
  peopleCount,
  articlePeopleCount,
  clusterCount,
  actionCount,
  ingestEnabled,
  clusteringEnabled,
  actionEnabled,
  loopEnabled,
  lastSyncedAt,
  lastChangeAt,
  pollIntervalMs,
  refreshing,
  onRefresh
}: {
  articleCount: number;
  ingestedArticleCount: number;
  peopleCount: number;
  articlePeopleCount: number;
  clusterCount: number;
  actionCount: number;
  ingestEnabled: boolean;
  clusteringEnabled: boolean;
  actionEnabled: boolean;
  loopEnabled: boolean;
  lastSyncedAt: string | null;
  lastChangeAt: string | null;
  pollIntervalMs: number;
  refreshing: boolean;
  onRefresh: () => void;
}) {
  return (
    <header className="absolute left-4 right-4 top-4 z-30 flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#d8d6cb] bg-[#fbfaf6]/95 px-4 py-3 shadow-sm backdrop-blur">
      <div className="flex min-w-0 items-center gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-[#1f6f68] text-white">
          <Network className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold">Article People Canvas</h1>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <Badge variant="outline">{articleCount} visible / {ingestedArticleCount} ingested articles</Badge>
            <Badge variant="outline">{peopleCount} person nodes</Badge>
            <Badge variant={articlePeopleCount ? "default" : "destructive"}>
              {articlePeopleCount} article people
            </Badge>
            <Badge variant={clusterCount ? "default" : "destructive"}>
              {clusterCount} clusters
            </Badge>
            <Badge variant={actionCount ? "default" : "destructive"}>
              {actionCount} actions
            </Badge>
            <Badge variant="outline">ingest {ingestEnabled ? "on" : "off"}</Badge>
            <Badge variant="outline">cluster {clusteringEnabled ? "on" : "off"}</Badge>
            <Badge variant="outline">act {actionEnabled ? "on" : "off"}</Badge>
            <Badge variant="outline">loop {loopEnabled ? "on" : "off"}</Badge>
            <Badge variant="outline">fallback {Math.round(pollIntervalMs / 1000)}s</Badge>
            {lastSyncedAt ? <Badge variant="outline">synced {formatClock(lastSyncedAt)}</Badge> : null}
            {lastChangeAt ? <Badge variant="default">new data {formatClock(lastChangeAt)}</Badge> : null}
          </div>
        </div>
      </div>
      <Button
        type="button"
        size="icon"
        variant="outline"
        aria-label="Refresh graph"
        onClick={onRefresh}
        disabled={refreshing}
      >
        <RefreshCw className={cn("h-4 w-4", refreshing && "animate-spin")} />
      </Button>
    </header>
  );
}

function GraphSurface({
  graph,
  selectedNodeId,
  selectedNeighborIds,
  onSelect
}: {
  graph: GraphData;
  selectedNodeId: string | null;
  selectedNeighborIds: Set<string>;
  onSelect: (id: string) => void;
}) {
  const hasSelection = Boolean(selectedNodeId);
  const [viewport, setViewport] = useState({ zoom: 1, panX: 0, panY: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const panStart = useRef<{ x: number; y: number; panX: number; panY: number } | null>(null);

  const zoomBy = useCallback((factor: number) => {
    setViewport((current) => ({
      ...current,
      zoom: clamp(current.zoom * factor, MIN_CANVAS_ZOOM, MAX_CANVAS_ZOOM)
    }));
  }, []);

  const resetViewport = useCallback(() => {
    panStart.current = null;
    setIsPanning(false);
    setViewport({ zoom: 1, panX: 0, panY: 0 });
  }, []);

  const handleWheel = useCallback((event: ReactWheelEvent<HTMLElement>) => {
    event.preventDefault();
    zoomBy(event.deltaY < 0 ? 1.12 : 0.88);
  }, [zoomBy]);

  const handlePointerDown = useCallback((event: ReactPointerEvent<HTMLElement>) => {
    if (event.button !== 0) {
      return;
    }
    if (event.target instanceof Element && event.target.closest("button,a")) {
      return;
    }
    panStart.current = {
      x: event.clientX,
      y: event.clientY,
      panX: viewport.panX,
      panY: viewport.panY
    };
    setIsPanning(true);
    event.currentTarget.setPointerCapture(event.pointerId);
  }, [viewport.panX, viewport.panY]);

  const handlePointerMove = useCallback((event: ReactPointerEvent<HTMLElement>) => {
    if (!panStart.current) {
      return;
    }
    setViewport((current) => ({
      ...current,
      panX: panStart.current ? panStart.current.panX + event.clientX - panStart.current.x : current.panX,
      panY: panStart.current ? panStart.current.panY + event.clientY - panStart.current.y : current.panY
    }));
  }, []);

  const stopPanning = useCallback((event: ReactPointerEvent<HTMLElement>) => {
    panStart.current = null;
    setIsPanning(false);
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  }, []);

  return (
    <section
      className={cn("relative h-full w-full overflow-hidden", isPanning ? "cursor-grabbing" : "cursor-grab")}
      style={{
        backgroundImage:
          "radial-gradient(circle at 1px 1px, rgba(70, 81, 73, 0.16) 1px, transparent 0)",
        backgroundSize: "28px 28px",
        touchAction: "none"
      }}
      onWheel={handleWheel}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={stopPanning}
      onPointerCancel={stopPanning}
    >
      <div
        className="absolute inset-0 will-change-transform"
        style={{
          transform: `translate(${viewport.panX}px, ${viewport.panY}px) scale(${viewport.zoom})`,
          transformOrigin: "center center"
        }}
      >
        <svg
          aria-hidden="true"
          className="absolute inset-0 h-full w-full"
          preserveAspectRatio="none"
          viewBox="0 0 100 100"
        >
          {graph.edges.map((edge) => {
            const from = graph.nodes.find((node) => node.id === edge.from);
            const to = graph.nodes.find((node) => node.id === edge.to);
            if (!from || !to) {
              return null;
            }
            if (
              edge.kind === "person_person" &&
              (!selectedNodeId || (edge.from !== selectedNodeId && edge.to !== selectedNodeId))
            ) {
              return null;
            }
            const active =
              !hasSelection || edge.from === selectedNodeId || edge.to === selectedNodeId;
            if (hasSelection && !active) {
              return null;
            }
            const midX = (from.x + to.x) / 2;
            const isPeopleLink = edge.kind === "person_person";
            const bend = isPeopleLink
              ? 7
              : from.type === "cluster" || to.type === "cluster"
                ? 0
                : from.type === "article"
                  ? -4
                  : 4;
            return (
              <path
                key={edge.id}
                d={`M ${from.x} ${from.y} C ${midX} ${from.y + bend}, ${midX} ${to.y - bend}, ${to.x} ${to.y}`}
                fill="none"
                stroke={active ? (isPeopleLink ? "#d54f37" : "#1f6f68") : "#c8c4b7"}
                strokeDasharray={isPeopleLink ? "1.1 0.85" : undefined}
                strokeOpacity={active ? (hasSelection ? (isPeopleLink ? 0.76 : 0.68) : 0.38) : 0.18}
                strokeWidth={active ? (isPeopleLink ? 0.38 : 0.34) : 0.22}
              />
            );
          })}
        </svg>

        {graph.nodes.map((node) => {
          const selected = node.id === selectedNodeId;
          const adjacent = selectedNeighborIds.has(node.id);
          const dimmed = hasSelection && !selected && !adjacent;
          return (
            <GraphNodeButton
              key={node.id}
              node={node}
              selected={selected}
              adjacent={adjacent}
              dimmed={dimmed}
              onSelect={onSelect}
            />
          );
        })}
      </div>

      <div className="absolute left-4 top-24 z-30 flex items-center gap-1 rounded-md border border-[#d8d6cb] bg-[#fbfaf6]/95 p-1 shadow-sm backdrop-blur">
        <Button
          type="button"
          size="icon"
          variant="outline"
          title="Zoom out"
          aria-label="Zoom out"
          disabled={viewport.zoom <= MIN_CANVAS_ZOOM}
          onClick={() => zoomBy(0.82)}
        >
          <ZoomOut className="h-4 w-4" />
        </Button>
        <span className="w-14 select-none text-center font-mono text-xs text-[#465149]">
          {Math.round(viewport.zoom * 100)}%
        </span>
        <Button
          type="button"
          size="icon"
          variant="outline"
          title="Zoom in"
          aria-label="Zoom in"
          disabled={viewport.zoom >= MAX_CANVAS_ZOOM}
          onClick={() => zoomBy(1.22)}
        >
          <ZoomIn className="h-4 w-4" />
        </Button>
        <Button
          type="button"
          size="icon"
          variant="outline"
          title="Reset canvas view"
          aria-label="Reset canvas view"
          onClick={resetViewport}
        >
          <RotateCcw className="h-4 w-4" />
        </Button>
      </div>

      {!graph.nodes.length ? (
        <div className="absolute inset-0 flex items-center justify-center p-8">
          <div className="rounded-md border border-[#d8d6cb] bg-white px-5 py-4 text-sm text-[#65716a] shadow-sm">
            No article or person nodes loaded yet.
          </div>
        </div>
      ) : null}
    </section>
  );
}

function GraphNodeButton({
  node,
  selected,
  adjacent,
  dimmed,
  onSelect
}: {
  node: GraphNode;
  selected: boolean;
  adjacent: boolean;
  dimmed: boolean;
  onSelect: (id: string) => void;
}) {
  const isArticle = node.type === "article";
  const isCluster = node.type === "cluster";
  const showLabel = selected || adjacent || isCluster;
  const personNodeSize = selected || adjacent ? "h-12 w-12" : "h-8 w-8";
  return (
    <button
      type="button"
      className={cn(
        "absolute z-10 flex -translate-x-1/2 -translate-y-1/2 cursor-pointer flex-col items-center gap-2 text-center transition duration-150",
        dimmed && "opacity-25",
        (selected || adjacent) && "z-20 scale-105"
      )}
      style={{ left: `${node.x}%`, top: `${node.y}%` }}
      onClick={() => onSelect(node.id)}
      aria-label={`Select ${node.type} ${node.label}`}
    >
      <span
        className={cn(
          "flex items-center justify-center rounded-full border-2 bg-white shadow-sm",
          isCluster ? "h-[72px] w-[72px]" : isArticle ? "h-16 w-16" : personNodeSize,
          selected
            ? "border-[#d54f37] ring-4 ring-[#d54f37]/15"
            : adjacent
              ? "border-[#1f6f68]"
              : "border-[#d8d6cb]",
          isCluster ? "text-[#d54f37]" : isArticle ? "text-[#7b5b2d]" : "text-[#1f6f68]"
        )}
      >
        {isCluster ? (
          <Network className="h-7 w-7" />
        ) : isArticle ? (
          <Newspaper className="h-6 w-6" />
        ) : (
          <UserRound className={cn(selected || adjacent ? "h-5 w-5" : "h-4 w-4")} />
        )}
      </span>
      {showLabel ? (
        <span
          className={cn(
            "max-w-[168px] rounded-md border bg-[#fbfaf6]/95 px-2 py-1 text-xs leading-4 shadow-sm",
            selected ? "border-[#d54f37]" : "border-[#d8d6cb]"
          )}
        >
          <span className="block truncate font-semibold">{node.label}</span>
          <span className="block truncate text-[#65716a]">{node.score}/100 | {node.subtitle}</span>
        </span>
      ) : null}
    </button>
  );
}

function NodeInspector({
  node,
  graph,
  canvas,
  onSelect,
  onClose
}: {
  node: GraphNode | null;
  graph: GraphData;
  canvas: CanvasData;
  onSelect: (id: string) => void;
  onClose: () => void;
}) {
  if (!node) {
    return (
      <aside className="absolute bottom-4 right-4 z-30 w-[380px] max-w-[calc(100vw-32px)] rounded-md border border-[#d8d6cb] bg-[#fbfaf6]/95 p-4 text-sm text-[#65716a] shadow-sm backdrop-blur">
        Select an article, cluster, or person node to inspect the evidence and relationships.
      </aside>
    );
  }

  const connected = connectedNodes(node, graph);

  return (
    <aside className="absolute bottom-4 right-4 z-30 max-h-[calc(100vh-120px)] w-[440px] max-w-[calc(100vw-32px)] overflow-auto rounded-md border border-[#d8d6cb] bg-[#fbfaf6]/95 p-4 shadow-sm backdrop-blur">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={node.type === "article" ? "secondary" : "default"}>
              {node.type}
            </Badge>
            <Badge variant="outline">{node.score}/100</Badge>
          </div>
          <h2 className="mt-3 text-lg font-semibold leading-6">{node.label}</h2>
          <p className="mt-1 text-sm text-[#65716a]">{node.subtitle}</p>
        </div>
        <Button type="button" variant="outline" size="sm" onClick={onClose}>
          Clear
        </Button>
      </div>

      {node.article ? (
        <ArticleInspector article={node.article} connected={connected} onSelect={onSelect} />
      ) : null}
      {node.cluster ? (
        <ClusterInspector cluster={node.cluster} connected={connected} onSelect={onSelect} />
      ) : null}
      {node.person ? (
        <PersonInspector person={node.person} connected={connected} canvas={canvas} onSelect={onSelect} />
      ) : null}
    </aside>
  );
}

function LiveMonitor({
  dashboard,
  pollCount,
  lastSyncedAt,
  lastChangeAt,
  lastPollDurationMs,
  nextPollAt,
  clock,
  triggeringIngest,
  triggeringCluster,
  triggeringAction,
  triggeringLoop,
  streamConnected,
  streamEventCount,
  collapsed,
  onToggleCollapsed,
  onRunIngest,
  onRunCluster,
  onRunAction,
  onRunLoop
}: {
  dashboard: DashboardPayload;
  pollCount: number;
  lastSyncedAt: string | null;
  lastChangeAt: string | null;
  lastPollDurationMs: number | null;
  nextPollAt: number | null;
  clock: number;
  triggeringIngest: boolean;
  triggeringCluster: boolean;
  triggeringAction: boolean;
  triggeringLoop: boolean;
  streamConnected: boolean;
  streamEventCount: number;
  collapsed: boolean;
  onToggleCollapsed: () => void;
  onRunIngest: () => void;
  onRunCluster: () => void;
  onRunAction: () => void;
  onRunLoop: () => void;
}) {
  const latestJob = dashboard.jobs[0];
  const latestAnalysis = dashboard.latest_analysis;
  const latestArticleAnalysis = [dashboard.latest_analysis, ...dashboard.analyses]
    .filter(Boolean)
    .find((analysis) => (analysis?.data?.articles?.length ?? 0) > 0);
  const latestArticles = latestArticleAnalysis?.data?.articles ?? [];
  const latestArticlePeople = latestArticles.reduce(
    (count, article) => count + (article.people?.length ?? 0),
    0
  );
  const liveScheduler = dashboard.live_ingest_scheduler;
  const clusterScheduler = dashboard.article_cluster_scheduler;
  const actionScheduler = dashboard.rust_action_scheduler;
  const loopScheduler = dashboard.agentic_loop_scheduler;
  const latestClusterAnalysis = dashboard.article_clusters;
  const latestClusters = latestClusterAnalysis?.data?.clusters ?? [];
  const latestActionAnalysis = dashboard.latest_actions;
  const latestActions = latestActionAnalysis?.data?.actions ?? [];
  const latestLoopAnalysis = dashboard.latest_agentic_loop;
  const latestLoopBranches = latestLoopAnalysis?.data?.branch_queries?.length ?? 0;
  const latestLoopArticles = latestLoopAnalysis?.data?.articles?.length ?? 0;
  const nextPollSeconds = nextPollAt === null ? null : Math.max(0, Math.ceil((nextPollAt - clock) / 1000));
  const nextBackendIngestSeconds =
    liveScheduler?.last_tick_at && liveScheduler.interval_seconds
      ? secondsUntil(liveScheduler.last_tick_at, liveScheduler.interval_seconds, clock)
      : null;
  const nextClusterSeconds =
    clusterScheduler?.last_tick_at && clusterScheduler.interval_seconds
      ? secondsUntil(clusterScheduler.last_tick_at, clusterScheduler.interval_seconds, clock)
      : null;
  const nextActionSeconds =
    actionScheduler?.last_tick_at && actionScheduler.interval_seconds
      ? secondsUntil(actionScheduler.last_tick_at, actionScheduler.interval_seconds, clock)
      : null;
  const nextLoopSeconds =
    loopScheduler?.last_tick_at && loopScheduler.interval_seconds
      ? secondsUntil(loopScheduler.last_tick_at, loopScheduler.interval_seconds, clock)
      : null;

  if (collapsed) {
    return (
      <aside className="absolute bottom-4 left-4 z-30 w-[330px] max-w-[calc(100vw-32px)] rounded-md border border-[#d8d6cb] bg-[#fbfaf6]/95 p-3 shadow-sm backdrop-blur">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className={cn("h-2.5 w-2.5 rounded-full", streamConnected ? "bg-[#1f6f68]" : "bg-[#d54f37]")} />
              <h2 className="truncate text-sm font-semibold">Live intake monitor</h2>
            </div>
            <div className="mt-2 flex flex-wrap gap-2">
              <Badge variant="outline">{streamConnected ? "stream on" : "fallback"}</Badge>
              <Badge variant="outline">{latestActions.length} actions</Badge>
              <Badge variant="outline">{latestLoopBranches} branches</Badge>
              {latestJob ? <Badge variant="outline">{String(latestJob.request.kind ?? "job")}</Badge> : null}
            </div>
          </div>
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label="Expand live monitor"
            onClick={onToggleCollapsed}
          >
            <ChevronUp className="h-4 w-4" />
          </Button>
        </div>
      </aside>
    );
  }

  return (
    <aside className="absolute bottom-4 left-4 z-30 max-h-[calc(100vh-112px)] w-[360px] max-w-[calc(100vw-32px)] overflow-auto rounded-md border border-[#d8d6cb] bg-[#fbfaf6]/95 p-3 shadow-sm backdrop-blur">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="relative flex h-3 w-3">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#1f6f68] opacity-55" />
              <span className="relative inline-flex h-3 w-3 rounded-full bg-[#1f6f68]" />
            </span>
            <h2 className="text-sm font-semibold">Live intake monitor</h2>
          </div>
          <p className="mt-1 text-xs text-[#65716a]">
            Frontend listens to the acquisition stream; fallback refresh runs only if it disconnects.
          </p>
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label="Collapse live monitor"
            onClick={onToggleCollapsed}
          >
            <ChevronDown className="h-4 w-4" />
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRunLoop}
            disabled={triggeringLoop}
          >
            {triggeringLoop ? <Loader2 className="h-4 w-4 animate-spin" /> : <Network className="h-4 w-4" />}
            Loop now
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRunAction}
            disabled={triggeringAction}
          >
            {triggeringAction ? <Loader2 className="h-4 w-4 animate-spin" /> : <Network className="h-4 w-4" />}
            Act now
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRunCluster}
            disabled={triggeringCluster}
          >
            {triggeringCluster ? <Loader2 className="h-4 w-4 animate-spin" /> : <Network className="h-4 w-4" />}
            Cluster now
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRunIngest}
            disabled={triggeringIngest}
          >
            {triggeringIngest ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
            Ingest now
          </Button>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
        <StatusTile label="stream" value={streamConnected ? "connected" : "fallback"} />
        <StatusTile label="stream events" value={`#${streamEventCount}`} />
        <StatusTile label="state syncs" value={`#${pollCount}`} />
        <StatusTile label="fallback refresh" value={nextPollSeconds === null ? "idle" : `${nextPollSeconds}s`} />
        <StatusTile label="last api sync" value={lastSyncedAt ? formatClock(lastSyncedAt) : "never"} />
        <StatusTile label="api latency" value={lastPollDurationMs === null ? "-" : `${lastPollDurationMs}ms`} />
        <StatusTile label="payload changed" value={lastChangeAt ? formatClock(lastChangeAt) : "not yet"} />
        <StatusTile
          label="backend ingest"
          value={liveScheduler?.enabled ? `next ${nextBackendIngestSeconds ?? "-"}s` : "off"}
        />
        <StatusTile
          label="article clusters"
          value={clusterScheduler?.enabled ? `next ${nextClusterSeconds ?? "-"}s` : "off"}
        />
        <StatusTile
          label="rust actions"
          value={actionScheduler?.enabled ? `next ${nextActionSeconds ?? "-"}s` : "off"}
        />
        <StatusTile
          label="agent loop"
          value={loopScheduler?.enabled ? `next ${nextLoopSeconds ?? "-"}s` : "off"}
        />
        <StatusTile label="latest job" value={latestJob ? `${latestJob.status} ${shortId(latestJob.id)}` : "none"} />
        <StatusTile label="latest analysis" value={latestAnalysis ? formatClock(latestAnalysis.created_at) : "none"} />
        <StatusTile label="latest articles" value={`${latestArticles.length}`} />
        <StatusTile label="latest people" value={`${latestArticlePeople}`} />
        <StatusTile label="latest clusters" value={`${latestClusters.length}`} />
        <StatusTile label="latest actions" value={`${latestActions.length}`} />
        <StatusTile label="latest branches" value={`${latestLoopBranches}`} />
        <StatusTile label="branch articles" value={`${latestLoopArticles}`} />
        <StatusTile
          label="clustered at"
          value={latestClusterAnalysis ? formatClock(latestClusterAnalysis.created_at) : "none"}
        />
        <StatusTile
          label="acted at"
          value={latestActionAnalysis ? formatClock(latestActionAnalysis.created_at) : "none"}
        />
      </div>

      {latestJob ? (
        <div className="mt-3 rounded-md border border-[#d8d6cb] bg-white px-3 py-2 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium">{String(latestJob.request.kind ?? "job")}</span>
            <Badge variant={latestJob.status === "failed" ? "destructive" : "outline"}>
              {latestJob.status}
            </Badge>
          </div>
          <p className="mt-1 text-[#65716a]">
            {latestJob.progress.stage ?? "queued"} {latestJob.progress.percent ?? 0}%
          </p>
        </div>
      ) : null}

      {latestActions[0] ? (
        <div className="mt-3 rounded-md border border-[#d8d6cb] bg-white px-3 py-2 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium">top action</span>
            <Badge variant={latestActions[0].priority === "high" ? "default" : "outline"}>
              {latestActions[0].score}/100
            </Badge>
          </div>
          <p className="mt-1 font-medium">{latestActions[0].target_name}</p>
          <p className="mt-1 line-clamp-2 text-[#65716a]">{latestActions[0].next_action}</p>
        </div>
      ) : null}

      {latestLoopAnalysis ? (
        <div className="mt-3 rounded-md border border-[#d8d6cb] bg-white px-3 py-2 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium">agentic loop</span>
            <Badge variant="outline">{latestLoopBranches} branches</Badge>
          </div>
          <p className="mt-1 line-clamp-2 text-[#65716a]">{latestLoopAnalysis.summary}</p>
        </div>
      ) : null}
    </aside>
  );
}

function StatusTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-[#d8d6cb] bg-white px-3 py-2">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-[#65716a]">{label}</p>
      <p className="mt-1 truncate font-mono text-[12px] text-[#1f2421]">{value}</p>
    </div>
  );
}

function ArticleInspector({
  article,
  connected,
  onSelect
}: {
  article: CanvasArticle;
  connected: GraphNode[];
  onSelect: (id: string) => void;
}) {
  return (
    <div className="mt-4 space-y-4">
      <div className="flex flex-wrap gap-2">
        <Badge variant="outline">{sourceDisplayName(article)}</Badge>
        {article.translationStatus && article.translationStatus !== "not_required" ? (
          <Badge variant={article.translationStatus === "translated" ? "default" : "secondary"}>
            {article.translationStatus === "translated" ? "translated" : "translation pending"}
          </Badge>
        ) : null}
      </div>
      <p className="text-sm leading-6">{article.summary}</p>
      {article.originalTitle || article.originalSummary ? (
        <div className="rounded-md border border-[#d8d6cb] bg-white px-3 py-2 text-xs text-[#65716a]">
          <p className="font-semibold uppercase">Original source text</p>
          {article.originalTitle ? <p className="mt-1">{article.originalTitle}</p> : null}
          {article.originalSummary ? <p className="mt-1 line-clamp-3">{article.originalSummary}</p> : null}
        </div>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {article.organizationNames.slice(0, 6).map((name) => (
          <Badge key={name} variant="secondary">
            {name}
          </Badge>
        ))}
      </div>
      <div>
        <p className="text-xs font-semibold uppercase text-[#65716a]">People involved</p>
        <div className="mt-2 grid gap-2">
          {connected
            .filter((item) => item.type === "person")
            .map((person) => (
              <ConnectedNodeButton key={person.id} node={person} onSelect={onSelect}>
                <p className="text-sm font-medium">{person.label}</p>
                <p className="text-xs text-[#65716a]">{person.subtitle}</p>
              </ConnectedNodeButton>
            ))}
          {!connected.some((item) => item.type === "person") ? (
            <p className="text-sm text-[#65716a]">No people are mapped to this article yet.</p>
          ) : null}
        </div>
      </div>
      <div>
        <p className="text-xs font-semibold uppercase text-[#65716a]">Live themes</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {connected
            .filter((item) => item.type === "cluster")
            .map((cluster) => (
              <Badge key={cluster.id} variant="outline">
                {cluster.label}
              </Badge>
            ))}
          {!connected.some((item) => item.type === "cluster") ? (
            <p className="text-sm text-[#65716a]">This article is not in a stored cluster yet.</p>
          ) : null}
        </div>
      </div>
      {article.url ? (
        <a
          href={article.url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-2 rounded-md border border-[#d8d6cb] bg-white px-3 py-2 text-sm font-medium text-[#1f6f68]"
        >
          <ExternalLink className="h-4 w-4" />
          Open source
        </a>
      ) : null}
    </div>
  );
}

function ClusterInspector({
  cluster,
  connected,
  onSelect
}: {
  cluster: CanvasCluster;
  connected: GraphNode[];
  onSelect: (id: string) => void;
}) {
  const articles = connected.filter((item) => item.type === "article");
  const people = connected.filter((item) => item.type === "person");

  return (
    <div className="mt-4 space-y-4">
      <p className="text-sm leading-6">{cluster.summary}</p>
      <div className="grid grid-cols-2 gap-2 text-xs">
        <StatusTile label="articles" value={`${cluster.articleCount}`} />
        <StatusTile label="people" value={`${cluster.peopleCount}`} />
      </div>
      <div>
        <p className="text-xs font-semibold uppercase text-[#65716a]">Keywords</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {cluster.keywords.slice(0, 10).map((keyword) => (
            <Badge key={keyword} variant="secondary">
              {keyword}
            </Badge>
          ))}
        </div>
      </div>
      <div>
        <p className="text-xs font-semibold uppercase text-[#65716a]">People this theme points to</p>
        <div className="mt-2 grid gap-2">
          {people.slice(0, 5).map((person) => (
            <ConnectedNodeButton key={person.id} node={person} onSelect={onSelect}>
              <p className="text-sm font-medium">{person.label}</p>
              <p className="text-xs text-[#65716a]">{person.subtitle}</p>
            </ConnectedNodeButton>
          ))}
          {!people.length ? (
            <p className="text-sm text-[#65716a]">No named people are attached to this cluster yet.</p>
          ) : null}
        </div>
      </div>
      <div>
        <p className="text-xs font-semibold uppercase text-[#65716a]">Evidence articles</p>
        <div className="mt-2 grid gap-2">
          {(articles.length ? articles : cluster.evidence.map((item) => ({
            id: item.article_id,
            label: item.title,
            subtitle: item.source,
            score: item.score
          }))).slice(0, 5).map((article) => (
            <div key={article.id} className="rounded-md border border-[#d8d6cb] bg-white px-3 py-2">
              <p className="text-sm font-medium">{article.label}</p>
              <p className="text-xs text-[#65716a]">{article.score}/100 | {article.subtitle}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function PersonInspector({
  person,
  connected,
  canvas,
  onSelect
}: {
  person: CanvasPerson;
  connected: GraphNode[];
  canvas: CanvasData;
  onSelect: (id: string) => void;
}) {
  const articleTitles = connected
    .filter((item) => item.type === "article")
    .map((item) => item.label);
  const fallbackTitles = person.articleIds
    .map((id) => canvas.articles.find((article) => article.id === id)?.title)
    .filter((title): title is string => Boolean(title));
  const titles = unique([...articleTitles, ...fallbackTitles]);
  const themes = connected
    .filter((item) => item.type === "cluster")
    .map((item) => item.label);
  const connectedPeople = connected.filter((item) => item.type === "person");

  return (
    <div className="mt-4 space-y-4">
      <p className="text-sm leading-6">{person.why || "No gravity explanation recorded yet."}</p>
      {connectedPeople.length ? (
        <div>
          <p className="text-xs font-semibold uppercase text-[#65716a]">Connected people</p>
          <div className="mt-2 grid gap-2">
            {connectedPeople.slice(0, 6).map((connectedPerson) => (
              <ConnectedNodeButton key={connectedPerson.id} node={connectedPerson} onSelect={onSelect}>
                <p className="text-sm font-medium">{connectedPerson.label}</p>
                <p className="text-xs text-[#65716a]">{connectedPerson.score}/100 | {connectedPerson.subtitle}</p>
              </ConnectedNodeButton>
            ))}
          </div>
        </div>
      ) : null}
      {themes.length ? (
        <div>
          <p className="text-xs font-semibold uppercase text-[#65716a]">Live themes</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {themes.map((theme) => (
              <Badge key={theme} variant="outline">
                {theme}
              </Badge>
            ))}
          </div>
        </div>
      ) : null}
      {person.nextAction ? (
        <div className="rounded-md border border-[#d8d6cb] bg-white p-3">
          <p className="text-xs font-semibold uppercase text-[#65716a]">Next action</p>
          <p className="mt-1 text-sm font-medium">{person.nextAction}</p>
        </div>
      ) : null}
      <div>
        <p className="text-xs font-semibold uppercase text-[#65716a]">Evidence articles</p>
        <div className="mt-2 grid gap-2">
          {titles.slice(0, 5).map((title) => (
            <div key={title} className="rounded-md border border-[#d8d6cb] bg-white px-3 py-2 text-sm">
              {title}
            </div>
          ))}
          {!titles.length ? (
            <p className="text-sm text-[#65716a]">No article evidence has been attached yet.</p>
          ) : null}
        </div>
      </div>
    </div>
  );
}

function ConnectedNodeButton({
  node,
  onSelect,
  children
}: {
  node: GraphNode;
  onSelect: (id: string) => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      className="w-full rounded-md border border-[#d8d6cb] bg-white px-3 py-2 text-left transition hover:border-[#1f6f68] hover:bg-[#f4fbf9] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1f6f68]/30"
      onClick={() => onSelect(node.id)}
      aria-label={`Inspect ${node.label}`}
    >
      {children}
    </button>
  );
}

function connectedNodes(node: GraphNode, graph: GraphData) {
  const ids = new Set(
    graph.edges.flatMap((edge) => {
      if (edge.from === node.id) {
        return [edge.to];
      }
      if (edge.to === node.id) {
        return [edge.from];
      }
      return [];
    })
  );
  return graph.nodes.filter((item) => ids.has(item.id));
}

function buildGraphData(canvas: CanvasData): GraphData {
  const peopleById = new Map(canvas.people.map((person) => [person.id, person]));
  const clusters = canvas.clusters.slice(0, 6);
  const clusteredArticleIds = new Set(clusters.flatMap((cluster) => cluster.articleIds));
  const clusteredPersonIds = clusters.flatMap((cluster) => cluster.people.map((person) => person.id));
  const priorityArticles = canvas.articles.filter((article) => clusteredArticleIds.has(article.id));
  const articles = uniqueById([...priorityArticles, ...canvas.articles]).slice(0, 16);
  const connectedPeopleIds = unique(
    [...articles.flatMap((article) => article.peopleIds), ...clusteredPersonIds].filter((id) =>
      peopleById.has(id)
    )
  );
  const fallbackPeopleIds = canvas.people
    .filter((person) => !connectedPeopleIds.includes(person.id))
    .map((person) => person.id);
  const peopleIds = unique([...connectedPeopleIds, ...fallbackPeopleIds]);
  const selectedPeople = peopleIds
    .map((id) => peopleById.get(id))
    .filter((person): person is CanvasPerson => Boolean(person));

  const articleNodes = articles.map((article, index) => {
    const { x, y } = graphPosition(index, articles.length, "article");
    return {
      id: article.id,
      type: "article" as const,
      label: article.title,
      subtitle: sourceDisplayName(article),
      score: article.score,
      x,
      y,
      article
    };
  });
  const clusterNodes = clusters.map((cluster, index) => {
    const { x, y } = graphPosition(index, clusters.length, "cluster");
    return {
      id: cluster.id,
      type: "cluster" as const,
      label: cluster.label,
      subtitle: `${cluster.articleCount} articles | ${cluster.peopleCount} people`,
      score: cluster.score,
      x,
      y,
      cluster
    };
  });
  const personNodes = selectedPeople.map((person, index) => {
    const { x, y } = graphPosition(index, selectedPeople.length, "person");
    return {
      id: person.id,
      type: "person" as const,
      label: person.name,
      subtitle: [person.role, person.organization].filter(Boolean).join(" | "),
      score: person.gravity,
      x,
      y,
      person
    };
  });
  const visibleArticles = new Set(articleNodes.map((node) => node.id));
  const visiblePeople = new Set(personNodes.map((node) => node.id));
  const articlePersonEdges = articles.flatMap((article) =>
    article.peopleIds
      .filter((personId) => visiblePeople.has(personId))
      .map((personId) => ({
        id: `${article.id}_${personId}`,
        from: article.id,
        to: personId,
        strength: Math.max(article.score, peopleById.get(personId)?.gravity ?? 0),
        kind: "article_person" as const,
        label: "mentioned in"
      }))
  );
  const clusterArticleEdges = clusters.flatMap((cluster) =>
    cluster.articleIds
      .filter((articleId) => visibleArticles.has(articleId))
      .map((articleId) => ({
        id: `${cluster.id}_${articleId}`,
        from: articleId,
        to: cluster.id,
        strength: cluster.score,
        kind: "article_cluster" as const,
        label: "supports theme"
      }))
  );
  const clusterPersonEdges = clusters.flatMap((cluster) =>
    cluster.people
      .filter((person) => visiblePeople.has(person.id))
      .map((person) => ({
        id: `${cluster.id}_${person.id}`,
        from: cluster.id,
        to: person.id,
        strength: Math.max(cluster.score, person.gravity),
        kind: "cluster_person" as const,
        label: "points to"
      }))
  );
  const personPersonEdges = buildPersonPersonEdges(selectedPeople, articles, clusters);

  return {
    nodes: [...articleNodes, ...clusterNodes, ...personNodes],
    edges: uniqueEdges([
      ...articlePersonEdges,
      ...clusterArticleEdges,
      ...clusterPersonEdges,
      ...personPersonEdges
    ])
  };
}

function buildPersonPersonEdges(
  people: CanvasPerson[],
  articles: CanvasArticle[],
  clusters: CanvasCluster[]
): GraphEdge[] {
  const articlesByPerson = new Map(people.map((person) => [person.id, new Set(person.articleIds)]));
  const clustersByPerson = new Map<string, Set<string>>();
  for (const cluster of clusters) {
    for (const person of cluster.people) {
      if (!clustersByPerson.has(person.id)) {
        clustersByPerson.set(person.id, new Set());
      }
      clustersByPerson.get(person.id)?.add(cluster.label);
    }
  }

  const articleTitles = new Map(articles.map((article) => [article.id, article.title]));
  const edges: GraphEdge[] = [];
  for (let leftIndex = 0; leftIndex < people.length; leftIndex += 1) {
    for (let rightIndex = leftIndex + 1; rightIndex < people.length; rightIndex += 1) {
      const left = people[leftIndex];
      const right = people[rightIndex];
      const sharedArticles = setIntersection(articlesByPerson.get(left.id), articlesByPerson.get(right.id));
      const sharedClusters = setIntersection(clustersByPerson.get(left.id), clustersByPerson.get(right.id));
      const sameOrganization =
        Boolean(left.organization) && Boolean(right.organization) && sameName(left.organization, right.organization);

      if (!sharedArticles.length && !sharedClusters.length && !sameOrganization) {
        continue;
      }

      const reasons = [
        sameOrganization ? `same org: ${left.organization}` : "",
        sharedClusters.length ? `shared theme: ${sharedClusters[0]}` : "",
        sharedArticles.length ? `shared source: ${articleTitles.get(sharedArticles[0]) ?? "article"}` : ""
      ].filter(Boolean);
      const sharedArticleScore = Math.min(20, sharedArticles.length * 8);
      const sharedClusterScore = Math.min(24, sharedClusters.length * 10);
      const organizationScore = sameOrganization ? 18 : 0;
      const gravityScore = Math.round((left.gravity + right.gravity) / 8);
      edges.push({
        id: [left.id, right.id].sort().join("_person_link_"),
        from: left.id,
        to: right.id,
        strength: Math.min(100, 42 + sharedArticleScore + sharedClusterScore + organizationScore + gravityScore),
        kind: "person_person",
        label: reasons.join(" | ")
      });
    }
  }

  return edges
    .sort((left, right) => right.strength - left.strength)
    .slice(0, 14);
}

function graphPosition(index: number, total: number, type: "article" | "cluster" | "person") {
  if (type === "cluster") {
    const yStep = total <= 1 ? 0 : 68 / (total - 1);
    return { x: 50, y: 18 + index * yStep };
  }
  if (type === "person") {
    const columns = total > 48 ? 5 : total > 28 ? 4 : 3;
    const row = Math.floor(index / columns);
    const col = index % columns;
    const rows = Math.max(1, Math.ceil(total / columns));
    const xStart = columns === 5 ? 56 : columns === 4 ? 59 : 63;
    const xStep = columns === 5 ? 8.8 : columns === 4 ? 10.6 : 13.5;
    const yStep = rows <= 1 ? 0 : 78 / (rows - 1);
    return { x: xStart + col * xStep, y: 12 + row * yStep };
  }
  const columns = 2;
  const row = Math.floor(index / columns);
  const col = index % columns;
  const rows = Math.max(1, Math.ceil(total / columns));
  const yStep = rows <= 1 ? 0 : 74 / (rows - 1);
  const y = 15 + row * yStep + (col === 1 ? 4 : 0);
  if (type === "article") {
    return { x: col === 0 ? 17 : 37, y };
  }
  return { x: col === 0 ? 64 : 84, y };
}

function buildCanvasData(dashboard: DashboardPayload): CanvasData {
  const people = new Map<string, CanvasPerson>();
  const articles = new Map<string, CanvasArticle>();
  const clusters = new Map<string, CanvasCluster>();
  const analyses = [dashboard.latest_analysis, ...dashboard.analyses].filter(Boolean);
  let ingestedArticleCount = 0;
  let articlePeopleCount = 0;

  for (const person of dashboard.people_index ?? []) {
    const name = normalizePersonName(person.name);
    if (!name) {
      continue;
    }
    upsertPerson(people, {
      id: stablePersonId(name),
      name,
      role: person.role,
      organization: person.organization,
      gravity: person.gravity,
      why: person.why,
      nextAction: person.next_action,
      sourceCount: person.source_count,
      articleIds: person.article_ids
    });
  }

  for (const analysis of analyses) {
    const data = analysis?.data;
    ingestedArticleCount += data?.articles?.length ?? 0;
    articlePeopleCount += data?.articles?.reduce(
      (count, article) => count + (article.people?.length ?? 0),
      0
    ) ?? 0;
    for (const person of [...(data?.people_intelligence ?? []), ...(data?.people_to_message ?? [])]) {
      const name = normalizePersonName(person.name);
      if (!name) {
        continue;
      }
      upsertPerson(people, {
        id: stablePersonId(name),
        name,
        role: person.role,
        organization: person.organization ?? person.company ?? "",
        gravity: person.gravity_score ?? person.outreach_score ?? 55,
        why: person.why_gravity ?? person.source_note ?? person.message_angle ?? "",
        nextAction: person.next_action ?? person.message_angle ?? "",
        sourceCount: person.source_event_ids?.length ?? 0,
        articleIds: person.source_event_ids ?? []
      });
    }

    for (const article of data?.articles ?? []) {
      const canvasArticle = articleToCanvasArticle(article);
      for (const person of article.people ?? []) {
        const name = normalizePersonName(person.name);
        if (!name) {
          continue;
        }
        const personId = stablePersonId(name);
        canvasArticle.peopleIds.push(personId);
        upsertPerson(people, {
          id: personId,
          name,
          role: person.role,
          organization: person.organization,
          gravity: article.impact_score,
          why: person.gravity_signal || person.reason_mentioned || article.why_it_matters,
          nextAction: articleNextAction(article, person.name),
          sourceCount: 1,
          articleIds: [canvasArticle.id]
        });
      }
      articles.set(canvasArticle.id, dedupeArticlePeople(canvasArticle));
    }
  }

  const clusterSources = [
    dashboard.article_clusters,
    ...analyses.filter((analysis) => analysis?.data?.kind === "article_clusters")
  ].filter(Boolean);

  for (const analysis of clusterSources) {
    for (const cluster of analysis?.data?.clusters ?? []) {
      const canvasCluster = clusterToCanvasCluster(cluster);
      if (!clusters.has(canvasCluster.id)) {
        clusters.set(canvasCluster.id, canvasCluster);
      }
      for (const person of canvasCluster.people) {
        const name = normalizePersonName(person.name);
        if (!name) {
          continue;
        }
        upsertPerson(people, {
          id: stablePersonId(name),
          name,
          role: person.role,
          organization: person.organization,
          gravity: person.gravity,
          why: person.why,
          nextAction: `Investigate ${person.name} through ${canvasCluster.label}.`,
          sourceCount: person.article_ids.length,
          articleIds: person.article_ids
        });
      }
    }
  }

  for (const event of dashboard.source_events) {
    const canvasArticle = eventToCanvasArticle(event, people);
    articles.set(canvasArticle.id, dedupeArticlePeople(canvasArticle));
  }

  for (const article of articles.values()) {
    for (const personId of article.peopleIds) {
      const person = people.get(personId);
      if (!person) {
        continue;
      }
      person.articleIds = unique([...person.articleIds, article.id]);
      person.sourceCount = person.articleIds.length;
    }
  }

  return {
    articles: [...articles.values()]
      .sort((left, right) => {
        const peopleDelta = right.peopleIds.length - left.peopleIds.length;
        return peopleDelta || right.score - left.score;
      })
      .slice(0, 40),
    people: [...people.values()]
      .sort((left, right) => right.gravity - left.gravity || right.sourceCount - left.sourceCount)
      .slice(0, 200),
    clusters: [...clusters.values()]
      .sort((left, right) => right.score - left.score || right.articleCount - left.articleCount)
      .slice(0, 12),
    ingestedArticleCount,
    articlePeopleCount
  };
}

function clusterToCanvasCluster(cluster: ArticleClusterRecord): CanvasCluster {
  return {
    id: cluster.id,
    label: cluster.label,
    summary: cluster.summary,
    score: cluster.score,
    articleCount: cluster.article_count,
    peopleCount: cluster.people_count,
    articleIds: cluster.article_ids,
    people: cluster.people,
    sources: cluster.sources,
    keywords: cluster.keywords,
    evidence: cluster.evidence,
    updatedAt: cluster.updated_at
  };
}

function eventToCanvasArticle(
  event: SourceEventRecord,
  people: Map<string, CanvasPerson>
): CanvasArticle {
  const orgNames = event.entities
    .filter((entity) => entity.type !== "person")
    .map((entity) => entity.name)
    .filter(Boolean);
  const peopleIds = event.entities
    .filter((entity) => entity.type === "person")
    .flatMap((entity) => {
      const name = normalizePersonName(entity.name);
      if (!name) {
        return [];
      }
      const personId = stablePersonId(name);
      upsertPerson(people, {
        id: personId,
        name,
        role: entity.role ?? "Person mentioned",
        organization: String((entity as { organization?: string }).organization ?? orgNames[0] ?? ""),
        gravity: event.score,
        why:
          String((entity as { gravity_signal?: string }).gravity_signal ?? "") ||
          event.interpretation.why_vc_cares ||
          event.summary,
        nextAction: event.interpretation.next_question ?? "",
        sourceCount: 1,
        articleIds: [event.id]
      });
      return [personId];
    });

  if (!peopleIds.length && orgNames.length) {
    for (const person of people.values()) {
      if (orgNames.some((org) => sameName(org, person.organization))) {
        peopleIds.push(person.id);
      }
    }
  }

  return {
    id: event.id,
    title: event.title,
    originalTitle: stringValue(event.interpretation.original_title),
    source: event.source,
    sourceCountry: stringValue(event.interpretation.source_country) || "Global",
    sourceCountryCode: stringValue(event.interpretation.source_country_code) || "GLOBAL",
    sourceLanguage: stringValue(event.interpretation.source_language) || "en",
    translationStatus: stringValue(event.interpretation.translation_status) || "not_required",
    url: event.source_url ?? "",
    summary: event.summary,
    originalSummary: stringValue(event.interpretation.original_summary),
    score: event.score,
    signalType: event.event_type,
    publishedAt: event.occurred_at,
    peopleIds: unique(peopleIds),
    organizationNames: unique(orgNames)
  };
}

function articleToCanvasArticle(article: ArticleRecord): CanvasArticle {
  return {
    id: article.id,
    title: article.title,
    originalTitle: article.original_title ?? "",
    source: article.source,
    sourceCountry: article.source_country ?? "Global",
    sourceCountryCode: article.source_country_code ?? "GLOBAL",
    sourceLanguage: article.source_language ?? "en",
    translationStatus: article.translation_status ?? "not_required",
    url: article.url,
    summary: article.summary,
    originalSummary: article.original_summary ?? "",
    score: article.impact_score,
    signalType: article.signal_type,
    publishedAt: article.published_at,
    peopleIds: [],
    organizationNames: unique(article.entities)
  };
}

function upsertPerson(people: Map<string, CanvasPerson>, incoming: CanvasPerson) {
  const current = people.get(incoming.id);
  if (!current) {
    people.set(incoming.id, {
      ...incoming,
      articleIds: unique(incoming.articleIds)
    });
    return;
  }
  current.role = current.role || incoming.role;
  current.organization = current.organization || incoming.organization;
  current.gravity = Math.max(current.gravity, incoming.gravity);
  current.why = current.why || incoming.why;
  current.nextAction = current.nextAction || incoming.nextAction;
  current.articleIds = unique([...current.articleIds, ...incoming.articleIds]);
  current.sourceCount = current.articleIds.length || Math.max(current.sourceCount, incoming.sourceCount);
}

function dedupeArticlePeople(article: CanvasArticle): CanvasArticle {
  return {
    ...article,
    peopleIds: unique(article.peopleIds),
    organizationNames: unique(article.organizationNames)
  };
}

function sourceDisplayName(article: CanvasArticle) {
  const flag = countryFlag(article.sourceCountryCode);
  const country = article.sourceCountry && article.sourceCountry !== "Global" ? article.sourceCountry : "";
  return [flag, article.source, country ? `(${country})` : ""].filter(Boolean).join(" ");
}

function countryFlag(countryCode: string) {
  const code = countryCode.trim().toUpperCase();
  if (!/^[A-Z]{2}$/.test(code)) {
    return "";
  }
  const base = 127397;
  return String.fromCodePoint(...[...code].map((char) => base + char.charCodeAt(0)));
}

function stringValue(value: unknown) {
  return typeof value === "string" ? value : "";
}

function stablePersonId(name: string) {
  return `person_${name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "unknown"}`;
}

function normalizePersonName(value: string) {
  let clean = value.replace(/\s+/g, " ").trim();
  if (!clean) {
    return "";
  }
  if (clean.includes(".")) {
    const pieces = clean
      .split(".")
      .map((piece) => piece.trim())
      .filter(Boolean);
    clean = pieces[pieces.length - 1] ?? clean;
  }
  clean = clean.replace(/\b(Co-founder|Founder|CEO|CTO|Chief Executive Officer|Chief Technology Officer)\b.*$/i, "").trim();
  const lowered = clean.toLowerCase();
  if (
    !clean ||
    clean.split(" ").length < 2 ||
    clean.split(" ").length > 4 ||
    ["unnamed founder"].includes(lowered) ||
    ["startup", "company", "defense", "technology", "university", "events", "ventures", "deep tech", "dinner", "conference", "summit", "forum"].some((term) =>
      lowered.includes(term)
    )
  ) {
    return "";
  }
  return clean;
}

function sameName(left: string, right: string) {
  return left.trim().toLowerCase() === right.trim().toLowerCase();
}

function unique(values: string[]) {
  return [...new Set(values.filter(Boolean))];
}

function setIntersection(left?: Set<string>, right?: Set<string>) {
  if (!left || !right) {
    return [];
  }
  return [...left].filter((value) => right.has(value));
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function uniqueById<T extends { id: string }>(values: T[]) {
  const seen = new Set<string>();
  return values.filter((value) => {
    if (seen.has(value.id)) {
      return false;
    }
    seen.add(value.id);
    return true;
  });
}

function uniqueEdges(values: GraphEdge[]) {
  const seen = new Set<string>();
  return values.filter((value) => {
    if (seen.has(value.id)) {
      return false;
    }
    seen.add(value.id);
    return true;
  });
}

function dashboardFingerprint(dashboard: DashboardPayload) {
  const latestAnalysis = dashboard.latest_analysis;
  const latestJob = dashboard.jobs[0];
  const latestSource = dashboard.source_events[0];
  const latestCluster = dashboard.article_clusters;
  return [
    latestAnalysis?.id ?? "no-analysis",
    latestAnalysis?.created_at ?? "",
    latestCluster?.id ?? "no-clusters",
    latestCluster?.created_at ?? "",
    latestJob ? `${latestJob.id}:${latestJob.status}:${latestJob.updated_at}` : "no-job",
    latestSource ? `${latestSource.id}:${latestSource.created_at}` : "no-source",
    dashboard.source_events.length,
    dashboard.people_index?.length ?? 0,
    dashboard.jobs.length,
    dashboard.live_ingest_scheduler?.last_job_id ?? "",
    dashboard.live_ingest_scheduler?.last_tick_at ?? "",
    dashboard.article_cluster_scheduler?.last_job_id ?? "",
    dashboard.article_cluster_scheduler?.last_tick_at ?? ""
  ].join("|");
}

function formatClock(value: string) {
  return new Date(value).toLocaleTimeString([], {
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit"
  });
}

function secondsUntil(lastTickAt: string, intervalSeconds: number, now: number) {
  const next = new Date(lastTickAt).getTime() + intervalSeconds * 1000;
  return Math.max(0, Math.ceil((next - now) / 1000));
}

function shortId(value: string) {
  return value.length <= 8 ? value : value.slice(-6);
}

function articleNextAction(article: ArticleRecord, personName: string) {
  if (article.signal_type === "procurement") {
    return `Ask ${personName} who can move fastest on this procurement signal.`;
  }
  if (article.signal_type === "risk" || article.signal_type === "supply") {
    return `Ask ${personName} which bottleneck creates the investment opening.`;
  }
  return `Ask ${personName} why this signal changes timing or founder priority.`;
}
