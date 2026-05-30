from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

from backend.app.models import NetworkEcosystemRequest
from backend.app.services.brightdata_mcp import BrightDataMCPClient
from backend.app.storage import Storage


THEMES = [
    {
        "id": "theme_applied_ai_agents",
        "label": "Applied AI And Agents",
        "keywords": ["agent", "ai", "llm", "openai", "langchain", "automation", "workflow"],
        "event_name": "Applied AI Operators Night",
        "event_type": "demo night",
    },
    {
        "id": "theme_builder_hackathons",
        "label": "Hackathons And Builder Communities",
        "keywords": ["hackathon", "builder", "demo", "github", "project", "developer"],
        "event_name": "Builder Proof Night",
        "event_type": "show-and-tell",
    },
    {
        "id": "theme_open_source_builder_proof",
        "label": "Open Source Builder Proof",
        "keywords": ["github", "repo", "repository", "open source", "stars", "forks", "typescript", "python", "rust"],
        "event_name": "Open Source Builder Proof Night",
        "event_type": "technical demo room",
    },
    {
        "id": "theme_science_bio_tools",
        "label": "Science Tools And Bio/Hardware",
        "keywords": ["biology", "bio", "lab", "science", "research", "hardware", "experiment"],
        "event_name": "Self-Directed Science Tools Salon",
        "event_type": "technical salon",
    },
    {
        "id": "theme_dual_use_robotics",
        "label": "Dual-Use Robotics And Defense",
        "keywords": ["defense", "robot", "drone", "autonomy", "procurement", "military", "dual-use"],
        "event_name": "Dual-Use Builder Roundtable",
        "event_type": "private roundtable",
    },
    {
        "id": "theme_content_networks",
        "label": "Creator Tools And Content Systems",
        "keywords": ["content", "youtube", "media", "creator", "engagement", "pipeline"],
        "event_name": "AI Content Systems Clinic",
        "event_type": "working session",
    },
    {
        "id": "theme_local_nyc",
        "label": "NYC Founder And Lab Network",
        "keywords": ["nyc", "new york", "brooklyn", "newlab", "cuny", "rutgers", "harvard"],
        "event_name": "NYC Technical Founder Map Night",
        "event_type": "network mapping session",
    },
]


SPONSOR_BASE = [
    {
        "name": "Newlab",
        "type": "venue/community",
        "fit_keywords": ["hardware", "robot", "new york", "builder", "demo", "lab"],
    },
    {
        "name": "Caid",
        "type": "operator network",
        "fit_keywords": ["ai", "agent", "software", "builder", "network"],
    },
    {
        "name": "Lightning AI",
        "type": "AI infrastructure",
        "fit_keywords": ["ai", "developer", "workflow", "model", "builder"],
    },
    {
        "name": "LangChain",
        "type": "agent tooling",
        "fit_keywords": ["agent", "workflow", "llm", "developer"],
    },
    {
        "name": "GitHub",
        "type": "developer platform",
        "fit_keywords": ["github", "developer", "open source", "project"],
    },
    {
        "name": "Brilliant Labs",
        "type": "hardware/community sponsor",
        "fit_keywords": ["ar", "vr", "hardware", "developer", "hackathon"],
    },
    {
        "name": "OpenClaw",
        "type": "creative AI tooling",
        "fit_keywords": ["3d", "model", "ai", "patent", "creative"],
    },
    {
        "name": "Validia",
        "type": "AI safety/data",
        "fit_keywords": ["agent", "dataset", "security", "ai"],
    },
    {
        "name": "Hugging Face",
        "type": "AI community",
        "fit_keywords": ["open source", "model", "ai", "developer"],
    },
    {
        "name": "TDK Ventures",
        "type": "deep tech venture",
        "fit_keywords": ["hardware", "science", "deep tech", "robot", "energy"],
    },
]


DEFAULT_EVENT_SOURCE_URLS: list[str] = []

EVENT_SOURCE_HOSTS = ("lu.ma", "luma.com", "cerebralvalley.ai")
GITHUB_HOSTS = ("github.com",)
HACKATHON_PROJECT_HOSTS = ("devpost.com", "lablab.ai")
EVENT_SOURCE_CANVAS_ENABLED = False
MONTH_LOOKUP = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


