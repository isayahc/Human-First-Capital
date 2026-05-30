"use client";

import Link from "next/link";
import { type ComponentType, useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bot,
  Brain,
  CheckCircle2,
  Clock3,
  Code2,
  Database,
  Eye,
  GitBranch,
  LayoutDashboard,
  Loader2,
  Radar,
  RefreshCw,
  Send,
  Sparkles,
  Target
} from "lucide-react";

import {
  ChatMessage,
  ChatToolCall,
  DashboardPayload,
  JobRecord,
  SandboxDashboardSpec,
  SandboxDashboardWidget,
  askCopilot,
  getAnalysis,
  getDashboard,
  getJob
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
import { Separator } from "@/components/ui/separator";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from "@/components/ui/table";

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

const defaultSuggestions = [
  "Rank the highest-gravity people to investigate first.",
  "Show who each person relies on and why it matters.",
  "Refresh live sources and extract new people of note.",
  "Generate a policy risk view for the top people and their companies."
];

export function AgentWorkspace() {
  const [dashboard, setDashboard] = useState<DashboardPayload>(emptyDashboard);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "I am ready to use the intelligence store as tools and turn it into a people map: gravity, dependencies, evidence, and next actions."
    }
  ]);
  const [input, setInput] = useState("Rank the highest-gravity people to investigate first.");
  const [toolCalls, setToolCalls] = useState<ChatToolCall[]>([]);
  const [sandboxes, setSandboxes] = useState<SandboxDashboardSpec[]>([]);
  const [activeSandboxId, setActiveSandboxId] = useState<string | null>(null);
  const [artifactView, setArtifactView] = useState<"preview" | "code" | "spec">("preview");
  const [suggestions, setSuggestions] = useState(defaultSuggestions);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isThinking, setIsThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeSandbox = useMemo(
    () =>
      sandboxes.find((sandbox) => sandbox.id === activeSandboxId) ??
      sandboxes[0] ??
      null,
    [activeSandboxId, sandboxes]
  );

  const activeJob = useMemo(
    () => dashboard.jobs.find((job) => job.id === activeJobId) ?? null,
    [activeJobId, dashboard.jobs]
  );

  const refresh = useCallback(async () => {
    setIsRefreshing(true);
    try {
      const payload = await getDashboard();
      setDashboard(payload);
      const running = payload.jobs.find(
        (job) => job.status === "queued" || job.status === "running"
      );
      setActiveJobId((current) => current ?? running?.id ?? null);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load intelligence memory");
    } finally {
      setIsRefreshing(false);
    }
  }, []);

  const runCopilot = useCallback(
    async (prompt: string, options?: { autoRunTools?: boolean; appendUser?: boolean }) => {
      const content = prompt.trim();
      if (!content) {
        return;
      }

      const appendUser = options?.appendUser ?? true;
      const outbound = appendUser ? [...messages, { role: "user" as const, content }] : [{ role: "user" as const, content }];
      if (appendUser) {
        setMessages(outbound);
      }
      setIsThinking(true);
      setError(null);

      try {
        const response = await askCopilot({
          messages: outbound,
          auto_run_tools: options?.autoRunTools ?? true
        });
        const sandbox = {
          ...response.dashboard,
          version: sandboxes.length + 1
        };
        setMessages((current) => [
          ...(appendUser ? current : messages),
          { role: "assistant", content: response.message }
        ]);
        setToolCalls(response.tool_calls);
        setSandboxes((current) => [sandbox, ...current]);
        setActiveSandboxId(sandbox.id);
        setSuggestions(response.suggested_prompts.length ? response.suggested_prompts : defaultSuggestions);

        const queued = [...response.tool_calls]
          .reverse()
          .find((tool) => tool.status === "queued" && tool.job_id);
        if (queued?.job_id) {
          setActiveJobId(queued.job_id);
        }
        void refresh();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to run decision agent");
        if (appendUser) {
          setMessages((current) => current.slice(0, -1));
        }
      } finally {
        setIsThinking(false);
      }
    },
    [messages, refresh, sandboxes.length]
  );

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
          await getAnalysis(job.analysis_id);
          setActiveJobId(null);
          void refresh();
        }
        if (job.status === "failed") {
          setActiveJobId(null);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to poll agent job");
      }
    }, 1800);

    return () => window.clearInterval(poll);
  }, [activeJobId, refresh]);

  async function submit(promptOverride?: string) {
    const content = promptOverride ?? input;
    setInput("");
    await runCopilot(content);
  }

  return (
    <main className="flex h-screen flex-col overflow-hidden bg-background">
      <header className="shrink-0 border-b bg-card/95">
        <div className="flex flex-col gap-4 px-4 py-3 md:flex-row md:items-center md:justify-between lg:px-5">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <Brain className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <h1 className="truncate text-xl font-semibold">People Discovery Agent</h1>
              <p className="truncate text-sm text-muted-foreground">
                Finds people of note, explains their gravity, and renders investigation artifacts
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={dashboard.scheduler.enabled ? "default" : "secondary"}>
              Watchtower {dashboard.scheduler.enabled ? "on" : "off"}
            </Badge>
            <Badge variant={dashboard.live_ingest_scheduler?.enabled ? "default" : "secondary"}>
              Source ingest {dashboard.live_ingest_scheduler?.enabled ? "on" : "off"}
            </Badge>
            {activeJob ? <StatusBadge status={activeJob.status} /> : null}
            <Button
              type="button"
              variant="outline"
              size="icon"
              aria-label="Refresh intelligence memory"
              onClick={() => void refresh()}
              disabled={isRefreshing}
            >
              <RefreshCw className={cn(isRefreshing && "animate-spin")} />
            </Button>
            <Button asChild variant="outline">
              <Link href="/dashboard">
                <LayoutDashboard />
                Dashboard
              </Link>
            </Button>
          </div>
        </div>
      </header>

      <div className="grid min-h-0 flex-1 xl:grid-cols-[420px_minmax(0,1fr)]">
        <section className="flex min-h-0 flex-col border-r bg-card/35">
          {error ? (
            <div className="m-3 flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span className="break-words">{error}</span>
            </div>
          ) : null}

          <div className="flex min-h-0 flex-1 flex-col">
            <div className="border-b p-4">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="flex items-center gap-2 font-semibold">
                    <Bot className="h-5 w-5" />
                    People Agent
                  </h2>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Uses memory as tools to rank people, map dependencies, and produce artifacts
                  </p>
                </div>
                {isThinking ? <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" /> : null}
              </div>
            </div>

            <div className="min-h-0 flex-1 overflow-auto p-4">
              <div className="space-y-3">
                {messages.map((message, index) => (
                  <div
                    key={`${message.role}-${index}-${message.content.slice(0, 16)}`}
                    className={cn(
                      "rounded-md border px-3 py-2 text-sm leading-6",
                      message.role === "assistant"
                        ? "bg-background"
                        : "ml-8 border-primary/30 bg-primary/5"
                    )}
                  >
                    <p className="mb-1 text-xs font-medium uppercase text-muted-foreground">
                      {message.role === "assistant" ? "Agent" : "You"}
                    </p>
                    <p className="whitespace-pre-line">{message.content}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="border-t p-4">
              <ToolStrip toolCalls={toolCalls} dashboard={dashboard} />
              <div className="mb-3 grid gap-2">
                {suggestions.slice(0, 3).map((suggestion) => (
                  <Button
                    key={suggestion}
                    type="button"
                    variant="outline"
                    className="h-auto justify-start whitespace-normal py-2 text-left"
                    onClick={() => void submit(suggestion)}
                    disabled={isThinking}
                  >
                    <Sparkles />
                    {suggestion}
                  </Button>
                ))}
              </div>
              <div className="flex gap-2">
                <Input
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      void submit();
                    }
                  }}
                  placeholder="Ask who matters, why, and who they rely on"
                />
                <Button
                  type="button"
                  size="icon"
                  aria-label="Send"
                  onClick={() => void submit()}
                  disabled={isThinking || !input.trim()}
                >
                  {isThinking ? <Loader2 className="animate-spin" /> : <Send />}
                </Button>
              </div>
            </div>
          </div>
        </section>

        <section className="min-w-0 overflow-hidden">
          <ArtifactWorkspace
            sandbox={activeSandbox}
            sandboxes={sandboxes}
            onSelect={setActiveSandboxId}
            view={artifactView}
            onView={setArtifactView}
            dashboard={dashboard}
            isThinking={isThinking}
          />
        </section>
      </div>
    </main>
  );
}

