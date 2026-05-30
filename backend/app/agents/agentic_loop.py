from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import os
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from backend.app.agents.live_ingest import LiveArticleIngestAgent
from backend.app.models import AgenticLoopRequest, LiveIngestRequest
from backend.app.services.brightdata_mcp import BrightDataMCPClient
from backend.app.source_catalog import source_catalog_for_categories
from backend.app.storage import Storage


class AgenticLoopAgent:
    def __init__(self, storage: Storage, live_ingest_agent: LiveArticleIngestAgent) -> None:
        self.storage = storage
        self.live_ingest_agent = live_ingest_agent
        self.brightdata = BrightDataMCPClient()

    async def run(self, job_id: str, request: AgenticLoopRequest) -> dict[str, Any]:
        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "loading_memory", "percent": 10},
        )
        context = self._load_context()
        frontier = self._build_frontier(context)
        branches = self._build_branches(frontier, request)

        self.storage.add_event(
            job_id,
            "Agentic Loop",
            "frontier_built",
            "Built a search frontier from source events, clusters, actions, people, and organizations.",
            {
                "people": len(frontier["people"]),
                "organizations": len(frontier["organizations"]),
                "themes": len(frontier["themes"]),
                "branches": len(branches),
            },
        )

        articles: list[dict[str, Any]] = []
        if branches and self.brightdata.available():
            self.storage.update_job(
                job_id,
                progress={"stage": "branching_direct_brightdata_search", "percent": 34},
            )
            articles = await asyncio.to_thread(
                self._run_direct_branch_research,
                job_id,
                request,
                branches,
            )
        elif branches and self.live_ingest_agent._live_agent_available():
            self.storage.update_job(
                job_id,
                progress={"stage": "branching_ag2_brightdata_search", "percent": 34},
            )
            articles = await self._run_branch_research(job_id, request, context, frontier, branches)
        else:
            self.storage.add_event(
                job_id,
                "Agentic Loop",
                "search_skipped",
                "No BrightData agent was available or no frontier branches were produced.",
                {"branches": branches},
            )

        self.storage.update_job(
            job_id,
            progress={"stage": "normalizing_branch_results", "percent": 70},
        )
        normalized = self._normalize_articles(articles, request)
        source_events = self.live_ingest_agent._source_events_from_articles(normalized)
        stored_source_events = []
        data = self._synthesize(context, frontier, branches, normalized, source_events)
        analysis = self.storage.create_analysis(
            job_id=job_id,
            title="Agentic Intelligence Loop",
            summary=data["executive_summary"],
            request={"kind": "agentic_loop", **request.model_dump()},
            data=data,
        )
        for event in source_events:
            saved_event = self.storage.create_source_event(
                {
                    **event,
                    "analysis_id": analysis["id"],
                }
            )
            if saved_event:
                stored_source_events.append(saved_event)
        data["stored_source_events"] = stored_source_events
        analysis = self.storage.update_analysis_data(analysis["id"], data) or analysis

        self.storage.update_job(
            job_id,
            status="succeeded",
            progress={"stage": "complete", "percent": 100},
            analysis_id=analysis["id"],
        )
        self.storage.add_event(
            job_id,
            "Agentic Loop",
            "completed",
            "Agentic loop completed and wrote branch results back into memory.",
            {
                "analysis_id": analysis["id"],
                "branches": len(branches),
                "articles": len(normalized),
                "stored_source_events": len(stored_source_events),
            },
        )
        return analysis

    def _load_context(self) -> dict[str, Any]:
        analyses = self.storage.list_analyses(limit=30)
        return {
            "source_events": self.storage.list_source_events(limit=90),
            "clusters": self._latest_kind(analyses, "article_clusters"),
            "actions": self._latest_kind(analyses, "rust_actions"),
            "agentic_loop": self._latest_kind(analyses, "agentic_loop"),
        }

    def _latest_kind(self, analyses: list[dict[str, Any]], kind: str) -> dict[str, Any] | None:
        for analysis in analyses:
            data = analysis.get("data", {})
            if isinstance(data, dict) and data.get("kind") == kind:
                return analysis
        return None

    def _build_frontier(self, context: dict[str, Any]) -> dict[str, Any]:
        people: dict[str, dict[str, Any]] = {}
        organizations: dict[str, dict[str, Any]] = {}
        themes: dict[str, dict[str, Any]] = {}

        for event in context["source_events"]:
            event_score = int(event.get("score") or 50)
            country_code = str(event.get("interpretation", {}).get("source_country_code") or "").upper()
            for entity in event.get("entities", []) or []:
                name = str(entity.get("name") or "").strip()
                if not name:
                    continue
                entity_type = str(entity.get("type") or "").strip()
                if entity_type == "person":
                    key = self._stable_key(name)
                    current = people.setdefault(
                        key,
                        {
                            "name": name,
                            "role": str(entity.get("role") or "Person mentioned"),
                            "organization": str(entity.get("organization") or ""),
                            "score": 0,
                            "country_code": country_code,
                            "parent_event_ids": [],
                            "reasons": [],
                        },
                    )
                    current["score"] = max(int(current["score"]), event_score)
                    current["parent_event_ids"] = self._dedupe(current["parent_event_ids"] + [event["id"]], 6)
                    current["reasons"] = self._dedupe(
                        current["reasons"]
                        + [str(entity.get("gravity_signal") or event.get("summary") or "")],
                        3,
                    )
                    continue
                if entity_type == "organization":
                    key = self._stable_key(name)
                    current = organizations.setdefault(
                        key,
                        {
                            "name": name,
                            "score": 0,
                            "country_code": country_code,
                            "parent_event_ids": [],
                            "reasons": [],
                        },
                    )
                    current["score"] = max(int(current["score"]), event_score)
                    current["parent_event_ids"] = self._dedupe(current["parent_event_ids"] + [event["id"]], 6)
                    current["reasons"] = self._dedupe(
                        current["reasons"] + [str(event.get("title") or "")],
                        3,
                    )

        cluster_data = (context.get("clusters") or {}).get("data", {})
        for cluster in cluster_data.get("clusters", []) or []:
            key = str(cluster.get("id") or self._stable_key(cluster.get("label", "")))
            themes[key] = {
                "id": key,
                "label": str(cluster.get("label") or "Theme"),
                "score": int(cluster.get("score") or 50),
                "keywords": [str(item) for item in cluster.get("keywords", []) or []][:8],
                "summary": str(cluster.get("summary") or ""),
                "article_ids": [str(item) for item in cluster.get("article_ids", []) or []][:8],
            }
            for person in cluster.get("people", []) or []:
                name = str(person.get("name") or "").strip()
                if not name:
                    continue
                key = self._stable_key(name)
                current = people.setdefault(
                    key,
                    {
                        "name": name,
                        "role": str(person.get("role") or "Person mentioned"),
                        "organization": str(person.get("organization") or ""),
                        "score": 0,
                        "country_code": "",
                        "parent_event_ids": [],
                        "reasons": [],
                    },
                )
                current["score"] = max(int(current["score"]), int(person.get("gravity") or 50))
                current["reasons"] = self._dedupe(current["reasons"] + [str(person.get("why") or "")], 3)

        action_data = (context.get("actions") or {}).get("data", {})
        for action in action_data.get("actions", []) or []:
            if action.get("target_type") != "person":
                continue
            name = str(action.get("target_name") or "").strip()
            if not name:
                continue
            key = self._stable_key(name)
            current = people.setdefault(
                key,
                {
                    "name": name,
                    "role": "Person from action memory",
                    "organization": "",
                    "score": 0,
                    "country_code": "",
                    "parent_event_ids": [],
                    "reasons": [],
                },
            )
            current["score"] = max(int(current["score"]), int(action.get("score") or 50))
            current["reasons"] = self._dedupe(current["reasons"] + [str(action.get("rationale") or "")], 3)

        return {
            "people": sorted(people.values(), key=lambda item: int(item["score"]), reverse=True)[:16],
            "organizations": sorted(organizations.values(), key=lambda item: int(item["score"]), reverse=True)[:16],
            "themes": sorted(themes.values(), key=lambda item: int(item["score"]), reverse=True)[:10],
        }

    def _build_branches(
        self,
        frontier: dict[str, Any],
        request: AgenticLoopRequest,
    ) -> list[dict[str, Any]]:
        branches: list[dict[str, Any]] = []

        investable_people = sorted(
            frontier["people"],
            key=self._investable_person_score,
            reverse=True,
        )
        for person in investable_people[:5]:
            organization = str(person.get("organization") or "").strip()
            score_hint = self._investable_person_score(person)
            query = (
                f'"{person["name"]}" "{organization}" founder startup pre-seed research spinout defense robotics procurement'
                if organization
                else f'"{person["name"]}" founder startup pre-seed research spinout industrial AI defense robotics'
            )
            branches.append(
                self._branch(
                    "person",
                    query,
                    f"Find fresh investable context around {person['name']} and who they rely on. Investability score: {score_hint}.",
                    person.get("country_code"),
                    person.get("parent_event_ids", []),
                )
            )

        for organization in frontier["organizations"][:4]:
            query = f'"{organization["name"]}" contract award procurement funding supply chain startup founder'
            branches.append(
                self._branch(
                    "organization",
                    query,
                    f"Find people and demand signals around {organization['name']}.",
                    organization.get("country_code"),
                    organization.get("parent_event_ids", []),
                )
            )

        for theme in frontier["themes"][:4]:
            keywords = " ".join(theme.get("keywords", [])[:4])
            query = f'"{theme["label"]}" startup founder procurement supply chain {keywords}'.strip()
            branches.append(
                self._branch(
                    "theme",
                    query,
                    f"Branch from live theme {theme['label']} into people and startup discovery.",
                    "",
                    theme.get("article_ids", []),
                )
            )

        deduped: list[dict[str, Any]] = []
        seen = set()
        for branch in branches:
            key = branch["query"].lower()
            if key in seen:
                continue
            seen.add(key)
            branch["id"] = f"branch_{hashlib.sha1(key.encode('utf-8')).hexdigest()[:10]}"
            deduped.append(branch)
        return deduped[: request.max_branches]

    def _investable_person_score(self, person: dict[str, Any]) -> int:
        text = " ".join(
            [
                str(person.get("name") or ""),
                str(person.get("role") or ""),
                str(person.get("organization") or ""),
                " ".join(str(reason) for reason in person.get("reasons", []) or []),
            ]
        ).lower()
        score = int(person.get("score") or 50)
        if any(
            term in text
            for term in [
                "founder",
                "co-founder",
                "ceo",
                "cto",
                "scientist",
                "researcher",
                "professor",
                "engineer",
                "operator",
                "inventor",
                "startup",
                "spinout",
            ]
        ):
            score += 26
        if any(term in text for term in ["pre-seed", "seed", "yc", "y combinator", "university"]):
            score += 14
        if any(
            term in text
            for term in [
                "secretary",
                "minister",
                "senator",
                "representative",
                "president",
                "prime minister",
                "colonel",
                "general",
                "department of defense",
                "pentagon",
            ]
        ):
            score -= 32
        return max(0, min(125, score))

    def _branch(
        self,
        branch_type: str,
        query: str,
        rationale: str,
        country_code: object,
        parent_event_ids: list[str],
    ) -> dict[str, Any]:
        country = str(country_code or "").upper()
        if country not in {"US", "CN", "GLOBAL"}:
            country = ""
        return {
            "id": "",
            "type": branch_type,
            "query": query,
            "country_code": country,
            "rationale": rationale,
            "parent_event_ids": parent_event_ids[:6],
        }

    def _run_direct_branch_research(
        self,
        job_id: str,
        request: AgenticLoopRequest,
        branches: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        queries = [
            {
                "query": branch["query"],
                "engine": "google",
                **(
                    {"geo_location": str(branch["country_code"])}
                    if branch.get("country_code") in {"US", "CN"}
                    else {}
                ),
            }
            for branch in branches
        ]
        self.storage.add_event(
            job_id,
            "Agentic Loop",
            "direct_brightdata_search",
            "Calling BrightData MCP search directly from the loop frontier.",
            {"queries": queries},
        )
        try:
            batch_results: list[dict[str, Any]] = []
            for index in range(0, len(queries), 5):
                chunk = queries[index : index + 5]
                try:
                    batch_results.extend(self.brightdata.search_engine_batch(chunk))
                except Exception as chunk_exc:
                    self.storage.add_event(
                        job_id,
                        "Agentic Loop",
                        "direct_search_chunk_failed",
                        "A BrightData batch chunk failed; retrying branch searches one at a time.",
                        {"error": str(chunk_exc), "queries": chunk},
                    )
                    for query in chunk:
                        try:
                            batch_results.append(
                                {
                                    "query": query["query"],
                                    "engine": query.get("engine", "google"),
                                    "result": self.brightdata.search_engine(
                                        str(query["query"]),
                                        engine=str(query.get("engine", "google")),
                                        geo_location=query.get("geo_location"),
                                    ),
                                }
                            )
                        except Exception as query_exc:
                            batch_results.append({"result": {"organic": []}})
                            self.storage.add_event(
                                job_id,
                                "Agentic Loop",
                                "direct_search_query_failed",
                                "A BrightData branch query failed.",
                                {"error": str(query_exc), "query": query},
                            )
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "Agentic Loop",
                "direct_search_failed",
                "Direct BrightData search failed before AG2 fallback.",
                {"error": str(exc)},
            )
            return []

        articles: list[dict[str, Any]] = []
        scrape_budget = min(4, max(1, request.max_articles // 2))
        scraped = 0
        for branch, batch_item in zip(branches, batch_results, strict=False):
            results = self._search_results(batch_item)
            for result in results[:4]:
                article = self._article_from_search_result(branch, result)
                if not article:
                    continue
                if scraped < scrape_budget and self._should_scrape_result(article["url"]):
                    try:
                        markdown = self.brightdata.scrape_as_markdown(article["url"])
                        article = self._enrich_article_from_markdown(article, markdown)
                        scraped += 1
                    except Exception as exc:
                        article["evidence"].append(f"Scrape unavailable: {exc}")
                articles.append(article)
                if len(articles) >= request.max_articles:
                    break
            if len(articles) >= request.max_articles:
                break

        self.storage.add_event(
            job_id,
            "Agentic Loop",
            "direct_brightdata_results",
            "Direct BrightData branch search produced candidate intelligence objects.",
            {
                "articles": len(articles),
                "scraped_pages": scraped,
                "people": sum(len(article.get("people", [])) for article in articles),
            },
        )
        return articles

    def _search_results(self, batch_item: dict[str, Any]) -> list[dict[str, Any]]:
        result = batch_item.get("result", batch_item) if isinstance(batch_item, dict) else {}
        if not isinstance(result, dict):
            return []
        items = result.get("organic") or result.get("results") or []
        cleaned = []
        for item in items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("link") or item.get("url") or "").strip()
            title = str(item.get("title") or "").strip()
            if not url or not title or self._blocked_url(url):
                continue
            cleaned.append(
                {
                    "url": url,
                    "title": title,
                    "description": str(item.get("description") or item.get("snippet") or "").strip(),
                }
            )
        return cleaned

    def _article_from_search_result(
        self,
        branch: dict[str, Any],
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        title = str(result.get("title") or "").strip()
        url = str(result.get("url") or "").strip()
        if not title or not url:
            return None
        summary = str(result.get("description") or title).strip()
        source = self._source_name_from_url(url)
        country_code, country_name, language = self._country_from_url(url)
        text = f"{title}. {summary}"
        organization = self._organization_from_result(title, url)
        people = self._extract_people_from_text(text, organization)
        branch_person = self._person_from_branch(branch, text)
        if branch_person:
            people = self._dedupe_people([branch_person, *people], 8)
        entities = self._dedupe(
            [
                organization,
                source,
                *[
                    match.strip()
                    for match in re.findall(
                        r"\b(?:[A-Z][A-Za-z0-9&.-]+(?:\s+[A-Z][A-Za-z0-9&.-]+){0,3})\b",
                        text,
                    )
                    if len(match.strip()) >= 3 and not self._looks_like_person(match)
                ],
            ],
            8,
        )
        return {
            "branch_query_id": branch["id"],
            "branch_query": branch["query"],
            "parent_event_ids": branch.get("parent_event_ids", []),
            "discovery_reason": branch["rationale"],
            "title": title,
            "original_title": "",
            "source": source,
            "source_country": country_name,
            "source_country_code": country_code,
            "source_language": language,
            "translation_status": "not_required" if language == "en" else "translation_pending",
            "category": self._category_from_text(text, url),
            "url": url,
            "published_at": datetime.now(timezone.utc).isoformat(),
            "summary": summary[:500],
            "original_summary": "",
            "signal_type": self.live_ingest_agent._infer_signal_type(text),
            "entities": entities,
            "people": people,
            "why_it_matters": (
                "This result extends a prior graph branch into a source that may reveal "
                "founders, operators, suppliers, buyers, or policy pressure."
            ),
            "evidence": [
                f"Branch query: {branch['query']}",
                summary[:300],
            ],
        }

    def _person_from_branch(self, branch: dict[str, Any], text: str) -> dict[str, str] | None:
        if branch.get("type") != "person":
            return None
        quoted = re.findall(r'"([^"]+)"', str(branch.get("query") or ""))
        if not quoted:
            return None
        name = quoted[0].strip()
        if not self._looks_like_person(name):
            return None
        organization = quoted[1].strip() if len(quoted) > 1 else ""
        if name.lower() not in text.lower() and organization.lower() not in text.lower():
            return None
        return {
            "name": name,
            "role": "Branch target",
            "organization": organization,
            "reason_mentioned": "This result matched a person branch created from prior graph memory.",
            "gravity_signal": str(branch.get("rationale") or "The loop selected this person as an investable diligence target."),
        }

    def _enrich_article_from_markdown(
        self,
        article: dict[str, Any],
        markdown: str,
    ) -> dict[str, Any]:
        compact = self._compact_markdown(markdown)
        if not compact:
            return article
        organization = self._organization_from_result(article["title"], article["url"])
        people = self._extract_yc_people_from_markdown(compact, organization)
        people.extend(self._extract_people_from_text(compact[:5000], organization))
        article["people"] = self._dedupe_people([*article.get("people", []), *people], 8)
        paragraphs = [
            line
            for line in compact.splitlines()
            if len(line) >= 80 and not line.startswith("[") and "cookie" not in line.lower()
        ]
        if paragraphs:
            article["summary"] = paragraphs[0][:500]
            article["evidence"] = self._dedupe(
                [*article.get("evidence", []), *[paragraph[:280] for paragraph in paragraphs[:3]]],
                5,
            )
        if organization:
            article["entities"] = self._dedupe([organization, *article.get("entities", [])], 8)
        if article["people"]:
            article["why_it_matters"] = (
                "The page identifies named people attached to the branch signal, giving the VC "
                "a human diligence target instead of only a company or trend."
            )
        return article

    def _extract_yc_people_from_markdown(
        self,
        markdown: str,
        organization: str,
    ) -> list[dict[str, str]]:
        if "Active Founders" not in markdown:
            return []
        section = markdown.split("Active Founders", 1)[1][:7000]
        lines = [self._clean_line(line) for line in section.splitlines()]
        lines = [line for line in lines if line]
        people: list[dict[str, str]] = []
        for index, line in enumerate(lines):
            if not self._looks_like_person(line):
                continue
            window = " ".join(lines[index + 1 : index + 8])
            if "founder" not in window.lower() and "ceo" not in window.lower() and "cto" not in window.lower():
                continue
            role_match = re.search(
                r"\b(Co-founder[^.]*|Founder[^.]*|CEO[^.]*|CTO[^.]*)",
                window,
                flags=re.IGNORECASE,
            )
            role = role_match.group(1)[:80] if role_match else "Founder"
            people.append(
                {
                    "name": line,
                    "role": role,
                    "organization": organization,
                    "reason_mentioned": f"{line} is listed in the active founder section.",
                    "gravity_signal": "Named founder on a company page surfaced by a branch from existing market memory.",
                }
            )
        return self._dedupe_people(people, 6)

    def _extract_people_from_text(self, text: str, organization: str) -> list[dict[str, str]]:
        people: list[dict[str, str]] = []
        patterns = [
            r"\b([A-Z][a-z]+(?:\s+[A-Z][A-Za-z'.-]+){1,3}),?\s+(co-founder|founder|ceo|cto|chief scientist|researcher|professor|engineer|operator)\b",
            r"\b(co-founder|founder|ceo|cto|chief scientist|researcher|professor|engineer|operator)\s+([A-Z][a-z]+(?:\s+[A-Z][A-Za-z'.-]+){1,3})\b",
        ]
        for pattern in patterns:
            for match in re.finditer(pattern, text, flags=re.IGNORECASE):
                if match.group(1).lower() in {
                    "co-founder",
                    "founder",
                    "ceo",
                    "cto",
                    "chief scientist",
                    "researcher",
                    "professor",
                    "engineer",
                    "operator",
                }:
                    role = match.group(1)
                    name = match.group(2)
                else:
                    name = match.group(1)
                    role = match.group(2)
                name = self._clean_line(name)
                if not self._looks_like_person(name):
                    continue
                people.append(
                    {
                        "name": name,
                        "role": role.title(),
                        "organization": organization,
                        "reason_mentioned": f"{name} appears in branch evidence as {role}.",
                        "gravity_signal": "The branch found a named operator attached to a startup, research, or market signal.",
                    }
                )
        return self._dedupe_people(people, 6)

    def _dedupe_people(self, people: list[dict[str, str]], limit: int) -> list[dict[str, str]]:
        seen = set()
        result = []
        for person in people:
            name = str(person.get("name") or "").strip()
            key = name.lower()
            if not name or key in seen:
                continue
            seen.add(key)
            result.append(person)
            if len(result) >= limit:
                break
        return result

    def _should_scrape_result(self, url: str) -> bool:
        if self._blocked_url(url):
            return False
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        if not path:
            return False
        lowered_path = f"/{path.lower()}"
        if any(part in lowered_path for part in ["/tag/", "/tags/", "/category/", "/author/", "/search"]):
            return False
        return True

    def _blocked_url(self, url: str) -> bool:
        lowered = url.lower()
        return any(
            blocked in lowered
            for blocked in [
                "linkedin.com",
                "facebook.com",
                "instagram.com",
                "threads.net",
                "twitter.com",
                "x.com/",
                "youtube.com",
                "reddit.com",
                ".pdf",
                "/login",
                "/signin",
            ]
        )

    def _source_name_from_url(self, url: str) -> str:
        host = urlparse(url).netloc.lower().replace("www.", "")
        names = {
            "ycombinator.com": "Y Combinator",
            "techcrunch.com": "TechCrunch",
            "defensenews.com": "Defense News",
            "breakingdefense.com": "Breaking Defense",
            "technologyreview.com": "MIT Technology Review",
            "english.news.cn": "Xinhua",
            "english.cas.cn": "Chinese Academy of Sciences",
        }
        return names.get(host, host or "BrightData Search")

    def _country_from_url(self, url: str) -> tuple[str, str, str]:
        host = urlparse(url).netloc.lower()
        if any(part in host for part in [".cn", "news.cn", "cas.cn", "miit.gov.cn", "mofcom.gov.cn"]):
            return "CN", "China", "zh" if "english." not in host and "eng." not in host else "en"
        if any(part in host for part in [".mil", ".gov", "techcrunch.com", "ycombinator.com", "defensenews.com"]):
            return "US", "United States", "en"
        return "GLOBAL", "Global", "en"

    def _category_from_text(self, text: str, url: str) -> str:
        lowered = f"{text} {url}".lower()
        if any(term in lowered for term in ["defense", "military", "pentagon", "missile", "drone", "uas"]):
            return "defense"
        if any(term in lowered for term in ["nasa", "science", "research", "academy", "phys.org"]):
            return "science"
        if any(term in lowered for term in ["government", ".gov", "contract", "procurement"]):
            return "government"
        if any(term in lowered for term in ["robot", "semiconductor", "ai", "software", "battery"]):
            return "technology"
        return "markets"

    def _organization_from_result(self, title: str, url: str) -> str:
        title = re.sub(r"\s*\|.*$", "", title).strip()
        title = re.sub(r"\s*:\s+.*$", "", title).strip()
        if title and len(title.split()) <= 5 and not title.lower().startswith(("top ", "how ", "why ")):
            return title
        path = urlparse(url).path.strip("/").split("/")
        if "companies" in path:
            slug = path[-1].replace("-", " ").strip()
            return slug.title()
        return self._source_name_from_url(url)

    def _compact_markdown(self, markdown: str) -> str:
        lines = [self._clean_line(line) for line in markdown.splitlines()]
        lines = [line for line in lines if line and not line.startswith("![")]
        return "\n".join(lines)[:16000]

    def _clean_line(self, value: str) -> str:
        value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
        value = re.sub(r"https?://\S+", "", value)
        value = re.sub(r"[_*`#>]+", " ", value)
        value = re.sub(r"\s+", " ", value).strip(" -:|")
        return value.strip()

    def _looks_like_person(self, value: str) -> bool:
        clean = self._clean_line(value)
        parts = clean.split()
        if not 2 <= len(parts) <= 4:
            return False
        lowered = clean.lower()
        if "." in clean:
            return False
        blocked = {
            "y combinator",
            "tech crunch",
            "defense news",
            "united states",
            "department defense",
            "mit technology",
            "startup directory",
            "active founders",
            "company launch",
        }
        if lowered in blocked:
            return False
        if any(
            term in lowered
            for term in [
                "startup",
                "company",
                "defense",
                "technology",
                "university",
                "events",
                "ventures",
                "deep tech",
                "dinner",
                "conference",
                "summit",
                "forum",
            ]
        ):
            return False
        return all(part[:1].isupper() for part in parts if part[:1].isalpha())

    async def _run_branch_research(
        self,
        job_id: str,
        request: AgenticLoopRequest,
        context: dict[str, Any],
        frontier: dict[str, Any],
        branches: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        try:
            from ag2_brightdata_agent import DEFAULT_MCP_WRAPPER, DEFAULT_MODEL, build_agent

            agent = build_agent(
                model=os.getenv("OPENAI_MODEL", DEFAULT_MODEL),
                mcp_wrapper=DEFAULT_MCP_WRAPPER,
            )
            response = await agent.ask(self._loop_prompt(request, context, frontier, branches))
            payload = self.live_ingest_agent._extract_json(await self._agent_response_text(response))
            articles = payload.get("articles", payload if isinstance(payload, list) else [])
            if not isinstance(articles, list):
                raise ValueError("agentic loop response did not include articles")
            branch_by_id = {branch["id"]: branch for branch in branches}
            enriched = []
            for article in articles[: request.max_articles]:
                if not isinstance(article, dict):
                    continue
                branch = branch_by_id.get(str(article.get("branch_query_id") or ""))
                if branch is None:
                    branch = branches[min(len(enriched), len(branches) - 1)]
                enriched.append(
                    {
                        **article,
                        "branch_query_id": branch["id"],
                        "branch_query": article.get("branch_query") or branch["query"],
                        "parent_event_ids": article.get("parent_event_ids") or branch["parent_event_ids"],
                        "discovery_reason": article.get("discovery_reason") or branch["rationale"],
                    }
                )
            return enriched
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "Agentic Loop",
                "branch_search_failed",
                "BrightData branch search failed; storing the frontier for the next cycle.",
                {"error": str(exc)},
            )
            return []

    async def _agent_response_text(self, response: Any) -> str:
        for attribute in ("content", "body", "text"):
            value = getattr(response, attribute, None)
            if callable(value):
                value = value()
            if inspect.isawaitable(value):
                value = await value
            if value:
                return str(value)
        return str(response)

    def _loop_prompt(
        self,
        request: AgenticLoopRequest,
        context: dict[str, Any],
        frontier: dict[str, Any],
        branches: list[dict[str, Any]],
    ) -> str:
        compact_frontier = {
            "people": [
                {
                    "name": item.get("name"),
                    "organization": item.get("organization"),
                    "score": item.get("score"),
                }
                for item in frontier["people"][:8]
            ],
            "organizations": [
                {
                    "name": item.get("name"),
                    "score": item.get("score"),
                }
                for item in frontier["organizations"][:8]
            ],
            "themes": [
                {
                    "label": item.get("label"),
                    "score": item.get("score"),
                    "keywords": item.get("keywords", [])[:4],
                }
                for item in frontier["themes"][:6]
            ],
        }
        recent_events = [
            {
                "id": event.get("id"),
                "title": event.get("title"),
                "source": event.get("source"),
                "score": event.get("score"),
                "country": event.get("interpretation", {}).get("source_country_code"),
                "summary": str(event.get("summary") or "")[:220],
            }
            for event in context["source_events"][:8]
        ]
        article_limit = min(request.max_articles, 12)
        return f"""
You are an agentic VC intelligence loop using Bright Data MCP tools.

Goal: branch from existing memory into new searches that map more people, organizations, dependencies, and investable early signals.

Rules:
- Use Bright Data search_engine/discover/search_engine_batch for each branch query.
- Prefer search result titles/snippets when they contain enough evidence.
- Scrape at most 4 total web pages, only HTML/news/government pages that look highly relevant.
- Do not scrape PDFs, LinkedIn, Facebook, social feeds, generic homepages, or massive documents.
- Extract named people and their organizations. Do not invent people.
- Prefer undervalued/pre-seed/no-funding operators, founders, researchers, program leads, suppliers, and buyers.
- For Chinese sources, translate title, summary, people reasons, why_it_matters, and evidence into English while preserving original_title/original_summary.
- Set source_country_code to US, CN, GLOBAL, or another ISO country code when obvious.
- Return at most {article_limit} articles.

Countries enabled: {", ".join(request.countries)}
Notes: {request.notes or "None"}

Branch queries:
{json.dumps(branches, ensure_ascii=False, indent=2)}

Current frontier:
{json.dumps(compact_frontier, ensure_ascii=False, indent=2)}

Recent source memory:
{json.dumps(recent_events, ensure_ascii=False, indent=2)}

Return strict JSON only:
{{
  "articles": [
    {{
      "branch_query_id": "branch id from Branch queries",
      "branch_query": "query used",
      "parent_event_ids": ["source event ids that caused this branch"],
      "discovery_reason": "why this result extends the graph",
      "title": "English title",
      "original_title": "original title if translated",
      "source": "source name",
      "source_country": "United States|China|Global|...",
      "source_country_code": "US|CN|GLOBAL|...",
      "source_language": "en|zh|...",
      "translation_status": "not_required|translated|translation_pending",
      "category": "markets|defense|technology|science|government",
      "url": "https://...",
      "published_at": "ISO date if available",
      "summary": "one sentence English summary",
      "original_summary": "original summary if translated",
      "signal_type": "demand|supply|risk|procurement|technology",
      "entities": ["company, agency, technology, program"],
      "people": [
        {{
          "name": "person name",
          "role": "founder, executive, scientist, program lead, investor, operator",
          "organization": "company or institution",
          "reason_mentioned": "why this person matters in the source",
          "gravity_signal": "why a VC should care about this person"
        }}
      ],
      "why_it_matters": "VC/investor relevance",
      "evidence": ["specific fact", "specific fact"]
    }}
  ]
}}
""".strip()

    def _normalize_articles(
        self,
        articles: list[dict[str, Any]],
        request: AgenticLoopRequest,
    ) -> list[dict[str, Any]]:
        live_request = LiveIngestRequest(
            categories=request.categories,
            countries=request.countries,
            keywords=self._keywords_from_articles(articles),
            max_articles=max(5, request.max_articles),
            live_scrape=True,
            notes=request.notes,
        )
        sources = source_catalog_for_categories(live_request.categories, live_request.countries)
        normalized = [
            self.live_ingest_agent._score_article(
                self.live_ingest_agent._normalize_article(article, live_request, sources),
                live_request,
            )
            for article in articles
        ]
        normalized.sort(key=lambda article: article["impact_score"], reverse=True)
        return normalized[: request.max_articles]

    def _keywords_from_articles(self, articles: list[dict[str, Any]]) -> list[str]:
        base = [
            "procurement",
            "founder",
            "startup",
            "robotics",
            "semiconductor",
            "supply chain",
            "defense",
            "industrial AI",
        ]
        for article in articles[:10]:
            base.extend(self._terms(str(article.get("branch_query") or "")))
            base.extend(self._terms(str(article.get("title") or "")))
        return self._dedupe(base, 18)

    def _synthesize(
        self,
        context: dict[str, Any],
        frontier: dict[str, Any],
        branches: list[dict[str, Any]],
        articles: list[dict[str, Any]],
        source_events: list[dict[str, Any]],
    ) -> dict[str, Any]:
        top_article = articles[0] if articles else None
        country_counts: dict[str, int] = {}
        for article in articles:
            country = str(article.get("source_country_code") or "GLOBAL")
            country_counts[country] = country_counts.get(country, 0) + 1
        executive_summary = (
            f"Agentic loop branched {len(branches)} searches from "
            f"{len(context['source_events'])} source events and found {len(articles)} new candidate articles."
        )
        if top_article:
            executive_summary += f" Top branch result: {top_article['title']} from {top_article['source']}."
        return {
            "kind": "agentic_loop",
            "mode": "branching_research",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "executive_summary": executive_summary,
            "kpis": {
                "demand_index": self._average([article.get("impact_score", 0) for article in articles], 55),
                "supply_constraint_index": self._average(
                    [
                        article.get("impact_score", 0)
                        for article in articles
                        if article.get("signal_type") in {"supply", "risk"}
                    ],
                    45,
                ),
                "procurement_velocity": self._average(
                    [
                        article.get("impact_score", 0)
                        for article in articles
                        if article.get("signal_type") == "procurement"
                    ],
                    50,
                ),
                "risk_score": 100 - min(100, len(source_events) * 6),
                "confidence": min(95, 48 + len(articles) * 3 + len(source_events)),
                "signal_count": len(source_events),
            },
            "thesis": [
                "The loop uses memory to decide what to search next.",
                "Branch queries target people, organizations, and themes that already show gravity.",
                "Every new result is fed back into source events so clustering and actions can compound.",
            ],
            "sector_scores": [],
            "signals": self.live_ingest_agent._signals_from_articles(articles),
            "contracts": [],
            "companies": [],
            "recommended_actions": [
                {
                    "priority": "high",
                    "action": f"Inspect branch: {branch['query']}",
                    "why": branch["rationale"],
                }
                for branch in branches[:6]
            ],
            "frontier": frontier,
            "branch_queries": branches,
            "articles": articles,
            "source_events": source_events,
            "stored_source_events": [],
            "metrics": {
                "branches": len(branches),
                "articles_found": len(articles),
                "source_events_created": len(source_events),
                "country_counts": country_counts,
            },
        }

    def _average(self, values: list[int], default: int) -> int:
        cleaned = [int(value) for value in values if int(value) > 0]
        if not cleaned:
            return default
        return round(sum(cleaned) / len(cleaned))

    def _terms(self, value: str) -> list[str]:
        return [
            term
            for term in re.split(r"[^a-zA-Z0-9\u3400-\u9fff]+", value.lower())
            if len(term) >= 4
        ][:8]

    def _stable_key(self, value: str) -> str:
        return hashlib.sha1(value.strip().lower().encode("utf-8")).hexdigest()[:12]

    def _dedupe(self, values: list[str], limit: int) -> list[str]:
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
