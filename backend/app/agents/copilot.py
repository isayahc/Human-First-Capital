from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.models import ChatRequest, ChatToolCall
from backend.app.storage import Storage


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class AnalystCopilotAgent:
    """Tool-using analyst that turns stored intelligence into people artifacts."""

    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def run(
        self,
        request: ChatRequest,
        queued_tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        prompt = self._latest_user_message(request)
        context = self._load_context()
        tool_calls = self._tool_calls(context, queued_tools or [])
        dashboard = self._dashboard_for_prompt(prompt, context)
        message = self._answer(prompt, context, dashboard, queued_tools or [])

        return {
            "message": message,
            "tool_calls": tool_calls,
            "dashboard": dashboard,
            "suggested_prompts": self._suggested_prompts(prompt, context),
        }

    def _load_context(self) -> dict[str, Any]:
        latest_analysis = self.storage.latest_analysis()
        return {
            "latest_analysis": latest_analysis,
            "analyses": self.storage.list_analyses(limit=8),
            "jobs": self.storage.list_jobs(limit=12),
            "alerts": self.storage.list_alerts(limit=30),
            "source_events": self.storage.list_source_events(limit=60),
            "decisions": self.storage.list_decisions(limit=30),
            "watches": self.storage.list_watches(limit=12),
        }

    def _tool_calls(
        self,
        context: dict[str, Any],
        queued_tools: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        people = self._people_intelligence(context)["profiles"]
        calls = [
            self._tool_call(
                "latest_analysis",
                f"Loaded latest analysis: {context['latest_analysis']['title'] if context['latest_analysis'] else 'none'}.",
                analysis_id=context["latest_analysis"]["id"] if context["latest_analysis"] else None,
            ),
            self._tool_call(
                "list_source_events",
                f"Loaded {len(context['source_events'])} interpreted source events.",
            ),
            self._tool_call(
                "rank_people_by_gravity",
                f"Resolved {len(people)} people profiles with gravity, dependencies, evidence, and next actions.",
            ),
            self._tool_call(
                "list_decisions",
                f"Loaded {len(context['decisions'])} versioned decisions.",
            ),
            self._tool_call(
                "list_jobs",
                f"Loaded {len(context['jobs'])} tracked agent jobs.",
            ),
            self._tool_call(
                "list_alerts",
                f"Loaded {len(context['alerts'])} open/passive watch alerts.",
            ),
            self._tool_call(
                "list_analyses",
                f"Loaded {len(context['analyses'])} historical intelligence objects.",
            ),
            self._tool_call(
                "list_watches",
                f"Loaded {len(context['watches'])} persistent thesis watches.",
            ),
        ]
        return [*queued_tools, *calls]

    def _dashboard_for_prompt(self, prompt: str, context: dict[str, Any]) -> dict[str, Any]:
        lower = prompt.lower()
        if any(term in lower for term in ["job", "running", "agent", "autopilot", "track"]):
            return self._operations_dashboard(context)
        if any(term in lower for term in ["policy", "state", "regulation", "law"]):
            return self._policy_dashboard(context)
        if any(term in lower for term in ["source", "feed", "news", "article", "military", "science"]):
            return self._people_discovery_dashboard(context, title="People Emerging From Live Sources")
        if any(term in lower for term in ["org", "relationship", "graph"]):
            return self._people_discovery_dashboard(context, title="People And Dependency Graph")
        return self._people_discovery_dashboard(context)

    def _people_discovery_dashboard(
        self,
        context: dict[str, Any],
        *,
        title: str = "People Discovery Command Center",
    ) -> dict[str, Any]:
        intelligence = self._people_intelligence(context)
        people = intelligence["profiles"]
        events = intelligence["evidence_events"]
        dependencies = intelligence["dependency_edges"]
        top_person = people[0] if people else None
        metrics = [
            {
                "label": "People Mapped",
                "value": len(people),
                "description": "Profiles resolved from startup, source, and graph memory",
            },
            {
                "label": "High Gravity",
                "value": len([person for person in people if int(person.get("gravity_score", 0)) >= 75]),
                "description": "People with urgent sourcing relevance",
            },
            {
                "label": "Dependency Edges",
                "value": len(dependencies),
                "description": "People-to-organization/person reliance signals",
            },
            {
                "label": "Evidence Events",
                "value": len(events),
                "description": "Source events supporting people rankings",
            },
        ]
        contact_rows = [
            {
                "Person": person["name"],
                "Organization": person.get("organization", ""),
                "Role": person.get("role", ""),
                "Gravity": person.get("gravity_score", 0),
                "Why They Matter": person.get("why_gravity", ""),
                "Relies On": self._dependency_summary(person),
                "Next Action": person.get("next_action", ""),
            }
            for person in people[:10]
        ]
        dependency_rows = [
            {
                "Person": edge.get("person_name"),
                "Relies On": edge.get("counterparty_name"),
                "Type": edge.get("counterparty_type"),
                "Relationship": edge.get("relationship"),
                "Strength": edge.get("strength"),
                "Why It Matters": edge.get("why", ""),
            }
            for edge in dependencies[:12]
        ]
        gravity_items = [
            {"label": person["name"], "value": int(person.get("gravity_score", 0))}
            for person in people[:8]
        ]
        summary = (
            f"Top person: {top_person['name']} at {top_person['gravity_score']}/100 because {top_person['why_gravity']}"
            if top_person
            else "No people have been resolved yet. Run live ingest or a startup scout watch to build the people graph."
        )

        return self._spec(
            title,
            summary,
            [
                self._widget("metric_grid", "People Intelligence State", {"metrics": metrics}),
                self._widget(
                    "table",
                    "People To Investigate First",
                    {"columns": ["Person", "Organization", "Role", "Gravity", "Why They Matter", "Relies On", "Next Action"], "rows": contact_rows},
                    "The primary output: who a VC should learn about, contact, or diligence next.",
                ),
                self._widget(
                    "bar_chart",
                    "Gravity Ranking",
                    {"items": gravity_items},
                    "Gravity combines role, evidence strength, dependency centrality, and underpriced opportunity.",
                ),
                self._widget(
                    "relationship_map",
                    "Who They Rely On",
                    {
                        "nodes": intelligence["graph"]["nodes"][:22],
                        "edges": intelligence["graph"]["edges"][:28],
                        "relationships": dependency_rows,
                    },
                    "Dependency edges expose who amplifies, validates, funds, buys from, or constrains the person.",
                ),
                self._widget(
                    "source_feed",
                    "Evidence Behind The People",
                    {"events": events[:8]},
                    "Every person ranking should trace back to source events and interpreted memory.",
                ),
            ],
        )

    def _investment_dashboard(self, context: dict[str, Any]) -> dict[str, Any]:
        latest = context["latest_analysis"]
        data = self._data_with(context, "decision_briefs") or (latest.get("data", {}) if latest else {})
        decision_briefs = data.get("decision_briefs", [])
        decisions = context["decisions"]
        alerts = context["alerts"]
        events = context["source_events"]
        top_brief = decision_briefs[0] if decision_briefs else None
        top_event = events[0] if events else None
        metrics = [
            {
                "label": "Tracked Decisions",
                "value": len(decisions),
                "description": "Versioned investment calls",
            },
            {
                "label": "Decision Briefs",
                "value": len(decision_briefs),
                "description": "Generated in latest Watchtower run",
            },
            {
                "label": "Open Alerts",
                "value": len([alert for alert in alerts if alert.get("status") == "open"]),
                "description": "Passive watch items",
            },
            {
                "label": "Source Events",
                "value": len(events),
                "description": "Interpreted feed items",
            },
        ]
        rows = [
            {
                "Entity": brief.get("entity_name"),
                "Decision": brief.get("decision"),
                "Conviction": brief.get("conviction"),
                "Next Action": brief.get("next_action"),
            }
            for brief in decision_briefs[:6]
        ]
        if not rows:
            rows = [
                {
                    "Entity": decision.get("entity_name"),
                    "Decision": decision.get("status"),
                    "Conviction": decision.get("conviction"),
                    "Next Action": (decision.get("versions") or [{}])[0].get("next_action", ""),
                }
                for decision in decisions[:6]
            ]
        return self._spec(
            "Agent Decision Workspace",
            self._summary_sentence(
                [
                    f"{len(decisions)} tracked decisions",
                    f"{len(decision_briefs)} generated decision briefs",
                    f"{len(events)} interpreted source events",
                ]
            ),
            [
                self._widget("metric_grid", "Decision State", {"metrics": metrics}),
                self._widget(
                    "decision_list",
                    "Who Should We Act On",
                    {
                        "decisions": rows,
                        "top_action": top_brief.get("next_action") if top_brief else None,
                    },
                    "The next action queue should drive outreach and diligence.",
                ),
                self._widget(
                    "source_feed",
                    "Latest Evidence",
                    {"events": events[:5]},
                    f"Newest signal: {top_event.get('title') if top_event else 'none'}",
                ),
                self._score_widget(decision_briefs, alerts, events),
            ],
        )

    def _source_dashboard(self, context: dict[str, Any]) -> dict[str, Any]:
        events = context["source_events"]
        source_counts: dict[str, int] = {}
        type_counts: dict[str, int] = {}
        for event in events:
            source_counts[event["source"]] = source_counts.get(event["source"], 0) + 1
            event_type = event["event_type"].split("_")[0]
            type_counts[event_type] = type_counts.get(event_type, 0) + 1
        return self._spec(
            "Live Source Intelligence Artifact",
            f"{len(events)} interpreted events grouped by source and signal type.",
            [
                self._widget(
                    "bar_chart",
                    "Source Coverage",
                    {"items": self._bar_items(source_counts, limit=10)},
                ),
                self._widget(
                    "bar_chart",
                    "Signal Mix",
                    {"items": self._bar_items(type_counts, limit=8)},
                ),
                self._widget(
                    "source_feed",
                    "Highest Signal Events",
                    {"events": sorted(events, key=lambda item: item["score"], reverse=True)[:8]},
                ),
            ],
        )

    def _relationship_dashboard(self, context: dict[str, Any]) -> dict[str, Any]:
        events = context["source_events"]
        data = self._data_with(context, "entity_graph", "people_to_message")
        graph = data.get("entity_graph", {})
        people = data.get("people_to_message", []) or self._people_from_events(events)
        relationships = []
        for event in events:
            for relationship in event.get("relationships", []):
                relationships.append(
                    {
                        "Event": event["title"],
                        "Relationship": relationship.get("label"),
                        "Type": relationship.get("type"),
                        "Strength": relationship.get("strength"),
                    }
                )
        return self._spec(
            "People And Organization Map",
            f"Mapped {len(people)} people, {len(graph.get('nodes', []))} graph nodes, and {len(relationships)} event relationships.",
            [
                self._widget(
                    "table",
                    "People To Message",
                    {
                        "columns": ["Name", "Company", "Role", "Priority", "Angle"],
                        "rows": [
                            {
                                "Name": person.get("name"),
                                "Company": person.get("company"),
                                "Role": person.get("role"),
                                "Priority": person.get("priority"),
                                "Angle": person.get("message_angle"),
                            }
                            for person in people[:8]
                        ],
                    },
                ),
                self._widget(
                    "relationship_map",
                    "Strongest Relationships",
                    {
                        "nodes": graph.get("nodes", [])[:18],
                        "edges": graph.get("edges", [])[:24],
                        "relationships": relationships[:12],
                    },
                ),
                self._widget(
                    "source_feed",
                    "Events With Entity Evidence",
                    {
                        "events": [
                            event
                            for event in events
                            if event.get("entities") or event.get("relationships")
                        ][:6]
                    },
                ),
            ],
        )

    def _operations_dashboard(self, context: dict[str, Any]) -> dict[str, Any]:
        jobs = context["jobs"]
        rows = [
            {
                "Job": job["id"],
                "Kind": job.get("request", {}).get("kind", "analysis"),
                "Status": job["status"],
                "Stage": job.get("progress", {}).get("stage", "queued"),
                "Updated": job["updated_at"],
            }
            for job in jobs[:8]
        ]
        status_counts: dict[str, int] = {}
        for job in jobs:
            status_counts[job["status"]] = status_counts.get(job["status"], 0) + 1
        return self._spec(
            "Agent Operations Artifact",
            f"{len(jobs)} tracked jobs loaded across collector, Watchtower, and ingest agents.",
            [
                self._widget("metric_grid", "Autopilot State", {"metrics": self._job_metrics(jobs)}),
                self._widget("bar_chart", "Job Status", {"items": self._bar_items(status_counts)}),
                self._widget("timeline", "Recent Agent Events", {"jobs": jobs[:8]}),
                self._widget("table", "Recent Jobs", {"columns": ["Job", "Kind", "Status", "Stage", "Updated"], "rows": rows}),
            ],
        )

    def _policy_dashboard(self, context: dict[str, Any]) -> dict[str, Any]:
        data = self._data_with(context, "policy_signals", "policy_impacts")
        policies = data.get("policy_signals", [])
        impacts = data.get("policy_impacts", [])
        posture_counts: dict[str, int] = {}
        for policy in policies:
            posture = policy.get("posture", "unknown")
            posture_counts[posture] = posture_counts.get(posture, 0) + 1
        return self._spec(
            "State Policy Decision Artifact",
            f"{len(policies)} policy objects and {len(impacts)} company impact edges from the latest analysis.",
            [
                self._widget("bar_chart", "Policy Posture", {"items": self._bar_items(posture_counts)}),
                self._widget(
                    "table",
                    "Policies That Can Move Companies",
                    {
                        "columns": ["State", "Posture", "Policy", "Opportunity", "Risk", "Score"],
                        "rows": [
                            {
                                "State": policy.get("state"),
                                "Posture": policy.get("posture"),
                                "Policy": policy.get("title"),
                                "Opportunity": policy.get("opportunity"),
                                "Risk": policy.get("risk"),
                                "Score": policy.get("impact_score"),
                            }
                            for policy in policies[:8]
                        ],
                    },
                ),
                self._widget(
                    "table",
                    "Company Impact Edges",
                    {
                        "columns": ["Company", "State", "Posture", "Policy", "Score"],
                        "rows": [
                            {
                                "Company": impact.get("company"),
                                "State": impact.get("state"),
                                "Posture": impact.get("posture"),
                                "Policy": impact.get("policy_title"),
                                "Score": impact.get("score"),
                            }
                            for impact in impacts[:10]
                        ],
                    },
                ),
            ],
        )

    def _score_widget(
        self,
        decision_briefs: list[dict[str, Any]],
        alerts: list[dict[str, Any]],
        events: list[dict[str, Any]],
    ) -> dict[str, Any]:
        items = []
        items.extend(
            {"label": brief.get("entity_name", "Brief"), "value": int(brief.get("conviction", 0))}
            for brief in decision_briefs[:5]
        )
        if not items:
            items.extend(
                {"label": alert.get("entity_name", "Alert"), "value": int(alert.get("score", 0))}
                for alert in alerts[:5]
            )
        if not items:
            items.extend(
                {"label": event.get("source", "Source"), "value": int(event.get("score", 0))}
                for event in events[:5]
            )
        return self._widget("bar_chart", "Conviction Scores", {"items": items})

    def _data_with(self, context: dict[str, Any], *keys: str) -> dict[str, Any]:
        candidates = []
        if context.get("latest_analysis"):
            candidates.append(context["latest_analysis"])
        candidates.extend(context.get("analyses", []))
        for analysis in candidates:
            data = analysis.get("data", {})
            if any(data.get(key) for key in keys):
                return data
        return {}

    def _analysis_data_objects(self, context: dict[str, Any]) -> list[dict[str, Any]]:
        analyses = []
        if context.get("latest_analysis"):
            analyses.append(context["latest_analysis"])
        analyses.extend(context.get("analyses", []))
        seen: set[str] = set()
        data_objects = []
        for analysis in analyses:
            analysis_id = str(analysis.get("id") or "")
            if analysis_id in seen:
                continue
            seen.add(analysis_id)
            data = analysis.get("data", {})
            if isinstance(data, dict):
                data_objects.append(data)
        return data_objects

    def _people_intelligence(self, context: dict[str, Any]) -> dict[str, Any]:
        events = context.get("source_events", [])
        decisions = context.get("decisions", [])
        data_objects = self._analysis_data_objects(context)
        profiles: dict[str, dict[str, Any]] = {}
        entity_index: dict[str, dict[str, Any]] = {}
        dependency_edges: list[dict[str, Any]] = []

        def person_key(name: Any, fallback_id: Any = "") -> str:
            clean = str(name or "").strip().lower()
            if not clean:
                clean = str(fallback_id or "unknown").strip().lower()
            return hashlib.sha1(clean.encode("utf-8")).hexdigest()[:12]

        def clean_list(values: Any, limit: int = 8) -> list[str]:
            if not isinstance(values, list):
                return []
            result = []
            for value in values:
                text = str(value or "").strip()
                if text and text not in result:
                    result.append(text)
                if len(result) >= limit:
                    break
            return result

        def ensure_profile(person: dict[str, Any], *, organization: str = "", seed_score: int = 50) -> dict[str, Any] | None:
            name = str(person.get("name") or "").strip()
            if not name:
                return None
            key = person_key(name, person.get("id"))
            profile = profiles.setdefault(
                key,
                {
                    "id": person.get("id") or f"person_{key}",
                    "name": name,
                    "role": str(person.get("role") or "Operator").strip(),
                    "organization": organization or str(person.get("company") or person.get("organization") or "").strip(),
                    "company_category": str(person.get("company_category") or "").strip(),
                    "linkedin_url": str(person.get("linkedin_url") or "").strip(),
                    "priority": str(person.get("priority") or "medium").strip() or "medium",
                    "outreach_score": int(person.get("outreach_score", seed_score) or seed_score),
                    "gravity_score": int(person.get("gravity_score", seed_score) or seed_score),
                    "what_they_do": str(person.get("what_they_do") or person.get("source_note") or "").strip(),
                    "why_gravity": str(person.get("why_gravity") or "").strip(),
                    "message_angle": str(person.get("message_angle") or "").strip(),
                    "next_action": "",
                    "underpriced_angle": str(person.get("underpriced_angle") or "").strip(),
                    "risk": str(person.get("risk") or "").strip(),
                    "evidence": [],
                    "source_events": [],
                    "source_urls": [],
                    "relies_on": [],
                    "raw_scores": [],
                },
            )
            profile["role"] = profile["role"] if profile["role"] != "Operator" else str(person.get("role") or profile["role"])
            profile["organization"] = profile["organization"] or organization or str(person.get("company") or person.get("organization") or "")
            profile["company_category"] = profile["company_category"] or str(person.get("company_category") or "")
            profile["linkedin_url"] = profile["linkedin_url"] or str(person.get("linkedin_url") or "")
            profile["message_angle"] = profile["message_angle"] or str(person.get("message_angle") or "")
            profile["what_they_do"] = profile["what_they_do"] or str(person.get("source_note") or "")
            profile["underpriced_angle"] = profile["underpriced_angle"] or str(person.get("underpriced_angle") or "")
            profile["risk"] = profile["risk"] or str(person.get("risk") or "")
            profile["outreach_score"] = max(int(profile["outreach_score"]), int(person.get("outreach_score", seed_score) or seed_score))
            profile["gravity_score"] = max(int(profile["gravity_score"]), int(person.get("gravity_score", seed_score) or seed_score))
            profile["raw_scores"].append(int(person.get("outreach_score", seed_score) or seed_score))
            profile["evidence"].extend(clean_list(person.get("evidence"), limit=4))
            return profile

        for event in events:
            for entity in event.get("entities", []):
                entity_id = str(entity.get("id") or "")
                if entity_id:
                    entity_index[entity_id] = {
                        "id": entity_id,
                        "type": entity.get("type", "entity"),
                        "name": entity.get("name") or entity.get("label") or "Unknown",
                        "role": entity.get("role") or entity.get("subtitle") or "",
                        "score": int(event.get("score", 50) or 50),
                    }

        for data in data_objects:
            graph = data.get("entity_graph", {}) if isinstance(data.get("entity_graph"), dict) else {}
            for node in graph.get("nodes", []):
                node_id = str(node.get("id") or "")
                if node_id:
                    entity_index[node_id] = {
                        "id": node_id,
                        "type": node.get("type", "entity"),
                        "name": node.get("label") or node.get("name") or "Unknown",
                        "role": node.get("subtitle") or node.get("role") or "",
                        "score": int(node.get("score", 50) or 50),
                    }

        for data in data_objects:
            for target in data.get("startup_targets", []) or []:
                organization = str(target.get("name") or "").strip()
                target_score = int(target.get("vc_return_score", target.get("discovery_score", 60)) or 60)
                for person in target.get("people", []) or []:
                    profile = ensure_profile(person, organization=organization, seed_score=target_score)
                    if not profile:
                        continue
                    profile["company_category"] = profile["company_category"] or str(target.get("category") or "")
                    profile["what_they_do"] = profile["what_they_do"] or f"{profile['role']} at {organization}, a {target.get('category', 'startup')} company."
                    profile["underpriced_angle"] = profile["underpriced_angle"] or str(target.get("undervalued_reason") or target.get("return_thesis") or "")
                    profile["risk"] = profile["risk"] or str(target.get("diligence_question") or "")
                    profile["evidence"].extend(clean_list(target.get("evidence"), limit=4))
                    if target.get("url"):
                        profile["source_urls"].append(str(target["url"]))
                    profile["raw_scores"].extend(
                        [
                            int(target.get("pricing_gap_score", 0) or 0),
                            int(target.get("traction_score", 0) or 0),
                            int(target.get("timing_score", 0) or 0),
                        ]
                    )

            for person in data.get("people_to_message", []) or []:
                ensure_profile(person, organization=str(person.get("company") or ""), seed_score=int(person.get("outreach_score", 60) or 60))

            for person in data.get("people_intelligence", []) or []:
                profile = ensure_profile(
                    person,
                    organization=str(person.get("organization") or person.get("company") or ""),
                    seed_score=int(person.get("gravity_score", person.get("outreach_score", 65)) or 65),
                )
                if not profile:
                    continue
                profile["gravity_score"] = max(int(profile.get("gravity_score", 0) or 0), int(person.get("gravity_score", 0) or 0))
                profile["what_they_do"] = profile["what_they_do"] or str(person.get("what_they_do") or "")
                profile["why_gravity"] = profile["why_gravity"] or str(person.get("why_gravity") or "")
                profile["underpriced_angle"] = profile["underpriced_angle"] or str(person.get("underpriced_angle") or "")
                profile["risk"] = profile["risk"] or str(person.get("risk") or "")
                profile["evidence"].extend(clean_list(person.get("evidence"), limit=5))
                for dependency in person.get("relies_on", []) or []:
                    dependency_id = dependency.get("id") or self._id("dependency", dependency.get("name", ""), dependency.get("relationship", ""))
                    profile.setdefault("relies_on", []).append(
                        {
                            "id": dependency_id,
                            "name": dependency.get("name", "Unknown"),
                            "type": dependency.get("type", "entity"),
                            "relationship": dependency.get("relationship", "relies on"),
                            "strength": int(dependency.get("strength", person.get("gravity_score", 50)) or 50),
                            "why": dependency.get("why", ""),
                        }
                    )
                    dependency_edges.append(
                        {
                            "person_id": profile["id"],
                            "person_name": profile["name"],
                            "counterparty_id": dependency_id,
                            "counterparty_name": dependency.get("name", "Unknown"),
                            "counterparty_type": dependency.get("type", "entity"),
                            "relationship": dependency.get("relationship", "relies on"),
                            "strength": int(dependency.get("strength", person.get("gravity_score", 50)) or 50),
                            "why": dependency.get("why", ""),
                        }
                    )

            for brief in data.get("decision_briefs", []) or []:
                for person in brief.get("people", []) or []:
                    profile = ensure_profile(person, organization=str(brief.get("entity_name") or ""), seed_score=int(brief.get("conviction", 60) or 60))
                    if not profile:
                        continue
                    profile["evidence"].extend(clean_list(brief.get("evidence"), limit=4))
                    profile["message_angle"] = profile["message_angle"] or str(brief.get("next_action") or "")
                    profile["underpriced_angle"] = profile["underpriced_angle"] or str(brief.get("rationale") or "")
                    profile["risk"] = profile["risk"] or "; ".join(clean_list(brief.get("risks"), limit=2))

        for decision in decisions:
            latest = (decision.get("versions") or [{}])[0]
            for person in latest.get("people", []) or []:
                profile = ensure_profile(person, organization=str(decision.get("entity_name") or ""), seed_score=int(decision.get("conviction", 60) or 60))
                if not profile:
                    continue
                profile["evidence"].extend(clean_list(latest.get("evidence"), limit=4))
                profile["message_angle"] = profile["message_angle"] or str(latest.get("next_action") or latest.get("recommendation") or "")

        for event in events:
            orgs = [
                entity
                for entity in event.get("entities", [])
                if entity.get("type") in {"organization", "company", "buyer", "agency"}
            ]
            default_org = str((orgs[0] or {}).get("name") or "") if orgs else ""
            for entity in event.get("entities", []):
                if entity.get("type") != "person":
                    continue
                profile = ensure_profile(entity, organization=default_org, seed_score=int(event.get("score", 55) or 55))
                if not profile:
                    continue
                profile["source_events"].append(
                    {
                        "id": event.get("id"),
                        "title": event.get("title"),
                        "source": event.get("source"),
                        "score": event.get("score"),
                    }
                )
                if event.get("source_url"):
                    profile["source_urls"].append(str(event["source_url"]))
                if event.get("summary"):
                    profile["evidence"].append(str(event["summary"]))
                profile["message_angle"] = profile["message_angle"] or str(event.get("interpretation", {}).get("next_question") or "")
                profile["why_gravity"] = profile["why_gravity"] or str(event.get("interpretation", {}).get("why_vc_cares") or "")
                profile["raw_scores"].append(int(event.get("score", 55) or 55))

            for relationship in event.get("relationships", []):
                dependency = self._dependency_from_relationship(relationship, entity_index, event)
                if not dependency:
                    continue
                dependency_edges.append(dependency)
                profile = profiles.get(person_key(dependency["person_name"], dependency["person_id"]))
                if profile is not None:
                    self._append_dependency(profile, dependency)

        for data in data_objects:
            graph = data.get("entity_graph", {}) if isinstance(data.get("entity_graph"), dict) else {}
            for edge in graph.get("edges", []):
                relationship = {
                    "from_id": edge.get("from"),
                    "to_id": edge.get("to"),
                    "type": edge.get("label", "graph_edge"),
                    "label": edge.get("label", "graph edge"),
                    "strength": edge.get("strength", 50),
                }
                dependency = self._dependency_from_relationship(relationship, entity_index, {"title": "Entity graph", "score": edge.get("strength", 50)})
                if not dependency:
                    continue
                dependency_edges.append(dependency)
                profile = profiles.get(person_key(dependency["person_name"], dependency["person_id"]))
                if profile is not None:
                    self._append_dependency(profile, dependency)

        resolved_profiles = []
        for profile in profiles.values():
            evidence = self._dedupe_strings(profile.get("evidence", []), limit=6)
            source_urls = self._dedupe_strings(profile.get("source_urls", []), limit=5)
            dependencies = self._dedupe_dependencies(profile.get("relies_on", []))
            evidence_count = len(evidence) + len(profile.get("source_events", []))
            relation_strength = sum(int(item.get("strength", 0) or 0) for item in dependencies[:5])
            base = max([int(score) for score in profile.get("raw_scores", []) if int(score) >= 0] or [int(profile.get("outreach_score", 50) or 50)])
            priority_bonus = {"high": 8, "medium": 3, "low": -4}.get(str(profile.get("priority", "medium")).lower(), 0)
            gravity = max(
                int(profile.get("gravity_score", 0) or 0),
                min(100, base + min(15, evidence_count * 3) + min(12, relation_strength // 90) + priority_bonus),
            )
            profile["gravity_score"] = max(0, min(100, gravity))
            profile["evidence"] = evidence
            profile["source_urls"] = source_urls
            profile["relies_on"] = dependencies[:6]
            profile["why_gravity"] = profile.get("why_gravity") or self._why_gravity(profile)
            profile["what_they_do"] = profile.get("what_they_do") or self._what_they_do(profile)
            profile["next_action"] = self._person_next_action(profile)
            resolved_profiles.append(profile)

        resolved_profiles.sort(
            key=lambda item: (int(item.get("gravity_score", 0)), int(item.get("outreach_score", 0))),
            reverse=True,
        )
        unique_dependencies = self._dedupe_dependency_edges(dependency_edges)
        graph = self._people_graph(resolved_profiles, unique_dependencies)
        evidence_events = self._people_evidence_events(events, resolved_profiles)
        return {
            "profiles": resolved_profiles,
            "dependency_edges": unique_dependencies,
            "evidence_events": evidence_events,
            "graph": graph,
        }

    def _dependency_from_relationship(
        self,
        relationship: dict[str, Any],
        entity_index: dict[str, dict[str, Any]],
        event: dict[str, Any],
    ) -> dict[str, Any] | None:
        from_id = str(relationship.get("from_id") or "")
        to_id = str(relationship.get("to_id") or "")
        from_entity = entity_index.get(from_id)
        to_entity = entity_index.get(to_id)
        if not from_entity or not to_entity:
            return None
        if from_entity.get("type") == "person":
            person = from_entity
            counterparty = to_entity
        elif to_entity.get("type") == "person":
            person = to_entity
            counterparty = from_entity
        else:
            return None
        strength = int(relationship.get("strength", event.get("score", 50)) or 50)
        label = str(relationship.get("label") or relationship.get("type") or "related")
        return {
            "person_id": person["id"],
            "person_name": person["name"],
            "counterparty_id": counterparty["id"],
            "counterparty_name": counterparty["name"],
            "counterparty_type": counterparty.get("type", "entity"),
            "relationship": label,
            "strength": max(0, min(100, strength)),
            "why": f"Connected through {event.get('title', 'a source event')}.",
        }

    def _append_dependency(self, profile: dict[str, Any], dependency: dict[str, Any]) -> None:
        profile.setdefault("relies_on", []).append(
            {
                "id": dependency["counterparty_id"],
                "name": dependency["counterparty_name"],
                "type": dependency["counterparty_type"],
                "relationship": dependency["relationship"],
                "strength": dependency["strength"],
                "why": dependency.get("why", ""),
            }
        )

    def _dedupe_strings(self, values: list[Any], *, limit: int) -> list[str]:
        result = []
        for value in values:
            text = str(value or "").strip()
            if text and text not in result:
                result.append(text)
            if len(result) >= limit:
                break
        return result

    def _dedupe_dependencies(self, dependencies: list[dict[str, Any]]) -> list[dict[str, Any]]:
        deduped: dict[str, dict[str, Any]] = {}
        for dependency in dependencies:
            key = f"{dependency.get('id')}|{dependency.get('relationship')}"
            current = deduped.get(key)
            if current is None or int(dependency.get("strength", 0) or 0) > int(current.get("strength", 0) or 0):
                deduped[key] = dependency
        return sorted(deduped.values(), key=lambda item: int(item.get("strength", 0) or 0), reverse=True)

    def _dedupe_dependency_edges(self, edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
        deduped: dict[str, dict[str, Any]] = {}
        for edge in edges:
            key = f"{edge.get('person_id')}|{edge.get('counterparty_id')}|{edge.get('relationship')}"
            current = deduped.get(key)
            if current is None or int(edge.get("strength", 0) or 0) > int(current.get("strength", 0) or 0):
                deduped[key] = edge
        return sorted(deduped.values(), key=lambda item: int(item.get("strength", 0) or 0), reverse=True)

    def _dependency_summary(self, person: dict[str, Any]) -> str:
        dependencies = person.get("relies_on", [])
        if not dependencies:
            return "Needs mapping"
        return "; ".join(
            f"{item.get('name')} ({item.get('relationship')})"
            for item in dependencies[:3]
        )

    def _why_gravity(self, profile: dict[str, Any]) -> str:
        dependencies = profile.get("relies_on", [])
        event_count = len(profile.get("source_events", []))
        org = profile.get("organization") or "their organization"
        if dependencies and event_count:
            return f"{profile['role']} at {org}, appears in {event_count} evidence events, and connects to {dependencies[0].get('name')}."
        if dependencies:
            return f"{profile['role']} at {org} with a strong dependency edge to {dependencies[0].get('name')}."
        if profile.get("underpriced_angle"):
            return str(profile["underpriced_angle"])
        return f"{profile['role']} at {org}; needs more live evidence before conviction rises."

    def _what_they_do(self, profile: dict[str, Any]) -> str:
        org = profile.get("organization") or "an unmapped organization"
        category = profile.get("company_category")
        if category:
            return f"{profile['role']} at {org}, operating in {category}."
        return f"{profile['role']} at {org}."

    def _person_next_action(self, profile: dict[str, Any]) -> str:
        if profile.get("message_angle"):
            return f"Message {profile['name']} about: {profile['message_angle']}"
        if profile.get("risk"):
            return f"Diligence {profile['name']} around: {profile['risk']}"
        if profile.get("relies_on"):
            counterparty = profile["relies_on"][0].get("name")
            return f"Map {profile['name']}'s reliance on {counterparty} and ask for proof of pull."
        return f"Find a warm path to {profile['name']} and validate why they are unusually early."

    def _people_graph(
        self,
        profiles: list[dict[str, Any]],
        dependencies: list[dict[str, Any]],
    ) -> dict[str, Any]:
        nodes: dict[str, dict[str, Any]] = {}
        edges = []
        for profile in profiles[:14]:
            nodes[profile["id"]] = {
                "id": profile["id"],
                "type": "person",
                "label": profile["name"],
                "subtitle": profile.get("role", ""),
                "score": profile.get("gravity_score", 0),
                "url": profile.get("linkedin_url", ""),
            }
            if profile.get("organization"):
                org_id = "org_" + hashlib.sha1(str(profile["organization"]).lower().encode("utf-8")).hexdigest()[:10]
                nodes.setdefault(
                    org_id,
                    {
                        "id": org_id,
                        "type": "company",
                        "label": profile["organization"],
                        "subtitle": profile.get("company_category", "organization"),
                        "score": max(40, int(profile.get("gravity_score", 50) or 50) - 5),
                        "url": "",
                    },
                )
                edges.append(
                    {
                        "id": self._id("edge", profile["id"], org_id, "operator"),
                        "from": profile["id"],
                        "to": org_id,
                        "label": "operator gravity",
                        "strength": profile.get("gravity_score", 0),
                    }
                )
        for dependency in dependencies[:24]:
            person_id = dependency.get("person_id")
            counterparty_id = dependency.get("counterparty_id")
            if person_id not in nodes:
                continue
            nodes.setdefault(
                counterparty_id,
                {
                    "id": counterparty_id,
                    "type": dependency.get("counterparty_type", "entity"),
                    "label": dependency.get("counterparty_name", "Unknown"),
                    "subtitle": dependency.get("relationship", ""),
                    "score": dependency.get("strength", 50),
                    "url": "",
                },
            )
            edges.append(
                {
                    "id": self._id("edge", person_id, counterparty_id, dependency.get("relationship", "relies")),
                    "from": person_id,
                    "to": counterparty_id,
                    "label": dependency.get("relationship", "relies on"),
                    "strength": dependency.get("strength", 50),
                }
            )
        return {
            "nodes": sorted(nodes.values(), key=lambda item: int(item.get("score", 0) or 0), reverse=True),
            "edges": sorted(edges, key=lambda item: int(item.get("strength", 0) or 0), reverse=True),
        }

    def _people_evidence_events(
        self,
        events: list[dict[str, Any]],
        profiles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        names = {str(profile.get("name", "")).lower() for profile in profiles[:20]}
        evidence = []
        for event in events:
            entity_names = {str(entity.get("name", "")).lower() for entity in event.get("entities", [])}
            if names & entity_names:
                evidence.append(event)
        if not evidence:
            evidence = events[:10]
        return sorted(evidence, key=lambda item: int(item.get("score", 0) or 0), reverse=True)

    def _people_from_events(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        people: dict[str, dict[str, Any]] = {}
        for event in events:
            company_names = [
                entity.get("name")
                for entity in event.get("entities", [])
                if entity.get("type") in {"organization", "company"}
            ]
            company = next((name for name in company_names if name), "")
            for entity in event.get("entities", []):
                if entity.get("type") != "person":
                    continue
                name = str(entity.get("name") or "").strip()
                if not name or name in people:
                    continue
                people[name] = {
                    "name": name,
                    "company": company,
                    "role": entity.get("role", "Mapped person"),
                    "priority": "medium",
                    "message_angle": event.get("interpretation", {}).get(
                        "next_question",
                        "Validate the source event and current buyer traction.",
                    ),
                }
        return list(people.values())

    def _answer(
        self,
        prompt: str,
        context: dict[str, Any],
        dashboard: dict[str, Any],
        queued_tools: list[dict[str, Any]],
    ) -> str:
        alerts = context["alerts"]
        events = context["source_events"]
        people = self._people_intelligence(context)["profiles"]
        launched = [tool for tool in queued_tools if tool.get("status") == "queued"]
        top_person = people[0] if people else None
        top_event = events[0] if events else None

        lines = [f"Created people artifact: {dashboard['title']}."]
        if top_person:
            lines.append(
                f"First person to investigate: {top_person['name']} at {top_person['gravity_score']}/100 gravity. {top_person['why_gravity']}"
            )
        else:
            lines.append(f"No resolved people yet. Memory loaded: {len(alerts)} alerts, {len(events)} source events, {len(context['jobs'])} jobs.")
        if top_event:
            lines.append(f"Newest evidence: {top_event['title']} from {top_event['source']}.")
        if launched:
            launched_text = ", ".join(f"{tool['name']} {tool['job_id']}" for tool in launched)
            lines.append(f"Queued fresh work: {launched_text}.")
        return "\n\n".join(lines)

    def _suggested_prompts(self, prompt: str, context: dict[str, Any]) -> list[str]:
        return [
            "Rank the highest-gravity people to investigate first.",
            "Show who each person relies on and why that matters.",
            "Refresh live sources and extract new people of note.",
            "Generate a state policy risk view for the top people and their companies.",
        ]

    def _job_metrics(self, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {"label": "Tracked Jobs", "value": len(jobs), "description": "Recent agent runs"},
            {
                "label": "Running",
                "value": len([job for job in jobs if job["status"] in {"queued", "running"}]),
                "description": "Active work",
            },
            {
                "label": "Succeeded",
                "value": len([job for job in jobs if job["status"] == "succeeded"]),
                "description": "Recent completions",
            },
            {
                "label": "Failed",
                "value": len([job for job in jobs if job["status"] == "failed"]),
                "description": "Needs attention",
            },
        ]

    def _spec(
        self,
        title: str,
        summary: str,
        widgets: list[dict[str, Any]],
    ) -> dict[str, Any]:
        generated_at = datetime.now(timezone.utc)
        digest = hashlib.sha1(f"{title}|{summary}|{generated_at.isoformat()}".encode("utf-8")).hexdigest()[:10]
        spec = {
            "id": f"sandbox_{digest}",
            "title": title,
            "summary": summary,
            "generated_at": generated_at.isoformat(),
            "version": 1,
            "artifact_kind": "html",
            "widgets": widgets,
        }
        code, status, model, error = self._generate_artifact_code_with_llm(spec)
        spec["artifact_code"] = code
        spec["codegen_status"] = status
        spec["codegen_model"] = model
        spec["codegen_error"] = error
        return spec

    def _generate_artifact_code_with_llm(
        self,
        spec: dict[str, Any],
    ) -> tuple[str, str, str | None, str | None]:
        self._load_env()
        model = os.getenv("ARTIFACT_CODEGEN_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
        base_url = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key and "api.openai.com" in base_url:
            error = "OPENAI_API_KEY is not configured. Set it in .env to enable real artifact code generation."
            return self._codegen_error_artifact(spec, error), "not_configured", model, error

        prompt = self._artifact_codegen_prompt(spec)
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You generate production-quality standalone HTML artifacts. "
                        "Return only full HTML. No markdown fences. No explanation."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.35,
        }
        url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            request = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = response.read().decode("utf-8")
            result = json.loads(raw)
            content = result["choices"][0]["message"]["content"]
            html = self._extract_html(content)
            if not html:
                raise ValueError("LLM response did not contain HTML.")
            return html, "generated", model, None
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError, ValueError, TimeoutError) as exc:
            error = f"LLM artifact code generation failed: {exc}"
            return self._codegen_error_artifact(spec, error), "failed", model, error

    def _artifact_codegen_prompt(self, spec: dict[str, Any]) -> str:
        compact = {
            "title": spec["title"],
            "summary": spec["summary"],
            "generated_at": spec["generated_at"],
            "widgets": spec["widgets"],
        }
        return f"""
Generate a standalone HTML/CSS/JavaScript artifact for a venture capital people-discovery agent.

Hard requirements:
- Return exactly one complete HTML document starting with <!doctype html>.
- Use only inline CSS and inline JavaScript. No external packages, fonts, images, CDNs, imports, or network calls.
- Render a polished Claude-style artifact, not a generic table dump.
- People are the primary objects. Do not make companies, sectors, or sources the main subject unless the data has no people.
- The artifact must make a decision obvious: who to investigate/contact first, what they do, why they have gravity, who or what they rely on, evidence, risks, and next actions.
- Do not invent LinkedIn URLs, employers, funding, credentials, or relationships. Use only the provided artifact data.
- Include charts/tables/cards appropriate to the widget data.
- Escape all dynamic text safely in JavaScript before inserting into the DOM.
- Keep colors restrained and professional. Avoid one-note purple/blue gradient styling.
- Fit inside an iframe at desktop and mobile widths.
- Do not include markdown fences or explanations.

Artifact data JSON:
{json.dumps(compact, ensure_ascii=False)}
""".strip()

    def _extract_html(self, content: str) -> str:
        stripped = content.strip()
        fenced = re.search(r"```(?:html)?\s*(.*?)\s*```", stripped, flags=re.DOTALL)
        if fenced:
            stripped = fenced.group(1).strip()
        start = stripped.lower().find("<!doctype html")
        if start < 0:
            start = stripped.lower().find("<html")
        if start > 0:
            stripped = stripped[start:]
        return stripped if "<html" in stripped.lower() and "</html>" in stripped.lower() else ""

    def _load_env(self) -> None:
        env_path = PROJECT_ROOT / ".env"
        if not env_path.exists():
            return
        for raw_line in env_path.read_text().splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = value

    def _codegen_error_artifact(self, spec: dict[str, Any], error: str) -> str:
        safe_title = self._html_escape(spec["title"])
        safe_error = self._html_escape(error)
        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{safe_title}</title>
  <style>
    body {{
      margin: 0;
      background: #f7f8f5;
      color: #1e2420;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    main {{
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 24px;
    }}
    section {{
      max-width: 760px;
      border: 1px solid #d8ded7;
      border-radius: 8px;
      background: white;
      padding: 24px;
      box-shadow: 0 1px 2px rgba(20, 30, 25, 0.04);
    }}
    h1 {{ margin: 0 0 12px; font-size: 24px; }}
    p {{ color: #66706a; line-height: 1.55; }}
    code {{
      display: block;
      white-space: pre-wrap;
      border: 1px solid #d8ded7;
      border-radius: 6px;
      background: #eef3ef;
      padding: 12px;
      color: #8a3828;
    }}
  </style>
</head>
<body>
  <main>
    <section>
      <h1>LLM artifact code generation is not active</h1>
      <p>This preview is not pretending to be generated code. Configure an OpenAI-compatible codegen model, then ask the agent again.</p>
      <code>{safe_error}</code>
      <p>Set OPENAI_API_KEY and optionally ARTIFACT_CODEGEN_MODEL or OPENAI_BASE_URL in .env.</p>
    </section>
  </main>
</body>
</html>"""

    def _artifact_code(self, spec: dict[str, Any]) -> str:
        payload = {
            "id": spec["id"],
            "title": spec["title"],
            "summary": spec["summary"],
            "generated_at": spec["generated_at"],
            "widgets": spec["widgets"],
        }
        payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{self._html_escape(spec["title"])}</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7f8f5;
      --panel: #ffffff;
      --ink: #1e2420;
      --muted: #66706a;
      --line: #d8ded7;
      --accent: #2d7d73;
      --accent-2: #3d5c99;
      --warn: #b8533b;
      --soft: #eef3ef;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.45;
    }}
    .artifact {{
      min-height: 100vh;
      padding: 28px;
    }}
    .topbar {{
      display: flex;
      gap: 18px;
      align-items: flex-start;
      justify-content: space-between;
      margin-bottom: 22px;
      border-bottom: 1px solid var(--line);
      padding-bottom: 18px;
    }}
    h1 {{
      margin: 0;
      font-size: clamp(24px, 3vw, 42px);
      letter-spacing: 0;
      line-height: 1.05;
    }}
    .summary {{
      margin: 10px 0 0;
      max-width: 880px;
      color: var(--muted);
      font-size: 15px;
    }}
    .stamp {{
      white-space: nowrap;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: var(--panel);
      padding: 8px 10px;
      color: var(--muted);
      font-size: 12px;
    }}
    .grid {{
      display: grid;
      gap: 16px;
      grid-template-columns: repeat(12, minmax(0, 1fr));
    }}
    .card {{
      grid-column: span 6;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      overflow: hidden;
      box-shadow: 0 1px 2px rgba(20, 30, 25, 0.04);
    }}
    .card.wide {{ grid-column: 1 / -1; }}
    .card-head {{
      border-bottom: 1px solid var(--line);
      padding: 14px 16px;
      background: linear-gradient(180deg, #ffffff, #fbfcfa);
    }}
    h2 {{
      margin: 0;
      font-size: 15px;
      letter-spacing: 0;
    }}
    .desc {{
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 12px;
    }}
    .content {{ padding: 16px; }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }}
    .metric {{
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 12px;
      background: var(--soft);
    }}
    .metric label {{
      display: block;
      color: var(--muted);
      font-size: 12px;
    }}
    .metric strong {{
      display: block;
      margin-top: 8px;
      font-size: 30px;
      line-height: 1;
    }}
    .metric span {{
      display: block;
      margin-top: 6px;
      color: var(--muted);
      font-size: 12px;
    }}
    .bar-row {{ margin: 0 0 12px; }}
    .bar-label {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      font-size: 13px;
      margin-bottom: 5px;
    }}
    .bar-track {{
      height: 9px;
      border-radius: 999px;
      background: var(--soft);
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      border-radius: 999px;
      background: linear-gradient(90deg, var(--accent), var(--accent-2));
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }}
    th, td {{
      border-bottom: 1px solid var(--line);
      padding: 10px 8px;
      vertical-align: top;
      text-align: left;
    }}
    th {{
      color: var(--muted);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: .04em;
    }}
    tr:last-child td {{ border-bottom: 0; }}
    .feed {{
      display: grid;
      gap: 12px;
    }}
    .event {{
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fff;
      padding: 12px;
    }}
    .chips {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 8px;
    }}
    .chip {{
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 3px 8px;
      color: var(--muted);
      font-size: 11px;
      background: var(--soft);
    }}
    .event h3 {{
      margin: 0;
      font-size: 14px;
    }}
    .event p {{
      margin: 6px 0 0;
      color: var(--muted);
      font-size: 13px;
    }}
    a {{
      color: var(--accent-2);
      text-decoration: none;
      font-weight: 600;
    }}
    @media (max-width: 920px) {{
      .artifact {{ padding: 18px; }}
      .topbar {{ flex-direction: column; }}
      .card {{ grid-column: 1 / -1; }}
      .metrics {{ grid-template-columns: 1fr; }}
      .stamp {{ white-space: normal; }}
    }}
  </style>
</head>
<body>
  <main class="artifact">
    <header class="topbar">
      <div>
        <h1 id="artifact-title"></h1>
        <p id="artifact-summary" class="summary"></p>
      </div>
      <div id="artifact-stamp" class="stamp"></div>
    </header>
    <section id="artifact-grid" class="grid"></section>
  </main>
  <script>
    const artifact = {payload_json};
    const grid = document.getElementById("artifact-grid");
    document.getElementById("artifact-title").textContent = artifact.title;
    document.getElementById("artifact-summary").textContent = artifact.summary;
    document.getElementById("artifact-stamp").textContent = new Date(artifact.generated_at).toLocaleString();

    function valueText(value) {{
      if (value === null || value === undefined) return "";
      if (Array.isArray(value)) return value.map(valueText).filter(Boolean).join(", ");
      if (typeof value === "object") {{
        return Object.entries(value).slice(0, 4).map(([k, v]) => `${{k}}: ${{valueText(v)}}`).join("; ");
      }}
      return String(value);
    }}

    function card(widget, body, wide = false) {{
      const el = document.createElement("article");
      el.className = "card" + (wide ? " wide" : "");
      el.innerHTML = `
        <div class="card-head">
          <h2></h2>
          ${{widget.description ? '<p class="desc"></p>' : ''}}
        </div>
        <div class="content"></div>
      `;
      el.querySelector("h2").textContent = widget.title;
      const desc = el.querySelector(".desc");
      if (desc) desc.textContent = widget.description;
      el.querySelector(".content").appendChild(body);
      return el;
    }}

    function renderMetricGrid(widget) {{
      const wrap = document.createElement("div");
      wrap.className = "metrics";
      (widget.data.metrics || []).forEach(metric => {{
        const item = document.createElement("div");
        item.className = "metric";
        item.innerHTML = "<label></label><strong></strong><span></span>";
        item.querySelector("label").textContent = valueText(metric.label);
        item.querySelector("strong").textContent = valueText(metric.value);
        item.querySelector("span").textContent = valueText(metric.description);
        wrap.appendChild(item);
      }});
      return card(widget, wrap);
    }}

    function renderBarChart(widget) {{
      const wrap = document.createElement("div");
      const items = widget.data.items || [];
      const max = Math.max(1, ...items.map(item => Number(item.value) || 0));
      items.forEach(item => {{
        const value = Number(item.value) || 0;
        const row = document.createElement("div");
        row.className = "bar-row";
        row.innerHTML = '<div class="bar-label"><span></span><strong></strong></div><div class="bar-track"><div class="bar-fill"></div></div>';
        row.querySelector("span").textContent = valueText(item.label);
        row.querySelector("strong").textContent = valueText(value);
        row.querySelector(".bar-fill").style.width = Math.max(4, Math.min(100, (value / max) * 100)) + "%";
        wrap.appendChild(row);
      }});
      return card(widget, wrap);
    }}

    function renderTable(widget, rowsKey = "rows") {{
      const rows = widget.data[rowsKey] || widget.data.rows || widget.data.decisions || widget.data.relationships || widget.data.edges || [];
      const columns = widget.data.columns || Array.from(new Set(rows.flatMap(row => Object.keys(row || {{}})))).slice(0, 6);
      const table = document.createElement("table");
      table.innerHTML = `<thead><tr>${{columns.map(col => `<th>${{col}}</th>`).join("")}}</tr></thead><tbody></tbody>`;
      const tbody = table.querySelector("tbody");
      rows.forEach(row => {{
        const tr = document.createElement("tr");
        columns.forEach(col => {{
          const td = document.createElement("td");
          td.textContent = valueText(row[col]);
          tr.appendChild(td);
        }});
        tbody.appendChild(tr);
      }});
      return card(widget, table, true);
    }}

    function renderFeed(widget) {{
      const wrap = document.createElement("div");
      wrap.className = "feed";
      (widget.data.events || []).forEach(event => {{
        const item = document.createElement("div");
        item.className = "event";
        item.innerHTML = '<div class="chips"></div><h3></h3><p></p>';
        const chips = item.querySelector(".chips");
        [event.event_type, event.score ? event.score + "/100" : null, event.source].filter(Boolean).forEach(label => {{
          const chip = document.createElement("span");
          chip.className = "chip";
          chip.textContent = valueText(label).replace("_", " ");
          chips.appendChild(chip);
        }});
        item.querySelector("h3").textContent = valueText(event.title);
        item.querySelector("p").textContent = valueText(event.summary);
        if (event.source_url) {{
          const link = document.createElement("a");
          link.href = event.source_url;
          link.target = "_blank";
          link.rel = "noreferrer";
          link.textContent = "Open source";
          item.appendChild(link);
        }}
        wrap.appendChild(item);
      }});
      return card(widget, wrap, true);
    }}

    function renderWidget(widget) {{
      if (widget.type === "metric_grid") return renderMetricGrid(widget);
      if (widget.type === "bar_chart") return renderBarChart(widget);
      if (widget.type === "source_feed") return renderFeed(widget);
      if (widget.type === "decision_list") return renderTable(widget, "decisions");
      if (widget.type === "relationship_map") return renderTable({{...widget, data: {{...widget.data, rows: widget.data.relationships?.length ? widget.data.relationships : widget.data.edges}}}});
      if (widget.type === "timeline") return renderTable({{...widget, data: {{...widget.data, rows: (widget.data.jobs || []).flatMap(job => (job.events || []).slice(-2).map(event => ({{...event, job_id: job.id, status: job.status}})))}}}});
      return renderTable(widget);
    }}

    artifact.widgets.forEach(widget => grid.appendChild(renderWidget(widget)));
  </script>
</body>
</html>"""

    def _html_escape(self, value: Any) -> str:
        return (
            str(value)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    def _widget(
        self,
        widget_type: str,
        title: str,
        data: dict[str, Any],
        description: str | None = None,
    ) -> dict[str, Any]:
        digest = hashlib.sha1(f"{widget_type}|{title}|{len(str(data))}".encode("utf-8")).hexdigest()[:10]
        return {
            "id": f"widget_{digest}",
            "type": widget_type,
            "title": title,
            "description": description,
            "data": data,
        }

    def _tool_call(
        self,
        name: str,
        summary: str,
        *,
        status: str = "used",
        job_id: str | None = None,
        analysis_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "name": name,
            "status": status,
            "summary": summary,
            "job_id": job_id,
            "analysis_id": analysis_id,
            "payload": payload or {},
        }

    def _bar_items(self, counts: dict[str, int], limit: int = 8) -> list[dict[str, Any]]:
        return [
            {"label": label, "value": value}
            for label, value in sorted(counts.items(), key=lambda item: item[1], reverse=True)[:limit]
        ]

    def _id(self, prefix: str, *parts: Any) -> str:
        digest = hashlib.sha1("|".join(str(part) for part in parts).encode("utf-8")).hexdigest()[:12]
        return f"{prefix}_{digest}"

    def _summary_sentence(self, parts: list[str]) -> str:
        clean = [part for part in parts if part]
        if not clean:
            return "No context loaded yet."
        return "Loaded " + ", ".join(clean) + "."

    def _latest_user_message(self, request: ChatRequest) -> str:
        for message in reversed(request.messages):
            if message.role == "user" and message.content.strip():
                return message.content.strip()
        return "Build a people discovery artifact for who a VC should investigate first."

    def wants_live_ingest(self, prompt: str) -> bool:
        return self._has(prompt, ["refresh", "ingest", "source", "news", "article", "feed", "military", "science"])

    def wants_watchtower(self, prompt: str) -> bool:
        return self._has(prompt, ["watchtower", "thesis", "decision", "alert", "diligence"])

    def wants_startup_scout(self, prompt: str) -> bool:
        return self._has(prompt, ["startup scout", "yc", "techcrunch", "startup", "founder", "preseed", "pre-seed"])

    def _has(self, prompt: str, terms: list[str]) -> bool:
        lower = prompt.lower()
        return any(re.search(rf"\b{re.escape(term)}\b", lower) for term in terms)