function ToolStrip({
  toolCalls,
  dashboard
}: {
  toolCalls: ChatToolCall[];
  dashboard: DashboardPayload;
}) {
  const queued = toolCalls.filter((tool) => tool.status === "queued").length;
  const peopleCount = peopleFromDashboard(dashboard).length;
  return (
    <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
      <Badge variant="outline">{peopleCount} people</Badge>
      <Badge variant="outline">{dashboard.source_events.length} sources</Badge>
      <Badge variant="outline">{dashboard.decisions.length} decisions</Badge>
      <Badge variant="outline">{dashboard.jobs.length} jobs</Badge>
      {queued ? <Badge variant="default">{queued} queued</Badge> : null}
      {toolCalls.slice(0, 3).map((tool) => (
        <span key={`${tool.name}-${tool.summary}`} className="truncate rounded-sm bg-muted px-2 py-1">
          {tool.name}
        </span>
      ))}
    </div>
  );
}

type PersonSurface = {
  name: string;
  role?: string;
  organization?: string;
  company?: string;
  gravity_score?: number;
  outreach_score?: number;
  why_gravity?: string;
  message_angle?: string;
  next_action?: string;
};

function peopleFromDashboard(dashboard: DashboardPayload): PersonSurface[] {
  const people = new Map<string, PersonSurface>();
  const analyses = [
    dashboard.latest_analysis,
    ...dashboard.analyses
  ].filter(Boolean);

  for (const analysis of analyses) {
    const data = analysis?.data;
    const profileLists = [
      data?.people_intelligence ?? [],
      data?.people_to_message ?? []
    ];
    for (const list of profileLists) {
      for (const person of list) {
        if (!person.name) {
          continue;
        }
        const existing = people.get(person.name);
        const incoming: PersonSurface = {
          name: person.name,
          role: person.role,
          organization: person.organization ?? person.company,
          company: person.company,
          gravity_score: person.gravity_score,
          outreach_score: person.outreach_score,
          why_gravity: person.why_gravity ?? person.source_note,
          message_angle: person.message_angle,
          next_action: person.next_action
        };
        const existingScore = existing?.gravity_score ?? existing?.outreach_score ?? 0;
        const incomingScore = incoming.gravity_score ?? incoming.outreach_score ?? 0;
        if (!existing || incomingScore > existingScore) {
          people.set(person.name, incoming);
        }
      }
    }
  }

  for (const event of dashboard.source_events) {
    for (const entity of event.entities) {
      if (entity.type !== "person" || !entity.name) {
        continue;
      }
      const existing = people.get(entity.name);
      if (!existing) {
        people.set(entity.name, {
          name: entity.name,
          role: entity.role,
          gravity_score: event.score,
          why_gravity: event.interpretation.why_vc_cares,
          next_action: event.interpretation.next_question
        });
      }
    }
  }

  return [...people.values()].sort(
    (left, right) =>
      (right.gravity_score ?? right.outreach_score ?? 0) -
      (left.gravity_score ?? left.outreach_score ?? 0)
  );
}