class NetworkEcosystemAgent:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.brightdata = BrightDataMCPClient(timeout_seconds=90)
        self.hackathon_subagent = HackathonDiscoverySubagent(self)
        self.people_profile_subagent = PeopleProfileDiscoverySubagent(self)

    async def run(self, job_id: str, request: NetworkEcosystemRequest) -> dict[str, Any]:
        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "loading_network_inputs", "percent": 8},
        )
        self.storage.add_event(
            job_id,
            "Network Ecosystem Agent",
            "started",
            "Building a personal ecosystem map from public LinkedIn, GitHub, event, and user-provided network input.",
            {"profile_query": request.profile_query, "has_connections_csv": bool(request.connections_csv)},
        )

        brightdata_ready = request.live_enrichment and self.brightdata.available()
        memory = self._latest_network_memory()
        memory_expansion = self._memory_expansion_queries(memory.get("data", {}), request) if memory else {}
        working_request = self._request_with_memory_expansion(job_id, request, memory, memory_expansion)
        if memory:
            self.storage.add_event(
                job_id,
                "Network Memory",
                "loaded",
                "Loaded the previous ecosystem graph so this run can reinforce, weaken, and branch from existing nodes.",
                {
                    "previous_analysis_id": memory.get("analysis_id"),
                    "previous_created_at": memory.get("created_at"),
                    "expansion_queries": memory_expansion,
                },
            )

        linkedin_result = self._empty_linkedin_result(request)
        if brightdata_ready:
            self.storage.update_job(
                job_id,
                progress={"stage": "linkedin_public_enrichment", "percent": 28},
            )
            linkedin_result = self._linkedin_public_enrichment(job_id, working_request)
        else:
            self.storage.add_event(
                job_id,
                "LinkedIn Public Enrichment",
                "skipped",
                "BrightData enrichment unavailable or disabled; using local network inputs only.",
                {},
            )

        github_result = self._empty_github_result(request)
        if brightdata_ready:
            self.storage.update_job(
                job_id,
                progress={"stage": "github_public_enrichment", "percent": 40},
            )
            github_result = self._github_public_enrichment(job_id, working_request, linkedin_result)
        else:
            self.storage.add_event(
                job_id,
                "GitHub Public Enrichment",
                "skipped",
                "BrightData enrichment unavailable or disabled; GitHub public builder-proof scraping skipped.",
                {},
            )

        hackathon_projects: list[dict[str, Any]] = []
        hackathon_discovery: dict[str, Any] = {
            "agent": "Hackathon Discovery Subagent",
            "search_plan": [],
            "search_results": [],
            "listing_pages": [],
            "hackathon_projects": [],
            "github_repositories": [],
            "event_sources": [],
        }
        if brightdata_ready:
            self.storage.update_job(
                job_id,
                progress={"stage": "hackathon_project_enrichment", "percent": 48},
            )
            hackathon_projects = self._hackathon_project_enrichment(job_id, working_request)
            self.storage.update_job(
                job_id,
                progress={"stage": "hackathon_discovery_subagent", "percent": 52},
            )
            hackathon_discovery = self.hackathon_subagent.run(
                job_id,
                working_request,
                self._hackathon_discovery_brief(
                    working_request,
                    linkedin_result,
                    github_result,
                    memory.get("data", {}) if memory else {},
                    hackathon_projects,
                ),
            )
            if hackathon_discovery.get("hackathon_projects"):
                hackathon_projects = self._dedupe_hackathon_projects(
                    [
                        *hackathon_projects,
                        *hackathon_discovery.get("hackathon_projects", []),
                    ]
                )
            if hackathon_discovery.get("github_repositories"):
                github_result["repositories"] = self._dedupe_github_repos(
                    [
                        *github_result.get("repositories", []),
                        *hackathon_discovery.get("github_repositories", []),
                    ]
                )[: working_request.max_github_repos + 18]
        else:
            self.storage.add_event(
                job_id,
                "Hackathon Project Enrichment",
                "skipped",
                "BrightData enrichment unavailable or disabled; Devpost/lablab.ai project scraping skipped.",
                {},
            )

        event_sources: list[dict[str, Any]] = []
        if brightdata_ready:
            self.storage.update_job(
                job_id,
                progress={"stage": "event_source_enrichment", "percent": 54},
            )
            event_sources = self._event_source_enrichment(job_id, working_request)
            if hackathon_discovery.get("event_sources"):
                event_sources = self._dedupe_event_sources(
                    [
                        *event_sources,
                        *hackathon_discovery.get("event_sources", []),
                    ]
                )
        else:
            self.storage.add_event(
                job_id,
                "Event Source Enrichment",
                "skipped",
                "BrightData enrichment unavailable or disabled; event source scraping skipped.",
                {},
            )

        branch_enrichment: dict[str, Any] = {
            "branch_plan": [],
            "event_sources": [],
            "hackathon_projects": [],
            "github_repositories": [],
        }
        if brightdata_ready:
            self.storage.update_job(
                job_id,
                progress={"stage": "contextual_branching", "percent": 62},
            )
            branch_enrichment = self._contextual_branch_enrichment(
                job_id,
                working_request,
                linkedin_result,
                github_result,
                hackathon_projects,
                event_sources,
            )
            if branch_enrichment.get("github_repositories"):
                github_result["repositories"] = self._dedupe_github_repos(
                    [
                        *github_result.get("repositories", []),
                        *branch_enrichment.get("github_repositories", []),
                    ]
                )[: working_request.max_github_repos + 6]
            if branch_enrichment.get("hackathon_projects"):
                hackathon_projects = self._dedupe_hackathon_projects(
                    [
                        *hackathon_projects,
                        *branch_enrichment.get("hackathon_projects", []),
                    ]
                )
            if branch_enrichment.get("event_sources"):
                event_sources = self._dedupe_event_sources(
                    [
                        *event_sources,
                        *branch_enrichment.get("event_sources", []),
                    ]
                )

        site_traversal: dict[str, Any] = {
            "pages": [],
            "event_sources": [],
            "hackathon_projects": [],
            "github_repositories": [],
        }
        if brightdata_ready:
            self.storage.update_job(
                job_id,
                progress={"stage": "site_traversal", "percent": 65},
            )
            site_traversal = self._site_traversal_enrichment(
                job_id,
                working_request,
                linkedin_result,
                github_result,
                hackathon_projects,
                event_sources,
                branch_enrichment,
            )
            if site_traversal.get("github_repositories"):
                github_result["repositories"] = self._dedupe_github_repos(
                    [
                        *github_result.get("repositories", []),
                        *site_traversal.get("github_repositories", []),
                    ]
                )[: working_request.max_github_repos + 12]
            if site_traversal.get("hackathon_projects"):
                hackathon_projects = self._dedupe_hackathon_projects(
                    [
                        *hackathon_projects,
                        *site_traversal.get("hackathon_projects", []),
                    ]
                )
            if site_traversal.get("event_sources"):
                event_sources = self._dedupe_event_sources(
                    [
                        *event_sources,
                        *site_traversal.get("event_sources", []),
                    ]
                )

        connections = self._parse_connections_csv(working_request.connections_csv, working_request.max_connections)
        people_profile_discovery: dict[str, Any] = {
            "agent": "People Profile Discovery Subagent",
            "search_plan": [],
            "matches": [],
            "people_enriched": 0,
            "linkedin_matches": 0,
            "github_matches": 0,
        }
        if brightdata_ready and getattr(working_request, "max_people_profile_searches", 0) > 0:
            self.storage.update_job(
                job_id,
                progress={"stage": "people_profile_discovery", "percent": 67},
            )
            profile_candidates = self._people(linkedin_result, github_result, hackathon_projects, connections, event_sources)
            if memory:
                profile_candidates = self._merge_people_with_memory(
                    profile_candidates,
                    (memory.get("data", {}) if isinstance(memory, dict) else {}),
                )
            people_profile_discovery = self.people_profile_subagent.run(
                job_id,
                working_request,
                profile_candidates,
            )

        self.storage.update_job(
            job_id,
            progress={"stage": "mapping_ecosystem", "percent": 70},
        )
        data = self._synthesize(
            working_request,
            linkedin_result,
            github_result,
            hackathon_projects,
            connections,
            event_sources,
            memory,
            memory_expansion,
            branch_enrichment,
            site_traversal,
            hackathon_discovery,
            people_profile_discovery,
        )

        analysis = self.storage.create_analysis(
            job_id=job_id,
            title="Network Ecosystem Strategy",
            summary=data["executive_summary"],
            request={"kind": "network_ecosystem", **request.model_dump()},
            data=data,
        )
        stored_decisions = self._persist_decisions(data, analysis["id"])
        data["stored_decisions"] = stored_decisions
        canvas_version = self._persist_canvas_entities(data, analysis["id"], job_id, working_request)
        if canvas_version:
            data["canvas_entities_version"] = self._canvas_version_summary(canvas_version)
        analysis = self.storage.update_analysis_data(analysis["id"], data) or analysis

        self.storage.update_job(
            job_id,
            status="succeeded",
            progress={"stage": "complete", "percent": 100},
            analysis_id=analysis["id"],
        )
        self.storage.add_event(
            job_id,
            "Network Ecosystem Agent",
            "completed",
            "Network ecosystem strategy completed.",
            {
                "analysis_id": analysis["id"],
                "clusters": len(data["network_clusters"]),
                "events": len(data["event_concepts"]),
                "event_sources": len(data["event_sources"]),
                "github_projects": len(data.get("github_projects", [])),
                "hackathon_projects": len(data.get("hackathon_projects", [])),
                "sponsors": len(data["sponsor_hypotheses"]),
                "warm_paths": len(data["warm_paths"]),
                "memory": data.get("memory", {}),
                "canvas_entities_version": data.get("canvas_entities_version"),
            },
        )
        return analysis

    def _persist_canvas_entities(
        self,
        data: dict[str, Any],
        analysis_id: str,
        job_id: str,
        request: NetworkEcosystemRequest,
    ) -> dict[str, Any]:
        graph = data.get("ecosystem_graph", {})
        if not isinstance(graph, dict):
            graph = {}
        nodes = [node for node in graph.get("nodes", []) if isinstance(node, dict)]
        edges = [edge for edge in graph.get("edges", []) if isinstance(edge, dict)]
        entities = self._serialize_canvas_entities(data, nodes, edges, analysis_id)
        serialized_edges = self._serialize_canvas_edges(nodes, edges)
        metadata = {
            "subject": request.profile_query,
            "location": request.location,
            "analysis_id": analysis_id,
            "generated_at": data.get("generated_at"),
            "source_kind": data.get("kind"),
            "entity_type_counts": self._entity_type_counts(entities),
        }
        version = self.storage.create_canvas_entity_version(
            canvas_id="network_ecosystem",
            analysis_id=analysis_id,
            job_id=job_id,
            kind=str(data.get("kind") or "network_ecosystem"),
            entities=entities,
            edges=serialized_edges,
            metadata=metadata,
        )
        self.storage.add_event(
            job_id,
            "Canvas Entity Store",
            "versioned",
            "Serialized the canvas entities and saved a versioned graph snapshot.",
            self._canvas_version_summary(version),
        )
        return version

    def _serialize_canvas_entities(
        self,
        data: dict[str, Any],
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        analysis_id: str,
    ) -> list[dict[str, Any]]:
        source_records = self._canvas_source_records(data)
        relationships_by_node = self._relationships_by_canvas_node(edges)
        entities: list[dict[str, Any]] = []
        for index, node in enumerate(nodes):
            node_id = str(node.get("id") or "").strip()
            if not node_id:
                continue
            node_type = str(node.get("type") or "unknown")
            source_record = source_records.get(node_type, {}).get(node_id, {})
            entities.append(
                {
                    "id": node_id,
                    "canvas_entity_id": node_id,
                    "type": node_type,
                    "label": str(node.get("label") or source_record.get("name") or source_record.get("title") or node_id),
                    "score": node.get("score", source_record.get("score")),
                    "index": index,
                    "analysis_id": analysis_id,
                    "canvas": {
                        "node": node,
                        "position": node.get("position") or node.get("layout"),
                        "pinned": bool(node.get("pinned", False)),
                    },
                    "entity": source_record,
                    "relationships": relationships_by_node.get(node_id, []),
                }
            )
        return entities

    def _serialize_canvas_edges(
        self,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        nodes_by_id = {str(node.get("id") or ""): node for node in nodes if node.get("id")}
        serialized: list[dict[str, Any]] = []
        for edge in edges:
            from_id = str(edge.get("from") or "")
            to_id = str(edge.get("to") or "")
            if not from_id or not to_id:
                continue
            serialized.append(
                {
                    **edge,
                    "from": from_id,
                    "to": to_id,
                    "from_label": nodes_by_id.get(from_id, {}).get("label", from_id),
                    "to_label": nodes_by_id.get(to_id, {}).get("label", to_id),
                }
            )
        return serialized

    def _canvas_source_records(self, data: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
        user_profile = data.get("user_profile", {})
        user_name = ""
        if isinstance(user_profile, dict):
            user_name = str(user_profile.get("display_name") or user_profile.get("profile_query") or "user")
        sources: dict[str, dict[str, dict[str, Any]]] = {
            "user": {self._id("user", user_name or "user"): user_profile if isinstance(user_profile, dict) else {}},
            "person": self._records_by_id(data.get("people", [])),
            "organization": self._records_by_id(data.get("organizations", [])),
            "github_project": self._records_by_id(data.get("github_projects", [])),
            "hackathon_project": self._records_by_id(data.get("hackathon_projects", [])),
            "theme": self._records_by_id(data.get("network_clusters", [])),
            "event": self._records_by_id(data.get("event_concepts", [])),
            "source_event": self._records_by_id(data.get("event_sources", [])),
            "sponsor": self._records_by_id(data.get("sponsor_hypotheses", [])),
        }
        return sources

    def _records_by_id(self, values: Any) -> dict[str, dict[str, Any]]:
        records: dict[str, dict[str, Any]] = {}
        if not isinstance(values, list):
            return records
        for value in values:
            if not isinstance(value, dict):
                continue
            record_id = str(value.get("id") or "").strip()
            if record_id:
                records[record_id] = value
        return records

    def _relationships_by_canvas_node(self, edges: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        relationships: dict[str, list[dict[str, Any]]] = {}
        for edge in edges:
            edge_id = str(edge.get("id") or "")
            from_id = str(edge.get("from") or "")
            to_id = str(edge.get("to") or "")
            if not from_id or not to_id:
                continue
            shared = {
                "edge_id": edge_id,
                "type": edge.get("type"),
                "label": edge.get("label"),
                "strength": edge.get("strength"),
            }
            relationships.setdefault(from_id, []).append({**shared, "direction": "out", "other_id": to_id})
            relationships.setdefault(to_id, []).append({**shared, "direction": "in", "other_id": from_id})
        return relationships

    def _entity_type_counts(self, entities: list[dict[str, Any]]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for entity in entities:
            entity_type = str(entity.get("type") or "unknown")
            counts[entity_type] = counts.get(entity_type, 0) + 1
        return counts

    def _canvas_version_summary(self, version: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": version.get("id"),
            "canvas_id": version.get("canvas_id"),
            "version_number": version.get("version_number"),
            "created_at": version.get("created_at"),
            "analysis_id": version.get("analysis_id"),
            "job_id": version.get("job_id"),
            "kind": version.get("kind"),
            "entity_count": version.get("entity_count"),
            "edge_count": version.get("edge_count"),
            "checksum": version.get("checksum"),
            "metadata": version.get("metadata", {}),
        }

    def _latest_network_memory(self) -> dict[str, Any]:
        analysis = self.storage.latest_analysis_by_kind("network_ecosystem")
        feedback = self.storage.list_entity_feedback("network_ecosystem", limit=200)
        if analysis:
            data = analysis.get("data", {})
            if isinstance(data, dict):
                return {
                    "analysis_id": analysis.get("id"),
                    "created_at": analysis.get("created_at"),
                    "data": data,
                    "feedback": feedback,
                }
        return {"feedback": feedback} if feedback else {}

    def _request_with_memory_expansion(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        memory: dict[str, Any],
        expansion: dict[str, list[str]],
    ) -> NetworkEcosystemRequest:
        if not memory or not any(expansion.values()):
            return request
        update = {
            "event_search_terms": self._dedupe(
                [*getattr(request, "event_search_terms", []), *expansion.get("event_search_terms", [])],
                14,
            ),
            "github_search_terms": self._dedupe(
                [*getattr(request, "github_search_terms", []), *expansion.get("github_search_terms", [])],
                14,
            ),
            "hackathon_search_terms": self._dedupe(
                [*getattr(request, "hackathon_search_terms", []), *expansion.get("hackathon_search_terms", [])],
                14,
            ),
        }
        self.storage.add_event(
            job_id,
            "Network Memory",
            "branch_queries",
            "Added BrightData search branches from weak, stale, and high-gravity graph nodes.",
            update,
        )
        return request.model_copy(update=update)

    def _memory_expansion_queries(
        self,
        data: dict[str, Any],
        request: NetworkEcosystemRequest,
    ) -> dict[str, list[str]]:
        if not data:
            return {"event_search_terms": [], "github_search_terms": [], "hackathon_search_terms": []}
        people = self._memory_people_to_revisit(data)
        organizations = self._memory_organizations_to_revisit(data)
        feedback = self._feedback_memory_signals()
        negative_labels = {str(label).lower() for label in feedback.get("negative_labels", [])}
        people = [person for person in people if person.lower() not in negative_labels]
        organizations = [org for org in organizations if org.lower() not in negative_labels]
        themes = [
            str(cluster.get("label") or "")
            for cluster in data.get("network_clusters", [])[:5]
            if isinstance(cluster, dict)
        ]
        action_targets = [
            str(play.get("target_name") or "")
            for play in data.get("action_plays", [])[:8]
            if isinstance(play, dict) and int(play.get("score", 0)) >= 72
        ]
        action_targets = [target for target in action_targets if target.lower() not in negative_labels]
        location = request.location or "New York"

        event_queries = []
        github_queries = []
        hackathon_queries = []
        for name in self._dedupe([*people, *organizations, *action_targets], 10):
            quoted = self._query_quote(name)
            event_queries.append(f'site:lu.ma {quoted} upcoming "Hosted By"')
            event_queries.append(f'site:luma.com {quoted} upcoming "{location}"')
            github_queries.append(f'site:github.com {quoted} "repositories"')
        for theme in self._dedupe(themes, 5):
            quoted = self._query_quote(theme)
            event_queries.append(f'site:lu.ma {quoted} upcoming "AI" "Hosted By"')
            hackathon_queries.append(f'site:devpost.com/software {quoted} github youtube')
            hackathon_queries.append(f'site:lablab.ai {quoted} "GitHub" "Demo"')
        for item in feedback.get("positive", [])[:12]:
            label = str(item.get("entity_label") or "").strip()
            if not label:
                continue
            quoted = self._query_quote(label)
            entity_type = str(item.get("entity_type") or "")
            event_queries.append(f'site:lu.ma {quoted} upcoming "Hosted By"')
            if entity_type in {"person", "organization", "github_project", "hackathon_project"}:
                github_queries.append(f'site:github.com {quoted} repositories')
            if entity_type in {"person", "theme", "event", "hackathon_project"}:
                hackathon_queries.append(f'site:devpost.com/software {quoted} github youtube')
                hackathon_queries.append(f'site:lablab.ai {quoted} "GitHub" "Demo"')
        for term in feedback.get("note_terms", [])[:8]:
            quoted = self._query_quote(str(term))
            event_queries.append(f'site:lu.ma {quoted} upcoming "Hosted By"')
            hackathon_queries.append(f'site:devpost.com/software {quoted} github youtube')
        return {
            "event_search_terms": self._dedupe(event_queries, 10),
            "github_search_terms": self._dedupe(github_queries, 8),
            "hackathon_search_terms": self._dedupe(hackathon_queries, 8),
        }

    def _feedback_memory_signals(self) -> dict[str, Any]:
        feedback = self.storage.list_entity_feedback("network_ecosystem", limit=200)
        positive = [item for item in feedback if item.get("sentiment") == "up"]
        negative = [item for item in feedback if item.get("sentiment") == "down"]
        note_terms = []
        for item in feedback:
            if item.get("sentiment") == "down":
                continue
            note_terms.extend(self._feedback_note_terms(str(item.get("note") or "")))
        return {
            "records": feedback,
            "positive": positive,
            "negative": negative,
            "positive_labels": self._dedupe([str(item.get("entity_label") or "") for item in positive], 30),
            "negative_labels": self._dedupe([str(item.get("entity_label") or "") for item in negative], 30),
            "note_terms": self._dedupe(note_terms, 24),
        }

    def _feedback_note_terms(self, note: str) -> list[str]:
        clean = re.sub(r"[^A-Za-z0-9\s.-]+", " ", note).strip()
        if not clean:
            return []
        stopwords = {
            "about",
            "again",
            "because",
            "could",
            "from",
            "have",
            "more",
            "need",
            "search",
            "that",
            "their",
            "these",
            "this",
            "with",
            "would",
        }
        words = [
            word
            for word in clean.split()
            if len(word) >= 3 and word.lower() not in stopwords
        ]
        phrases = []
        if words:
            phrases.append(" ".join(words[:7]))
        if len(words) > 7:
            phrases.append(" ".join(words[7:14]))
        return [phrase for phrase in phrases if 3 <= len(phrase) <= 90]

    def _hackathon_discovery_brief(
        self,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        memory_data: dict[str, Any],
        known_projects: list[dict[str, Any]],
    ) -> dict[str, Any]:
        themes: list[str] = []
        themes.extend(request.goals)
        for repo in github.get("repositories", [])[:8]:
            if isinstance(repo, dict):
                themes.extend(repo.get("signals", [])[:4])
                themes.extend(repo.get("topics", [])[:4])
                if repo.get("language"):
                    themes.append(str(repo["language"]))
        for cluster in memory_data.get("network_clusters", [])[:8]:
            if isinstance(cluster, dict):
                themes.append(str(cluster.get("label") or ""))
                themes.extend(str(keyword) for keyword in cluster.get("keywords", [])[:4])
        for project in known_projects[:8]:
            themes.extend(project.get("themes", [])[:4])
            themes.extend(project.get("tech_tags", [])[:4])

        people = [linkedin.get("display_name") or request.profile_query]
        for person in memory_data.get("people", [])[:12]:
            if isinstance(person, dict) and person.get("name"):
                people.append(str(person["name"]))

        organizations = [linkedin.get("current_company", "")]
        for org in memory_data.get("organizations", [])[:12]:
            if isinstance(org, dict) and org.get("name"):
                organizations.append(str(org["name"]))

        return {
            "profile_query": request.profile_query,
            "location": request.location,
            "goals": request.goals[:8],
            "themes": self._dedupe([theme for theme in themes if 2 <= len(str(theme).strip()) <= 80], 16),
            "people": self._dedupe([person for person in people if self._looks_like_person(str(person))], 10),
            "organizations": self._dedupe([self._clean_org_name(str(org)) for org in organizations if org], 10),
            "known_project_urls": self._dedupe(
                [str(project.get("source_url") or "") for project in known_projects if isinstance(project, dict)],
                40,
            ),
            "known_project_titles": self._dedupe(
                [str(project.get("title") or "") for project in known_projects if isinstance(project, dict)],
                30,
            ),
        }

    def _contextual_branch_enrichment(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        hackathon_projects: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
    ) -> dict[str, Any]:
        plan = self._contextual_branch_plan(request, linkedin, github, hackathon_projects, event_sources)
        if not plan:
            return {"branch_plan": [], "event_sources": [], "hackathon_projects": [], "github_repositories": []}

        queries = [
            {
                "query": item["query"],
                "engine": "google",
                "geo_location": "us",
            }
            for item in plan[:10]
        ]
        search_results: list[dict[str, str]] = []
        try:
            for index in range(0, len(queries), 5):
                for payload in self.brightdata.search_engine_batch(queries[index : index + 5]):
                    search_results.extend(self._search_results(payload))
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "Contextual Branch Search",
                "search_failed",
                "Same-run contextual branch search failed.",
                {"error": str(exc), "queries": queries},
            )
            return {"branch_plan": plan, "event_sources": [], "hackathon_projects": [], "github_repositories": []}

        search_results = self._dedupe_results(search_results)
        self.storage.add_event(
            job_id,
            "Contextual Branch Search",
            "searched",
            "Used current run context to branch into adjacent events, builders, repos, and hackathon projects.",
            {"branch_plan": plan, "results": search_results[:12]},
        )

        known_event_urls = {
            str(event.get("source_url") or "").split("?")[0].rstrip("/")
            for event in event_sources
            if isinstance(event, dict)
        }
        known_project_urls = {
            str(project.get("source_url") or "").split("?")[0].rstrip("/")
            for project in hackathon_projects
            if isinstance(project, dict)
        }
        known_repo_urls = {
            self._canonical_github_repo_url(str(repo.get("url") or ""))
            for repo in github.get("repositories", [])
            if isinstance(repo, dict) and repo.get("url")
        }

        event_urls = self._dedupe(
            [
                result.get("url", "").split("?")[0].rstrip("/")
                for result in search_results
                if self._is_event_source_url(result.get("url", ""))
                and result.get("url", "").split("?")[0].rstrip("/") not in known_event_urls
            ],
            4,
        )
        project_urls = self._dedupe(
            [
                result.get("url", "").split("?")[0].rstrip("/")
                for result in search_results
                if self._is_hackathon_project_url(result.get("url", ""))
                and result.get("url", "").split("?")[0].rstrip("/") not in known_project_urls
            ],
            4,
        )
        repo_urls = self._dedupe(
            [
                self._canonical_github_repo_url(result.get("url", ""))
                for result in search_results
                if self._is_github_repo_url(result.get("url", ""))
                and self._canonical_github_repo_url(result.get("url", "")) not in known_repo_urls
            ],
            4,
        )

        branched_events = []
        for url in event_urls:
            try:
                parsed = self._parse_event_source_page(url, self.brightdata.scrape_as_markdown(url))
                if parsed:
                    parsed["branch_source"] = "same_run_context"
                    branched_events.append(parsed)
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Contextual Branch Search",
                    "event_branch_failed",
                    "Failed to scrape a contextual event branch.",
                    {"url": url, "error": str(exc)},
                )

        branched_projects = []
        branched_repos = []
        for url in project_urls:
            try:
                project = self._parse_hackathon_project_page(url, self.brightdata.scrape_as_markdown(url))
                if not project:
                    continue
                project["branch_source"] = "same_run_context"
                github_url = str(project.get("github_url") or "")
                if github_url and self._is_github_repo_url(github_url):
                    try:
                        repo = self._parse_github_repo_markdown(
                            github_url,
                            self.brightdata.scrape_as_markdown(github_url),
                        )
                        if repo:
                            repo["source"] = "same_run_branch_project_repo"
                            repo["hackathon_project_id"] = project["id"]
                            project["github_repo"] = repo
                            project["github_project_id"] = repo["id"]
                            branched_repos.append(repo)
                    except Exception as repo_exc:
                        self.storage.add_event(
                            job_id,
                            "Contextual Branch Search",
                            "project_repo_branch_failed",
                            "Contextual project branch found a repo but repo scrape failed.",
                            {"project_url": url, "github_url": github_url, "error": str(repo_exc)},
                        )
                branched_projects.append(project)
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Contextual Branch Search",
                    "project_branch_failed",
                    "Failed to scrape a contextual hackathon branch.",
                    {"url": url, "error": str(exc)},
                )

        for url in repo_urls:
            try:
                repo = self._parse_github_repo_markdown(url, self.brightdata.scrape_as_markdown(url))
                if repo:
                    repo["source"] = "same_run_context_branch"
                    branched_repos.append(repo)
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Contextual Branch Search",
                    "repo_branch_failed",
                    "Failed to scrape a contextual GitHub repository branch.",
                    {"url": url, "error": str(exc)},
                )

        result = {
            "branch_plan": plan,
            "search_results": search_results[:20],
            "event_sources": self._dedupe_event_sources(branched_events),
            "hackathon_projects": self._dedupe_hackathon_projects(branched_projects),
            "github_repositories": self._dedupe_github_repos(branched_repos),
        }
        self.storage.add_event(
            job_id,
            "Contextual Branch Search",
            "completed",
            "Completed same-run branching from current context.",
            {
                "branch_queries": len(plan),
                "event_sources": len(result["event_sources"]),
                "hackathon_projects": len(result["hackathon_projects"]),
                "github_repositories": len(result["github_repositories"]),
            },
        )
        return result

    def _site_traversal_enrichment(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        hackathon_projects: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
        branch_enrichment: dict[str, Any],
    ) -> dict[str, Any]:
        max_pages = max(0, min(18, int(getattr(request, "max_hackathon_projects", 8) or 8) + 8))
        seeds = self._traversal_seed_urls(github, hackathon_projects, event_sources, branch_enrichment)
        if not seeds or max_pages <= 0:
            return {"pages": [], "event_sources": [], "hackathon_projects": [], "github_repositories": []}

        visited: set[str] = set()
        frontier = seeds[:8]
        pages: list[dict[str, Any]] = []
        traversed_events: list[dict[str, Any]] = []
        traversed_projects: list[dict[str, Any]] = []
        traversed_repos: list[dict[str, Any]] = []

        for depth in range(2):
            if len(visited) >= max_pages:
                break
            current_urls = []
            for url in frontier:
                clean = self._canonical_traversal_url(url)
                if clean and clean not in visited:
                    current_urls.append(clean)
                if len(current_urls) >= min(6, max_pages - len(visited)):
                    break
            if not current_urls:
                break

            next_frontier: list[str] = []
            for url in current_urls:
                visited.add(url)
                try:
                    markdown = self.brightdata.scrape_as_markdown(url)
                except Exception as exc:
                    self.storage.add_event(
                        job_id,
                        "Site Traversal",
                        "page_failed",
                        "BrightData failed while traversing an evidence page.",
                        {"url": url, "depth": depth, "error": str(exc)},
                    )
                    continue

                parsed_kind = ""
                if self._is_event_source_url(url):
                    parsed = self._parse_event_source_page(url, markdown)
                    if parsed:
                        parsed["branch_source"] = "site_traversal"
                        parsed["traversal_depth"] = depth
                        traversed_events.append(parsed)
                        parsed_kind = "event_source"
                elif self._is_hackathon_project_url(url):
                    parsed = self._parse_hackathon_project_page(url, markdown)
                    if parsed:
                        parsed["branch_source"] = "site_traversal"
                        parsed["traversal_depth"] = depth
                        traversed_projects.append(parsed)
                        parsed_kind = "hackathon_project"
                        github_url = str(parsed.get("github_url") or "")
                        if github_url and self._is_github_repo_url(github_url):
                            next_frontier.append(github_url)
                elif self._is_github_repo_url(url):
                    parsed = self._parse_github_repo_markdown(url, markdown)
                    if parsed:
                        parsed["source"] = "site_traversal"
                        parsed["traversal_depth"] = depth
                        traversed_repos.append(parsed)
                        parsed_kind = "github_repository"

                links = self._rank_traversal_links(url, markdown, request, linkedin, github)
                next_frontier.extend(link["url"] for link in links[:4])
                pages.append(
                    {
                        "url": url,
                        "depth": depth,
                        "host": urlparse(url).netloc.lower().removeprefix("www."),
                        "title": self._page_title(markdown),
                        "parsed_as": parsed_kind or "context_page",
                        "characters": len(markdown),
                        "links_found": len(self._markdown_links(markdown, url)),
                        "links_followed": links[:4],
                        "evidence_excerpt": self._page_excerpt(markdown),
                    }
                )
                if len(visited) >= max_pages:
                    break

            frontier = self._dedupe([url for url in next_frontier if self._canonical_traversal_url(url) not in visited], 12)

        result = {
            "pages": pages,
            "event_sources": self._dedupe_event_sources(traversed_events),
            "hackathon_projects": self._dedupe_hackathon_projects(traversed_projects),
            "github_repositories": self._dedupe_github_repos(traversed_repos),
        }
        self.storage.add_event(
            job_id,
            "Site Traversal",
            "completed",
            "Traversed evidence links with BrightData instead of stopping at the first scraped page.",
            {
                "seed_urls": seeds[:8],
                "pages": len(result["pages"]),
                "event_sources": len(result["event_sources"]),
                "hackathon_projects": len(result["hackathon_projects"]),
                "github_repositories": len(result["github_repositories"]),
            },
        )
        return result

    def _traversal_seed_urls(
        self,
        github: dict[str, Any],
        hackathon_projects: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
        branch_enrichment: dict[str, Any],
    ) -> list[str]:
        urls: list[str] = []
        urls.extend(str(event.get("source_url") or "") for event in event_sources[:8])
        urls.extend(str(project.get("source_url") or "") for project in hackathon_projects[:6])
        urls.extend(str(project.get("github_url") or "") for project in hackathon_projects[:6])
        urls.extend(str(repo.get("url") or "") for repo in github.get("repositories", [])[:6] if isinstance(repo, dict))
        for result in branch_enrichment.get("search_results", [])[:16]:
            urls.append(str(result.get("url") or ""))
        urls.extend(str(event.get("source_url") or "") for event in branch_enrichment.get("event_sources", [])[:4])
        urls.extend(str(project.get("source_url") or "") for project in branch_enrichment.get("hackathon_projects", [])[:4])
        urls.extend(str(repo.get("url") or "") for repo in branch_enrichment.get("github_repositories", [])[:4])
        return self._dedupe([self._canonical_traversal_url(url) for url in urls if self._traversable_url(url)], 18)

    def _traversable_url(self, url: str) -> bool:
        try:
            parsed = urlparse(str(url or ""))
        except ValueError:
            return False
        host = parsed.netloc.lower().removeprefix("www.")
        if not host:
            return False
        if host in EVENT_SOURCE_HOSTS or host in HACKATHON_PROJECT_HOSTS or host in GITHUB_HOSTS:
            return True
        return False

    def _canonical_traversal_url(self, url: str) -> str:
        clean = str(url or "").strip()
        if not clean:
            return ""
        try:
            if self._is_github_repo_url(clean):
                return self._canonical_github_repo_url(clean)
            parsed = urlparse(clean)
        except ValueError:
            return ""
        if parsed.scheme not in {"http", "https"}:
            return ""
        return clean.split("#")[0].split("?")[0].rstrip("/")

    def _rank_traversal_links(
        self,
        page_url: str,
        markdown: str,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
    ) -> list[dict[str, Any]]:
        links = []
        try:
            page_host = urlparse(page_url).netloc.lower().removeprefix("www.")
        except ValueError:
            page_host = ""
        context_terms = self._traversal_context_terms(request, linkedin, github)
        for label, raw_url in self._markdown_links(markdown, page_url):
            url = self._canonical_traversal_url(raw_url)
            if not url or url == self._canonical_traversal_url(page_url) or not self._traversable_url(url):
                continue
            try:
                parsed = urlparse(url)
            except ValueError:
                continue
            host = parsed.netloc.lower().removeprefix("www.")
            text = f"{label} {url}".lower()
            score = 0
            if host == page_host:
                score += 20
            if self._is_event_source_url(url):
                score += 24
            if self._is_hackathon_project_url(url):
                score += 26
            if self._is_github_repo_url(url):
                score += 28
            for keyword in [
                "hosted",
                "speaker",
                "organizer",
                "team",
                "project",
                "software",
                "github",
                "demo",
                "youtube",
                "sponsor",
                "people",
                "profile",
                "repo",
                "repository",
                "event",
                "calendar",
                "community",
            ]:
                if keyword in text:
                    score += 6
            for term in context_terms:
                if term and term.lower() in text:
                    score += 8
            if any(blocked in text for blocked in ["login", "signin", "sign-in", "pricing", "privacy", "terms", "help", "mailto:", "javascript:"]):
                score -= 80
            if score >= 20:
                links.append({"url": url, "label": self._clean_line(label)[:90], "score": score})
        deduped: dict[str, dict[str, Any]] = {}
        for link in sorted(links, key=lambda item: int(item["score"]), reverse=True):
            deduped.setdefault(link["url"], link)
        return list(deduped.values())[:10]

    def _markdown_links(self, markdown: str, base_url: str) -> list[tuple[str, str]]:
        links: list[tuple[str, str]] = []
        for label, url in re.findall(r"\[([^\]]{1,140})\]\(([^)\" ]+)", markdown):
            if url.startswith(("mailto:", "javascript:", "#")):
                continue
            absolute = urljoin(base_url, url)
            links.append((self._clean_line(label), absolute))
        for url in re.findall(r"https?://[^\s)\"\\]+", markdown):
            links.append(("", url.rstrip(".,;]")))
        return links

    def _traversal_context_terms(
        self,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
    ) -> list[str]:
        values = [
            request.profile_query,
            request.location,
            linkedin.get("display_name", ""),
            linkedin.get("current_company", ""),
            github.get("username", ""),
            github.get("display_name", ""),
        ]
        for repo in github.get("repositories", [])[:4]:
            if isinstance(repo, dict):
                values.extend(repo.get("signals", [])[:3])
                values.extend(repo.get("topics", [])[:3])
        return self._dedupe([str(value).strip() for value in values if 2 <= len(str(value).strip()) <= 60], 12)

    def _page_title(self, markdown: str) -> str:
        for line in [self._clean_line(line) for line in markdown.splitlines()[:40]]:
            if 4 <= len(line) <= 120 and not line.lower().startswith(("http", "skip to", "sign in")):
                return line
        return ""

    def _page_excerpt(self, markdown: str) -> str:
        lines = [self._clean_line(line) for line in markdown.splitlines()]
        lines = [line for line in lines if 20 <= len(line) <= 260 and not line.startswith(("![", "http"))]
        return " ".join(lines[:3])[:600]

    def _contextual_branch_plan(
        self,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        hackathon_projects: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
    ) -> list[dict[str, str]]:
        plan: list[dict[str, str]] = []
        location = request.location or "New York"

        names = []
        names.extend(name for name in [linkedin.get("display_name"), request.profile_query] if name)
        for project in hackathon_projects[:5]:
            names.extend(str(maker.get("name") or "") for maker in project.get("makers", [])[:3])
        for event in event_sources[:5]:
            names.extend(str(name or "") for name in event.get("organizer_people", [])[:3])

        organizations = []
        organizations.extend(str(item.get("name") or "") for item in github.get("organizations", [])[:4])
        organizations.extend(str(event_org or "") for event in event_sources[:5] for event_org in event.get("organizer_organizations", [])[:3])
        organizations.extend(str(project.get("team_name") or "") for project in hackathon_projects[:5])

        themes = []
        for repo in github.get("repositories", [])[:6]:
            themes.extend(repo.get("signals", [])[:3])
            themes.extend(repo.get("topics", [])[:3])
        for project in hackathon_projects[:6]:
            themes.extend(project.get("themes", [])[:3])
            themes.extend(project.get("tech_tags", [])[:3])
        for event in event_sources[:6]:
            themes.extend(event.get("themes", [])[:3])

        for name in self._dedupe([name for name in names if self._looks_like_person(str(name))], 6):
            quoted = self._query_quote(name)
            plan.append(
                {
                    "mode": "deepen_person",
                    "target": name,
                    "query": f'site:github.com {quoted} "repositories"',
                    "reason": "Find builder proof and collaborators around a person discovered in this run.",
                }
            )
            plan.append(
                {
                    "mode": "branch_rooms",
                    "target": name,
                    "query": f'site:lu.ma {quoted} "{location}" upcoming "Hosted By"',
                    "reason": "Prioritize upcoming events or communities this person may organize, attend, or anchor.",
                }
            )

        for org in self._dedupe([self._clean_org_name(str(org)) for org in organizations if org], 5):
            quoted = self._query_quote(org)
            plan.append(
                {
                    "mode": "branch_organization",
                    "target": org,
                    "query": f'site:lu.ma {quoted} "AI" upcoming "Hosted By"',
                    "reason": "Find upcoming rooms, sponsors, or conveners attached to an organization found this run.",
                }
            )

        for theme in self._dedupe([theme for theme in themes if 2 <= len(str(theme)) <= 70], 5):
            quoted = self._query_quote(theme)
            plan.append(
                {
                    "mode": "broaden_theme",
                    "target": theme,
                    "query": f'site:devpost.com/software {quoted} github youtube',
                    "reason": "Find undervalued builders/projects in the same theme before they become obvious companies.",
                }
            )
            plan.append(
                {
                    "mode": "broaden_theme",
                    "target": theme,
                    "query": f'site:lablab.ai {quoted} "GitHub" "Demo"',
                    "reason": "Find lablab.ai projects and makers related to the current graph theme.",
                }
            )

        return self._dedupe_branch_plan(plan, 12)

    def _linkedin_public_enrichment(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
    ) -> dict[str, Any]:
        profile_url = self._profile_url_from_request(request)
        search_results = self._linkedin_search_results(job_id, request, profile_url)
        if not profile_url:
            profile_url = self._best_linkedin_profile(search_results)

        markdown = ""
        if profile_url:
            markdown = self.brightdata.scrape_as_markdown(profile_url)
            self.storage.add_event(
                job_id,
                "LinkedIn Public Enrichment",
                "profile_scraped",
                "Scraped public LinkedIn profile data through BrightData.",
                {"profile_url": profile_url, "characters": len(markdown)},
            )

        parsed = self._parse_linkedin_markdown(markdown, profile_url or "", search_results)
        parsed = self._apply_search_profile_fallback(parsed, search_results, request)
        parsed["raw_excerpt"] = markdown[:4000]
        return parsed

    def _linkedin_search_results(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        profile_url: str,
    ) -> list[dict[str, str]]:
        queries = []
        profile_slug = self._linkedin_slug(profile_url or request.linkedin_url or request.profile_query)
        if profile_slug:
            queries.append({"query": f"site:linkedin.com/in/{profile_slug}", "engine": "google", "geo_location": "us"})
            queries.append({"query": f'"{profile_slug}" LinkedIn', "engine": "google", "geo_location": "us"})
        if request.profile_query:
            queries.append({"query": f'"{request.profile_query}" LinkedIn', "engine": "google", "geo_location": "us"})
            queries.append({"query": f'site:linkedin.com/in "{request.profile_query}" LinkedIn', "engine": "google", "geo_location": "us"})
        unique_queries: list[dict[str, str]] = []
        seen = set()
        for query in queries:
            key = query["query"].lower()
            if key in seen:
                continue
            seen.add(key)
            unique_queries.append(query)
        if not unique_queries:
            return []

        results: list[dict[str, str]] = []
        try:
            for item in self.brightdata.search_engine_batch(unique_queries[:5]):
                results.extend(self._search_results(item))
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "LinkedIn Public Enrichment",
                "profile_search_batch_failed",
                "BrightData profile search batch failed; retrying one query.",
                {"error": str(exc)},
            )
            try:
                results.extend(
                    self._search_results(
                        self.brightdata.search_engine(unique_queries[0]["query"], engine="google", geo_location="us")
                    )
                )
            except Exception as retry_exc:
                self.storage.add_event(
                    job_id,
                    "LinkedIn Public Enrichment",
                    "profile_search_failed",
                    "BrightData profile search failed.",
                    {"error": str(retry_exc), "queries": unique_queries},
                )
                return []

        deduped = self._dedupe_results(results)
        self.storage.add_event(
            job_id,
            "LinkedIn Public Enrichment",
            "profile_search",
            "Searched BrightData for public profile metadata and adjacent public signals.",
            {"queries": unique_queries, "results": deduped[:8]},
        )
        return deduped

    def _github_public_enrichment(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
    ) -> dict[str, Any]:
        urls = self._github_urls(request, linkedin)
        profile_url = next((url for url in urls if self._is_github_profile_url(url)), "")
        search_results = self._github_search_results(job_id, request, linkedin, profile_url)
        if not profile_url:
            profile_url = self._best_github_profile(search_results)

        profile_markdown = ""
        repositories_markdown = ""
        parsed = self._empty_github_result(request)
        if profile_url:
            try:
                profile_markdown = self.brightdata.scrape_as_markdown(profile_url)
                parsed = self._parse_github_profile_markdown(profile_url, profile_markdown, search_results, request, linkedin)
                self.storage.add_event(
                    job_id,
                    "GitHub Public Enrichment",
                    "profile_scraped",
                    "Scraped public GitHub profile data through BrightData.",
                    {
                        "profile_url": profile_url,
                        "username": parsed.get("username"),
                        "repositories": parsed.get("repositories_count"),
                        "characters": len(profile_markdown),
                    },
                )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "GitHub Public Enrichment",
                    "profile_failed",
                    "GitHub profile scrape failed.",
                    {"profile_url": profile_url, "error": str(exc)},
                )
            try:
                repositories_markdown = self.brightdata.scrape_as_markdown(f"{profile_url.rstrip('/')}?tab=repositories")
                self.storage.add_event(
                    job_id,
                    "GitHub Public Enrichment",
                    "repositories_page_scraped",
                    "Scraped public GitHub repositories tab through BrightData.",
                    {"profile_url": profile_url, "characters": len(repositories_markdown)},
                )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "GitHub Public Enrichment",
                    "repositories_page_failed",
                    "GitHub repositories tab scrape failed; using profile and search results only.",
                    {"profile_url": profile_url, "error": str(exc)},
                )

        repo_urls = [
            *[url for url in urls if self._is_github_repo_url(url)],
            *self._github_repo_urls(profile_markdown, profile_url),
            *self._github_repo_urls(repositories_markdown, profile_url),
            *[
                result.get("url", "")
                for result in search_results
                if self._is_github_repo_url(result.get("url", ""))
            ],
        ]
        repo_urls = self._dedupe([self._canonical_github_repo_url(url) for url in repo_urls if url], request.max_github_repos)

        repo_records = list(parsed.get("repositories", []))
        for repo_url in repo_urls[: request.max_github_repos]:
            try:
                markdown = self.brightdata.scrape_as_markdown(repo_url)
                repo = self._parse_github_repo_markdown(repo_url, markdown)
                if repo:
                    repo_records.append(repo)
                    self.storage.add_event(
                        job_id,
                        "GitHub Public Enrichment",
                        "repository_scraped",
                        "Scraped public GitHub repository builder-proof signal.",
                        {
                            "repo_url": repo_url,
                            "repo": repo.get("full_name"),
                            "score": repo.get("score"),
                            "language": repo.get("language"),
                        },
                    )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "GitHub Public Enrichment",
                    "repository_failed",
                    "GitHub repository scrape failed.",
                    {"repo_url": repo_url, "error": str(exc)},
                )

        parsed["repositories"] = self._dedupe_github_repos(repo_records)[: request.max_github_repos]
        parsed["raw_excerpt"] = profile_markdown[:4000]
        parsed["public_search_results"] = search_results[:10]
        return parsed

    def _github_search_results(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        profile_url: str,
    ) -> list[dict[str, str]]:
        queries: list[str] = [*getattr(request, "github_search_terms", [])]
        username = request.github_username or self._github_username_from_url(profile_url or request.github_url or "")
        if username:
            queries.extend(
                [
                    f"site:github.com/{username} GitHub",
                    f"site:github.com/{username} repositories",
                ]
            )
        profile_query = str(request.profile_query or "").strip()
        display_name = str(linkedin.get("display_name") or "").strip()
        for name in [profile_query, display_name]:
            if name:
                queries.append(f'site:github.com "{name}" GitHub')
        unique_queries = []
        seen = set()
        for query in queries:
            clean = str(query).strip()
            if not clean or clean.lower() in seen:
                continue
            seen.add(clean.lower())
            unique_queries.append({"query": clean, "engine": "google", "geo_location": "us"})
        if not unique_queries:
            return []

        results: list[dict[str, str]] = []
        try:
            for item in self.brightdata.search_engine_batch(unique_queries[:5]):
                results.extend(self._search_results(item))
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "GitHub Public Enrichment",
                "github_search_batch_failed",
                "BrightData GitHub search batch failed; retrying first query.",
                {"error": str(exc)},
            )
            try:
                results.extend(
                    self._search_results(
                        self.brightdata.search_engine(unique_queries[0]["query"], engine="google", geo_location="us")
                    )
                )
            except Exception as retry_exc:
                self.storage.add_event(
                    job_id,
                    "GitHub Public Enrichment",
                    "github_search_failed",
                    "BrightData GitHub search failed.",
                    {"error": str(retry_exc), "queries": unique_queries},
                )
                return []

        deduped = [result for result in self._dedupe_results(results) if self._is_github_url(result.get("url", ""))]
        self.storage.add_event(
            job_id,
            "GitHub Public Enrichment",
            "github_search",
            "Searched BrightData for public GitHub profile and repository metadata.",
            {"queries": unique_queries, "results": deduped[:10]},
        )
        return deduped

    def _hackathon_project_enrichment(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
    ) -> list[dict[str, Any]]:
        if request.max_hackathon_projects <= 0:
            return []
        results = self._hackathon_project_search(job_id, request)
        urls = [
            *getattr(request, "hackathon_project_urls", []),
            *[
                result.get("url", "")
                for result in results
                if self._is_hackathon_project_url(result.get("url", ""))
            ],
        ]
        urls = self._dedupe([url.split("?")[0].rstrip("/") for url in urls if url], request.max_hackathon_projects)

        projects: list[dict[str, Any]] = []
        for url in urls[: request.max_hackathon_projects]:
            try:
                markdown = self.brightdata.scrape_as_markdown(url)
                project = self._parse_hackathon_project_page(url, markdown)
                if not project:
                    continue

                github_url = str(project.get("github_url") or "")
                if github_url and self._is_github_repo_url(github_url):
                    try:
                        repo_markdown = self.brightdata.scrape_as_markdown(github_url)
                        repo = self._parse_github_repo_markdown(github_url, repo_markdown)
                        if repo:
                            repo["source"] = "hackathon_project_github"
                            repo["hackathon_project_id"] = project["id"]
                            project["github_repo"] = repo
                            project["github_project_id"] = repo["id"]
                    except Exception as repo_exc:
                        self.storage.add_event(
                            job_id,
                            "Hackathon Project Enrichment",
                            "repository_failed",
                            "Found a project repository, but GitHub repository scrape failed.",
                            {"project_url": url, "github_url": github_url, "error": str(repo_exc)},
                        )

                projects.append(project)
                self.storage.add_event(
                    job_id,
                    "Hackathon Project Enrichment",
                    "project_scraped",
                    "Scraped Devpost/lablab.ai hackathon project and extracted repo/video links.",
                    {
                        "url": url,
                        "title": project.get("title"),
                        "platform": project.get("platform"),
                        "github_url": project.get("github_url"),
                        "youtube_url": project.get("youtube_url"),
                        "score": project.get("score"),
                    },
                )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Hackathon Project Enrichment",
                    "project_failed",
                    "Hackathon project scrape failed.",
                    {"url": url, "error": str(exc)},
                )

        return self._dedupe_hackathon_projects(projects)

    def _hackathon_project_search(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
    ) -> list[dict[str, str]]:
        queries = [
            *getattr(request, "hackathon_search_terms", []),
            'site:devpost.com/software "Try it out" "github.com" AI',
            'site:devpost.com/software "Built With" "youtube" "AI"',
            'site:lablab.ai/ai-hackathons "Github" "Demo" "AI"',
            'site:lablab.ai/u/ "GitHub:" "Demo video:"',
        ]
        unique_queries = []
        seen = set()
        for query in queries:
            clean = str(query).strip()
            if not clean or clean.lower() in seen:
                continue
            seen.add(clean.lower())
            unique_queries.append({"query": clean, "engine": "google", "geo_location": "us"})
        if not unique_queries:
            return []

        results: list[dict[str, str]] = []
        try:
            for item in self.brightdata.search_engine_batch(unique_queries[:5]):
                results.extend(self._search_results(item))
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "Hackathon Project Enrichment",
                "project_search_batch_failed",
                "BrightData hackathon project search batch failed; retrying first query.",
                {"error": str(exc)},
            )
            try:
                results.extend(
                    self._search_results(
                        self.brightdata.search_engine(unique_queries[0]["query"], engine="google", geo_location="us")
                    )
                )
            except Exception as retry_exc:
                self.storage.add_event(
                    job_id,
                    "Hackathon Project Enrichment",
                    "project_search_failed",
                    "BrightData hackathon project search failed.",
                    {"error": str(retry_exc), "queries": unique_queries},
                )
                return []

        deduped = [result for result in self._dedupe_results(results) if self._is_hackathon_project_url(result.get("url", ""))]
        self.storage.add_event(
            job_id,
            "Hackathon Project Enrichment",
            "project_search",
            "Searched BrightData for Devpost and lablab.ai project pages with GitHub/video signals.",
            {"queries": unique_queries, "results": deduped[:10]},
        )
        return deduped

    def _event_source_enrichment(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
    ) -> list[dict[str, Any]]:
        urls = self._event_source_urls(request)
        results = self._event_source_search(job_id, request)
        for result in results:
            url = result.get("url", "")
            if self._is_event_source_url(url):
                urls.append(url)
        urls = self._dedupe([url.split("?")[0].rstrip("/") for url in urls if url], 10)

        parsed_sources: list[dict[str, Any]] = []
        for url in urls[:8]:
            try:
                markdown = self.brightdata.scrape_as_markdown(url)
                parsed = self._parse_event_source_page(url, markdown)
                if parsed:
                    parsed_sources.append(parsed)
                    self.storage.add_event(
                        job_id,
                        "Event Source Enrichment",
                        "source_scraped",
                        "Scraped and parsed event source.",
                        {
                            "url": url,
                            "title": parsed.get("title"),
                            "source_kind": parsed.get("source_kind"),
                            "organizers": len(parsed.get("organizer_people", []))
                            + len(parsed.get("organizer_organizations", [])),
                        },
                    )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Event Source Enrichment",
                    "source_failed",
                    "Event source scrape failed.",
                    {"url": url, "error": str(exc)},
                )

        return self._dedupe_event_sources(parsed_sources)

    def _event_source_urls(self, request: NetworkEcosystemRequest) -> list[str]:
        urls = [*DEFAULT_EVENT_SOURCE_URLS, *getattr(request, "event_source_urls", [])]
        return [url for url in urls if self._is_event_source_url(url)]

    def _event_source_search(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
    ) -> list[dict[str, str]]:
        year = datetime.now(timezone.utc).year
        next_year = year + 1
        location = str(getattr(request, "location", "") or "San Francisco").strip()
        queries = [
            f'site:lu.ma "AI" upcoming "Hosted By" "{location}"',
            f'site:luma.com "AI" upcoming "Hosted By" "{location}"',
            f'site:lu.ma "Join Waitlist" "AI" "{location}"',
            f'site:lu.ma "Registration" "AI" "{year}"',
            f'site:lu.ma "AI" "Hosted By" "{year}" OR "{next_year}"',
            'site:cerebralvalley.ai/e "Upcoming" "AI"',
            *getattr(request, "event_search_terms", []),
            f'site:lu.ma "Past Event" "AI" "{location}"',
            'site:cerebralvalley.ai/e "Past Event" "AI"',
        ]
        unique_queries = []
        seen = set()
        for query in queries:
            clean = str(query).strip()
            if not clean or clean.lower() in seen:
                continue
            seen.add(clean.lower())
            unique_queries.append({"query": clean, "engine": "google", "geo_location": "us"})
        if not unique_queries:
            return []

        results: list[dict[str, str]] = []
        searched_queries = unique_queries[:10]
        for index in range(0, len(searched_queries), 5):
            batch = searched_queries[index : index + 5]
            try:
                for item in self.brightdata.search_engine_batch(batch):
                    results.extend(self._search_results(item))
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Event Source Enrichment",
                    "source_search_batch_failed",
                    "BrightData event source search batch failed; retrying one query.",
                    {"error": str(exc), "queries": batch},
                )
                try:
                    results.extend(
                        self._search_results(
                            self.brightdata.search_engine(batch[0]["query"], engine="google", geo_location="us")
                        )
                    )
                except Exception as retry_exc:
                    self.storage.add_event(
                        job_id,
                        "Event Source Enrichment",
                        "source_search_failed",
                        "BrightData event source search failed.",
                        {"error": str(retry_exc), "queries": batch},
                    )
                    continue

        def event_search_rank(result: dict[str, str]) -> tuple[int, int]:
            text = f"{result.get('title', '')} {result.get('description', '')} {result.get('url', '')}".lower()
            if any(term in text for term in ["upcoming", "registration", "join waitlist", str(year), str(next_year)]):
                return (0, -len(text))
            if "past event" in text or "/past" in text:
                return (2, -len(text))
            return (1, -len(text))

        deduped = [
            result
            for result in sorted(self._dedupe_results(results), key=event_search_rank)
            if self._is_event_source_url(result.get("url", ""))
        ]
        self.storage.add_event(
            job_id,
            "Event Source Enrichment",
            "source_search",
            "Searched BrightData for event pages, prioritizing future/upcoming events while retaining some past event context.",
            {"queries": searched_queries, "results": deduped[:10]},
        )
        return deduped

    def _is_event_source_url(self, url: str) -> bool:
        parsed = urlparse(str(url or ""))
        host = parsed.netloc.lower().removeprefix("www.")
        if host not in EVENT_SOURCE_HOSTS:
            return False
        path = parsed.path.lower()
        if host == "cerebralvalley.ai":
            return path.startswith(("/u/", "/e/", "/events", "/about"))
        return not any(part in path for part in ["/signin", "/discover", "/pricing", "/help"])

    def _parse_event_source_page(self, url: str, markdown: str) -> dict[str, Any] | None:
        lines = self._event_lines(markdown)
        if not lines:
            return None
        platform = self._event_platform(url)
        source_kind = self._event_source_kind(url)
        title = self._event_title(lines, platform)
        if not title:
            return None

        presented_by = self._section_items(
            lines,
            "Presented by",
            ["Hosted By", "Registration", "About Event", "Location", "Contact the Host", "Report Event"],
            limit=5,
            item_kind="organization",
        )
        hosted_by = self._section_items(
            lines,
            "Hosted By",
            ["Contact the Host", "Report Event", "Registration", "About Event", "Location", title],
            limit=12,
            item_kind="person",
        )
        if source_kind in {"community", "calendar"} and title not in presented_by:
            presented_by = [title, *presented_by]

        description = self._section_text(lines, "About Event", ["Location", "Presented by", "Hosted By", "Contact the Host", "Report Event"], limit=1100)
        if not description and source_kind in {"community", "calendar"}:
            description = self._section_text(lines, "About", ["Messages", "Chat", "Events", "Search"], limit=900)
        location = self._event_location(lines)
        temporal = self._event_temporal_context(lines)
        status = temporal.get("status") or self._first_present(lines, ["Past Event", "Event Full", "Registration", "Request to Join", "Join Waitlist"])
        organizer_people = [name for name in hosted_by if self._looks_like_event_person(name)]
        organizer_orgs = [name for name in presented_by if self._clean_org_name(name)]
        if source_kind == "community" and title not in organizer_orgs:
            organizer_orgs.insert(0, title)
        event_type = self._event_type(title, description)
        score = self._event_source_score(title, description, organizer_people, organizer_orgs, source_kind, str(temporal.get("temporal_status") or "unknown"))

        return {
            "id": self._id("source_event", url, title),
            "title": title,
            "source_url": url,
            "platform": platform,
            "source_kind": source_kind,
            "event_type": event_type,
            "status": status,
            "temporal_status": temporal.get("temporal_status", "unknown"),
            "date_text": temporal.get("date_text", ""),
            "starts_at": temporal.get("starts_at"),
            "location": location,
            "presented_by": organizer_orgs[:8],
            "hosted_by": organizer_people[:12],
            "organizer_people": organizer_people[:12],
            "organizer_organizations": organizer_orgs[:8],
            "summary": description[:700],
            "themes": self._event_themes(f"{title} {description}"),
            "score": score,
            "evidence": [item for item in [description[:260], location, ", ".join(organizer_people[:4])] if item],
        }

    def _is_hackathon_project_url(self, url: str) -> bool:
        try:
            parsed = urlparse(str(url or ""))
        except ValueError:
            return False
        host = parsed.netloc.lower().removeprefix("www.")
        if host not in HACKATHON_PROJECT_HOSTS:
            return False
        parts = [part for part in parsed.path.split("/") if part]
        if host == "devpost.com":
            return len(parts) == 2 and parts[0] == "software" and parts[1] not in {"built-with"}
        if host == "lablab.ai":
            return (
                (len(parts) >= 4 and parts[0] == "ai-hackathons")
                or (len(parts) >= 2 and parts[0] in {"u", "apps"})
            )
        return False

    def _is_hackathon_listing_url(self, url: str) -> bool:
        try:
            parsed = urlparse(str(url or ""))
        except ValueError:
            return False
        host = parsed.netloc.lower().removeprefix("www.")
        parts = [part for part in parsed.path.split("/") if part]
        if host == "devpost.com":
            return bool(parts) and parts[0] == "hackathons"
        if host == "lablab.ai":
            return (
                (bool(parts) and parts[0] == "ai-hackathons" and len(parts) <= 3)
                or (len(parts) == 1 and parts[0] in {"apps", "event"})
            )
        return False

    def _hackathon_project_urls_from_listing(self, listing_url: str, markdown: str) -> list[str]:
        urls = []
        for _label, url in self._markdown_links(markdown, listing_url):
            if self._is_hackathon_project_url(url):
                urls.append(url)
        urls.extend(re.findall(r"https?://devpost\.com/software/[A-Za-z0-9_-]+", markdown))
        urls.extend(re.findall(r"https?://lablab\.ai/(?:apps|ai-hackathons/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)[^\s)\"\\]*", markdown))
        return self._dedupe([url.split("?")[0].rstrip("/") for url in urls if self._is_hackathon_project_url(url)], 30)

    def _parse_hackathon_project_page(self, url: str, markdown: str) -> dict[str, Any] | None:
        parsed = urlparse(url)
        host = parsed.netloc.lower().removeprefix("www.")
        lines = [self._clean_line(line) for line in markdown.splitlines()]
        lines = [line for line in lines if line]
        if host == "devpost.com":
            return self._parse_devpost_project(url, markdown, lines)
        if host == "lablab.ai":
            return self._parse_lablab_project(url, markdown, lines)
        return None

    def _parse_devpost_project(self, url: str, markdown: str, lines: list[str]) -> dict[str, Any] | None:
        title = self._devpost_title(markdown, lines)
        if not title:
            return None
        tagline = self._line_after(lines, title, blocked={"Like 1", "Comment", "Story", "Updates"})
        summary = self._hackathon_summary(lines, title, ["Built With", "Try it out", "Submitted to", "Created by"])
        github_url = self._first_url(self._github_urls_from_text(markdown))
        youtube_url = self._first_url(self._youtube_urls_from_text(markdown))
        live_url = self._first_url(self._hackathon_live_urls(markdown, url))
        makers = self._devpost_makers(markdown)
        hackathon = self._line_after_label(lines, "Submitted to")
        tech_tags = self._devpost_tech_tags(markdown, lines)
        project = {
            "id": self._id("hackathon_project", url, title),
            "title": title,
            "platform": "Devpost",
            "source_kind": "hackathon_project",
            "source_url": url,
            "summary": summary,
            "tagline": tagline,
            "hackathon": hackathon,
            "team_name": "",
            "makers": makers,
            "github_url": github_url,
            "youtube_url": youtube_url,
            "demo_url": youtube_url or live_url,
            "live_url": live_url,
            "tech_tags": tech_tags,
            "themes": self._hackathon_themes(f"{title} {tagline} {summary} {' '.join(tech_tags)}"),
            "score": 0,
        }
        project["score"] = self._hackathon_project_score(project)
        project["evidence"] = self._hackathon_project_evidence(project)
        return project

    def _parse_lablab_project(self, url: str, markdown: str, lines: list[str]) -> dict[str, Any] | None:
        title = self._lablab_project_title(url, markdown, lines)
        if not title:
            return None
        team_name = self._regex_value(markdown, r"Created by team \[([^\]]+)\]")
        created_at = self._regex_value(markdown, r"Created by team \[[^\]]+\]\([^)]+\) on ([A-Za-z]{3,9}\s+\d{1,2},\s+\d{4})")
        summary = self._hackathon_summary(lines, title, ["Category tags:", "Explore more applications", "Upcoming AI Hackathons"])
        github_url = self._first_url(self._github_urls_from_text(markdown))
        youtube_url = self._first_url(self._youtube_urls_from_text(markdown))
        live_url = self._first_url(self._hackathon_live_urls(markdown, url))
        makers = self._lablab_makers(markdown)
        hackathon = self._lablab_hackathon(url, markdown, lines, title)
        tech_tags = self._lablab_tags(markdown)
        project = {
            "id": self._id("hackathon_project", url, title),
            "title": title,
            "platform": "lablab.ai",
            "source_kind": "hackathon_project",
            "source_url": url,
            "summary": summary,
            "tagline": "",
            "hackathon": hackathon,
            "team_name": team_name,
            "makers": makers,
            "created_at_label": created_at,
            "github_url": github_url,
            "youtube_url": youtube_url,
            "demo_url": youtube_url or live_url,
            "live_url": live_url,
            "tech_tags": tech_tags,
            "themes": self._hackathon_themes(f"{title} {summary} {' '.join(tech_tags)}"),
            "score": 0,
        }
        project["score"] = self._hackathon_project_score(project)
        project["evidence"] = self._hackathon_project_evidence(project)
        return project

    def _devpost_title(self, markdown: str, lines: list[str]) -> str:
        match = re.search(r"```\s*([^|`]+?)\s*\|\s*Devpost", markdown)
        if match:
            return self._clean_line(match.group(1))
        for index, line in enumerate(lines[:160]):
            if line == "Devpost" or "Devpost" in line or line in {"Hackathons", "Projects", "Story", "Updates"}:
                continue
            if 2 <= len(line) <= 90 and index + 1 < len(lines) and "Like" in lines[index + 1]:
                return line
        return ""

    def _lablab_project_title(self, url: str, markdown: str, lines: list[str]) -> str:
        match = re.search(r"AI app:\s+(.+?)\s+for\s+[^\n]+", markdown)
        if match:
            return self._clean_line(match.group(1))
        for index, line in enumerate(lines[:220]):
            if line.startswith("Created by team") and index > 0:
                return lines[index - 1]
        for index, line in enumerate(lines[:220]):
            if "Latest Submissions" in line and index + 1 < len(lines):
                for candidate in lines[index + 1 : index + 8]:
                    if 2 <= len(candidate) <= 100 and not candidate.startswith("@"):
                        return candidate
        parts = [part for part in urlparse(url).path.split("/") if part]
        return parts[-1].replace("-", " ").title() if parts else ""

    def _hackathon_summary(self, lines: list[str], title: str, end_labels: list[str]) -> str:
        start = 0
        for index, line in enumerate(lines):
            if line == title:
                start = index + 1
                break
        end = len(lines)
        lowered_end = {label.lower() for label in end_labels}
        for index in range(start, len(lines)):
            if lines[index].lower() in lowered_end:
                end = index
                break
        blocked = {
            "Like 1",
            "Comment",
            "Story",
            "Updates",
            "Built With",
            "Try it out",
            "Submitted to",
            "Created by",
            "Category tags:",
        }
        chunks = []
        for line in lines[start:end]:
            if line in blocked or line.startswith(("Code Tube – screenshot", "Home", "App Discovery")):
                continue
            if 12 <= len(line) <= 700:
                chunks.append(line)
            if len(" ".join(chunks)) >= 1100:
                break
        return " ".join(chunks)[:1200]

    def _github_urls_from_text(self, text: str) -> list[str]:
        urls = re.findall(r"https?://github\.com/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?", text)
        return self._dedupe([self._canonical_github_repo_url(url) if self._is_github_repo_url(url) else url.rstrip("/") for url in urls], 12)

    def _youtube_urls_from_text(self, text: str) -> list[str]:
        urls = re.findall(
            r"https?://(?:www\.)?(?:youtube\.com/watch\?v=[^\s)\"\\]+|youtu\.be/[^\s)\"\\]+|youtube\.com/embed/[^\s)\"\\]+)",
            text,
            flags=re.IGNORECASE,
        )
        return self._dedupe([url.rstrip(".,;]>") for url in urls], 8)

    def _hackathon_live_urls(self, markdown: str, page_url: str) -> list[str]:
        page_host = urlparse(page_url).netloc.lower().removeprefix("www.")
        blocked_hosts = {"github.com", "youtube.com", "youtu.be", page_host, "devpost.com", "lablab.ai"}
        urls = []
        for _label, url in re.findall(r"\[([^\]]{2,100})\]\((https?://[^)\" ]+)", markdown):
            host = urlparse(url).netloc.lower().removeprefix("www.")
            if host in blocked_hosts or "cloudfront.net" in host or "storage.googleapis.com" in host:
                continue
            if any(term in host for term in ["linkedin.com", "twitter.com", "x.com", "instagram.com", "discord"]):
                continue
            urls.append(url.split("?")[0].rstrip("/"))
        return self._dedupe(urls, 8)

    def _first_url(self, urls: list[str]) -> str:
        return urls[0] if urls else ""

    def _line_after(self, lines: list[str], value: str, *, blocked: set[str] | None = None) -> str:
        blocked = blocked or set()
        for index, line in enumerate(lines):
            if line == value:
                for candidate in lines[index + 1 : index + 8]:
                    if candidate not in blocked and 2 <= len(candidate) <= 220:
                        return candidate.strip("“”\"")
        return ""

    def _line_after_label(self, lines: list[str], label: str) -> str:
        for index, line in enumerate(lines):
            if line == label:
                for candidate in lines[index + 1 : index + 8]:
                    if 2 <= len(candidate) <= 120 and candidate.lower() not in {"image"}:
                        return candidate
        return ""

    def _devpost_makers(self, markdown: str) -> list[dict[str, str]]:
        makers = []
        for name, url in re.findall(r"\[([^\]]{2,80})\]\((https://devpost\.com/[A-Za-z0-9_-]+)\)", markdown):
            clean = self._clean_line(name)
            if clean.lower() in {"devpost", "hackathons", "projects"}:
                continue
            makers.append({"name": clean, "url": url, "source": "devpost_creator"})
        return self._dedupe_named(makers)[:8]

    def _lablab_makers(self, markdown: str) -> list[dict[str, str]]:
        makers = []
        for name, path in re.findall(r"\[([^\]]{2,80})\]\(/u/(@?[A-Za-z0-9_.-]+)\)", markdown):
            clean = self._clean_line(name)
            if clean and "profile image" not in clean.lower():
                makers.append({"name": clean, "url": f"https://lablab.ai/u/{path}", "source": "lablab_profile"})
        return self._dedupe_named(makers)[:8]

    def _devpost_tech_tags(self, markdown: str, lines: list[str]) -> list[str]:
        tags = [self._clean_line(label) for label in re.findall(r"\[([^\]]{2,60})\]\(https://devpost\.com/software/built-with/[^)]+\)", markdown)]
        if tags:
            return self._dedupe(tags, 20)
        if "Built With" not in lines:
            return []
        start = lines.index("Built With") + 1
        end = lines.index("Try it out") if "Try it out" in lines[start:] else min(len(lines), start + 30)
        return self._dedupe([line for line in lines[start:end] if 2 <= len(line) <= 40], 20)

    def _lablab_tags(self, markdown: str) -> list[str]:
        tags = [self._clean_line(label).strip(",") for label in re.findall(r"\[([^\]]{2,60})\]\(/(?:apps/topic|tech)/[^)]+\)", markdown)]
        return self._dedupe([tag for tag in tags if tag.lower() not in {"github", "demo", "presentation"}], 20)

    def _lablab_hackathon(self, url: str, markdown: str, lines: list[str], title: str) -> str:
        match = re.search(rf"AI app:\s+{re.escape(title)}\s+for\s+([^\n]+)", markdown)
        if match:
            return self._clean_line(match.group(1))
        link_match = re.search(r"\[Hackathon link\]\(https://lablab\.ai/ai-hackathons/([^)]+)\)", markdown)
        if link_match:
            return link_match.group(1).replace("-", " ").title()
        parts = [part for part in urlparse(url).path.split("/") if part]
        if len(parts) >= 2 and parts[0] == "ai-hackathons":
            return parts[1].replace("-", " ").title()
        return self._line_after_label(lines, "Hackathon link")

    def _hackathon_themes(self, text: str) -> list[str]:
        lowered = text.lower()
        themes = []
        for label, terms in {
            "AI agents": ["agent", "autonomous", "workflow", "llm"],
            "developer tools": ["developer", "github", "code", "api", "octokit"],
            "security": ["security", "threat", "soc", "monitoring", "cve"],
            "education": ["learn", "course", "student", "tutorial"],
            "finance/commerce": ["payment", "usdc", "market", "wallet", "transaction"],
            "data intelligence": ["bright data", "scrape", "search", "intelligence", "signals"],
            "local/open-source AI": ["local", "open source", "rocm", "model"],
        }.items():
            if any(term in lowered for term in terms):
                themes.append(label)
        return themes[:7]

    def _hackathon_project_score(self, project: dict[str, Any]) -> int:
        score = 48
        score += 18 if project.get("github_url") else 0
        score += 14 if project.get("youtube_url") else 0
        score += 7 if project.get("live_url") else 0
        score += min(10, len(project.get("makers", [])) * 3)
        score += min(12, len(project.get("tech_tags", [])) * 2)
        score += min(10, len(project.get("themes", [])) * 2)
        score += 6 if project.get("team_name") else 0
        return min(100, score)

    def _hackathon_project_evidence(self, project: dict[str, Any]) -> list[str]:
        evidence = []
        if project.get("summary"):
            evidence.append(str(project["summary"])[:280])
        if project.get("github_url"):
            evidence.append(f"Repository: {project['github_url']}")
        if project.get("youtube_url"):
            evidence.append(f"Demo video: {project['youtube_url']}")
        if project.get("hackathon"):
            evidence.append(f"Hackathon: {project['hackathon']}")
        if project.get("tech_tags"):
            evidence.append(f"Built with: {', '.join(project.get('tech_tags', [])[:8])}")
        return evidence

    def _empty_github_result(self, request: NetworkEcosystemRequest) -> dict[str, Any]:
        username = request.github_username or self._github_username_from_url(request.github_url or "")
        return {
            "profile_url": request.github_url or (f"https://github.com/{username}" if username else ""),
            "username": username,
            "display_name": "",
            "bio": "",
            "location": request.location,
            "followers": "",
            "following": "",
            "repositories_count": "",
            "stars_count": "",
            "organizations": [],
            "links": [],
            "repositories": [],
            "raw_excerpt": "",
            "public_search_results": [],
        }

    def _github_urls(self, request: NetworkEcosystemRequest, linkedin: dict[str, Any]) -> list[str]:
        urls = [
            request.github_url or "",
            *getattr(request, "github_urls", []),
        ]
        username = str(request.github_username or "").strip().lstrip("@")
        if username:
            urls.append(f"https://github.com/{username}")
        profile_query = str(request.profile_query or "").strip().lstrip("@")
        if self._looks_like_github_username(profile_query):
            urls.append(f"https://github.com/{profile_query}")
        blob = self._blob(linkedin)
        urls.extend(re.findall(r"https?://github\.com/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?", blob))
        return self._dedupe([url.split("?")[0].rstrip("/") for url in urls if self._is_github_url(url)], 20)

    def _is_github_url(self, url: str) -> bool:
        parsed = urlparse(str(url or ""))
        return parsed.netloc.lower().removeprefix("www.") in GITHUB_HOSTS

    def _is_github_profile_url(self, url: str) -> bool:
        if not self._is_github_url(url):
            return False
        parts = [part for part in urlparse(url).path.split("/") if part]
        blocked = {"features", "topics", "trending", "marketplace", "login", "signup", "orgs", "collections"}
        return len(parts) == 1 and parts[0].lower() not in blocked

    def _is_github_repo_url(self, url: str) -> bool:
        if not self._is_github_url(url):
            return False
        parts = [part for part in urlparse(url).path.split("/") if part]
        blocked_owner = {
            "features",
            "topics",
            "trending",
            "marketplace",
            "login",
            "signup",
            "orgs",
            "collections",
            "user-attachments",
            "users",
            "apps",
            "settings",
        }
        blocked_second = {"followers", "following", "repositories", "stars", "projects", "packages", "achievements"}
        return len(parts) >= 2 and parts[0].lower() not in blocked_owner and parts[1].lower() not in blocked_second

    def _canonical_github_repo_url(self, url: str) -> str:
        parsed = urlparse(str(url or ""))
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) < 2:
            return str(url or "").split("?")[0].rstrip("/")
        return f"https://github.com/{parts[0]}/{parts[1]}"

    def _github_username_from_url(self, url: str) -> str:
        parsed = urlparse(str(url or ""))
        if parsed.netloc.lower().removeprefix("www.") not in GITHUB_HOSTS:
            return ""
        parts = [part for part in parsed.path.split("/") if part]
        return parts[0] if parts else ""

    def _looks_like_github_username(self, value: str) -> bool:
        return bool(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", value or ""))

    def _best_github_profile(self, results: list[dict[str, str]]) -> str:
        for result in results:
            url = result.get("url", "").split("?")[0].rstrip("/")
            if self._is_github_profile_url(url):
                return url
        for result in results:
            url = result.get("url", "").split("?")[0].rstrip("/")
            if self._is_github_repo_url(url):
                return f"https://github.com/{self._github_username_from_url(url)}"
        return ""

    def _github_repo_urls(self, markdown: str, profile_url: str) -> list[str]:
        urls = []
        for _label, path in re.findall(r"\[([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\]\(/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\)", markdown):
            urls.append(f"https://github.com/{path}")
        for url in re.findall(r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", markdown):
            urls.append(url)
        profile_owner = self._github_username_from_url(profile_url)
        if profile_owner:
            for repo_name in re.findall(rf"\[({re.escape(profile_owner)}/[A-Za-z0-9_.-]+)\]\(/({re.escape(profile_owner)}/[A-Za-z0-9_.-]+)\)", markdown):
                urls.append(f"https://github.com/{repo_name[1]}")
        return self._dedupe([self._canonical_github_repo_url(url) for url in urls if self._is_github_repo_url(url)], 30)

    def _parse_github_profile_markdown(
        self,
        profile_url: str,
        markdown: str,
        search_results: list[dict[str, str]],
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
    ) -> dict[str, Any]:
        lines = [self._clean_line(line) for line in markdown.splitlines()]
        lines = [line for line in lines if line]
        first_line = lines[0] if lines else ""
        username = self._github_username_from_url(profile_url) or request.github_username or ""
        title_match = re.search(r"^([A-Za-z0-9-]+)\s+\(([^)]+)\)\s+·\s+GitHub", first_line)
        if title_match:
            username = username or title_match.group(1)
            display_name = title_match.group(2).strip()
        else:
            display_name = str(linkedin.get("display_name") or request.profile_query or username)
        if username:
            for line in lines[:120]:
                match = re.search(rf"(.+?)\s+{re.escape(username)}$", line)
                if match and 1 <= len(match.group(1).split()) <= 5:
                    display_name = match.group(1).strip()
                    break

        bio = self._github_bio(lines, display_name, username)
        organizations = self._github_organizations(markdown, username)
        links = self._github_links(markdown)
        repositories = self._github_repositories_from_markdown(markdown, profile_url)
        first_result = search_results[0] if search_results else {}
        return {
            "profile_url": profile_url,
            "username": username,
            "display_name": display_name,
            "bio": bio or first_result.get("description", ""),
            "location": self._github_location(lines) or linkedin.get("location") or request.location,
            "followers": self._regex_value(markdown, r"(\d+[KkMm]?\+?)\s+followers"),
            "following": self._regex_value(markdown, r"(\d+[KkMm]?\+?)\s+following"),
            "repositories_count": self._regex_value(markdown, r"Repositories\s+(\d+[KkMm]?)"),
            "stars_count": self._regex_value(markdown, r"Stars\s+(\d+[KkMm]?)"),
            "organizations": organizations,
            "links": links,
            "repositories": repositories,
        }

    def _github_bio(self, lines: list[str], display_name: str, username: str) -> str:
        blocked = {display_name, username, f"@{username}", "Organizations", "Achievements", "Pinned Loading"}
        candidates = []
        for line in lines[:180]:
            lowered = line.lower()
            if line in blocked or "github" in lowered or "follow" == lowered or "followers" in lowered:
                continue
            if "repositories" in lowered or "stars" in lowered or "projects" in lowered:
                continue
            if 12 <= len(line) <= 260:
                candidates.append(line)
        return " ".join(candidates[:3])[:500]

    def _github_location(self, lines: list[str]) -> str:
        for line in lines[:220]:
            if self._looks_like_location(line) or line.lower() in {"brooklyn", "new york", "san francisco"}:
                return line
        return ""

    def _github_organizations(self, markdown: str, username: str) -> list[dict[str, str]]:
        orgs = []
        for label, path in re.findall(r"\[@?([A-Za-z0-9_.-]+)\]\(/([A-Za-z0-9_.-]+)\)", markdown):
            if label.lower() == username.lower():
                continue
            if "/" in path:
                continue
            orgs.append({"name": label, "url": f"https://github.com/{path}", "source": "github_profile"})
        for label, url in re.findall(r"\[@?([A-Za-z0-9_.-]+)\]\((https?://github\.com/[A-Za-z0-9_.-]+)\)", markdown):
            if label.lower() != username.lower():
                orgs.append({"name": label, "url": url.split("?")[0], "source": "github_profile"})
        return self._dedupe_named(orgs)[:12]

    def _github_links(self, markdown: str) -> list[dict[str, str]]:
        links = []
        for label, url in re.findall(r"\[([^\]]{2,80})\]\((https?://[^)]+)\)", markdown):
            if "github.com" in url:
                continue
            clean = self._clean_line(label)
            if clean:
                links.append({"label": clean, "url": url.split("?")[0]})
        return self._dedupe_named([{"name": item["label"], "url": item["url"]} for item in links])[:10]

    def _github_repositories_from_markdown(self, markdown: str, profile_url: str) -> list[dict[str, Any]]:
        repositories = []
        seen = set()
        for match in re.finditer(r"\[([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\]\(/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\)", markdown):
            full_name = match.group(2)
            if full_name.lower() in seen:
                continue
            seen.add(full_name.lower())
            url = f"https://github.com/{full_name}"
            chunk = markdown[match.end() : match.end() + 900]
            repositories.append(self._github_repo_from_chunk(url, full_name, chunk))
        return self._dedupe_github_repos(repositories)

    def _github_repo_from_chunk(self, url: str, full_name: str, chunk: str) -> dict[str, Any]:
        owner, name = full_name.split("/", 1)
        clean_lines = [self._clean_line(line) for line in chunk.splitlines()]
        clean_lines = [line for line in clean_lines if line]
        description = ""
        for line in clean_lines[:16]:
            lowered = line.lower()
            if (
                "public" in lowered
                or "private" in lowered
                or "/stargazers" in lowered
                or "/forks" in lowered
                or line == full_name
                or line in {"Python", "TypeScript", "JavaScript", "Rust", "Go"}
            ):
                continue
            if 8 <= len(line) <= 240:
                description = line
                break
        language = self._repo_language(chunk)
        repo = {
            "id": self._id("github_repo", full_name),
            "name": name,
            "full_name": full_name,
            "owner": owner,
            "url": url,
            "description": description,
            "language": language,
            "stars": self._github_metric(chunk, "stargazers"),
            "forks": self._github_metric(chunk, "forks"),
            "signals": self._github_signals(f"{full_name} {description} {chunk}"),
            "readme_excerpt": "",
            "source": "github_public",
        }
        repo["score"] = self._github_repo_score(repo)
        repo["evidence"] = self._github_repo_evidence(repo)
        return repo

    def _parse_github_repo_markdown(self, url: str, markdown: str) -> dict[str, Any] | None:
        parsed = urlparse(url)
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) < 2:
            return None
        owner, name = parts[:2]
        full_name = f"{owner}/{name}"
        lines = [self._clean_line(line) for line in markdown.splitlines()]
        lines = [line for line in lines if line]
        about = self._section_text(lines, "About", ["Resources", "Releases", "Packages", "Contributors", "Languages"], limit=500)
        description = about or self._github_repo_description(lines, full_name)
        readme_excerpt = self._github_readme_excerpt(lines)
        repo = {
            "id": self._id("github_repo", full_name),
            "name": name,
            "full_name": full_name,
            "owner": owner,
            "url": self._canonical_github_repo_url(url),
            "description": description,
            "language": self._repo_language(markdown),
            "stars": self._github_metric(markdown, "stargazers") or self._regex_value(markdown, r"(\d+[KkMm]?)\s+stars?"),
            "forks": self._github_metric(markdown, "forks") or self._regex_value(markdown, r"(\d+[KkMm]?)\s+forks?"),
            "watchers": self._github_metric(markdown, "watchers") or self._regex_value(markdown, r"(\d+[KkMm]?)\s+watching"),
            "topics": self._github_topics(markdown),
            "signals": self._github_signals(f"{full_name} {description} {readme_excerpt}"),
            "readme_excerpt": readme_excerpt,
            "source": "github_public",
        }
        repo["score"] = self._github_repo_score(repo)
        repo["evidence"] = self._github_repo_evidence(repo)
        return repo

    def _github_repo_description(self, lines: list[str], full_name: str) -> str:
        blocked = {"Code", "Issues", "Pull requests", "Actions", "Projects", "Security", "Insights", "Public"}
        for line in lines[:160]:
            if line in blocked or line == full_name or "github" in line.lower():
                continue
            if 12 <= len(line) <= 280 and not line.startswith(("@", "#")):
                return line
        return ""

    def _github_readme_excerpt(self, lines: list[str]) -> str:
        start = -1
        for index, line in enumerate(lines):
            if "readme" in line.lower():
                start = index + 1
                break
        if start < 0:
            return ""
        blocked = {"Footer", "License", "Code", "Issues", "Pull requests", "Actions", "Projects"}
        excerpt_lines = []
        for line in lines[start : start + 28]:
            if line in blocked:
                break
            if 3 <= len(line) <= 260:
                excerpt_lines.append(line)
        return " ".join(excerpt_lines)[:900]

    def _repo_language(self, text: str) -> str:
        for language in ["TypeScript", "Python", "JavaScript", "Rust", "Go", "C++", "C#", "Java", "Swift", "Kotlin", "Jupyter Notebook", "HTML", "CSS", "Shell"]:
            if re.search(rf"\b{re.escape(language)}\b", text, flags=re.IGNORECASE):
                return language
        return ""

    def _github_metric(self, text: str, metric: str) -> str:
        match = re.search(rf"\[?(\d+(?:\.\d+)?[KkMm]?)\]?\([^)]*/{metric}\)", text)
        if match:
            return match.group(1)
        match = re.search(rf"(\d+(?:\.\d+)?[KkMm]?)\s+{metric}", text, flags=re.IGNORECASE)
        return match.group(1) if match else ""

    def _github_topics(self, markdown: str) -> list[str]:
        candidates = re.findall(r"topic:([A-Za-z0-9_.-]+)", markdown, flags=re.IGNORECASE)
        candidates.extend(re.findall(r"/topics/([A-Za-z0-9_.-]+)", markdown, flags=re.IGNORECASE))
        return self._dedupe(candidates, 10)

    def _github_signals(self, text: str) -> list[str]:
        lowered = text.lower()
        signals = []
        for label, terms in {
            "AI/agentic systems": ["agent", "llm", "openai", "langchain", "automation"],
            "developer tooling": ["developer", "sdk", "api", "tool", "workflow"],
            "hardware/CAD": ["cad", "robot", "hardware", "manufacturing", "3d"],
            "science/research": ["science", "research", "biology", "lab", "experiment"],
            "supply chain": ["supply chain", "procurement", "logistics", "inventory"],
            "open source proof": ["open source", "license", "readme", "fork", "star"],
            "hackathon velocity": ["hackathon", "demo", "prototype", "mvp"],
        }.items():
            if any(term in lowered for term in terms):
                signals.append(label)
        return signals[:7]

    def _github_repo_score(self, repo: dict[str, Any]) -> int:
        score = 45
        score += min(18, self._metric_number(str(repo.get("stars", ""))) // 3)
        score += min(12, self._metric_number(str(repo.get("forks", ""))) * 2)
        score += 7 if repo.get("language") else 0
        score += 8 if repo.get("description") else 0
        score += 8 if repo.get("readme_excerpt") else 0
        score += min(14, len(repo.get("signals", [])) * 4)
        return min(100, score)

    def _github_repo_evidence(self, repo: dict[str, Any]) -> list[str]:
        evidence = []
        if repo.get("description"):
            evidence.append(str(repo["description"])[:240])
        metrics = ", ".join(
            item
            for item in [
                f"{repo.get('stars')} stars" if repo.get("stars") else "",
                f"{repo.get('forks')} forks" if repo.get("forks") else "",
                str(repo.get("language") or ""),
            ]
            if item
        )
        if metrics:
            evidence.append(metrics)
        if repo.get("signals"):
            evidence.append(f"Signals: {', '.join(repo.get('signals', [])[:5])}")
        if repo.get("readme_excerpt"):
            evidence.append(str(repo["readme_excerpt"])[:260])
        return evidence

    def _metric_number(self, value: str) -> int:
        clean = str(value or "").strip().lower().replace(",", "")
        match = re.search(r"(\d+(?:\.\d+)?)([km]?)", clean)
        if not match:
            return 0
        number = float(match.group(1))
        suffix = match.group(2)
        if suffix == "k":
            number *= 1000
        if suffix == "m":
            number *= 1000000
        return int(number)

    def _dedupe_github_repos(self, values: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_repo: dict[str, dict[str, Any]] = {}
        for value in values:
            if not isinstance(value, dict):
                continue
            full_name = str(value.get("full_name") or "").lower()
            if not full_name:
                continue
            current = by_repo.get(full_name)
            if not current or int(value.get("score", 0)) > int(current.get("score", 0)):
                by_repo[full_name] = value
        return sorted(by_repo.values(), key=lambda item: int(item.get("score", 0)), reverse=True)

    def _dedupe_hackathon_projects(self, values: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = set()
        result = []
        for value in sorted(values, key=lambda item: int(item.get("score", 0)), reverse=True):
            key = str(value.get("source_url") or value.get("title") or "").split("?")[0].rstrip("/").lower()
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(value)
        return result

    def _empty_linkedin_result(self, request: NetworkEcosystemRequest) -> dict[str, Any]:
        return {
            "profile_url": request.linkedin_url or "",
            "display_name": request.profile_query,
            "headline": "",
            "current_company": "",
            "location": request.location,
            "followers": "",
            "connections": "",
            "about": "",
            "activity": [],
            "mentioned_people": [],
            "mentioned_organizations": [],
            "hashtags": [],
            "similar_profiles": [],
            "raw_excerpt": "",
        }

    def _profile_url_from_request(self, request: NetworkEcosystemRequest) -> str:
        candidate = (request.linkedin_url or request.profile_query or "").strip()
        if "linkedin.com/in/" in candidate:
            return candidate if candidate.startswith("http") else f"https://{candidate}"
        return ""

    def _linkedin_slug(self, value: str | None) -> str:
        candidate = str(value or "").strip()
        if not candidate:
            return ""
        if "linkedin.com/in/" in candidate:
            parsed = urlparse(candidate if candidate.startswith("http") else f"https://{candidate}")
            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) >= 2 and parts[0] == "in":
                return parts[1]
        return candidate.strip("/").split("/")[-1] if "/" in candidate else candidate

    def _is_linkedin_profile_url(self, url: str) -> bool:
        parsed = urlparse(str(url or ""))
        host = parsed.netloc.lower().removeprefix("www.")
        parts = [part for part in parsed.path.split("/") if part]
        return host == "linkedin.com" and len(parts) >= 2 and parts[0].lower() == "in"

    def _canonical_linkedin_profile_url(self, url: str) -> str:
        if not self._is_linkedin_profile_url(url):
            return ""
        parsed = urlparse(str(url or ""))
        parts = [part for part in parsed.path.split("/") if part]
        return f"https://www.linkedin.com/in/{parts[1]}"

    def _canonical_github_profile_url(self, url: str) -> str:
        if self._is_github_profile_url(url):
            parsed = urlparse(str(url or ""))
            parts = [part for part in parsed.path.split("/") if part]
            return f"https://github.com/{parts[0]}"
        if self._is_github_repo_url(url):
            parsed = urlparse(str(url or ""))
            parts = [part for part in parsed.path.split("/") if part]
            return f"https://github.com/{parts[0]}"
        return ""

    def _person_lookup_key(self, value: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()

    def _search_results(self, payload: dict[str, Any]) -> list[dict[str, str]]:
        if isinstance(payload, dict) and isinstance(payload.get("result"), dict):
            payload = payload["result"]
        results = []
        items = []
        if isinstance(payload, dict):
            items = payload.get("organic") or payload.get("results") or []
        if isinstance(payload, list):
            items = payload
        for item in items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("link") or item.get("url") or "").strip()
            title = str(item.get("title") or "").strip()
            if not url or not title:
                continue
            results.append(
                {
                    "url": url,
                    "title": title,
                    "description": str(item.get("description") or item.get("snippet") or "").strip(),
                }
            )
        return results

    def _best_linkedin_profile(self, results: list[dict[str, str]]) -> str:
        for result in results:
            url = result.get("url", "")
            if "linkedin.com/in/" in url and not any(part in url for part in ["/posts/", "/recent-activity/"]):
                return url
        return ""

    def _parse_linkedin_markdown(
        self,
        markdown: str,
        profile_url: str,
        search_results: list[dict[str, str]],
    ) -> dict[str, Any]:
        lines = [self._clean_line(line) for line in markdown.splitlines()]
        lines = [line for line in lines if line]
        first_result = search_results[0] if search_results else {}
        display_name = self._first_profile_name(lines) or self._name_from_title(first_result.get("title", "")) or "Unknown person"
        headline = self._headline_from_title(lines[0] if lines else first_result.get("title", ""), display_name)
        current_company = self._current_company(markdown)
        location = self._first_match(lines, [r".*Metropolitan Area$", r".*,\s*[A-Z]{2}$", r".* Area$"])
        followers = self._regex_value(markdown, r"(\d+[Kk]?\+?)\s+followers")
        connections = self._regex_value(markdown, r"(\d+\+?|500\+)\s+connections")
        about = self._section_text(lines, "About", ["Activity", "Experience", "Education"], limit=900)
        posts = self._activity_posts(markdown, display_name)
        mentioned_people = self._linked_people(markdown, display_name)
        mentioned_orgs = self._linked_organizations(markdown)
        hashtags = self._hashtags(markdown)
        similar_profiles = self._similar_profiles(lines)

        return {
            "profile_url": profile_url,
            "display_name": display_name,
            "headline": headline,
            "current_company": current_company,
            "location": location,
            "followers": followers,
            "connections": connections,
            "about": about,
            "activity": posts,
            "mentioned_people": mentioned_people,
            "mentioned_organizations": mentioned_orgs,
            "hashtags": hashtags,
            "similar_profiles": similar_profiles,
        }

    def _apply_search_profile_fallback(
        self,
        parsed: dict[str, Any],
        search_results: list[dict[str, str]],
        request: NetworkEcosystemRequest,
    ) -> dict[str, Any]:
        best = self._best_profile_result(search_results)
        if not best:
            if self._invalid_profile_name(str(parsed.get("display_name") or "")):
                parsed["display_name"] = request.profile_query
            return parsed

        title = best.get("title", "")
        description = re.sub(r"\s*Read more\s*$", "", best.get("description", ""), flags=re.IGNORECASE).strip()
        if not parsed.get("profile_url"):
            parsed["profile_url"] = best.get("url", "")
        if self._invalid_profile_name(str(parsed.get("display_name") or "")):
            parsed["display_name"] = self._name_from_title(title) or request.profile_query
        if not parsed.get("headline") or "skip to main content" in str(parsed.get("headline")).lower():
            parsed["headline"] = self._headline_from_title(title, str(parsed.get("display_name") or ""))
        if not parsed.get("about"):
            parsed["about"] = description
        if not parsed.get("followers"):
            parsed["followers"] = self._regex_value(description, r"(\d+[Kk]?\+?)\s+followers")
        if not parsed.get("connections"):
            parsed["connections"] = self._regex_value(description, r"(\d+\+?|500\+)\s+connections")
        snippet_location = self._location_from_snippet(description)
        if snippet_location:
            parsed["location"] = snippet_location
        elif request.location and (
            not parsed.get("location")
            or str(parsed.get("location")).lower() in {"greater seattle area", "ciudad del este"}
        ):
            parsed["location"] = request.location
        if not parsed.get("current_company"):
            parsed["current_company"] = self._company_from_snippet(description, parsed.get("location", ""))
        parsed["public_search_results"] = search_results[:10]
        return parsed

    def _parse_connections_csv(self, csv_text: str | None, limit: int) -> list[dict[str, Any]]:
        if not csv_text:
            return []
        cleaned = csv_text.strip().lstrip("\ufeff")
        if not cleaned:
            return []
        reader = csv.DictReader(io.StringIO(cleaned))
        rows = []
        for row in reader:
            name = self._coalesce(row, ["Name", "Full Name"])
            if not name:
                first = self._coalesce(row, ["First Name", "First"])
                last = self._coalesce(row, ["Last Name", "Last"])
                name = f"{first} {last}".strip()
            if not name:
                continue
            rows.append(
                {
                    "id": self._id("person", name),
                    "name": name,
                    "role": self._coalesce(row, ["Position", "Title", "Job Title", "Headline"]),
                    "organization": self._coalesce(row, ["Company", "Organization", "Current Company"]),
                    "linkedin_url": self._coalesce(row, ["URL", "Profile URL", "LinkedIn URL"]),
                    "connected_on": self._coalesce(row, ["Connected On"]),
                    "source": "linkedin_connection_csv",
                }
            )
            if len(rows) >= limit:
                break
        return rows

    def _synthesize(
        self,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        hackathon_projects: list[dict[str, Any]],
        connections: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
        memory: dict[str, Any] | None = None,
        memory_expansion: dict[str, list[str]] | None = None,
        branch_enrichment: dict[str, Any] | None = None,
        site_traversal: dict[str, Any] | None = None,
        hackathon_discovery: dict[str, Any] | None = None,
        people_profile_discovery: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        memory_data = (memory or {}).get("data", {}) if isinstance(memory, dict) else {}
        branch_enrichment = branch_enrichment or {}
        site_traversal = site_traversal or {}
        hackathon_discovery = hackathon_discovery or {}
        people_profile_discovery = people_profile_discovery or {}
        fresh_event_ids = {event.get("id") for event in event_sources if isinstance(event, dict)}
        event_sources = self._merge_event_sources_with_memory(event_sources, memory_data)
        fresh_hackathon_ids = {project.get("id") for project in hackathon_projects if isinstance(project, dict)}
        hackathon_projects = self._merge_hackathon_projects_with_memory(hackathon_projects, memory_data)
        github_projects = self._dedupe_github_repos(
            [
                *github.get("repositories", []),
                *[
                    project.get("github_repo")
                    for project in hackathon_projects
                    if isinstance(project.get("github_repo"), dict)
                ],
            ]
        )
        fresh_github_ids = {project.get("id") for project in github_projects if isinstance(project, dict)}
        github_projects = self._merge_github_projects_with_memory(github_projects, memory_data)
        github = {**github, "repositories": github_projects}
        people = self._people(linkedin, github, hackathon_projects, connections, event_sources)
        fresh_person_ids = {person.get("id") for person in people if isinstance(person, dict)}
        people = self._merge_people_with_memory(people, memory_data)
        people = self._merge_people_profile_discovery(people, people_profile_discovery)
        organizations = self._organizations(linkedin, github, hackathon_projects, connections, event_sources)
        fresh_org_ids = {org.get("id") for org in organizations if isinstance(org, dict)}
        organizations = self._merge_organizations_with_memory(organizations, memory_data)
        clusters = self._network_clusters(request, linkedin, github, people, organizations, event_sources, github_projects, hackathon_projects)
        warm_paths = self._warm_paths(linkedin, people, organizations, clusters)
        event_concepts = self._event_concepts(request, linkedin, github_projects, hackathon_projects, clusters, people, organizations, warm_paths, event_sources)
        sponsor_hypotheses = self._sponsor_hypotheses(linkedin, clusters, event_concepts, organizations, warm_paths)
        action_plays = self._action_plays(
            linkedin,
            github,
            github_projects,
            hackathon_projects,
            clusters,
            people,
            organizations,
            event_sources,
            event_concepts,
            sponsor_hypotheses,
            warm_paths,
        )
        graph = self._graph(linkedin, github_projects, hackathon_projects, people, organizations, clusters, event_concepts, sponsor_hypotheses, warm_paths, event_sources)
        feedback_memory = self._feedback_memory_signals()
        memory_report = self._memory_report(
            memory or {},
            memory_expansion or {},
            {
                "people": fresh_person_ids,
                "organizations": fresh_org_ids,
                "event_sources": fresh_event_ids,
                "github_projects": fresh_github_ids,
                "hackathon_projects": fresh_hackathon_ids,
            },
            {
                "people": people,
                "organizations": organizations,
                "event_sources": event_sources,
                "github_projects": github_projects,
                "hackathon_projects": hackathon_projects,
            },
            feedback_memory,
        )

        top_cluster = clusters[0] if clusters else {"label": "Unmapped network", "score": 0}
        top_event = event_concepts[0] if event_concepts else {"name": "No event concept yet"}
        executive_summary = (
            f"Mapped {len(people)} people, {len(organizations)} organizations, and "
            f"{len(clusters)} network clusters around {linkedin.get('display_name') or request.profile_query}. "
            f"Scraped {len(event_sources)} event/community sources, {len(github_projects)} GitHub projects, "
            f"and {len(hackathon_projects)} hackathon projects. "
            f"Strongest position: {top_cluster['label']} ({top_cluster['score']}/100). "
            f"First event to test: {top_event['name']}."
        )
        return {
            "kind": "network_ecosystem",
            "mode": "public_people_builder_network",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "executive_summary": executive_summary,
            "user_profile": linkedin,
            "github_profile": github,
            "github_projects": github_projects,
            "hackathon_projects": hackathon_projects,
            "network_inputs": {
                "connections_imported": len(connections),
                "goals": request.goals,
                "location": request.location,
                "event_budget": request.event_budget,
                "privacy_note": "Uses public LinkedIn pages, public GitHub pages, public Devpost/lablab.ai project pages, public event pages, and user-provided connection exports. Private contact fields and private repositories are not used.",
            },
            "network_clusters": clusters,
            "event_sources": event_sources,
            "event_organizers": self._event_organizer_map(event_sources),
            "people": people,
            "organizations": organizations,
            "event_concepts": event_concepts,
            "sponsor_hypotheses": sponsor_hypotheses,
            "warm_paths": warm_paths,
            "action_plays": action_plays,
            "ecosystem_graph": graph,
            "memory": memory_report,
            "search_frontier": {
                "branch_plan": branch_enrichment.get("branch_plan", []),
                "search_results": branch_enrichment.get("search_results", []),
                "new_event_sources": len(branch_enrichment.get("event_sources", [])),
                "new_hackathon_projects": len(branch_enrichment.get("hackathon_projects", [])),
                "new_github_repositories": len(branch_enrichment.get("github_repositories", [])),
                "hackathon_subagent_queries": len(hackathon_discovery.get("search_plan", [])),
                "hackathon_subagent_results": len(hackathon_discovery.get("search_results", [])),
                "hackathon_listing_pages": len(hackathon_discovery.get("listing_pages", [])),
                "hackathon_projects_from_subagent": len(hackathon_discovery.get("hackathon_projects", [])),
                "traversed_pages": len(site_traversal.get("pages", [])),
                "traversal_event_sources": len(site_traversal.get("event_sources", [])),
                "traversal_hackathon_projects": len(site_traversal.get("hackathon_projects", [])),
                "traversal_github_repositories": len(site_traversal.get("github_repositories", [])),
            },
            "hackathon_discovery": {
                "agent": hackathon_discovery.get("agent", "Hackathon Discovery Subagent"),
                "brief": hackathon_discovery.get("brief", {}),
                "search_plan": hackathon_discovery.get("search_plan", []),
                "listing_pages": hackathon_discovery.get("listing_pages", []),
                "discovered_project_urls": hackathon_discovery.get("discovered_project_urls", []),
                "projects_added": len(hackathon_discovery.get("hackathon_projects", [])),
                "repos_added": len(hackathon_discovery.get("github_repositories", [])),
                "events_added": len(hackathon_discovery.get("event_sources", [])),
            },
            "people_profile_discovery": {
                "agent": people_profile_discovery.get("agent", "People Profile Discovery Subagent"),
                "search_plan": people_profile_discovery.get("search_plan", []),
                "matches": people_profile_discovery.get("matches", []),
                "people_enriched": people_profile_discovery.get("people_enriched", 0),
                "linkedin_matches": people_profile_discovery.get("linkedin_matches", 0),
                "github_matches": people_profile_discovery.get("github_matches", 0),
            },
            "site_traversal": {
                "pages": site_traversal.get("pages", []),
                "event_sources": [
                    {"id": item.get("id"), "title": item.get("title"), "source_url": item.get("source_url")}
                    for item in site_traversal.get("event_sources", [])
                ],
                "hackathon_projects": [
                    {"id": item.get("id"), "title": item.get("title"), "source_url": item.get("source_url")}
                    for item in site_traversal.get("hackathon_projects", [])
                ],
                "github_repositories": [
                    {"id": item.get("id"), "full_name": item.get("full_name"), "url": item.get("url")}
                    for item in site_traversal.get("github_repositories", [])
                ],
            },
            "kpis": {
                "network_position_score": self._average([cluster["score"] for cluster in clusters], 55),
                "event_readiness": self._average([event["score"] for event in event_concepts], 45),
                "sponsor_fit": self._average([sponsor["fit_score"] for sponsor in sponsor_hypotheses], 40),
                "warm_path_count": len(warm_paths),
                "event_source_count": len(event_sources),
                "event_organizer_count": len(self._event_organizer_map(event_sources)),
                "github_project_count": len(github_projects),
                "hackathon_project_count": len(hackathon_projects),
                "builder_proof_score": self._average([project.get("score", 0) for project in github_projects], 45),
                "hackathon_discovery_score": self._average([project.get("score", 0) for project in hackathon_projects], 45),
                "confidence": min(95, 45 + len(people) + len(organizations) // 2 + len(github_projects) * 3 + len(hackathon_projects) * 3 + len(linkedin.get("activity", [])) * 3),
                "signal_count": len(people) + len(organizations) + len(clusters) + len(event_sources) + len(github_projects) + len(hackathon_projects),
                "memory_reinforced_nodes": memory_report.get("reinforced_nodes", 0),
                "memory_carried_nodes": memory_report.get("carried_nodes", 0),
                "memory_stale_nodes": memory_report.get("stale_nodes", 0),
            },
            "recommended_actions": [
                *[
                    {
                        "priority": play["priority"],
                        "action": play["decision"],
                        "why": play["why_now"],
                        "play_id": play["id"],
                    }
                    for play in action_plays[:3]
                ],
            ],
        }

    def _merge_people_with_memory(
        self,
        people: list[dict[str, Any]],
        memory_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        return self._merge_memory_records(
            people,
            memory_data.get("people", []),
            score_field="gravity",
            cap=350,
            decay=10,
        )

    def _merge_people_profile_discovery(
        self,
        people: list[dict[str, Any]],
        profile_discovery: dict[str, Any],
    ) -> list[dict[str, Any]]:
        matches = profile_discovery.get("matches", []) if isinstance(profile_discovery, dict) else []
        if not matches:
            return people
        by_id = {str(match.get("person_id") or ""): match for match in matches if isinstance(match, dict)}
        by_name = {
            self._person_lookup_key(str(match.get("name") or "")): match
            for match in matches
            if isinstance(match, dict) and match.get("name")
        }

        enriched: list[dict[str, Any]] = []
        for person in people:
            current = dict(person)
            match = by_id.get(str(current.get("id") or "")) or by_name.get(self._person_lookup_key(str(current.get("name") or "")))
            if not match:
                enriched.append(current)
                continue

            linkedin_url = self._canonical_linkedin_profile_url(str(match.get("linkedin_url") or ""))
            github_url = self._canonical_github_profile_url(str(match.get("github_url") or ""))
            evidence = current.get("evidence", [])
            if isinstance(evidence, str):
                evidence = [evidence]
            evidence = [str(item) for item in evidence if item]

            if linkedin_url and not self._is_linkedin_profile_url(str(current.get("linkedin_url") or "")):
                current["linkedin_url"] = linkedin_url
                evidence.append(f"Public LinkedIn candidate: {linkedin_url}")
            existing_github = str(current.get("github_url") or "")
            if github_url and not self._is_github_profile_url(existing_github):
                if existing_github and self._is_github_repo_url(existing_github):
                    current["related_project_github_url"] = existing_github
                current["github_url"] = github_url
                evidence.append(f"Public GitHub candidate: {github_url}")

            if linkedin_url or github_url:
                current["profile_discovery"] = {
                    "confidence": match.get("confidence", 0),
                    "linkedin_score": match.get("linkedin_score", 0),
                    "github_score": match.get("github_score", 0),
                    "linkedin_evidence": match.get("linkedin_evidence", ""),
                    "github_evidence": match.get("github_evidence", ""),
                }
                current["evidence"] = self._dedupe(evidence, 10)
                current["gravity"] = min(100, int(current.get("gravity", 55) or 55) + (8 if linkedin_url else 0) + (8 if github_url else 0))
            enriched.append(current)
        return sorted(enriched, key=lambda item: int(item.get("gravity", 0) or 0), reverse=True)

    def _merge_organizations_with_memory(
        self,
        organizations: list[dict[str, Any]],
        memory_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        return self._merge_memory_records(
            organizations,
            memory_data.get("organizations", []),
            score_field="gravity",
            cap=260,
            decay=9,
        )

    def _merge_event_sources_with_memory(
        self,
        event_sources: list[dict[str, Any]],
        memory_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        return self._merge_memory_records(
            event_sources,
            memory_data.get("event_sources", []),
            score_field="score",
            cap=60,
            decay=8,
        )

    def _merge_github_projects_with_memory(
        self,
        github_projects: list[dict[str, Any]],
        memory_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        merged = self._merge_memory_records(
            github_projects,
            memory_data.get("github_projects", []),
            score_field="score",
            cap=48,
            decay=7,
        )
        return self._dedupe_github_repos(merged)[:48]

    def _merge_hackathon_projects_with_memory(
        self,
        hackathon_projects: list[dict[str, Any]],
        memory_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        merged = self._merge_memory_records(
            hackathon_projects,
            memory_data.get("hackathon_projects", []),
            score_field="score",
            cap=48,
            decay=8,
        )
        return self._dedupe_hackathon_projects(merged)[:48]

    def _merge_memory_records(
        self,
        fresh_records: list[dict[str, Any]],
        previous_records: list[dict[str, Any]],
        *,
        score_field: str,
        cap: int,
        decay: int,
    ) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc).isoformat()
        by_id: dict[str, dict[str, Any]] = {}
        for record in fresh_records:
            if not isinstance(record, dict):
                continue
            key = str(record.get("id") or self._stable_record_id(record))
            if not key:
                continue
            current = dict(record)
            current["id"] = key
            current.setdefault("first_seen_at", now)
            current["last_seen_at"] = now
            current["memory_status"] = "fresh"
            current["seen_count"] = int(current.get("seen_count", 0) or 0) + 1
            current["confidence"] = min(100, int(current.get(score_field, 55) or 55) + 5)
            by_id[key] = current

        for previous in previous_records:
            if not isinstance(previous, dict):
                continue
            key = str(previous.get("id") or self._stable_record_id(previous))
            if not key:
                continue
            previous_score = int(previous.get(score_field, previous.get("confidence", 55)) or 55)
            current = by_id.get(key)
            if current:
                current_score = int(current.get(score_field, previous_score) or previous_score)
                current[score_field] = min(100, max(current_score, previous_score + 2))
                current["memory_status"] = "reinforced"
                current["first_seen_at"] = previous.get("first_seen_at") or previous.get("last_seen_at") or current.get("first_seen_at")
                current["seen_count"] = int(previous.get("seen_count", 1) or 1) + 1
                current["confidence"] = min(100, max(int(current.get("confidence", 0) or 0), previous_score + 10))
                current["evidence"] = self._combine_text_lists(previous.get("evidence", []), current.get("evidence", []), limit=8)
                current["why"] = self._better_text(current.get("why", ""), previous.get("why", ""))
                continue

            carried = dict(previous)
            carried["id"] = key
            carried[score_field] = max(20, previous_score - decay)
            carried["confidence"] = max(20, int(previous.get("confidence", previous_score) or previous_score) - decay)
            carried["memory_status"] = "stale_needs_recheck"
            carried["first_seen_at"] = previous.get("first_seen_at") or previous.get("last_seen_at") or now
            carried["last_seen_at"] = previous.get("last_seen_at") or previous.get("generated_at") or ""
            carried["stale_since"] = now
            carried["seen_count"] = int(previous.get("seen_count", 1) or 1)
            carried["why"] = self._append_once(
                str(carried.get("why") or ""),
                "Carried from graph memory and needs fresh evidence before conviction increases.",
            )
            by_id[key] = carried

        return sorted(
            by_id.values(),
            key=lambda item: (int(item.get(score_field, 0) or 0), int(item.get("confidence", 0) or 0)),
            reverse=True,
        )[:cap]

    def _memory_report(
        self,
        memory: dict[str, Any],
        expansion: dict[str, list[str]],
        fresh_ids: dict[str, set[object]],
        final_records: dict[str, list[dict[str, Any]]],
        feedback: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        data = memory.get("data", {}) if isinstance(memory, dict) else {}
        previous_memory = data.get("memory", {}) if isinstance(data, dict) else {}
        feedback = feedback or {}
        final_ids = {
            key: {record.get("id") for record in records if isinstance(record, dict)}
            for key, records in final_records.items()
        }
        previous_ids = {
            "people": {item.get("id") for item in data.get("people", []) if isinstance(item, dict)},
            "organizations": {item.get("id") for item in data.get("organizations", []) if isinstance(item, dict)},
            "event_sources": {item.get("id") for item in data.get("event_sources", []) if isinstance(item, dict)},
            "github_projects": {item.get("id") for item in data.get("github_projects", []) if isinstance(item, dict)},
            "hackathon_projects": {item.get("id") for item in data.get("hackathon_projects", []) if isinstance(item, dict)},
        }
        new_nodes = sum(len(fresh_ids.get(key, set()) - previous_ids.get(key, set())) for key in final_ids)
        reinforced_nodes = sum(len(fresh_ids.get(key, set()) & previous_ids.get(key, set())) for key in final_ids)
        carried_nodes = sum(len(final_ids.get(key, set()) - fresh_ids.get(key, set())) for key in final_ids)
        stale_nodes = sum(
            1
            for records in final_records.values()
            for record in records
            if isinstance(record, dict) and record.get("memory_status") == "stale_needs_recheck"
        )
        return {
            "enabled": True,
            "iteration": int(previous_memory.get("iteration", 0) or 0) + 1,
            "previous_analysis_id": memory.get("analysis_id"),
            "previous_created_at": memory.get("created_at"),
            "new_nodes": new_nodes,
            "reinforced_nodes": reinforced_nodes,
            "carried_nodes": carried_nodes,
            "stale_nodes": stale_nodes,
            "expansion_queries": expansion,
            "correction_log": [
                f"Reinforced {reinforced_nodes} nodes that reappeared with fresh evidence.",
                f"Carried {carried_nodes} nodes forward with decayed confidence instead of dropping them.",
                f"Queued {sum(len(values) for values in expansion.values())} branch searches from graph memory.",
                f"Applied {len(feedback.get('records', []))} user feedback records to future search steering.",
            ],
            "feedback": {
                "records": len(feedback.get("records", [])),
                "upvoted": len(feedback.get("positive", [])),
                "downvoted": len(feedback.get("negative", [])),
                "positive_labels": feedback.get("positive_labels", [])[:12],
                "negative_labels": feedback.get("negative_labels", [])[:12],
                "note_terms": feedback.get("note_terms", [])[:12],
            },
        }

    def _memory_people_to_revisit(self, data: dict[str, Any]) -> list[str]:
        people = [person for person in data.get("people", []) if isinstance(person, dict)]
        ranked = sorted(
            people,
            key=lambda person: (
                1 if person.get("memory_status") == "stale_needs_recheck" else 0,
                int(person.get("gravity", person.get("score", 0)) or 0),
            ),
            reverse=True,
        )
        return [str(person.get("name") or "") for person in ranked[:8] if person.get("name")]

    def _memory_organizations_to_revisit(self, data: dict[str, Any]) -> list[str]:
        organizations = [org for org in data.get("organizations", []) if isinstance(org, dict)]
        ranked = sorted(
            organizations,
            key=lambda org: (
                1 if org.get("memory_status") == "stale_needs_recheck" else 0,
                int(org.get("gravity", org.get("score", 0)) or 0),
            ),
            reverse=True,
        )
        return [str(org.get("name") or "") for org in ranked[:8] if org.get("name")]

    def _stable_record_id(self, record: dict[str, Any]) -> str:
        for prefix, field in [
            ("person", "name"),
            ("org", "name"),
            ("source_event", "source_url"),
            ("github_repo", "full_name"),
            ("hackathon_project", "source_url"),
        ]:
            value = str(record.get(field) or "").strip()
            if value:
                return self._id(prefix, value)
        return ""

    def _combine_text_lists(self, first: Any, second: Any, *, limit: int) -> list[str]:
        values: list[str] = []
        for source in [first, second]:
            if isinstance(source, str):
                values.append(source)
            elif isinstance(source, list):
                values.extend(str(item) for item in source if item)
        return self._dedupe([self._clean_line(value) for value in values if self._clean_line(value)], limit)

    def _better_text(self, current: Any, previous: Any) -> str:
        current_text = str(current or "")
        previous_text = str(previous or "")
        return current_text if len(current_text) >= len(previous_text) else previous_text

    def _append_once(self, value: str, addition: str) -> str:
        if addition in value:
            return value
        return f"{value} {addition}".strip()

    def _query_quote(self, value: str) -> str:
        clean = re.sub(r"\s+", " ", str(value or "")).strip().replace('"', "")
        return f'"{clean}"' if " " in clean else clean

    def _dedupe_branch_plan(self, plan: list[dict[str, str]], limit: int) -> list[dict[str, str]]:
        seen = set()
        result = []
        for item in plan:
            query = str(item.get("query") or "").strip()
            if not query:
                continue
            key = query.lower()
            if key in seen:
                continue
            seen.add(key)
            result.append(item)
            if len(result) >= limit:
                break
        return result

    def _people(
        self,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        hackathon_projects: list[dict[str, Any]],
        connections: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        people: dict[str, dict[str, Any]] = {}
        github_name = str(github.get("display_name") or "").strip()
        if github_name and self._looks_like_person(github_name):
            key = self._id("person", github_name)
            people.setdefault(
                key,
                {
                    "id": key,
                    "name": github_name,
                    "role": "Public GitHub builder profile",
                    "organization": ", ".join(item.get("name", "") for item in github.get("organizations", [])[:2]),
                    "source": "public_github_profile",
                    "linkedin_url": "",
                    "github_url": github.get("profile_url", ""),
                    "gravity": max(72, self._average([repo.get("score", 0) for repo in github.get("repositories", [])], 62)),
                    "why": (
                        "This person has public GitHub builder proof. Repositories can reveal technical taste, "
                        "project velocity, collaboration surface, and credible event/sponsor angles."
                    ),
                    "evidence": [
                        github.get("bio", ""),
                        f"{github.get('repositories_count') or len(github.get('repositories', []))} public repositories",
                        f"{github.get('stars_count') or ''} stars",
                    ],
                },
            )
        for project in hackathon_projects:
            for maker in project.get("makers", []):
                name = str(maker.get("name") or "").strip()
                if not name or not self._looks_like_person(name):
                    continue
                key = self._id("person", name)
                current = people.setdefault(
                    key,
                    {
                        "id": key,
                        "name": name,
                        "role": "Hackathon project maker",
                        "organization": project.get("team_name") or project.get("hackathon", ""),
                        "source": "hackathon_project_creator",
                        "linkedin_url": "",
                        "github_url": "",
                        "related_project_github_url": project.get("github_url", ""),
                        "gravity": max(64, min(90, int(project.get("score", 64)))),
                        "why": (
                            f"Built or submitted {project.get('title')} on {project.get('platform')}. "
                            "Hackathon submissions with public repo/demo links are early builder signals before companies are obvious."
                        ),
                        "hackathon_project_ids": [project.get("id")],
                        "evidence": project.get("evidence", []),
                    },
                )
                current["gravity"] = max(int(current.get("gravity", 0)), max(64, min(90, int(project.get("score", 64)))))
                current.setdefault("hackathon_project_ids", []).append(project.get("id"))
        for person in linkedin.get("mentioned_people", []):
            name = str(person.get("name") or "").strip()
            if not name:
                continue
            key = self._id("person", name)
            people[key] = {
                "id": key,
                "name": name,
                "role": "Mentioned in public LinkedIn activity",
                "organization": "",
                "source": "public_linkedin_activity",
                "linkedin_url": person.get("url", ""),
                "gravity": 70,
                "why": "This person appears in the user's public LinkedIn activity, which is a plausible warm-path signal.",
            }
        for person in connections:
            key = str(person["id"])
            current = people.setdefault(
                key,
                {
                    **person,
                    "gravity": 60,
                    "why": "Imported from user-provided LinkedIn connection export.",
                },
            )
            current["role"] = current.get("role") or person.get("role", "")
            current["organization"] = current.get("organization") or person.get("organization", "")
        for person in self.storage.list_people_index(limit=120):
            name = str(person.get("name") or "").strip()
            if not name or not self._looks_like_person(name):
                continue
            key = self._id("person", name)
            people.setdefault(
                key,
                {
                    "id": key,
                    "name": name,
                    "role": person.get("role", ""),
                    "organization": self._clean_org_name(str(person.get("organization") or "")),
                    "source": "live_source_people_index",
                    "linkedin_url": "",
                    "gravity": max(40, min(78, int(person.get("gravity", 55)) - 12)),
                    "why": (
                        "Live ecosystem signal from current source feeds. "
                        f"{person.get('why') or 'This person appears in the intelligence graph.'}"
                    ),
                    "next_action": person.get("next_action", ""),
                    "evidence": person.get("evidence", []),
                    "article_ids": person.get("article_ids", []),
                },
            )
        for event in event_sources:
            for name in event.get("organizer_people", []):
                clean = self._clean_line(str(name))
                if not clean or not self._looks_like_event_person(clean):
                    continue
                key = self._id("person", clean)
                current = people.setdefault(
                    key,
                    {
                        "id": key,
                        "name": clean,
                        "role": "Event organizer",
                        "organization": ", ".join(event.get("organizer_organizations", [])[:2]),
                        "source": "event_source_organizer",
                        "linkedin_url": "",
                        "gravity": max(62, min(86, int(event.get("score", 65)))),
                        "why": (
                            f"Organizes or hosts {event.get('title')} on {event.get('platform')}. "
                            "Organizer gravity comes from convening a room, not company maturity."
                        ),
                        "source_event_ids": [event.get("id")],
                        "evidence": event.get("evidence", []),
                    },
                )
                current["gravity"] = max(int(current.get("gravity", 0)), max(62, min(86, int(event.get("score", 65)))))
                current.setdefault("source_event_ids", []).append(event.get("id"))
        return sorted(people.values(), key=lambda item: int(item.get("gravity", 0)), reverse=True)[:300]

    def _organizations(
        self,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        hackathon_projects: list[dict[str, Any]],
        connections: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        orgs: dict[str, dict[str, Any]] = {}
        for name in [linkedin.get("current_company"), *[item.get("name") for item in linkedin.get("mentioned_organizations", [])]]:
            clean = str(name or "").strip()
            if not clean:
                continue
            key = self._id("org", clean)
            orgs[key] = {
                "id": key,
                "name": clean,
                "type": "mentioned organization",
                "source": "public_linkedin",
                "gravity": 72,
                "why": "Mentioned in public LinkedIn profile or activity.",
            }
        for org in github.get("organizations", []):
            clean = self._clean_org_name(str(org.get("name") or ""))
            if not clean:
                continue
            key = self._id("org", clean)
            orgs[key] = {
                "id": key,
                "name": clean,
                "type": "GitHub organization",
                "source": "public_github_profile",
                "gravity": 74,
                "why": "Organization appears on the public GitHub profile, which is direct builder-network evidence.",
                "github_url": org.get("url", ""),
            }
        for repo in github.get("repositories", []):
            owner = self._clean_org_name(str(repo.get("owner") or ""))
            username = str(github.get("username") or "").lower()
            if not owner or owner.lower() == username:
                continue
            key = self._id("org", owner)
            current = orgs.setdefault(
                key,
                {
                    "id": key,
                    "name": owner,
                    "type": "GitHub repository owner",
                    "source": "public_github_repository",
                    "gravity": 58,
                    "why": "Owns or hosts a public repository connected to the subject's builder graph.",
                    "github_url": f"https://github.com/{owner}",
                    "project_count": 0,
                    "github_project_ids": [],
                },
            )
            current["project_count"] = int(current.get("project_count", 0)) + 1
            current["gravity"] = max(int(current.get("gravity", 58)), min(88, int(repo.get("score", 60)) + 4))
            current.setdefault("github_project_ids", []).append(repo.get("id"))
        for project in hackathon_projects:
            for name, org_type in [
                (project.get("team_name"), "hackathon team"),
                (project.get("hackathon"), "hackathon program"),
            ]:
                clean = self._clean_org_name(str(name or ""))
                if not clean:
                    continue
                key = self._id("org", clean)
                current = orgs.setdefault(
                    key,
                    {
                        "id": key,
                        "name": clean,
                        "type": org_type,
                        "source": "hackathon_project",
                        "gravity": max(58, min(84, int(project.get("score", 58)))),
                        "why": f"Connected to public hackathon project {project.get('title')} on {project.get('platform')}.",
                        "hackathon_project_ids": [],
                    },
                )
                current["gravity"] = max(int(current.get("gravity", 0)), max(58, min(84, int(project.get("score", 58)))))
                current.setdefault("hackathon_project_ids", []).append(project.get("id"))
        for connection in connections:
            org = self._clean_org_name(str(connection.get("organization") or ""))
            if not org:
                continue
            key = self._id("org", org)
            current = orgs.setdefault(
                key,
                {
                    "id": key,
                    "name": org,
                    "type": "connection employer",
                    "source": "linkedin_connection_csv",
                    "gravity": 50,
                    "why": "Employer represented inside imported network.",
                    "connection_count": 0,
                },
            )
            current["connection_count"] = int(current.get("connection_count", 0)) + 1
            current["gravity"] = min(95, int(current.get("gravity", 50)) + 3)
        for person in self.storage.list_people_index(limit=120):
            org = self._clean_org_name(str(person.get("organization") or ""))
            if not org:
                continue
            key = self._id("org", org)
            current = orgs.setdefault(
                key,
                {
                    "id": key,
                    "name": org,
                    "type": "live ecosystem organization",
                    "source": "live_source_people_index",
                    "gravity": 48,
                    "why": "Organization appears through people in current source-feed intelligence.",
                    "connection_count": 0,
                },
            )
            current["connection_count"] = int(current.get("connection_count", 0)) + 1
            current["gravity"] = min(84, int(current.get("gravity", 48)) + 2)
        for event in event_sources:
            for name in event.get("organizer_organizations", []):
                org = self._clean_org_name(str(name))
                if not org:
                    continue
                key = self._id("org", org)
                current = orgs.setdefault(
                    key,
                    {
                        "id": key,
                        "name": org,
                        "type": "event organizer",
                        "source": "event_source",
                        "gravity": max(62, min(88, int(event.get("score", 65)))),
                        "why": f"Organizes, presents, or owns event/community source: {event.get('title')}.",
                        "event_count": 0,
                        "source_event_ids": [],
                    },
                )
                current["event_count"] = int(current.get("event_count", 0)) + 1
                current["gravity"] = max(int(current.get("gravity", 0)), max(62, min(88, int(event.get("score", 65)))))
                current.setdefault("source_event_ids", []).append(event.get("id"))
        return sorted(orgs.values(), key=lambda item: int(item.get("gravity", 0)), reverse=True)[:200]

    def _network_clusters(
        self,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        people: list[dict[str, Any]],
        organizations: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
        github_projects: list[dict[str, Any]],
        hackathon_projects: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        text = self._network_text(linkedin, github, people, organizations, request, event_sources, github_projects, hackathon_projects)
        clusters = []
        for theme in THEMES:
            hits = [keyword for keyword in theme["keywords"] if keyword in text]
            matching_people = [
                person
                for person in people
                if any(keyword in self._blob(person).lower() for keyword in theme["keywords"])
            ][:10]
            matching_orgs = [
                org
                for org in organizations
                if any(keyword in self._blob(org).lower() for keyword in theme["keywords"])
            ][:10]
            matching_events = [
                event
                for event in event_sources
                if any(keyword in self._blob(event).lower() for keyword in theme["keywords"])
            ][:8]
            matching_projects = [
                project
                for project in github_projects
                if any(keyword in self._blob(project).lower() for keyword in theme["keywords"])
            ][:8]
            matching_hackathons = [
                project
                for project in hackathon_projects
                if any(keyword in self._blob(project).lower() for keyword in theme["keywords"])
            ][:8]
            score = min(
                100,
                42
                + len(hits) * 9
                + len(matching_people) * 3
                + len(matching_orgs) * 2
                + len(matching_events) * 4
                + len(matching_projects) * 5
                + len(matching_hackathons) * 5,
            )
            if hits or matching_people or matching_orgs or matching_events or matching_projects or matching_hackathons:
                clusters.append(
                    {
                        "id": theme["id"],
                        "label": theme["label"],
                        "score": score,
                        "keywords": hits or theme["keywords"][:3],
                        "summary": self._cluster_summary(theme["label"], hits, matching_people, matching_orgs, [*matching_projects, *matching_hackathons]),
                        "people": matching_people,
                        "organizations": matching_orgs,
                        "source_events": matching_events,
                        "github_projects": matching_projects,
                        "hackathon_projects": matching_hackathons,
                        "event_name": theme["event_name"],
                        "event_type": theme["event_type"],
                    }
                )
        return sorted(clusters, key=lambda item: int(item["score"]), reverse=True)[:8]

    def _event_concepts(
        self,
        request: NetworkEcosystemRequest,
        linkedin: dict[str, Any],
        github_projects: list[dict[str, Any]],
        hackathon_projects: list[dict[str, Any]],
        clusters: list[dict[str, Any]],
        people: list[dict[str, Any]],
        organizations: list[dict[str, Any]],
        warm_paths: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        concepts = []
        for cluster in clusters[:5]:
            anchor_people = [person["name"] for person in cluster.get("people", [])[:6]]
            anchor_orgs = [org["name"] for org in cluster.get("organizations", [])[:6]]
            anchor_projects = [project["full_name"] for project in cluster.get("github_projects", [])[:5]]
            if not anchor_projects:
                anchor_projects = [project["full_name"] for project in github_projects[:3]]
            anchor_hackathon_projects = [project["title"] for project in cluster.get("hackathon_projects", [])[:5]]
            if not anchor_hackathon_projects:
                anchor_hackathon_projects = [project["title"] for project in hackathon_projects[:3]]
            source_events = cluster.get("source_events", [])[:4]
            organizer_people = [
                name
                for source_event in source_events
                for name in source_event.get("organizer_people", [])[:3]
            ][:8]
            organizer_orgs = [
                name
                for source_event in source_events
                for name in source_event.get("organizer_organizations", [])[:3]
            ][:8]
            anchor_people = self._dedupe([*anchor_people, *organizer_people], 8)
            anchor_orgs = self._dedupe([*anchor_orgs, *organizer_orgs], 8)
            score = min(100, int(cluster["score"]) + min(10, len(warm_paths)) + (8 if anchor_people else 0))
            concepts.append(
                {
                    "id": self._id("event", cluster["label"]),
                    "name": cluster.get("event_name") or f"{cluster['label']} Night",
                    "event_type": cluster.get("event_type") or "community event",
                    "score": score,
                    "theme_id": cluster["id"],
                    "audience": self._audience_for_cluster(cluster),
                    "why_this_room": (
                        f"{linkedin.get('display_name')} already has public/network adjacency to "
                        f"{cluster['label'].lower()}, so the event can be positioned from credibility rather than cold audience building."
                    ),
                    "format": self._format_for_budget(request.event_budget, cluster.get("event_type", "")),
                    "anchor_people": anchor_people,
                    "anchor_organizations": anchor_orgs,
                    "anchor_projects": anchor_projects,
                    "anchor_hackathon_projects": anchor_hackathon_projects,
                    "market_examples": [
                        {
                            "id": event["id"],
                            "title": event["title"],
                            "platform": event.get("platform"),
                            "source_url": event.get("source_url"),
                            "organizers": [*event.get("organizer_people", [])[:3], *event.get("organizer_organizations", [])[:2]],
                        }
                        for event in source_events
                    ],
                    "source_event_ids": [event["id"] for event in source_events],
                    "sponsor_value": self._sponsor_value(cluster),
                    "run_of_show": [
                        "20 min arrival and map-the-room prompt",
                        "3 fast demos or operator stories, with GitHub/project evidence where available",
                        "moderated sponsor-relevant problem discussion",
                        "structured asks: hires, pilots, intros, projects",
                        "post-event brief with attendee themes and sponsor leads",
                    ],
                    "first_invites": [person["name"] for person in people[:10]],
                    "success_metric": "15 credible attendees, 3 intro requests, 1 sponsor follow-up, and 2 project or hiring leads.",
                }
            )
        return concepts

    def _sponsor_hypotheses(
        self,
        linkedin: dict[str, Any],
        clusters: list[dict[str, Any]],
        events: list[dict[str, Any]],
        organizations: list[dict[str, Any]],
        warm_paths: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        candidates = {sponsor["name"]: dict(sponsor) for sponsor in SPONSOR_BASE}
        for org in organizations[:30]:
            candidates.setdefault(
                org["name"],
                {
                    "name": org["name"],
                    "type": org.get("type", "network organization"),
                    "fit_keywords": self._terms(org["name"]),
                },
            )
        cluster_text = " ".join(self._blob(cluster) for cluster in clusters).lower()
        path_names = {path["target_name"].lower() for path in warm_paths}
        sponsors = []
        for name, candidate in candidates.items():
            keywords = [str(keyword).lower() for keyword in candidate.get("fit_keywords", [])]
            keyword_hits = [keyword for keyword in keywords if keyword and keyword in cluster_text]
            warm = name.lower() in path_names or any(name.lower() in str(path.get("path", "")).lower() for path in warm_paths)
            fit_score = min(100, 48 + len(keyword_hits) * 9 + (20 if warm else 0))
            if fit_score < 55 and name not in {linkedin.get("current_company"), "Newlab", "Lightning AI"}:
                continue
            compatible_events = [
                event["id"]
                for event in events
                if any(keyword in self._blob(event).lower() for keyword in keywords)
            ][:3]
            sponsors.append(
                {
                    "id": self._id("sponsor", name),
                    "name": name,
                    "type": candidate.get("type", "sponsor"),
                    "fit_score": fit_score,
                    "why_compatible": self._sponsor_reason(name, candidate, keyword_hits, warm),
                    "activation": self._activation_for_sponsor(candidate),
                    "compatible_event_ids": compatible_events or [event["id"] for event in events[:2]],
                    "warm_path": self._warm_path_for(name, warm_paths),
                    "first_ask": f"Would {name} want to underwrite a small, high-signal room of technical builders and get a post-event intelligence brief?",
                }
            )
        return sorted(sponsors, key=lambda item: int(item["fit_score"]), reverse=True)[:14]

    def _warm_paths(
        self,
        linkedin: dict[str, Any],
        people: list[dict[str, Any]],
        organizations: list[dict[str, Any]],
        clusters: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        user_name = linkedin.get("display_name") or "User"
        paths = []
        for person in people[:30]:
            source = str(person.get("source", "network adjacency"))
            is_warm = source in {"public_linkedin_activity", "linkedin_connection_csv"}
            paths.append(
                {
                    "id": self._id("path", user_name, person["name"]),
                    "from": user_name,
                    "target_name": person["name"],
                    "target_type": "person",
                    "path": [user_name, person["name"]],
                    "relationship": "warm network path" if is_warm else "ecosystem target from live intelligence",
                    "strength": int(person.get("gravity", 60)) if is_warm else min(52, int(person.get("gravity", 52))),
                    "ask": (
                        f"Ask {person['name']} who else should be in the room and which sponsor would care."
                        if is_warm
                        else f"Find a connector to {person['name']} before asking for a call."
                    ),
                    "why": person.get("why", ""),
                }
            )
        for org in organizations[:20]:
            source = str(org.get("source", "network organization"))
            is_warm = source in {"public_linkedin", "linkedin_connection_csv"}
            paths.append(
                {
                    "id": self._id("path", user_name, org["name"]),
                    "from": user_name,
                    "target_name": org["name"],
                    "target_type": "organization",
                    "path": [user_name, org["name"]],
                    "relationship": "warm organization path" if is_warm else "organization to map through connectors",
                    "strength": int(org.get("gravity", 55)) if is_warm else min(54, int(org.get("gravity", 54))),
                    "ask": (
                        f"Ask for a small sponsor/venue/pilot conversation with {org['name']}."
                        if is_warm
                        else f"Identify one mutual or ecosystem connector before approaching {org['name']}."
                    ),
                    "why": org.get("why", ""),
                }
            )
        return sorted(paths, key=lambda item: int(item["strength"]), reverse=True)[:50]

    def _action_plays(
        self,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        github_projects: list[dict[str, Any]],
        hackathon_projects: list[dict[str, Any]],
        clusters: list[dict[str, Any]],
        people: list[dict[str, Any]],
        organizations: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
        event_concepts: list[dict[str, Any]],
        sponsors: list[dict[str, Any]],
        warm_paths: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        plays: list[dict[str, Any]] = []
        user_name = str(linkedin.get("display_name") or "You")
        top_sponsors = sponsors[:4]
        top_concept = event_concepts[0] if event_concepts else {}

        for project in sorted(github_projects, key=lambda item: int(item.get("score", 0)), reverse=True)[:6]:
            score = min(100, int(project.get("score", 55)) + (8 if project.get("signals") else 0))
            target = str(project.get("full_name") or project.get("name") or "GitHub project")
            sponsor_targets = self._compatible_sponsors_for_project(project, top_sponsors)
            signals = ", ".join(project.get("signals", [])[:3]) or "builder proof"
            plays.append(
                {
                    "id": self._id("play", "builder_proof", target),
                    "title": f"Use {target} as builder proof",
                    "play_type": "builder_proof",
                    "priority": self._priority(score),
                    "score": score,
                    "target_type": "github_project",
                    "target_name": target,
                    "target_role": "Public repository showing technical taste, execution surface, and possible collaborator graph.",
                    "source_event_id": "",
                    "source_event_title": "",
                    "source_url": project.get("url", ""),
                    "decision": (
                        f"Treat {target} as a source of people discovery: inspect collaborators, issues, forks, stars, "
                        "and adjacent projects before deciding who to meet."
                    ),
                    "why_now": (
                        f"{target} carries public GitHub evidence around {signals}. "
                        "For a people-first investing or event strategy, public building is stronger signal than profile copy."
                    ),
                    "next_action": (
                        f"Search for contributors, forks, stargazers, and LinkedIn matches around {target}; then invite the strongest "
                        "builders to a small demo or sponsor-validation room."
                    ),
                    "success_metric": "Three named builders, one sponsor/buyer hypothesis, and one reason the project is or is not investable.",
                    "evidence": project.get("evidence", []),
                    "linked_people": [{"name": github.get("display_name") or user_name, "role": "repository owner/profile"}],
                    "linked_organizations": [project.get("owner", "")],
                    "sponsor_targets": [sponsor["name"] for sponsor in sponsor_targets[:3]],
                    "status": "proposed",
                }
            )

        for project in sorted(hackathon_projects, key=lambda item: int(item.get("score", 0)), reverse=True)[:8]:
            score = min(100, int(project.get("score", 55)) + (10 if project.get("github_url") else 0))
            title = str(project.get("title") or "Hackathon project")
            makers = [maker.get("name", "") for maker in project.get("makers", []) if maker.get("name")]
            sponsor_targets = self._compatible_sponsors_for_project(project, top_sponsors)
            plays.append(
                {
                    "id": self._id("play", "hackathon_project_diligence", title, project.get("source_url", "")),
                    "title": f"Diligence the team behind {title}",
                    "play_type": "hackathon_project_diligence",
                    "priority": self._priority(score),
                    "score": score,
                    "target_type": "hackathon_project",
                    "target_name": title,
                    "target_role": f"{project.get('platform')} submission with public demo/repo evidence.",
                    "source_event_id": "",
                    "source_event_title": project.get("hackathon", ""),
                    "source_url": project.get("source_url", ""),
                    "decision": (
                        f"Use {title} to find the people behind the project, verify the repository/demo, "
                        "and decide whether the makers deserve a conversation before they look fundable."
                    ),
                    "why_now": (
                        f"{title} has public hackathon evidence from {project.get('platform')}. "
                        f"Repo: {'yes' if project.get('github_url') else 'missing'}; "
                        f"video: {'yes' if project.get('youtube_url') else 'missing'}. "
                        "This is exactly where pre-seed and no-funding talent can hide."
                    ),
                    "next_action": (
                        "Open the repo and demo, map the makers to LinkedIn/GitHub, then ask one specific question: "
                        "what changed since the hackathon and who is still building?"
                    ),
                    "success_metric": "One maker reply, verified repo activity, demo quality read, and a continue/pass decision.",
                    "evidence": project.get("evidence", []),
                    "linked_people": [{"name": name, "role": "maker"} for name in makers[:6]],
                    "linked_organizations": [item for item in [project.get("team_name"), project.get("hackathon")] if item],
                    "sponsor_targets": [sponsor["name"] for sponsor in sponsor_targets[:3]],
                    "status": "proposed",
                }
            )

        for source_event in sorted(event_sources, key=lambda item: int(item.get("score", 0)), reverse=True)[:8]:
            organizers = [
                *source_event.get("organizer_people", [])[:4],
                *source_event.get("organizer_organizations", [])[:3],
            ]
            if not organizers:
                continue
            target = organizers[0]
            sponsor_targets = self._compatible_sponsors_for_event(source_event, top_sponsors)
            score = min(
                100,
                int(source_event.get("score", 55))
                + min(10, len(organizers) * 2)
                + (8 if sponsor_targets else 0),
            )
            event_title = source_event.get("title", "the event")
            play_type = "organizer_outreach" if source_event.get("source_kind") == "event" else "ecosystem_mapping"
            plays.append(
                {
                    "id": self._id("play", play_type, target, event_title),
                    "title": f"Map the room behind {event_title}",
                    "play_type": play_type,
                    "priority": self._priority(score),
                    "score": score,
                    "target_type": "organizer",
                    "target_name": target,
                    "target_role": "Person or organization controlling access to a high-signal room.",
                    "source_event_id": source_event.get("id"),
                    "source_event_title": event_title,
                    "source_url": source_event.get("source_url", ""),
                    "decision": f"Contact {target} to map builders, sponsors, and repeat attendees around {event_title}.",
                    "why_now": (
                        f"{event_title} is a concentrated signal of who is building or convening around "
                        f"{', '.join(source_event.get('themes', [])[:3]) or source_event.get('event_type', 'AI/event networks')}. "
                        "The organizer has information advantage: attendees, sponsor demand, and which builders are recurring."
                    ),
                    "next_action": (
                        f"Ask {target} for a 15-minute debrief: who was unusually technical, who sponsored or should sponsor, "
                        "and which two people are worth meeting next."
                    ),
                    "success_metric": "One organizer reply, two named builders, one sponsor lead, and one follow-up event thesis.",
                    "evidence": [
                        source_event.get("summary", ""),
                        f"Organizers: {', '.join(organizers[:6])}",
                        f"Source: {source_event.get('source_url', '')}",
                    ],
                    "linked_people": [
                        {"name": name, "role": "organizer"}
                        for name in source_event.get("organizer_people", [])[:6]
                    ],
                    "linked_organizations": source_event.get("organizer_organizations", [])[:6],
                    "sponsor_targets": [sponsor["name"] for sponsor in sponsor_targets[:3]],
                    "status": "proposed",
                }
            )

        for organizer in self._event_organizer_map(event_sources)[:8]:
            events = organizer.get("events", [])
            if len(events) < 2:
                continue
            score = min(100, int(organizer.get("score", 65)) + len(events) * 6)
            target = organizer["name"]
            plays.append(
                {
                    "id": self._id("play", "repeat_convener", target),
                    "title": f"Treat {target} as a repeat convener",
                    "play_type": "repeat_convener",
                    "priority": self._priority(score),
                    "score": score,
                    "target_type": str(organizer.get("type", "organizer")),
                    "target_name": target,
                    "target_role": "Repeat organizer with evidence of room-building.",
                    "source_event_id": events[0].get("id", ""),
                    "source_event_title": events[0].get("title", ""),
                    "source_url": events[0].get("source_url", ""),
                    "decision": f"Build a relationship map around {target}, because repeat conveners can reveal undervalued founders before funding rounds.",
                    "why_now": (
                        f"{target} appears across {len(events)} event sources. Repeat conveners are leverage points: "
                        "they know recurring attendees, who is hiring, who is sponsoring, and what themes have real pull."
                    ),
                    "next_action": f"Create a target list from {target}'s event history and ask for one founder/sponsor intro.",
                    "success_metric": "One relationship map, three recurring attendees, and one sponsor/venue hypothesis.",
                    "evidence": [event.get("title", "") for event in events[:4]],
                    "linked_people": [{"name": target}] if organizer.get("type") == "person" else [],
                    "linked_organizations": [target] if organizer.get("type") != "person" else [],
                    "sponsor_targets": [sponsor["name"] for sponsor in top_sponsors[:3]],
                    "status": "proposed",
                }
            )

        if top_concept and top_sponsors:
            sponsor = top_sponsors[0]
            score = min(100, int(top_concept.get("score", 65)) + int(sponsor.get("fit_score", 60)) // 5)
            plays.append(
                {
                    "id": self._id("play", "sponsor_validation", top_concept.get("id"), sponsor.get("id")),
                    "title": f"Validate sponsor demand for {top_concept.get('name')}",
                    "play_type": "sponsor_validation",
                    "priority": self._priority(score),
                    "score": score,
                    "target_type": "sponsor",
                    "target_name": sponsor["name"],
                    "target_role": sponsor.get("type", "sponsor"),
                    "source_event_id": "",
                    "source_event_title": top_concept.get("name", ""),
                    "source_url": "",
                    "decision": f"Ask {sponsor['name']} whether {top_concept.get('name')} is sponsor-worthy before building it.",
                    "why_now": (
                        f"{top_concept.get('name')} has a {top_concept.get('score', 0)}/100 concept score and "
                        f"{sponsor['name']} is a {sponsor.get('fit_score', 0)}/100 sponsor fit. "
                        "A sponsor response is a stronger signal than another dashboard metric."
                    ),
                    "next_action": "Send the lightweight sponsor ask and track reply/no-reply as a decision version.",
                    "success_metric": "Sponsor says yes, redirects to a better buyer, or gives a concrete objection.",
                    "evidence": [
                        top_concept.get("why_this_room", ""),
                        sponsor.get("why_compatible", ""),
                        sponsor.get("activation", ""),
                    ],
                    "linked_people": [{"name": name} for name in top_concept.get("anchor_people", [])[:4]],
                    "linked_organizations": [sponsor["name"], *top_concept.get("anchor_organizations", [])[:4]],
                    "sponsor_targets": [sponsor["name"]],
                    "status": "proposed",
                }
            )

        for path in warm_paths[:8]:
            if path.get("target_type") not in {"person", "organization"}:
                continue
            target = path.get("target_name", "")
            if not target:
                continue
            score = min(100, int(path.get("strength", 50)) + 12)
            plays.append(
                {
                    "id": self._id("play", "warm_path_probe", target),
                    "title": f"Use warm path to test {target}",
                    "play_type": "warm_path_probe",
                    "priority": self._priority(score),
                    "score": score,
                    "target_type": path.get("target_type"),
                    "target_name": target,
                    "target_role": path.get("relationship", ""),
                    "source_event_id": "",
                    "source_event_title": "",
                    "source_url": "",
                    "decision": f"Use the warmest available path to ask {target} for one useful network read.",
                    "why_now": path.get("why", "") or "Warm paths should be converted into information before cold research expands.",
                    "next_action": path.get("ask", f"Ask {target} for one specific intro or market read."),
                    "success_metric": "One reply with a named person, event, sponsor, or reason this path is weak.",
                    "evidence": [path.get("relationship", ""), path.get("why", "")],
                    "linked_people": [{"name": target}] if path.get("target_type") == "person" else [],
                    "linked_organizations": [target] if path.get("target_type") == "organization" else [],
                    "sponsor_targets": [],
                    "status": "proposed",
                }
            )

        return self._dedupe_action_plays(plays)[:20]

    def _graph(
        self,
        linkedin: dict[str, Any],
        github_projects: list[dict[str, Any]],
        hackathon_projects: list[dict[str, Any]],
        people: list[dict[str, Any]],
        orgs: list[dict[str, Any]],
        clusters: list[dict[str, Any]],
        events: list[dict[str, Any]],
        sponsors: list[dict[str, Any]],
        warm_paths: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
    ) -> dict[str, Any]:
        user_id = self._id("user", linkedin.get("display_name") or "user")
        graph_hackathon_projects = hackathon_projects[:48]
        graph_github_projects = github_projects[:24]
        maker_person_ids = {
            self._id("person", str(maker.get("name") or ""))
            for project in graph_hackathon_projects
            for maker in project.get("makers", [])[:8]
            if self._looks_like_person(str(maker.get("name") or ""))
        }
        graph_people: list[dict[str, Any]] = []
        seen_people: set[str] = set()
        for person in [*people[:40], *[person for person in people if person.get("id") in maker_person_ids]]:
            person_id = str(person.get("id") or "")
            if not person_id or person_id in seen_people:
                continue
            seen_people.add(person_id)
            graph_people.append(person)
            if len(graph_people) >= 90:
                break
        nodes = [
            {
                "id": user_id,
                "type": "user",
                "label": linkedin.get("display_name") or "User",
                "score": 100,
            }
        ]
        nodes.extend({"id": p["id"], "type": "person", "label": p["name"], "score": p.get("gravity", 60)} for p in graph_people)
        nodes.extend({"id": o["id"], "type": "organization", "label": o["name"], "score": o.get("gravity", 55)} for o in orgs[:30])
        nodes.extend(
            {
                "id": project["id"],
                "type": "github_project",
                "label": project["full_name"],
                "score": project.get("score", 55),
            }
            for project in graph_github_projects
        )
        nodes.extend(
            {
                "id": project["id"],
                "type": "hackathon_project",
                "label": project["title"],
                "score": project.get("score", 55),
            }
            for project in graph_hackathon_projects
        )
        nodes.extend({"id": c["id"], "type": "theme", "label": c["label"], "score": c["score"]} for c in clusters)
        nodes.extend({"id": e["id"], "type": "event", "label": e["name"], "score": e["score"]} for e in events)
        if EVENT_SOURCE_CANVAS_ENABLED:
            nodes.extend(
                {
                    "id": e["id"],
                    "type": "source_event",
                    "label": e["title"],
                    "score": e.get("score", 60),
                }
                for e in event_sources[:20]
            )
        nodes.extend({"id": s["id"], "type": "sponsor", "label": s["name"], "score": s["fit_score"]} for s in sponsors)

        node_ids = {node["id"] for node in nodes}
        edges = []
        for project in graph_github_projects:
            edges.append(
                {
                    "id": self._id("edge", user_id, project["id"]),
                    "from": user_id,
                    "to": project["id"],
                    "type": "builder_proof",
                    "strength": project.get("score", 55),
                    "label": "public GitHub project",
                }
            )
            owner = self._clean_org_name(str(project.get("owner") or ""))
            if owner:
                edges.append(
                    {
                        "id": self._id("edge", project["id"], self._id("org", owner)),
                        "from": project["id"],
                        "to": self._id("org", owner),
                        "type": "repo_owner",
                        "strength": project.get("score", 55),
                        "label": "owned by",
                    }
                )
        for project in graph_hackathon_projects:
            edges.append(
                {
                    "id": self._id("edge", user_id, project["id"]),
                    "from": user_id,
                    "to": project["id"],
                    "type": "hackathon_signal",
                    "strength": project.get("score", 55),
                    "label": project.get("platform", "hackathon project"),
                }
            )
            github_project_id = project.get("github_project_id")
            if github_project_id:
                edges.append(
                    {
                        "id": self._id("edge", project["id"], github_project_id),
                        "from": project["id"],
                        "to": github_project_id,
                        "type": "project_repo",
                        "strength": project.get("score", 55),
                        "label": "repository",
                    }
                )
            for maker in project.get("makers", [])[:5]:
                name = str(maker.get("name") or "")
                if self._looks_like_person(name):
                    edges.append(
                        {
                            "id": self._id("edge", project["id"], self._id("person", name)),
                            "from": project["id"],
                            "to": self._id("person", name),
                            "type": "project_maker",
                            "strength": project.get("score", 55),
                            "label": "maker",
                        }
                    )
            for org_name in [project.get("team_name"), project.get("hackathon")]:
                org = self._clean_org_name(str(org_name or ""))
                if org:
                    edges.append(
                        {
                            "id": self._id("edge", project["id"], self._id("org", org)),
                            "from": project["id"],
                            "to": self._id("org", org),
                            "type": "project_org",
                            "strength": project.get("score", 55),
                            "label": "team/program",
                        }
                    )
        for path in warm_paths[:45]:
            target_id = self._id("person" if path["target_type"] == "person" else "org", path["target_name"])
            edges.append(
                {
                    "id": self._id("edge", user_id, target_id),
                    "from": user_id,
                    "to": target_id,
                    "type": "warm_path",
                    "strength": path["strength"],
                    "label": path["relationship"],
                }
            )
        for cluster in clusters:
            for person in cluster.get("people", [])[:8]:
                edges.append({"id": self._id("edge", cluster["id"], person["id"]), "from": cluster["id"], "to": person["id"], "type": "theme_person", "strength": cluster["score"]})
            for org in cluster.get("organizations", [])[:8]:
                edges.append({"id": self._id("edge", cluster["id"], org["id"]), "from": cluster["id"], "to": org["id"], "type": "theme_org", "strength": cluster["score"]})
            for project in cluster.get("github_projects", [])[:8]:
                edges.append({"id": self._id("edge", cluster["id"], project["id"]), "from": cluster["id"], "to": project["id"], "type": "theme_project", "strength": cluster["score"]})
            for project in cluster.get("hackathon_projects", [])[:8]:
                edges.append({"id": self._id("edge", cluster["id"], project["id"]), "from": cluster["id"], "to": project["id"], "type": "theme_hackathon_project", "strength": cluster["score"]})
        for event in events:
            edges.append({"id": self._id("edge", user_id, event["id"]), "from": user_id, "to": event["id"], "type": "can_host", "strength": event["score"]})
            if EVENT_SOURCE_CANVAS_ENABLED:
                for source_event_id in event.get("source_event_ids", [])[:4]:
                    edges.append(
                        {
                            "id": self._id("edge", event["id"], source_event_id),
                            "from": event["id"],
                            "to": source_event_id,
                            "type": "market_example",
                            "strength": event["score"],
                        }
                    )
        if EVENT_SOURCE_CANVAS_ENABLED:
            for source_event in event_sources[:20]:
                for name in source_event.get("organizer_people", [])[:6]:
                    person_id = self._id("person", name)
                    edges.append(
                        {
                            "id": self._id("edge", source_event["id"], person_id),
                            "from": source_event["id"],
                            "to": person_id,
                            "type": "organizer",
                            "strength": source_event.get("score", 60),
                            "label": "hosted by",
                        }
                    )
                for name in source_event.get("organizer_organizations", [])[:6]:
                    org_id = self._id("org", name)
                    edges.append(
                        {
                            "id": self._id("edge", source_event["id"], org_id),
                            "from": source_event["id"],
                            "to": org_id,
                            "type": "presented_by",
                            "strength": source_event.get("score", 60),
                            "label": "presented by",
                        }
                    )
        edges.extend(self._person_relationship_edges(graph_people, graph_hackathon_projects, event_sources, clusters, node_ids))
        for sponsor in sponsors:
            for event_id in sponsor.get("compatible_event_ids", [])[:2]:
                edges.append({"id": self._id("edge", sponsor["id"], event_id), "from": sponsor["id"], "to": event_id, "type": "sponsors", "strength": sponsor["fit_score"]})
        return {"nodes": nodes, "edges": self._dedupe_edges(edges)}

    def _person_relationship_edges(
        self,
        people: list[dict[str, Any]],
        hackathon_projects: list[dict[str, Any]],
        event_sources: list[dict[str, Any]],
        clusters: list[dict[str, Any]],
        node_ids: set[str],
    ) -> list[dict[str, Any]]:
        edges: list[dict[str, Any]] = []
        person_names = {person["name"] for person in people[:80] if person.get("name")}

        for event in event_sources[:24]:
            names = [name for name in event.get("organizer_people", [])[:8] if name in person_names]
            edges.extend(
                self._pair_edges(
                    names,
                    edge_type="co_organizer",
                    label=f"co-organized {event.get('title', 'event')}",
                    strength=int(event.get("score", 60) or 60),
                    node_ids=node_ids,
                )
            )

        for project in hackathon_projects[:24]:
            names = [
                str(maker.get("name") or "")
                for maker in project.get("makers", [])[:8]
                if str(maker.get("name") or "") in person_names
            ]
            edges.extend(
                self._pair_edges(
                    names,
                    edge_type="co_builder",
                    label=f"built {project.get('title', 'project')}",
                    strength=int(project.get("score", 60) or 60),
                    node_ids=node_ids,
                )
            )

        for cluster in clusters[:8]:
            names = [person.get("name", "") for person in cluster.get("people", [])[:10]]
            edges.extend(
                self._pair_edges(
                    [name for name in names if name in person_names],
                    edge_type="shared_theme",
                    label=cluster.get("label", "shared theme"),
                    strength=int(cluster.get("score", 60) or 60),
                    node_ids=node_ids,
                    max_pairs=10,
                )
            )

        people_by_org: dict[str, list[str]] = {}
        for person in people[:80]:
            org = self._clean_org_name(str(person.get("organization") or ""))
            name = str(person.get("name") or "")
            if org and name:
                people_by_org.setdefault(org, []).append(name)
        for org, names in people_by_org.items():
            edges.extend(
                self._pair_edges(
                    names[:10],
                    edge_type="same_organization",
                    label=f"same organization: {org}",
                    strength=58,
                    node_ids=node_ids,
                    max_pairs=8,
                )
            )
        return edges

    def _pair_edges(
        self,
        names: list[str],
        *,
        edge_type: str,
        label: str,
        strength: int,
        node_ids: set[str],
        max_pairs: int = 12,
    ) -> list[dict[str, Any]]:
        clean_names = self._dedupe([name for name in names if self._looks_like_person(name)], 12)
        edges = []
        for left_index, left in enumerate(clean_names):
            for right in clean_names[left_index + 1 :]:
                left_id = self._id("person", left)
                right_id = self._id("person", right)
                if left_id not in node_ids or right_id not in node_ids:
                    continue
                edges.append(
                    {
                        "id": self._id("edge", edge_type, left_id, right_id, label),
                        "from": left_id,
                        "to": right_id,
                        "type": edge_type,
                        "strength": max(35, min(100, strength)),
                        "label": label[:90],
                    }
                )
                if len(edges) >= max_pairs:
                    return edges
        return edges

    def _persist_decisions(self, data: dict[str, Any], analysis_id: str) -> list[dict[str, Any]]:
        stored = []
        for event in data.get("event_concepts", [])[:3]:
            stored.append(
                self.storage.create_decision(
                    {
                        "entity_name": event["name"],
                        "entity_type": "event_concept",
                        "status": "investigating",
                        "conviction": event["score"],
                        "recommendation": f"Pilot {event['name']} as a small room before scaling.",
                        "thesis": event["why_this_room"],
                        "rationale": event["sponsor_value"],
                        "next_action": "Pre-sell the concept to eight warm-path people and two sponsor candidates.",
                        "evidence": [event["why_this_room"], event["sponsor_value"]],
                        "risks": ["Network may be too diffuse without a strong anchor guest.", "Sponsor value must be specific, not just logo exposure."],
                        "people": [{"name": name} for name in event.get("anchor_people", [])[:6]],
                        "source": {"analysis_id": analysis_id, "event_id": event["id"]},
                        "analysis_id": analysis_id,
                    }
                )
            )
        for sponsor in data.get("sponsor_hypotheses", [])[:4]:
            stored.append(
                self.storage.create_decision(
                    {
                        "entity_name": sponsor["name"],
                        "entity_type": "sponsor_hypothesis",
                        "status": "investigating",
                        "conviction": sponsor["fit_score"],
                        "recommendation": sponsor["first_ask"],
                        "thesis": sponsor["why_compatible"],
                        "rationale": sponsor["activation"],
                        "next_action": "Send a short sponsor validation message through the warmest path.",
                        "evidence": [sponsor["why_compatible"], sponsor.get("warm_path", "")],
                        "risks": ["Sponsor may prefer recruiting, sales, or brand value; ask must match their incentive."],
                        "people": [],
                        "source": {"analysis_id": analysis_id, "sponsor_id": sponsor["id"]},
                        "analysis_id": analysis_id,
                    }
                )
            )
        for play in data.get("action_plays", [])[:5]:
            stored.append(
                self.storage.create_decision(
                    {
                        "entity_name": play["target_name"],
                        "entity_type": f"action_play:{play['play_type']}",
                        "status": "reach_out" if play["play_type"] in {"organizer_outreach", "warm_path_probe"} else "investigating",
                        "conviction": play["score"],
                        "recommendation": play["decision"],
                        "thesis": play["why_now"],
                        "rationale": play.get("why_now", ""),
                        "next_action": play["next_action"],
                        "note": play.get("success_metric", ""),
                        "evidence": play.get("evidence", []),
                        "risks": [
                            "The target may not respond without a warm path.",
                            "Organizer signal can be noisy unless validated with named attendees or repeat behavior.",
                        ],
                        "people": play.get("linked_people", []),
                        "source": {
                            "analysis_id": analysis_id,
                            "play_id": play["id"],
                            "source_event_id": play.get("source_event_id", ""),
                            "source_url": play.get("source_url", ""),
                        },
                        "analysis_id": analysis_id,
                    }
                )
            )
        return [item for item in stored if item]

    def _first_profile_name(self, lines: list[str]) -> str:
        blocked = {
            "LinkedIn",
            "Top Content",
            "People",
            "Learning",
            "Jobs",
            "Games",
            "Get the app",
            "Sign in",
            "Join now",
            "Accept",
            "Reject",
            "Accept Reject",
        }
        for line in lines[:80]:
            if line in blocked or "LinkedIn" in line or "Sign in" in line:
                continue
            if 1 <= len(line.split()) <= 4 and not any(char in line for char in ["@", "://"]):
                return line
        return ""

    def _invalid_profile_name(self, value: str) -> bool:
        lowered = value.strip().lower()
        return (
            not lowered
            or lowered == "unknown person"
            or lowered
            in {
                "top content",
                "people",
                "learning",
                "jobs",
                "games",
                "get the app",
                "accept",
                "reject",
                "accept reject",
            }
            or "skip to main content" in lowered
            or "cookie" in lowered
        )

    def _name_from_title(self, title: str) -> str:
        return title.split(" - ", 1)[0].strip() if title else ""

    def _headline_from_title(self, title: str, name: str) -> str:
        clean = title.replace("| LinkedIn", "").strip()
        if " - " in clean:
            parts = [part.strip() for part in clean.split(" - ") if part.strip()]
            if parts and parts[0].lower() == name.lower():
                return " - ".join(parts[1:])
        return clean

    def _current_company(self, markdown: str) -> str:
        company_matches = re.findall(r"\[([^\]]+)\]\(https://www\.linkedin\.com/company/[^)]+", markdown)
        for name in company_matches:
            clean = self._clean_line(name)
            if clean and clean.lower() not in {"linkedin", "top content"}:
                return clean
        return ""

    def _activity_posts(self, markdown: str, display_name: str) -> list[dict[str, Any]]:
        blocks = re.split(r"\[public\\?_profile\\?__posts\]", markdown)
        posts = []
        for block in blocks[:8]:
            text = self._clean_line(re.sub(r"\[[^\]]+\]\([^)]+\)", "", block))
            if len(text) < 160 or display_name not in text[:400]:
                continue
            reactions = self._regex_value(block, r"\]\((?:[^)]*)\)\s*\n\n(\d+[Kk]?)\s*(?:\[\d+ Comments|Comments)")
            comments = self._regex_value(block, r"(\d+)\s+Comments")
            posts.append(
                {
                    "id": self._id("post", text[:90]),
                    "summary": text[:700],
                    "reactions": reactions,
                    "comments": comments,
                    "people": [item["name"] for item in self._linked_people(block, display_name)[:12]],
                    "organizations": [item["name"] for item in self._linked_organizations(block)[:12]],
                    "hashtags": self._hashtags(block)[:12],
                }
            )
        return posts[:6]

    def _linked_people(self, markdown: str, display_name: str) -> list[dict[str, str]]:
        people = []
        for label, url in re.findall(r"\[([^\]]{2,80})\]\((https?://[^)]*linkedin\.com/in/[^)]*)\)", markdown):
            name = self._clean_line(label)
            if not self._looks_like_person(name) or name.lower() == display_name.lower():
                continue
            people.append({"name": name, "url": url.split("?")[0]})
        return self._dedupe_named(people)

    def _linked_organizations(self, markdown: str) -> list[dict[str, str]]:
        orgs = []
        for label, url in re.findall(r"\[([^\]]{2,90})\]\((https?://[^)]*linkedin\.com/company/[^)]*)\)", markdown):
            name = self._clean_line(label)
            if not name or name.lower() == "linkedin":
                continue
            orgs.append({"name": name, "url": url.split("?")[0]})
        return self._dedupe_named(orgs)

    def _hashtags(self, markdown: str) -> list[str]:
        return self._dedupe([match.lower() for match in re.findall(r"#([A-Za-z0-9_+-]+)", markdown)], 30)

    def _similar_profiles(self, lines: list[str]) -> list[dict[str, str]]:
        profiles = []
        if "Other similar profiles" not in lines:
            return profiles
        start = lines.index("Other similar profiles")
        window = lines[start + 1 : start + 80]
        for idx, line in enumerate(window):
            if self._looks_like_person(line):
                company = window[idx + 1] if idx + 1 < len(window) else ""
                profiles.append({"name": line, "company": company})
        return profiles[:10]

    def _best_profile_result(self, search_results: list[dict[str, str]]) -> dict[str, str]:
        for result in search_results:
            if "linkedin.com/in/" in result.get("url", ""):
                return result
        return search_results[0] if search_results else {}

    def _location_from_snippet(self, description: str) -> str:
        match = re.search(
            r"([A-Z][A-Za-z .'-]+(?:Metropolitan Area|Area|,\s*[A-Z]{2}|, United States))",
            description,
        )
        return match.group(1).strip() if match else ""

    def _company_from_snippet(self, description: str, location: str) -> str:
        pieces = [piece.strip() for piece in description.split(".") if piece.strip()]
        blocked = {
            "see your",
            "see your mutual connections",
            "software engineer",
            "hackathon enthusiast",
            "biotech hobbyist",
        }
        if location:
            for index, piece in enumerate(pieces):
                if location.lower() in piece.lower() and index > 0:
                    candidate = pieces[index - 1]
                    if candidate.lower() not in blocked and len(candidate.split()) <= 5:
                        return candidate
        for piece in pieces:
            lowered = piece.lower()
            if lowered in blocked or "followers" in lowered or "connections" in lowered:
                continue
            if 1 <= len(piece.split()) <= 4 and piece[:1].isupper():
                return piece
        return ""

    def _event_lines(self, markdown: str) -> list[str]:
        lines = []
        blocked = {
            "[",
            "]",
            "[]",
            "\\[",
            "\\]",
            "Sign In",
            "Discover Events",
            "Discover",
            "Pricing",
            "Help",
            "Contact the Host",
            "Report Event",
            "Subscribe",
        }
        for line in markdown.splitlines():
            clean = self._clean_line(line).strip("\\[]")
            clean = re.sub(r"^\s*Avatar for\s+", "", clean)
            clean = re.sub(r"^\s*Cover Image for\s+", "", clean)
            clean = clean.strip()
            if (
                not clean
                or clean in blocked
                or clean.startswith(("http", "(", "/", "?"))
                or "?k=c" in clean
                or clean in {"(", ")", "(/)"}
            ):
                continue
            lines.append(clean)
        return lines

    def _event_platform(self, url: str) -> str:
        host = urlparse(url).netloc.lower().removeprefix("www.")
        if host in {"lu.ma", "luma.com"}:
            return "Lu.ma"
        if host == "cerebralvalley.ai":
            return "Cerebral Valley"
        return host or "event source"

    def _event_source_kind(self, url: str) -> str:
        parsed = urlparse(url)
        path = parsed.path.lower()
        if "/u/" in path:
            return "community"
        if "/calendar/" in path or path.rstrip("/") == "/events":
            return "calendar"
        return "event"

    def _event_title(self, lines: list[str], platform: str) -> str:
        for line in lines[:20]:
            clean = line.replace("· Luma", "").replace("| Luma", "").strip()
            if not clean or clean.lower() in {"events", "search", "registration"}:
                continue
            if "Cover Image" in clean or "Sign In" in clean:
                continue
            if len(clean) <= 120:
                return clean
        return ""

    def _section_items(
        self,
        lines: list[str],
        start_label: str,
        end_labels: list[str],
        *,
        limit: int,
        item_kind: str,
    ) -> list[str]:
        lowered = [line.lower() for line in lines]
        if start_label.lower() not in lowered:
            return []
        start = lowered.index(start_label.lower()) + 1
        end = len(lines)
        stop_set = {label.lower() for label in end_labels}
        for index in range(start, len(lines)):
            if lines[index].lower() in stop_set:
                end = index
                break
        items = []
        for line in lines[start:end]:
            clean = self._clean_line(line)
            if not self._looks_like_event_item(clean, item_kind):
                continue
            items.append(clean)
            if len(items) >= limit:
                break
        return self._dedupe(items, limit)

    def _looks_like_event_item(self, value: str, item_kind: str) -> bool:
        clean = self._clean_line(value)
        if not clean or len(clean) > 90:
            return False
        lowered = clean.lower()
        blocked_terms = [
            "instagram",
            "x.com",
            "welcome",
            "request to join",
            "join waitlist",
            "you will be asked",
            "registration",
            "past event",
            "event full",
            "about event",
            "location",
            "image",
            "report",
        ]
        if any(term in lowered for term in blocked_terms):
            return False
        if item_kind == "person":
            return self._looks_like_event_person(clean)
        return bool(self._clean_org_name(clean)) and len(clean.split()) <= 8

    def _looks_like_event_person(self, value: str) -> bool:
        clean = self._clean_line(value)
        if not clean or len(clean) > 60:
            return False
        lowered = clean.lower()
        if any(
            term in lowered
            for term in [
                "event",
                "ai",
                "crypto @",
                "frontier tower",
                "cerebral valley",
                "local &",
                "new york",
                "toronto",
                "san francisco",
                "london",
            ]
        ):
            return False
        parts = clean.split()
        if len(parts) == 1:
            return parts[0][:1].isupper() and len(parts[0]) >= 3
        return 2 <= len(parts) <= 4 and all(part[:1].isupper() for part in parts if part[:1].isalpha())

    def _event_location(self, lines: list[str]) -> str:
        lowered = [line.lower() for line in lines]
        if "location" in lowered:
            start = lowered.index("location") + 1
            for line in lines[start : start + 5]:
                if self._looks_like_location(line):
                    return line
        for line in lines[:120]:
            if self._looks_like_location(line):
                return line
        return ""

    def _looks_like_location(self, value: str) -> bool:
        lowered = value.lower()
        return any(term in lowered for term in ["san francisco", "palo alto", "new york", "register to see address", "market street", "ferry building"])

    def _first_present(self, lines: list[str], values: list[str]) -> str:
        line_set = {line.lower(): line for line in lines}
        for value in values:
            if value.lower() in line_set:
                return line_set[value.lower()]
        return ""

    def _event_temporal_context(self, lines: list[str]) -> dict[str, Any]:
        explicit_status = self._first_present(lines, ["Past Event", "Event Full", "Registration", "Request to Join", "Join Waitlist"])
        date_text = self._event_date_text(lines)
        starts_at = self._parse_event_date(date_text)
        now = datetime.now(timezone.utc)
        lowered = " ".join(lines[:80]).lower()
        if "past event" in lowered or explicit_status.lower() == "past event":
            temporal_status = "past"
        elif starts_at is not None:
            temporal_status = "future" if starts_at.date() >= now.date() else "past"
        elif explicit_status.lower() in {"registration", "request to join", "join waitlist", "event full"}:
            temporal_status = "future"
        elif "upcoming" in lowered:
            temporal_status = "future"
        else:
            temporal_status = "unknown"

        status = explicit_status
        if not status and temporal_status == "future":
            status = "Upcoming"
        if not status and temporal_status == "past":
            status = "Past Event"
        return {
            "status": status,
            "temporal_status": temporal_status,
            "date_text": date_text,
            "starts_at": starts_at.isoformat() if starts_at else None,
        }

    def _event_date_text(self, lines: list[str]) -> str:
        month_pattern = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
        for line in lines[:120]:
            clean = self._clean_line(line)
            if re.search(rf"\b{month_pattern}\b", clean, flags=re.IGNORECASE) and re.search(r"\b\d{1,2}\b", clean):
                return clean[:140]
            if re.search(r"\b(today|tomorrow)\b", clean, flags=re.IGNORECASE):
                return clean[:140]
        return ""

    def _parse_event_date(self, value: str) -> datetime | None:
        clean = self._clean_line(value)
        if not clean:
            return None
        now = datetime.now(timezone.utc)
        lowered = clean.lower()
        if "today" in lowered:
            return now
        if "tomorrow" in lowered:
            return now + timedelta(days=1)

        month_pattern = r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
        match = re.search(rf"\b{month_pattern}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?\b", clean, flags=re.IGNORECASE)
        if not match:
            match = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{month_pattern}(?:,?\s+(\d{{4}}))?\b", clean, flags=re.IGNORECASE)
            if match:
                day = int(match.group(1))
                month_name = match.group(2)
                year_text = match.group(3)
            else:
                return None
        else:
            month_name = match.group(1)
            day = int(match.group(2))
            year_text = match.group(3)

        month = MONTH_LOOKUP.get(month_name.lower()[:3]) or MONTH_LOOKUP.get(month_name.lower())
        if not month:
            return None
        year = int(year_text) if year_text else now.year
        try:
            parsed = datetime(year, month, day, tzinfo=timezone.utc)
        except ValueError:
            return None
        if not year_text and parsed.date() < (now - timedelta(days=14)).date() and "past event" not in lowered:
            parsed = datetime(year + 1, month, day, tzinfo=timezone.utc)
        return parsed

    def _event_type(self, title: str, description: str) -> str:
        text = f"{title} {description}".lower()
        if "hackathon" in text:
            return "hackathon"
        if "demo" in text:
            return "demo night"
        if "summit" in text:
            return "summit"
        if "mixer" in text or "social" in text:
            return "mixer"
        if "salon" in text:
            return "salon"
        if "meetup" in text:
            return "meetup"
        if "calendar" in text:
            return "event calendar"
        return "community event"

    def _event_themes(self, text: str) -> list[str]:
        lowered = text.lower()
        themes = []
        for label, terms in {
            "AI agents": ["agent", "automation", "autonomous"],
            "open source": ["open-source", "open source", "oss"],
            "hackathon": ["hackathon", "build", "demo"],
            "founders": ["founder", "startup", "vc", "investor"],
            "sponsors": ["sponsor", "credits", "support"],
            "community": ["community", "meet", "network"],
        }.items():
            if any(term in lowered for term in terms):
                themes.append(label)
        return themes[:6]

    def _event_source_score(
        self,
        title: str,
        description: str,
        organizer_people: list[str],
        organizer_orgs: list[str],
        source_kind: str,
        temporal_status: str = "unknown",
    ) -> int:
        text = f"{title} {description}".lower()
        score = 52
        score += min(18, len(organizer_people) * 4 + len(organizer_orgs) * 3)
        if source_kind == "community":
            score += 8
        if any(term in text for term in ["ai", "agent", "hackathon", "founder", "startup", "demo"]):
            score += 12
        if any(term in text for term in ["openai", "anthropic", "foundry", "sponsor", "credits"]):
            score += 8
        if temporal_status == "future":
            score += 14
        elif temporal_status == "past":
            score -= 12
        return max(0, min(100, score))

    def _event_organizer_map(self, event_sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
        organizers: dict[str, dict[str, Any]] = {}
        for event in event_sources:
            for name in event.get("organizer_people", []):
                key = self._id("person", name)
                item = organizers.setdefault(
                    key,
                    {
                        "id": key,
                        "name": name,
                        "type": "person",
                        "events": [],
                        "score": 0,
                    },
                )
                item["events"].append({"id": event["id"], "title": event["title"], "source_url": event["source_url"]})
                item["score"] = max(int(item["score"]), int(event.get("score", 0)))
            for name in event.get("organizer_organizations", []):
                key = self._id("org", name)
                item = organizers.setdefault(
                    key,
                    {
                        "id": key,
                        "name": name,
                        "type": "organization",
                        "events": [],
                        "score": 0,
                    },
                )
                item["events"].append({"id": event["id"], "title": event["title"], "source_url": event["source_url"]})
                item["score"] = max(int(item["score"]), int(event.get("score", 0)))
        return sorted(organizers.values(), key=lambda item: (len(item["events"]), item["score"]), reverse=True)

    def _section_text(self, lines: list[str], start_label: str, end_labels: list[str], *, limit: int) -> str:
        if start_label not in lines:
            return ""
        start = lines.index(start_label) + 1
        end = len(lines)
        for label in end_labels:
            if label in lines[start:]:
                end = min(end, start + lines[start:].index(label))
        text = " ".join(line for line in lines[start:end] if "Sign in" not in line and "Password" not in line)
        return text[:limit]

    def _cluster_summary(
        self,
        label: str,
        hits: list[str],
        people: list[dict[str, Any]],
        orgs: list[dict[str, Any]],
        projects: list[dict[str, Any]],
    ) -> str:
        pieces = []
        if hits:
            pieces.append(f"Keyword evidence: {', '.join(hits[:5])}.")
        if people:
            pieces.append(f"People nearby: {', '.join(person['name'] for person in people[:4])}.")
        if orgs:
            pieces.append(f"Organizations nearby: {', '.join(org['name'] for org in orgs[:4])}.")
        if projects:
            project_names = [
                str(project.get("full_name") or project.get("title") or project.get("name") or "")
                for project in projects[:3]
            ]
            pieces.append(f"Builder proof: {', '.join(name for name in project_names if name)}.")
        return f"{label} is a plausible network position. " + " ".join(pieces)

    def _audience_for_cluster(self, cluster: dict[str, Any]) -> str:
        label = cluster["label"].lower()
        if "science" in label:
            return "scientific tool builders, lab operators, AI-for-research hackers, and early sponsors"
        if "defense" in label or "robotics" in label:
            return "dual-use founders, robotics engineers, procurement-literate operators, and deep-tech investors"
        if "hackathon" in label:
            return "hackathon winners, technical founders, devtool teams, and community sponsors"
        if "content" in label:
            return "AI content builders, creator-tool hackers, and growth/product sponsors"
        return "technical builders, founders, operators, and sponsor-side ecosystem leads"

    def _format_for_budget(self, budget: str, event_type: str) -> str:
        if budget == "premium":
            return f"40-person curated {event_type} with food, sponsor remarks, demos, and a post-event intelligence memo."
        if budget == "moderate":
            return f"25-person {event_type} with one sponsor, three demos, and structured intro cards."
        return f"12-18 person {event_type} in a borrowed room or partner venue; validate demand before production spend."

    def _sponsor_value(self, cluster: dict[str, Any]) -> str:
        return (
            f"A sponsor gets direct access to a curated room around {cluster['label']}, plus a readable map of people, "
            "projects, hiring/pilot needs, and follow-up opportunities."
        )

    def _sponsor_reason(self, name: str, candidate: dict[str, Any], hits: list[str], warm: bool) -> str:
        hit_text = f" Theme fit: {', '.join(hits)}." if hits else ""
        warm_text = " There is a warm or public-network path." if warm else ""
        return f"{name} fits as a {candidate.get('type', 'sponsor')} because the event creates concentrated access to relevant builders.{hit_text}{warm_text}"

    def _activation_for_sponsor(self, candidate: dict[str, Any]) -> str:
        sponsor_type = str(candidate.get("type", "")).lower()
        if "venue" in sponsor_type:
            return "Venue sponsorship, founder access, and post-event ecosystem brief."
        if "venture" in sponsor_type:
            return "Dealflow lens, founder access, and a private follow-up list of high-signal people."
        if "developer" in sponsor_type or "tool" in sponsor_type or "ai" in sponsor_type:
            return "Demo credits, API/product feedback, hiring signal, and developer advocacy content."
        return "Small cash or in-kind support in exchange for curated access and sponsor-relevant insights."

    def _warm_path_for(self, name: str, warm_paths: list[dict[str, Any]]) -> str:
        for path in warm_paths:
            if name.lower() in " ".join(str(item) for item in path.get("path", [])).lower():
                return " -> ".join(path["path"])
        return "Needs one warm intro or public-context opener."

    def _compatible_sponsors_for_event(
        self,
        source_event: dict[str, Any],
        sponsors: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        text = self._blob(source_event).lower()
        compatible = []
        for sponsor in sponsors:
            sponsor_text = self._blob(sponsor).lower()
            if any(term in text for term in self._terms(sponsor_text)) or any(
                str(term).lower() in sponsor_text for term in source_event.get("themes", [])
            ):
                compatible.append(sponsor)
        return compatible or sponsors[:2]

    def _compatible_sponsors_for_project(
        self,
        project: dict[str, Any],
        sponsors: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        text = self._blob(project).lower()
        compatible = []
        for sponsor in sponsors:
            sponsor_text = self._blob(sponsor).lower()
            if any(term in text for term in self._terms(sponsor_text)) or any(
                str(term).lower() in sponsor_text for term in project.get("signals", [])
            ):
                compatible.append(sponsor)
        return compatible or sponsors[:2]

    def _priority(self, score: int) -> str:
        if score >= 82:
            return "high"
        if score >= 65:
            return "medium"
        return "low"

    def _network_text(
        self,
        linkedin: dict[str, Any],
        github: dict[str, Any],
        people: list[dict[str, Any]],
        organizations: list[dict[str, Any]],
        request: NetworkEcosystemRequest,
        event_sources: list[dict[str, Any]],
        github_projects: list[dict[str, Any]],
        hackathon_projects: list[dict[str, Any]],
    ) -> str:
        return " ".join(
            [
                request.location,
                " ".join(request.goals),
                self._blob(linkedin),
                self._blob(github),
                " ".join(self._blob(post) for post in linkedin.get("activity", [])),
                " ".join(self._blob(person) for person in people[:120]),
                " ".join(self._blob(org) for org in organizations[:80]),
                " ".join(self._blob(event) for event in event_sources[:40]),
                " ".join(self._blob(project) for project in github_projects[:40]),
                " ".join(self._blob(project) for project in hackathon_projects[:40]),
            ]
        ).lower()

    def _coalesce(self, row: dict[str, str], keys: list[str]) -> str:
        lower_row = {str(key).strip().lower(): str(value or "").strip() for key, value in row.items()}
        for key in keys:
            value = lower_row.get(key.lower())
            if value:
                return value
        return ""

    def _first_match(self, lines: list[str], patterns: list[str]) -> str:
        for line in lines:
            for pattern in patterns:
                if re.fullmatch(pattern, line):
                    return line
        return ""

    def _regex_value(self, text: str, pattern: str) -> str:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        return match.group(1).strip() if match else ""

    def _looks_like_person(self, value: str) -> bool:
        clean = self._clean_line(value)
        if not clean or "." in clean:
            return False
        lowered = clean.lower()
        if any(
            term in lowered
            for term in [
                "company",
                "profile",
                "activity",
                "linkedin",
                "followers",
                "connections",
                "login",
                "tools",
                "startup",
                "spinoffs",
                "home page",
                "library",
                "menu",
                "privacy",
                "terms",
                "copyright",
            ]
        ):
            return False
        parts = clean.split()
        return 2 <= len(parts) <= 4 and all(part[:1].isupper() for part in parts if part[:1].isalpha())

    def _clean_line(self, value: str) -> str:
        value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
        value = re.sub(r"https?://\S+", "", value)
        value = re.sub(r"[_*`#>]+", " ", value)
        value = re.sub(r"\s+", " ", value).strip(" -:|")
        return value.strip()

    def _terms(self, value: str) -> list[str]:
        return [term for term in re.split(r"[^a-zA-Z0-9]+", value.lower()) if len(term) >= 3][:8]

    def _clean_org_name(self, value: str) -> str:
        clean = self._clean_line(value)
        lowered = clean.lower()
        if clean.startswith(("(", "/", "?")) or "?k=c" in clean or clean in {"(", ")", "(/)"}:
            return ""
        if lowered in {"company", "organization", "spinoffs + startups", "homepage"}:
            return ""
        if any(term in lowered for term in ["home page", "library", "login", "privacy", "terms"]):
            return ""
        return clean

    def _blob(self, value: Any) -> str:
        if isinstance(value, dict):
            return " ".join(self._blob(item) for item in value.values())
        if isinstance(value, list):
            return " ".join(self._blob(item) for item in value)
        return str(value or "")

    def _average(self, values: list[int], default: int) -> int:
        cleaned = [int(value) for value in values if int(value) > 0]
        return round(sum(cleaned) / len(cleaned)) if cleaned else default

    def _dedupe_named(self, values: list[dict[str, str]]) -> list[dict[str, str]]:
        seen = set()
        result = []
        for value in values:
            key = value["name"].lower()
            if key in seen:
                continue
            seen.add(key)
            result.append(value)
        return result

    def _dedupe(self, values: list[str], limit: int) -> list[str]:
        if limit <= 0:
            return []
        seen = set()
        result = []
        for value in values:
            clean = str(value).strip()
            if not clean or clean.lower() in seen:
                continue
            seen.add(clean.lower())
            result.append(clean)
            if len(result) >= limit:
                break
        return result

    def _dedupe_results(self, values: list[dict[str, str]]) -> list[dict[str, str]]:
        seen = set()
        result = []
        for value in values:
            key = value.get("url", "").split("?")[0].rstrip("/")
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(value)
        return result

    def _dedupe_event_sources(self, values: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = set()
        result = []
        for value in values:
            key = str(value.get("source_url") or value.get("id") or "").split("?")[0].rstrip("/")
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(value)
        return sorted(result, key=self._event_source_sort_key)

    def _event_source_sort_key(self, item: dict[str, Any]) -> tuple[int, int, str]:
        temporal_rank = {"future": 0, "unknown": 1, "past": 2}.get(str(item.get("temporal_status") or "unknown"), 1)
        return (temporal_rank, -int(item.get("score", 0) or 0), str(item.get("starts_at") or ""))

    def _dedupe_action_plays(self, values: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = set()
        result = []
        for value in sorted(values, key=lambda item: int(item.get("score", 0)), reverse=True):
            key = (
                value.get("play_type"),
                value.get("target_name"),
                value.get("source_event_title") or value.get("source_event_id"),
            )
            if key in seen:
                continue
            seen.add(key)
            value["evidence"] = [item for item in value.get("evidence", []) if item]
            result.append(value)
        return result

    def _dedupe_edges(self, edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = set()
        result = []
        for edge in edges:
            key = edge["id"]
            if key in seen:
                continue
            seen.add(key)
            result.append(edge)
        return result

    def _id(self, prefix: str, *parts: Any) -> str:
        raw = "|".join(str(part) for part in parts)
        return f"{prefix}_{hashlib.sha1(raw.lower().encode('utf-8')).hexdigest()[:12]}"


class PeopleProfileDiscoverySubagent:
    """Focused BrightData worker for public LinkedIn/GitHub discovery.

    It receives only compact person records and returns profile candidates. The
    network agent then merges those links back into people before graph
    synthesis.
    """

    def __init__(self, network_agent: NetworkEcosystemAgent) -> None:
        self.agent = network_agent
        self.storage = network_agent.storage
        self.brightdata = network_agent.brightdata

    def run(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        people: list[dict[str, Any]],
    ) -> dict[str, Any]:
        candidates = self._candidate_people(people, int(getattr(request, "max_people_profile_searches", 28) or 28))
        search_plan = self._search_plan(candidates)
        self.storage.add_event(
            job_id,
            "People Profile Discovery Subagent",
            "started",
            "Searching public LinkedIn and GitHub profiles for discovered people.",
            {"candidates": len(candidates), "queries": len(search_plan)},
        )
        matches_by_id: dict[str, dict[str, Any]] = {
            candidate["id"]: {
                "person_id": candidate["id"],
                "name": candidate["name"],
                "organization": candidate.get("organization", ""),
                "role": candidate.get("role", ""),
                "linkedin_url": candidate.get("linkedin_url", ""),
                "github_url": self.agent._canonical_github_profile_url(candidate.get("github_url", "")),
                "linkedin_score": 0,
                "github_score": 0,
                "linkedin_evidence": "",
                "github_evidence": "",
            }
            for candidate in candidates
        }

        for index in range(0, len(search_plan), 5):
            batch = search_plan[index : index + 5]
            try:
                payloads = self.brightdata.search_engine_batch(
                    [
                        {"query": item["query"], "engine": "google", "geo_location": "us"}
                        for item in batch
                    ]
                )
                batch_matches = 0
                for offset, item in enumerate(batch):
                    payload = payloads[offset] if offset < len(payloads) else {}
                    results = self.agent._dedupe_results(self.agent._search_results(payload))
                    best = self._best_result(item, results)
                    if not best:
                        continue
                    match = matches_by_id[item["person_id"]]
                    if item["platform"] == "linkedin" and int(best["score"]) > int(match.get("linkedin_score", 0)):
                        match["linkedin_url"] = best["url"]
                        match["linkedin_score"] = best["score"]
                        match["linkedin_evidence"] = best["evidence"]
                        batch_matches += 1
                    if item["platform"] == "github" and int(best["score"]) > int(match.get("github_score", 0)):
                        match["github_url"] = best["url"]
                        match["github_score"] = best["score"]
                        match["github_evidence"] = best["evidence"]
                        batch_matches += 1
                self.storage.update_job(
                    job_id,
                    progress={
                        "stage": "people_profile_discovery:search",
                        "percent": min(69, 67 + (index // 5) + 1),
                    },
                )
                self.storage.add_event(
                    job_id,
                    "People Profile Discovery Subagent",
                    "search_batch_completed",
                    "Completed a public profile search batch.",
                    {
                        "batch": (index // 5) + 1,
                        "total_batches": (len(search_plan) + 4) // 5,
                        "queries": [item["query"] for item in batch],
                        "matches": batch_matches,
                    },
                )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "People Profile Discovery Subagent",
                    "search_batch_failed",
                    "Public profile search batch failed.",
                    {"error": str(exc), "queries": [item["query"] for item in batch]},
                )

        matches: list[dict[str, Any]] = []
        for match in matches_by_id.values():
            linkedin_score = int(match.get("linkedin_score", 0) or 0)
            github_score = int(match.get("github_score", 0) or 0)
            if linkedin_score <= 0 and github_score <= 0:
                continue
            match["confidence"] = min(100, max(linkedin_score, github_score, (linkedin_score + github_score) // 2))
            matches.append(match)
        matches = sorted(matches, key=lambda item: int(item.get("confidence", 0) or 0), reverse=True)
        result = {
            "agent": "People Profile Discovery Subagent",
            "search_plan": search_plan,
            "matches": matches,
            "people_enriched": len(matches),
            "linkedin_matches": sum(1 for match in matches if match.get("linkedin_url")),
            "github_matches": sum(1 for match in matches if match.get("github_url")),
        }
        self.storage.add_event(
            job_id,
            "People Profile Discovery Subagent",
            "completed",
            "Public people profile discovery completed.",
            {
                "candidates": len(candidates),
                "queries": len(search_plan),
                "people_enriched": result["people_enriched"],
                "linkedin_matches": result["linkedin_matches"],
                "github_matches": result["github_matches"],
            },
        )
        return result

    def _candidate_people(self, people: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
        candidates: list[dict[str, Any]] = []
        seen = set()
        preferred_sources = {
            "hackathon_project_creator",
            "event_source_organizer",
            "public_github_profile",
            "public_linkedin_activity",
            "linkedin_connection_csv",
        }
        ranked = sorted(
            [person for person in people if isinstance(person, dict)],
            key=lambda person: (
                1 if str(person.get("source") or "") in preferred_sources else 0,
                int(person.get("gravity", 0) or 0),
            ),
            reverse=True,
        )
        for person in ranked:
            name = self.agent._clean_line(str(person.get("name") or ""))
            if not name or not self.agent._looks_like_person(name):
                continue
            key = self.agent._person_lookup_key(name)
            if key in seen:
                continue
            needs_linkedin = not self.agent._is_linkedin_profile_url(str(person.get("linkedin_url") or ""))
            needs_github = not self.agent._is_github_profile_url(str(person.get("github_url") or ""))
            if not needs_linkedin and not needs_github:
                continue
            seen.add(key)
            candidates.append(
                {
                    "id": str(person.get("id") or self.agent._id("person", name)),
                    "name": name,
                    "role": str(person.get("role") or ""),
                    "organization": str(person.get("organization") or ""),
                    "linkedin_url": str(person.get("linkedin_url") or ""),
                    "github_url": str(person.get("github_url") or ""),
                    "needs_linkedin": needs_linkedin,
                    "needs_github": needs_github,
                    "gravity": int(person.get("gravity", 0) or 0),
                }
            )
            if len(candidates) >= limit:
                break
        return candidates

    def _search_plan(self, candidates: list[dict[str, Any]]) -> list[dict[str, str]]:
        plan: list[dict[str, str]] = []
        for person in candidates:
            name = person["name"]
            org = self.agent._clean_org_name(str(person.get("organization") or ""))
            role = self.agent._clean_line(str(person.get("role") or ""))
            context = org or role
            quoted_name = self.agent._query_quote(name)
            if person.get("needs_linkedin"):
                query = f"site:linkedin.com/in {quoted_name}"
                if context:
                    query = f"{query} {self.agent._query_quote(context)}"
                plan.append(
                    {
                        "person_id": person["id"],
                        "name": name,
                        "platform": "linkedin",
                        "query": query,
                    }
                )
            if person.get("needs_github"):
                query = f"site:github.com {quoted_name} \"Follow\" \"Repositories\""
                if context:
                    query = f"{query} {self.agent._query_quote(context)}"
                plan.append(
                    {
                        "person_id": person["id"],
                        "name": name,
                        "platform": "github",
                        "query": query,
                    }
                )
        return self._dedupe_plan(plan, 240)

    def _best_result(self, item: dict[str, str], results: list[dict[str, str]]) -> dict[str, Any] | None:
        best: dict[str, Any] | None = None
        for result in results:
            scored = self._score_result(item, result)
            if not scored:
                continue
            if best is None or int(scored["score"]) > int(best["score"]):
                best = scored
        return best

    def _score_result(self, item: dict[str, str], result: dict[str, str]) -> dict[str, Any] | None:
        platform = item.get("platform", "")
        name = item.get("name", "")
        url = str(result.get("url") or "").split("?")[0].rstrip("/")
        title = str(result.get("title") or "")
        description = str(result.get("description") or "")
        text = f"{title} {description} {url}".lower()
        tokens = self._name_tokens(name)
        if not tokens:
            return None
        token_hits = sum(1 for token in tokens if token in text)
        if token_hits == 0:
            return None
        score = 20 + token_hits * 12
        if token_hits >= min(2, len(tokens)):
            score += 22

        if platform == "linkedin":
            canonical = self.agent._canonical_linkedin_profile_url(url)
            if not canonical:
                return None
            score += 42
            if "/in/" in canonical:
                score += 8
        elif platform == "github":
            if not self.agent._is_github_profile_url(url):
                return None
            canonical = self.agent._canonical_github_profile_url(url)
            if not canonical:
                return None
            score += 48
        else:
            return None

        if score < 58:
            return None
        return {
            "url": canonical,
            "score": min(100, score),
            "evidence": f"{title} - {description}"[:260],
        }

    def _name_tokens(self, name: str) -> list[str]:
        blocked = {"and", "the", "ai", "ml", "m", "dr", "mr", "mrs", "ms"}
        return [
            token
            for token in re.findall(r"[a-z0-9]+", str(name or "").lower())
            if len(token) >= 2 and token not in blocked
        ][:4]

    def _dedupe_plan(self, plan: list[dict[str, str]], limit: int) -> list[dict[str, str]]:
        seen = set()
        result: list[dict[str, str]] = []
        for item in plan:
            query = str(item.get("query") or "").strip()
            key = (str(item.get("person_id") or ""), str(item.get("platform") or ""), query.lower())
            if not query or key in seen:
                continue
            seen.add(key)
            result.append(item)
            if len(result) >= limit:
                break
        return result


class HackathonDiscoverySubagent:
    """Focused BrightData worker for hackathon/project discovery.

    The network agent passes a compact brief here instead of the whole graph. The
    subagent owns hackathon-specific search expansion, listing-page traversal,
    and project/repo parsing.
    """

    def __init__(self, network_agent: NetworkEcosystemAgent) -> None:
        self.agent = network_agent
        self.storage = network_agent.storage
        self.brightdata = network_agent.brightdata

    def run(
        self,
        job_id: str,
        request: NetworkEcosystemRequest,
        brief: dict[str, Any],
    ) -> dict[str, Any]:
        search_plan = self._search_plan(request, brief)
        self.storage.add_event(
            job_id,
            "Hackathon Discovery Subagent",
            "started",
            "Launching focused hackathon discovery from a compact brief, not the full network graph.",
            {
                "themes": brief.get("themes", [])[:8],
                "known_projects": len(brief.get("known_project_urls", [])),
                "queries": len(search_plan),
            },
        )

        search_results = self._run_searches(job_id, search_plan)
        known_urls = {
            str(url).split("?")[0].rstrip("/")
            for url in brief.get("known_project_urls", [])
            if url
        }
        listing_urls = self.agent._dedupe(
            [
                result.get("url", "").split("?")[0].rstrip("/")
                for result in search_results
                if self.agent._is_hackathon_listing_url(result.get("url", ""))
            ],
            10,
        )
        direct_project_urls = self.agent._dedupe(
            [
                result.get("url", "").split("?")[0].rstrip("/")
                for result in search_results
                if self.agent._is_hackathon_project_url(result.get("url", ""))
            ],
            40,
        )
        event_urls = self.agent._dedupe(
            [
                result.get("url", "").split("?")[0].rstrip("/")
                for result in search_results
                if self.agent._is_event_source_url(result.get("url", ""))
            ],
            8,
        )

        listing_pages: list[dict[str, Any]] = []
        listing_project_urls: list[str] = []
        for listing_index, listing_url in enumerate(listing_urls[:8], start=1):
            try:
                markdown = self.brightdata.scrape_as_markdown(listing_url)
                project_urls = self.agent._hackathon_project_urls_from_listing(listing_url, markdown)
                listing_project_urls.extend(project_urls)
                listing_pages.append(
                    {
                        "url": listing_url,
                        "title": self.agent._page_title(markdown),
                        "project_urls": project_urls[:12],
                        "links_found": len(self.agent._markdown_links(markdown, listing_url)),
                        "evidence_excerpt": self.agent._page_excerpt(markdown),
                    }
                )
                self.storage.update_job(
                    job_id,
                    progress={
                        "stage": "hackathon_discovery_subagent:listing_traversal",
                        "percent": min(62, 54 + listing_index),
                    },
                )
                self.storage.add_event(
                    job_id,
                    "Hackathon Discovery Subagent",
                    "listing_traversed",
                    "Traversed a hackathon listing page and extracted project links.",
                    {
                        "url": listing_url,
                        "title": self.agent._page_title(markdown),
                        "project_urls": len(project_urls),
                        "links_found": len(self.agent._markdown_links(markdown, listing_url)),
                    },
                )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Hackathon Discovery Subagent",
                    "listing_failed",
                    "Hackathon listing traversal failed.",
                    {"url": listing_url, "error": str(exc)},
                )

        target_project_count = min(36, max(12, int(request.max_hackathon_projects or 18) + 8))
        project_urls = [
            url
            for url in self.agent._dedupe([*direct_project_urls, *listing_project_urls, *getattr(request, "hackathon_project_urls", [])], 80)
            if url not in known_urls
        ][:target_project_count]

        projects: list[dict[str, Any]] = []
        repos: list[dict[str, Any]] = []
        for project_index, url in enumerate(project_urls, start=1):
            try:
                markdown = self.brightdata.scrape_as_markdown(url)
                project = self.agent._parse_hackathon_project_page(url, markdown)
                if not project:
                    continue
                project["branch_source"] = "hackathon_discovery_subagent"
                project["discovery_reason"] = self._project_discovery_reason(url, search_results, listing_pages)
                github_url = str(project.get("github_url") or "")
                if github_url and self.agent._is_github_repo_url(github_url) and len(repos) < 14:
                    try:
                        repo_markdown = self.brightdata.scrape_as_markdown(github_url)
                        repo = self.agent._parse_github_repo_markdown(github_url, repo_markdown)
                        if repo:
                            repo["source"] = "hackathon_discovery_subagent"
                            repo["hackathon_project_id"] = project["id"]
                            project["github_repo"] = repo
                            project["github_project_id"] = repo["id"]
                            repos.append(repo)
                            self.storage.add_event(
                                job_id,
                                "Hackathon Discovery Subagent",
                                "repository_scraped",
                                "Scraped a GitHub repository attached to a discovered hackathon project.",
                                {
                                    "project_url": url,
                                    "github_url": github_url,
                                    "repo": repo.get("full_name"),
                                    "score": repo.get("score"),
                                },
                            )
                    except Exception as repo_exc:
                        self.storage.add_event(
                            job_id,
                            "Hackathon Discovery Subagent",
                            "project_repo_failed",
                            "Subagent found a project repo but repository scrape failed.",
                            {"project_url": url, "github_url": github_url, "error": str(repo_exc)},
                        )
                projects.append(project)
                self.storage.update_job(
                    job_id,
                    progress={
                        "stage": "hackathon_discovery_subagent:project_enrichment",
                        "percent": min(70, 62 + project_index // 3),
                    },
                )
                self.storage.add_event(
                    job_id,
                    "Hackathon Discovery Subagent",
                    "project_scraped",
                    "Scraped a discovered hackathon project page.",
                    {
                        "url": url,
                        "title": project.get("title"),
                        "platform": project.get("platform"),
                        "github_url": project.get("github_url"),
                        "youtube_url": project.get("youtube_url"),
                        "score": project.get("score"),
                    },
                )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Hackathon Discovery Subagent",
                    "project_failed",
                    "Subagent project scrape failed.",
                    {"url": url, "error": str(exc)},
                )

        event_sources: list[dict[str, Any]] = []
        for url in event_urls[:6]:
            try:
                event = self.agent._parse_event_source_page(url, self.brightdata.scrape_as_markdown(url))
                if event:
                    event["branch_source"] = "hackathon_discovery_subagent"
                    event_sources.append(event)
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Hackathon Discovery Subagent",
                    "event_failed",
                    "Subagent hackathon/event scrape failed.",
                    {"url": url, "error": str(exc)},
                )

        result = {
            "agent": "Hackathon Discovery Subagent",
            "brief": {
                "themes": brief.get("themes", [])[:12],
                "people": brief.get("people", [])[:8],
                "organizations": brief.get("organizations", [])[:8],
                "known_project_titles": brief.get("known_project_titles", [])[:10],
            },
            "search_plan": search_plan,
            "search_results": search_results[:30],
            "listing_pages": listing_pages,
            "discovered_project_urls": project_urls,
            "hackathon_projects": self.agent._dedupe_hackathon_projects(projects),
            "github_repositories": self.agent._dedupe_github_repos(repos),
            "event_sources": self.agent._dedupe_event_sources(event_sources),
        }
        self.storage.add_event(
            job_id,
            "Hackathon Discovery Subagent",
            "completed",
            "Focused hackathon discovery completed.",
            {
                "queries": len(search_plan),
                "search_results": len(search_results),
                "listing_pages": len(listing_pages),
                "project_urls": len(project_urls),
                "projects": len(result["hackathon_projects"]),
                "repos": len(result["github_repositories"]),
                "events": len(result["event_sources"]),
            },
        )
        return result

    def _search_plan(
        self,
        request: NetworkEcosystemRequest,
        brief: dict[str, Any],
    ) -> list[dict[str, str]]:
        plan: list[dict[str, str]] = []
        base_queries = [
            'site:devpost.com/hackathons AI hackathon "prizes"',
            'site:devpost.com/software "Built With" "Try it out" "github.com"',
            'site:devpost.com/software "Submitted to" "github.com" "AI"',
            'site:lablab.ai/ai-hackathons "Upcoming AI Hackathons"',
            'site:lablab.ai/ai-hackathons "Applications submitted" "Github"',
            'site:lablab.ai/apps "Github" "Demo"',
            'site:lablab.ai/u/ "GitHub:" "Demo video:"',
            'site:lu.ma hackathon AI upcoming "Hosted By"',
            'site:lu.ma hackathon AI "Join Waitlist"',
            'site:lu.ma hackathon AI "Past Event"',
        ]
        for query in [*getattr(request, "hackathon_search_terms", []), *base_queries]:
            plan.append({"mode": "seed", "target": "hackathon_index", "query": query, "reason": "Seed hackathon listings and project pages."})

        for theme in brief.get("themes", [])[:10]:
            quoted = self.agent._query_quote(str(theme))
            plan.extend(
                [
                    {
                        "mode": "theme_project_search",
                        "target": str(theme),
                        "query": f'site:devpost.com/software {quoted} github youtube',
                        "reason": "Find Devpost projects in a graph-relevant theme.",
                    },
                    {
                        "mode": "theme_hackathon_search",
                        "target": str(theme),
                        "query": f'site:devpost.com/hackathons {quoted} hackathon prizes',
                        "reason": "Find hackathon programs likely to contain more projects.",
                    },
                    {
                        "mode": "theme_lablab_search",
                        "target": str(theme),
                        "query": f'site:lablab.ai {quoted} "Github" "Demo"',
                        "reason": "Find lablab projects and makers in the same theme.",
                    },
                    {
                        "mode": "theme_event_search",
                        "target": str(theme),
                        "query": f'site:lu.ma {quoted} upcoming "Hosted By"',
                        "reason": "Find upcoming events where theme-relevant builders may show up.",
                    },
                ]
            )

        for org in brief.get("organizations", [])[:6]:
            quoted = self.agent._query_quote(str(org))
            plan.append(
                {
                    "mode": "organizer_hackathon_search",
                    "target": str(org),
                    "query": f'{quoted} upcoming hackathon event devpost lablab github demo',
                    "reason": "Find upcoming events, projects, or hackathons attached to an organization in the graph.",
                }
            )

        return self._dedupe_plan(plan, 32)

    def _run_searches(self, job_id: str, search_plan: list[dict[str, str]]) -> list[dict[str, str]]:
        queries = [
            {"query": item["query"], "engine": "google", "geo_location": "us"}
            for item in search_plan
            if item.get("query")
        ]
        results: list[dict[str, str]] = []
        for index in range(0, len(queries), 5):
            batch = queries[index : index + 5]
            try:
                batch_results: list[dict[str, str]] = []
                for payload in self.brightdata.search_engine_batch(batch):
                    batch_results.extend(self.agent._search_results(payload))
                results.extend(batch_results)
                self.storage.update_job(
                    job_id,
                    progress={
                        "stage": "hackathon_discovery_subagent:search",
                        "percent": min(58, 52 + (index // 5) + 1),
                    },
                )
                self.storage.add_event(
                    job_id,
                    "Hackathon Discovery Subagent",
                    "search_batch_completed",
                    "Completed a BrightData hackathon search batch.",
                    {
                        "batch": (index // 5) + 1,
                        "total_batches": (len(queries) + 4) // 5,
                        "queries": [item.get("query") for item in batch],
                        "results": len(batch_results),
                    },
                )
            except Exception as exc:
                self.storage.add_event(
                    job_id,
                    "Hackathon Discovery Subagent",
                    "search_batch_failed",
                    "Hackathon search batch failed.",
                    {"error": str(exc), "queries": batch},
                )
        return self.agent._dedupe_results(results)

    def _project_discovery_reason(
        self,
        url: str,
        search_results: list[dict[str, str]],
        listing_pages: list[dict[str, Any]],
    ) -> str:
        clean = url.split("?")[0].rstrip("/")
        for result in search_results:
            if result.get("url", "").split("?")[0].rstrip("/") == clean:
                return f"Found directly in BrightData search: {result.get('title', '')}"
        for listing in listing_pages:
            if clean in listing.get("project_urls", []):
                return f"Found by traversing hackathon listing: {listing.get('title') or listing.get('url')}"
        return "Found by hackathon discovery traversal."

    def _dedupe_plan(self, plan: list[dict[str, str]], limit: int) -> list[dict[str, str]]:
        seen = set()
        result = []
        for item in plan:
            query = str(item.get("query") or "").strip()
            if not query:
                continue
            key = query.lower()
            if key in seen:
                continue
            seen.add(key)
            result.append(item)
            if len(result) >= limit:
                break
        return result