function ArtifactWorkspace({
  sandbox,
  sandboxes,
  onSelect,
  view,
  onView,
  dashboard,
  isThinking
}: {
  sandbox: SandboxDashboardSpec | null;
  sandboxes: SandboxDashboardSpec[];
  onSelect: (id: string) => void;
  view: "preview" | "code" | "spec";
  onView: (view: "preview" | "code" | "spec") => void;
  dashboard: DashboardPayload;
  isThinking: boolean;
}) {
  if (!sandbox) {
    return (
      <div className="flex h-full items-center justify-center p-8">
        <div className="rounded-md border bg-card p-6">
          <div className="flex items-center gap-2">
            {isThinking ? <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" /> : null}
            <p className="font-medium">{isThinking ? "Generating artifact" : "Artifact canvas ready"}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="shrink-0 border-b bg-card/80 px-5 py-3">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">Artifact v{sandbox.version}</Badge>
              <Badge variant={sandbox.codegen_status === "generated" ? "default" : "destructive"}>
                {sandbox.codegen_status}
              </Badge>
              {sandbox.codegen_model ? (
                <Badge variant="outline">{sandbox.codegen_model}</Badge>
              ) : null}
              <Badge variant="outline">{formatDateTime(sandbox.generated_at)}</Badge>
              <Badge variant="secondary">{sandbox.widgets.length} widgets</Badge>
            </div>
            <h2 className="mt-2 truncate text-lg font-semibold">{sandbox.title}</h2>
            <p className="mt-1 truncate text-sm text-muted-foreground">{sandbox.summary}</p>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            <div className="grid grid-cols-3 gap-1 rounded-md bg-muted p-1">
              <button
                type="button"
                className={cn(
                  "inline-flex h-8 items-center justify-center gap-2 rounded-sm px-3 text-sm font-medium",
                  view === "preview" ? "bg-card text-foreground shadow-sm" : "text-muted-foreground"
                )}
                onClick={() => onView("preview")}
              >
                <Eye className="h-4 w-4" />
                Preview
              </button>
              <button
                type="button"
                className={cn(
                  "inline-flex h-8 items-center justify-center gap-2 rounded-sm px-3 text-sm font-medium",
                  view === "code" ? "bg-card text-foreground shadow-sm" : "text-muted-foreground"
                )}
                onClick={() => onView("code")}
              >
                <Code2 className="h-4 w-4" />
                Code
              </button>
              <button
                type="button"
                className={cn(
                  "inline-flex h-8 items-center justify-center gap-2 rounded-sm px-3 text-sm font-medium",
                  view === "spec" ? "bg-card text-foreground shadow-sm" : "text-muted-foreground"
                )}
                onClick={() => onView("spec")}
              >
                <Code2 className="h-4 w-4" />
                Spec
              </button>
            </div>
            {sandboxes.slice(0, 5).map((item) => (
              <Button
                key={item.id}
                type="button"
                variant={item.id === sandbox.id ? "default" : "outline"}
                size="sm"
                onClick={() => onSelect(item.id)}
              >
                v{item.version}
              </Button>
            ))}
          </div>
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-auto bg-muted/25 p-5">
        {view === "preview" ? (
          <ArtifactPreview sandbox={sandbox} dashboard={dashboard} />
        ) : view === "code" ? (
          <ArtifactCode sandbox={sandbox} />
        ) : (
          <ArtifactSpec sandbox={sandbox} />
        )}
      </div>
    </div>
  );
}

function ArtifactPreview({
  sandbox,
  dashboard
}: {
  sandbox: SandboxDashboardSpec;
  dashboard: DashboardPayload;
}) {
  return (
    <div className="mx-auto max-w-[1280px] space-y-4">
      <DecisionRibbon dashboard={dashboard} />
      <div className="overflow-hidden rounded-md border bg-card">
        {sandbox.codegen_error ? (
          <div className="border-b bg-destructive/10 px-4 py-2 text-sm text-destructive">
            {sandbox.codegen_error}
          </div>
        ) : null}
        <iframe
          title={sandbox.title}
          srcDoc={sandbox.artifact_code}
          sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"
          className="h-[760px] w-full bg-white"
        />
      </div>
    </div>
  );
}

function DecisionRibbon({ dashboard }: { dashboard: DashboardPayload }) {
  const decision = dashboard.decisions[0];
  const latest = decision?.versions[0];
  const topPerson = peopleFromDashboard(dashboard)[0];
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_360px]">
      <Card>
        <CardHeader>
          <CardTitle>Top Person Signal</CardTitle>
          <CardDescription>The artifact should explain who matters, why, and what to do next</CardDescription>
        </CardHeader>
        <CardContent>
          {topPerson ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="destructive">gravity {topPerson.gravity_score ?? topPerson.outreach_score ?? 0}/100</Badge>
                {topPerson.organization ?? topPerson.company ? (
                  <Badge variant="outline">{topPerson.organization ?? topPerson.company}</Badge>
                ) : null}
              </div>
              <h3 className="text-2xl font-semibold">{topPerson.name}</h3>
              <p className="text-sm leading-6 text-muted-foreground">
                {topPerson.why_gravity || topPerson.message_angle || "The agent has a person signal but needs more evidence."}
              </p>
              {topPerson.next_action || topPerson.message_angle ? (
                <p className="rounded-md border bg-background p-3 text-sm font-medium">
                  {topPerson.next_action || `Message about: ${topPerson.message_angle}`}
                </p>
              ) : null}
            </div>
          ) : decision ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={decision.status === "reach_out" ? "destructive" : "default"}>
                  {decision.status}
                </Badge>
                <Badge variant="outline">Conviction {decision.conviction}/100</Badge>
                <Badge variant="secondary">v{decision.current_version}</Badge>
              </div>
              <h3 className="text-2xl font-semibold">{decision.entity_name}</h3>
              <p className="text-sm leading-6 text-muted-foreground">
                {latest?.thesis || latest?.recommendation || "No thesis recorded yet."}
              </p>
              {latest?.next_action ? (
                <p className="rounded-md border bg-background p-3 text-sm font-medium">
                  {latest.next_action}
                </p>
              ) : null}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No mapped people yet.</p>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Memory Loaded</CardTitle>
          <CardDescription>Tools available to the agent</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-3">
            <MemoryMetric icon={Brain} label="People" value={peopleFromDashboard(dashboard).length} />
            <MemoryMetric icon={Database} label="Sources" value={dashboard.source_events.length} />
            <MemoryMetric icon={Target} label="Decisions" value={dashboard.decisions.length} />
            <MemoryMetric icon={Radar} label="Watches" value={dashboard.watches.length} />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function ArtifactSpec({ sandbox }: { sandbox: SandboxDashboardSpec }) {
  const { artifact_code: _artifactCode, ...specWithoutCode } = sandbox;
  return (
    <div className="mx-auto max-w-[1280px] rounded-md border bg-card">
      <div className="border-b px-4 py-3">
        <h3 className="font-semibold">Artifact JSON</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          This is the generated dashboard artifact contract without the HTML payload.
        </p>
      </div>
      <pre className="max-h-[calc(100vh-220px)] overflow-auto p-4 text-xs leading-5">
        {JSON.stringify(specWithoutCode, null, 2)}
      </pre>
    </div>
  );
}

function ArtifactCode({ sandbox }: { sandbox: SandboxDashboardSpec }) {
  return (
    <div className="mx-auto max-w-[1280px] rounded-md border bg-card">
      <div className="border-b px-4 py-3">
        <h3 className="font-semibold">Generated HTML Artifact</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          This is the generated code currently rendered in Preview.
        </p>
      </div>
      <pre className="max-h-[calc(100vh-220px)] overflow-auto p-4 text-xs leading-5">
        {sandbox.artifact_code}
      </pre>
    </div>
  );
}

function ToolMemoryPanel({
  toolCalls,
  dashboard
}: {
  toolCalls: ChatToolCall[];
  dashboard: DashboardPayload;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Tool Memory</CardTitle>
        <CardDescription>Every answer is grounded in the gathered system state</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-2">
          <MemoryMetric icon={Database} label="Sources" value={dashboard.source_events.length} />
          <MemoryMetric icon={Target} label="Decisions" value={dashboard.decisions.length} />
          <MemoryMetric icon={Radar} label="Watches" value={dashboard.watches.length} />
          <MemoryMetric icon={Activity} label="Jobs" value={dashboard.jobs.length} />
        </div>
        <Separator />
        <div className="space-y-2">
          {toolCalls.slice(0, 10).map((tool) => (
            <div key={`${tool.name}-${tool.job_id ?? tool.summary}`} className="rounded-md border p-3">
              <div className="flex items-center justify-between gap-2">
                <Badge variant={tool.status === "queued" ? "default" : "outline"}>
                  {tool.status}
                </Badge>
                {tool.job_id ? (
                  <span className="font-mono text-xs text-muted-foreground">{tool.job_id}</span>
                ) : null}
              </div>
              <p className="mt-2 text-sm font-medium">{tool.name}</p>
              <p className="mt-1 text-xs text-muted-foreground">{tool.summary}</p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function MemoryMetric({
  icon: Icon,
  label,
  value
}: {
  icon: ComponentType<{ className?: string }>;
  label: string;
  value: number;
}) {
  return (
    <div className="rounded-md border p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">{label}</p>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </div>
      <p className="mt-2 text-2xl font-semibold">{value}</p>
    </div>
  );
}

function DecisionMemory({ dashboard }: { dashboard: DashboardPayload }) {
  const latestEvents = dashboard.source_events.slice(0, 3);
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
      <Card>
        <CardHeader>
          <CardTitle>Decision Ledger</CardTitle>
          <CardDescription>Versioned calls the agent can reason over</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 md:grid-cols-2">
            {dashboard.decisions.slice(0, 4).map((decision) => {
              const latest = decision.versions[0];
              return (
                <div key={decision.id} className="rounded-md border p-4">
                  <div className="flex items-center justify-between gap-3">
                    <Badge variant={decision.status === "reach_out" ? "destructive" : "secondary"}>
                      {decision.status}
                    </Badge>
                    <span className="text-sm font-semibold">v{decision.current_version}</span>
                  </div>
                  <p className="mt-3 font-semibold">{decision.entity_name}</p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Conviction {decision.conviction}/100
                  </p>
                  {latest ? (
                    <p className="mt-3 text-sm">{latest.next_action || latest.recommendation}</p>
                  ) : null}
                </div>
              );
            })}
            {dashboard.decisions.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No tracked decisions yet.
              </p>
            ) : null}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Newest Evidence</CardTitle>
          <CardDescription>Source events available to the agent</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {latestEvents.map((event) => (
              <div key={event.id} className="rounded-md border p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="outline">{event.event_type.replace("_", " ")}</Badge>
                  <Badge variant="secondary">{event.score}/100</Badge>
                </div>
                <p className="mt-2 text-sm font-medium">{event.title}</p>
                <p className="mt-1 text-xs text-muted-foreground">{event.source}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function GeneratedWorkspace({
  sandbox,
  sandboxes,
  onSelect
}: {
  sandbox: SandboxDashboardSpec | null;
  sandboxes: SandboxDashboardSpec[];
  onSelect: (id: string) => void;
}) {
  if (!sandbox) {
    return (
      <div className="rounded-md border bg-card p-6">
        <div className="flex items-center gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
          <p className="font-medium">Preparing decision workspace</p>
        </div>
      </div>
    );
  }

  return (
    <section className="space-y-4">
      <div className="rounded-md border bg-card p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">workspace v{sandbox.version}</Badge>
              <Badge variant="outline">{formatDateTime(sandbox.generated_at)}</Badge>
            </div>
            <h2 className="mt-3 text-xl font-semibold">{sandbox.title}</h2>
            <p className="mt-2 text-sm text-muted-foreground">{sandbox.summary}</p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            {sandboxes.slice(0, 5).map((item) => (
              <Button
                key={item.id}
                type="button"
                variant={item.id === sandbox.id ? "default" : "outline"}
                size="sm"
                onClick={() => onSelect(item.id)}
              >
                v{item.version}
              </Button>
            ))}
          </div>
        </div>
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        {sandbox.widgets.map((widget) => (
          <SandboxWidget key={widget.id} widget={widget} />
        ))}
      </div>
    </section>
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
    return <BarWidget widget={widget} />;
  }

  if (widget.type === "source_feed") {
    return (
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <SourceEventList events={asRecords(widget.data.events)} />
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
          <RecordTable rows={asRecords(widget.data.decisions)} />
        </CardContent>
      </Card>
    );
  }

  if (widget.type === "relationship_map") {
    const relationships = asRecords(widget.data.relationships);
    const edges = asRecords(widget.data.edges);
    return (
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <GitBranch className="h-5 w-5" />
            {widget.title}
          </CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <RecordTable rows={(relationships.length ? relationships : edges).slice(0, 12)} />
        </CardContent>
      </Card>
    );
  }

  if (widget.type === "timeline") {
    const events = asRecords(widget.data.jobs).flatMap((job) =>
      asRecords(job.events).slice(-2).map((event) => ({
        ...event,
        job_id: job.id,
        status: job.status
      }))
    );
    return (
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle>{widget.title}</CardTitle>
          {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <RecordTable rows={events.slice(0, 10)} />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{widget.title}</CardTitle>
        {widget.description ? <CardDescription>{widget.description}</CardDescription> : null}
      </CardHeader>
      <CardContent>
        <RecordTable columns={asStrings(widget.data.columns)} rows={asRecords(widget.data.rows)} />
      </CardContent>
    </Card>
  );
}

function BarWidget({ widget }: { widget: SandboxDashboardWidget }) {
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

function SourceEventList({ events }: { events: Record<string, unknown>[] }) {
  return (
    <div className="space-y-3">
      {events.map((event, index) => (
        <div key={`${String(event.id ?? event.title)}-${index}`} className="rounded-md border p-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">{String(event.event_type ?? "signal").replace("_", " ")}</Badge>
            <Badge variant="secondary">{String(event.score ?? 0)}/100</Badge>
            {event.source_url ? (
              <a
                href={String(event.source_url)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
              >
                Source <ArrowUpRight className="h-3 w-3" />
              </a>
            ) : null}
          </div>
          <p className="mt-2 font-medium">{String(event.title ?? "")}</p>
          <p className="mt-1 text-sm text-muted-foreground">{String(event.summary ?? "")}</p>
        </div>
      ))}
    </div>
  );
}

function RecordTable({
  columns,
  rows
}: {
  columns?: string[];
  rows: Record<string, unknown>[];
}) {
  const resolvedColumns = columns?.length
    ? columns
    : Array.from(new Set(rows.flatMap((row) => Object.keys(row)))).slice(0, 6);

  if (!rows.length) {
    return <p className="text-sm text-muted-foreground">No records in this generated view.</p>;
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
                <TableCell key={column} className="max-w-[420px] align-top text-sm">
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

function StatusBadge({ status }: { status: JobRecord["status"] }) {
  const icon = {
    queued: Clock3,
    running: Loader2,
    succeeded: CheckCircle2,
    failed: AlertTriangle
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

function replaceJob(jobs: JobRecord[], job: JobRecord) {
  const without = jobs.filter((item) => item.id !== job.id);
  return [job, ...without].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );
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
    return Object.entries(value as Record<string, unknown>)
      .slice(0, 4)
      .map(([key, item]) => `${key}: ${formatCell(item)}`)
      .join("; ");
  }
  return String(value);
}

function formatDateTime(value: string) {
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(new Date(value));
}
