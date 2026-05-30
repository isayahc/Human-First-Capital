from __future__ import annotations

import asyncio
import email.utils
import hashlib
import html
import inspect
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.models import LiveIngestRequest
from backend.app.services.translation import TranslationTool
from backend.app.source_catalog import source_catalog_for_categories
from backend.app.storage import Storage


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class LiveArticleIngestAgent:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.translation_tool = TranslationTool()

    async def run(self, job_id: str, request: LiveIngestRequest) -> dict[str, Any]:
        request_payload = request.model_dump()
        sources = source_catalog_for_categories(request.categories, request.countries)
        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "source_catalog", "percent": 8},
        )
        self.storage.add_event(
            job_id,
            "Live Ingest",
            "started",
            "Live article ingestion started.",
            {
                "categories": request.categories,
                "countries": request.countries,
                "sources": [source["id"] for source in sources],
            },
        )

        articles: list[dict[str, Any]] = []
        mode = "source_catalog_seeded"
        if request.live_scrape and self._live_agent_available():
            mode = "live"
            articles = await self._run_live_brightdata_agent(job_id, request, sources)

        if request.live_scrape and not articles:
            self.storage.update_job(
                job_id,
                progress={"stage": "rss_feeds", "percent": 34},
            )
            articles = await self._fetch_feed_articles(job_id, request, sources)
            if articles:
                mode = "live_feeds"

        if not articles:
            self.storage.add_event(
                job_id,
                "Live Ingest",
                "fallback",
                "No live article fetch succeeded; using source-catalog seed signals.",
                {"source_count": len(sources)},
            )
            articles = self._seed_articles(request, sources)

        self.storage.update_job(job_id, progress={"stage": "scoring", "percent": 78})
        normalized = [
            self._score_article(self._normalize_article(article, request, sources), request)
            for article in articles
        ]
        normalized.sort(key=lambda article: article["impact_score"], reverse=True)
        normalized = normalized[: request.max_articles]

        data = self._synthesize(request, normalized, sources, mode)
        analysis = self.storage.create_analysis(
            job_id=job_id,
            title="Live Article Ingest",
            summary=data["executive_summary"],
            request=request_payload,
            data=data,
        )
        source_events = self._source_events_from_articles(normalized)
        stored_source_events = []
        for event in source_events:
            saved_event = self.storage.create_source_event(
                {
                    **event,
                    "analysis_id": analysis["id"],
                }
            )
            if saved_event:
                stored_source_events.append(saved_event)
        data["source_events"] = source_events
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
            "Live Ingest",
            "completed",
            "Live article ingestion completed and stored.",
            {"analysis_id": analysis["id"], "articles": len(normalized), "mode": mode},
        )
        return analysis

    def _live_agent_available(self) -> bool:
        try:
            from ag2_brightdata_agent import (
                DEFAULT_MCP_WRAPPER,
                ensure_brightdata_token,
                ensure_mcp_wrapper,
                load_env,
            )

            load_env(PROJECT_ROOT / ".env")
            ensure_brightdata_token()
            ensure_mcp_wrapper(DEFAULT_MCP_WRAPPER)
            return bool(os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_BASE_URL"))
        except Exception:
            return False

    async def _run_live_brightdata_agent(
        self,
        job_id: str,
        request: LiveIngestRequest,
        sources: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        try:
            from ag2_brightdata_agent import DEFAULT_MCP_WRAPPER, DEFAULT_MODEL, build_agent

            self.storage.add_event(
                job_id,
                "Bright Data Live Ingest",
                "scraping",
                "Calling AG2 with Bright Data MCP search/scrape tools for live articles.",
                {"sources": [source["name"] for source in sources]},
            )
            agent = build_agent(
                model=os.getenv("OPENAI_MODEL", DEFAULT_MODEL),
                mcp_wrapper=DEFAULT_MCP_WRAPPER,
            )
            response = await agent.ask(self._live_prompt(request, sources))
            payload = self._extract_json(await self._agent_response_text(response))
            articles = payload.get("articles", payload if isinstance(payload, list) else [])
            if not isinstance(articles, list):
                raise ValueError("live response did not include articles")
            return articles
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "Bright Data Live Ingest",
                "fallback",
                "Bright Data/AG2 live ingest failed; trying public feeds.",
                {"error": str(exc)},
            )
            await asyncio.sleep(0)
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

    def _live_prompt(
        self,
        request: LiveIngestRequest,
        sources: list[dict[str, Any]],
    ) -> str:
        source_lines = "\n".join(
            (
                f"- {source['name']} [{source.get('country_code', 'GLOBAL')}, "
                f"{source.get('language', 'en')}] ({source['category']}): "
                f"{source['search_query']} | {source['url']}"
            )
            for source in sources
        )
        return f"""
Use Bright Data MCP tools to ingest current public articles and source pages.

Categories: {", ".join(request.categories)}
Countries: {", ".join(request.countries)}
Keywords: {", ".join(request.keywords)}
Investor notes: {request.notes or "None"}
Maximum articles: {request.max_articles}

Sources to search and scrape:
{source_lines}

Return strict JSON only:
{{
  "articles": [
    {{
      "title": "article title",
      "original_title": "original title when source language is not English, otherwise empty",
      "source": "source name",
      "source_id": "configured source id if known",
      "source_country": "United States|China|Global|...",
      "source_country_code": "US|CN|GLOBAL|...",
      "source_language": "en|zh|...",
      "translation_status": "not_required|translated|translation_pending",
      "category": "markets|defense|technology|science|government",
      "url": "https://...",
      "published_at": "ISO date if available",
      "summary": "one sentence",
      "original_summary": "original summary when translated, otherwise empty",
      "signal_type": "demand|supply|risk|procurement|technology",
      "entities": ["company, agency, technology, program"],
      "people": [
        {{
          "name": "person name",
          "role": "founder, executive, scientist, program lead, investor, operator",
          "organization": "company or institution",
          "reason_mentioned": "why this person matters in the article",
          "gravity_signal": "why a VC should care about this person"
        }}
      ],
      "why_it_matters": "VC/investor relevance",
      "evidence": ["specific fact", "specific fact"]
    }}
  ]
}}

Prioritize named people behind procurement demand, supply bottlenecks, defense production, scientific breakthroughs, startup opportunity, or technology adoption. Do not invent people; only include names found or strongly attributable in the scraped source.
For Chinese-language pages, translate title, summary, why_it_matters, evidence, and people reasons into English, preserve original_title/original_summary, and set source_country_code to CN.
""".strip()

    async def _fetch_feed_articles(
        self,
        job_id: str,
        request: LiveIngestRequest,
        sources: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        feed_sources = [source for source in sources if source.get("feed_url")]
        tasks = [
            asyncio.to_thread(self._fetch_single_feed, source, request)
            for source in feed_sources
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        articles: list[dict[str, Any]] = []
        for source, result in zip(feed_sources, results, strict=False):
            if isinstance(result, Exception):
                self.storage.add_event(
                    job_id,
                    "RSS Feed Ingest",
                    "feed_error",
                    f"Could not read feed for {source['name']}.",
                    {"source": source["id"], "error": str(result)},
                )
                continue
            articles.extend(result)
            self.storage.add_event(
                job_id,
                "RSS Feed Ingest",
                "feed_collected",
                f"Collected {len(result)} articles from {source['name']}.",
                {"source": source["id"], "count": len(result)},
            )
        return articles

    def _fetch_single_feed(
        self,
        source: dict[str, Any],
        request: LiveIngestRequest,
    ) -> list[dict[str, Any]]:
        feed_url = source["feed_url"]
        req = urllib.request.Request(
            feed_url,
            headers={
                "User-Agent": "SupplyDemandIntelligence/0.1 (+https://localhost)",
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
            },
        )
        with urllib.request.urlopen(req, timeout=12) as response:
            raw = response.read(1_500_000)
        root = ET.fromstring(raw)
        entries = self._rss_items(root) or self._atom_entries(root)
        articles = []
        for entry in entries[: max(3, min(12, request.max_articles))]:
            article = {
                "title": self._child_text(entry, ["title"]),
                "original_title": "",
                "source": source["name"],
                "source_id": source["id"],
                "source_country": source.get("country_name", "Global"),
                "source_country_code": source.get("country_code", "GLOBAL"),
                "source_language": source.get("language", "en"),
                "translation_required": bool(source.get("translation_required", False)),
                "category": source["category"],
                "url": self._entry_link(entry),
                "published_at": self._entry_date(entry),
                "summary": self._clean_summary(
                    self._child_text(entry, ["description", "summary", "content"])
                ),
                "original_summary": "",
                "signal_type": self._infer_signal_type(
                    self._child_text(entry, ["title"])
                    + " "
                    + self._child_text(entry, ["description", "summary", "content"])
                ),
                "entities": [],
                "people": [],
                "why_it_matters": source["why"],
                "evidence": [source["why"]],
            }
            if article["translation_required"]:
                article["original_title"] = article["title"]
                article["original_summary"] = article["summary"]
            if article["title"] and self._matches_keywords(article, request.keywords):
                articles.append(article)
        return articles

    def _rss_items(self, root: ET.Element) -> list[ET.Element]:
        return root.findall(".//item")

    def _atom_entries(self, root: ET.Element) -> list[ET.Element]:
        return [
            element
            for element in root.iter()
            if self._strip_namespace(element.tag) == "entry"
        ]

    def _child_text(self, entry: ET.Element, names: list[str]) -> str:
        wanted = set(names)
        for child in entry.iter():
            if self._strip_namespace(child.tag) in wanted and child.text:
                return html.unescape(child.text.strip())
        return ""

    def _entry_link(self, entry: ET.Element) -> str:
        for child in entry.iter():
            if self._strip_namespace(child.tag) != "link":
                continue
            href = child.attrib.get("href")
            if href:
                return href.strip()
            if child.text:
                return child.text.strip()
        return ""

    def _entry_date(self, entry: ET.Element) -> str:
        raw = self._child_text(entry, ["pubDate", "published", "updated", "date"])
        if not raw:
            return datetime.now(timezone.utc).isoformat()
        try:
            parsed = email.utils.parsedate_to_datetime(raw)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.isoformat()
        except (TypeError, ValueError):
            return raw

    def _strip_namespace(self, value: str) -> str:
        return value.rsplit("}", 1)[-1]

    def _clean_summary(self, value: str) -> str:
        text = re.sub(r"<[^>]+>", " ", value)
        text = re.sub(r"\s+", " ", text).strip()
        return html.unescape(text[:420])

    def _matches_keywords(self, article: dict[str, Any], keywords: list[str]) -> bool:
        if article.get("translation_required") or str(article.get("source_language", "")).lower().startswith("zh"):
            return True
        if not keywords:
            return True
        haystack = f"{article.get('title', '')} {article.get('summary', '')}".lower()
        tokens = [
            token
            for keyword in keywords
            for token in re.split(r"[^a-z0-9]+", keyword.lower())
            if len(token) >= 4
        ]
        return not tokens or any(token in haystack for token in tokens)

    def _seed_articles(
        self,
        request: LiveIngestRequest,
        sources: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        articles = []
        for source in sources:
            keyword = request.keywords[len(articles) % len(request.keywords)] if request.keywords else "supply chain"
            articles.append(
                {
                    "title": f"{source['name']} watch: {keyword}",
                    "original_title": "",
                    "source": source["name"],
                    "source_id": source["id"],
                    "source_country": source.get("country_name", "Global"),
                    "source_country_code": source.get("country_code", "GLOBAL"),
                    "source_language": source.get("language", "en"),
                    "translation_required": bool(source.get("translation_required", False)),
                    "category": source["category"],
                    "url": source["url"],
                    "published_at": datetime.now(timezone.utc).isoformat(),
                    "summary": f"Monitor {source['name']} for live articles related to {keyword}.",
                    "original_summary": "",
                    "signal_type": self._infer_signal_type(keyword),
                    "entities": [],
                    "people": [],
                    "why_it_matters": source["why"],
                    "evidence": [source["search_query"], source["why"]],
                }
            )
        return articles

    def _normalize_article(
        self,
        article: dict[str, Any],
        request: LiveIngestRequest,
        sources: list[dict[str, Any]],
    ) -> dict[str, Any]:
        source = self._source_for_article(article, sources)
        article = self.translation_tool.normalize_article(article, source)
        title = str(article.get("title") or "Untitled article").strip()
        url = str(article.get("url") or "").strip()
        article_id = "article_" + hashlib.sha1(f"{title}|{url}".encode("utf-8")).hexdigest()[:10]
        evidence = article.get("evidence")
        if not isinstance(evidence, list):
            evidence = [str(evidence)] if evidence else []
        entities = article.get("entities")
        if not isinstance(entities, list):
            entities = []
        people = article.get("people")
        if not isinstance(people, list):
            people = []
        normalized_people = []
        for person in people[:8]:
            if not isinstance(person, dict):
                continue
            name = str(person.get("name") or "").strip()
            if not name:
                continue
            normalized_people.append(
                {
                    "name": name,
                    "role": str(person.get("role") or "Person mentioned").strip(),
                    "organization": str(person.get("organization") or "").strip(),
                    "reason_mentioned": str(person.get("reason_mentioned") or "").strip(),
                    "gravity_signal": str(person.get("gravity_signal") or "").strip(),
                }
            )
        category = str(article.get("category") or (request.categories[0] if request.categories else "markets"))
        return {
            "id": article_id,
            "title": title,
            "original_title": str(article.get("original_title") or "").strip(),
            "source": str(article.get("source") or "Unknown source").strip(),
            "source_id": str(article.get("source_id") or source.get("id", "")).strip(),
            "source_country": str(article.get("source_country") or source.get("country_name", "Global")).strip(),
            "source_country_code": str(article.get("source_country_code") or source.get("country_code", "GLOBAL")).strip(),
            "source_language": str(article.get("source_language") or source.get("language", "en")).strip(),
            "translation_status": str(article.get("translation_status") or "not_required").strip(),
            "translated_from": str(article.get("translated_from") or "").strip(),
            "translator": str(article.get("translator") or "").strip(),
            "branch_query_id": str(article.get("branch_query_id") or "").strip(),
            "branch_query": str(article.get("branch_query") or "").strip(),
            "discovery_reason": str(article.get("discovery_reason") or "").strip(),
            "parent_event_ids": [
                str(item)
                for item in article.get("parent_event_ids", [])
                if str(item).strip()
            ][:8]
            if isinstance(article.get("parent_event_ids"), list)
            else [],
            "category": category,
            "url": url,
            "published_at": str(article.get("published_at") or datetime.now(timezone.utc).isoformat()),
            "summary": str(article.get("summary") or title).strip(),
            "original_summary": str(article.get("original_summary") or "").strip(),
            "signal_type": self._valid_signal_type(str(article.get("signal_type") or "")),
            "entities": [str(entity) for entity in entities[:8]],
            "people": normalized_people,
            "why_it_matters": str(article.get("why_it_matters") or "Potential market signal.").strip(),
            "evidence": [str(item) for item in evidence[:5]],
        }

    def _source_for_article(
        self,
        article: dict[str, Any],
        sources: list[dict[str, Any]],
    ) -> dict[str, Any]:
        source_id = str(article.get("source_id") or "").strip().lower()
        source_name = str(article.get("source") or "").strip().lower()
        for source in sources:
            if source_id and source["id"].lower() == source_id:
                return source
            if source_name and source["name"].lower() == source_name:
                return source
        for source in sources:
            source_url = str(source.get("url") or "").lower()
            article_url = str(article.get("url") or "").lower()
            if source_url and article_url and source_url.split("//")[-1].split("/")[0] in article_url:
                return source
        return {}

    def _score_article(
        self,
        article: dict[str, Any],
        request: LiveIngestRequest,
    ) -> dict[str, Any]:
        text = " ".join(
            [
                article["title"],
                article["summary"],
                article["why_it_matters"],
                " ".join(article["evidence"]),
            ]
        ).lower()
        score = 52
        keyword_hits = sum(1 for keyword in request.keywords if keyword.lower() in text)
        score += min(18, keyword_hits * 6)
        if article["category"] in {"defense", "government"}:
            score += 10
        if article["category"] in {"technology", "science"}:
            score += 7
        if article.get("source_country_code") == "CN":
            score += 4
        if any(term in text for term in ["contract", "award", "procurement", "funding", "production"]):
            score += 10
        if any(term in text for term in ["shortage", "risk", "delay", "tariff", "bottleneck"]):
            score += 8
        if any(term in text for term in ["battery", "robot", "semiconductor", "drone", "munition", "grid"]):
            score += 7
        if article.get("people"):
            score += min(8, len(article["people"]) * 3)
        score = max(0, min(100, score))
        article.update(
            {
                "impact_score": score,
                "confidence": max(45, min(95, score - 5 + min(10, len(article["evidence"]) * 3))),
            }
        )
        return article

    def _synthesize(
        self,
        request: LiveIngestRequest,
        articles: list[dict[str, Any]],
        sources: list[dict[str, Any]],
        mode: str,
    ) -> dict[str, Any]:
        top = articles[0] if articles else None
        demand_index = self._average([article["impact_score"] for article in articles], 60)
        confidence = self._average([article["confidence"] for article in articles], 58)
        procurement_velocity = self._average(
            [
                article["impact_score"]
                for article in articles
                if article["signal_type"] in {"procurement", "demand"}
            ],
            demand_index,
        )
        risk_score = self._average(
            [
                article["impact_score"]
                for article in articles
                if article["signal_type"] in {"risk", "supply"}
            ],
            45,
        )
        executive_summary = (
            f"Ingested {len(articles)} live-source articles from {len(sources)} configured sources."
        )
        country_names = sorted(
            {
                str(article.get("source_country") or "Global")
                for article in articles
                if article.get("source_country")
            }
        )
        if country_names:
            executive_summary += f" Countries covered: {', '.join(country_names)}."
        if top:
            executive_summary += f" Highest-impact signal: {top['title']} from {top['source']}."

        return {
            "kind": "live_sources",
            "mode": mode,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "executive_summary": executive_summary,
            "source_catalog": sources,
            "articles": articles,
            "kpis": {
                "demand_index": demand_index,
                "supply_constraint_index": risk_score,
                "procurement_velocity": procurement_velocity,
                "risk_score": risk_score,
                "confidence": confidence,
                "signal_count": len(articles),
            },
            "thesis": [
                "Live source coverage should mix investor news, official defense pages, technology reporting, and science feeds.",
                "Official military and government sources are better for procurement demand; technology and science sources are better for early market formation.",
                "High-impact articles should be converted into company, sector, and contract watchlist objects.",
            ],
            "sector_scores": self._sector_scores(articles),
            "signals": self._signals_from_articles(articles),
            "contracts": [],
            "companies": [],
            "recommended_actions": [
                {
                    "priority": "high",
                    "action": "Run this ingest daily and diff new high-impact article signals.",
                    "why": "Fresh article deltas are more useful than stale source snapshots for VC sourcing.",
                },
                {
                    "priority": "medium",
                    "action": "Add article-to-company extraction for repeated entities.",
                    "why": "Repeated mentions across source categories indicate investable momentum.",
                },
            ],
        }

    def _source_events_from_articles(self, articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        events = []
        for article in articles:
            source_entity = self._entity(article["source"], "organization", "source")
            source_entity.update(
                {
                    "country": article.get("source_country", "Global"),
                    "country_code": article.get("source_country_code", "GLOBAL"),
                    "language": article.get("source_language", "en"),
                }
            )
            mentioned_entities = [
                self._entity(name, "organization", "mentioned entity")
                for name in article.get("entities", [])
                if str(name).strip()
            ]
            mentioned_by_name = {entity["name"].lower(): entity for entity in mentioned_entities}
            people_entities = []
            for person in article.get("people", []):
                person_entity = self._entity(person["name"], "person", person.get("role") or "person mentioned")
                person_entity.update(
                    {
                        "organization": person.get("organization", ""),
                        "reason_mentioned": person.get("reason_mentioned", ""),
                        "gravity_signal": person.get("gravity_signal", ""),
                    }
                )
                people_entities.append(person_entity)
                organization = str(person.get("organization") or "").strip()
                if organization and organization.lower() not in mentioned_by_name:
                    org_entity = self._entity(organization, "organization", "person affiliation")
                    mentioned_entities.append(org_entity)
                    mentioned_by_name[organization.lower()] = org_entity
            entities = [source_entity, *mentioned_entities, *people_entities]
            relationships = [
                {
                    "from_id": source_entity["id"],
                    "to_id": entity["id"],
                    "type": "source_to_organization",
                    "label": f"{article['source']} reported on {entity['name']}",
                    "strength": max(50, min(95, int(article["confidence"]))),
                }
                for entity in mentioned_entities
            ]
            for person, person_entity in zip(article.get("people", []), people_entities, strict=False):
                relationships.append(
                    {
                        "from_id": source_entity["id"],
                        "to_id": person_entity["id"],
                        "type": "source_to_person",
                        "label": f"{article['source']} reported on {person_entity['name']}",
                        "strength": max(50, min(95, int(article["confidence"]))),
                    }
                )
                organization = str(person.get("organization") or "").strip().lower()
                org_entity = mentioned_by_name.get(organization)
                if org_entity:
                    relationships.append(
                        {
                            "from_id": person_entity["id"],
                            "to_id": org_entity["id"],
                            "type": "person_to_organization",
                            "label": f"{person_entity['name']} -> {org_entity['name']}",
                            "strength": max(50, min(95, int(article["confidence"]))),
                        }
                    )
            fingerprint = "live_article_" + hashlib.sha1(
                f"{article['title']}|{article['url']}".encode("utf-8")
            ).hexdigest()[:12]
            events.append(
                {
                    "occurred_at": article["published_at"],
                    "event_type": f"{article['category']}_{article['signal_type']}",
                    "source": article["source"],
                    "source_url": article["url"],
                    "title": article["title"],
                    "summary": article["summary"],
                    "score": article["impact_score"],
                    "fingerprint": fingerprint,
                    "entities": entities,
                    "relationships": relationships,
                    "interpretation": {
                        "decision_relevance": self._decision_relevance(article),
                        "why_vc_cares": article["why_it_matters"],
                        "source_country": article.get("source_country", "Global"),
                        "source_country_code": article.get("source_country_code", "GLOBAL"),
                        "source_language": article.get("source_language", "en"),
                        "translation_status": article.get("translation_status", "not_required"),
                        "translated_from": article.get("translated_from", ""),
                        "translator": article.get("translator", ""),
                        "original_title": article.get("original_title", ""),
                        "original_summary": article.get("original_summary", ""),
                        "branch_query_id": article.get("branch_query_id", ""),
                        "branch_query": article.get("branch_query", ""),
                        "discovery_reason": article.get("discovery_reason", ""),
                        "parent_event_ids": article.get("parent_event_ids", []),
                        "people_implications": [
                            person.get("gravity_signal") or person.get("reason_mentioned")
                            for person in article.get("people", [])
                            if person.get("gravity_signal") or person.get("reason_mentioned")
                        ],
                        "next_question": self._next_question(article),
                        "confidence": article["confidence"],
                    },
                    "evidence": article["evidence"],
                }
            )
        return events

    def _entity(self, name: str, entity_type: str, role: str) -> dict[str, str]:
        clean_name = str(name).strip() or "Unknown"
        digest = hashlib.sha1(f"{entity_type}|{clean_name}".encode("utf-8")).hexdigest()[:10]
        return {
            "id": f"{entity_type}_{digest}",
            "type": entity_type,
            "name": clean_name,
            "role": role,
        }

    def _decision_relevance(self, article: dict[str, Any]) -> str:
        signal_type = article["signal_type"]
        if signal_type == "procurement" or article["impact_score"] >= 82:
            return "diligence"
        if signal_type in {"risk", "supply"}:
            return "watch"
        return "context"

    def _next_question(self, article: dict[str, Any]) -> str:
        if article["signal_type"] == "procurement":
            return "Which startups or suppliers can serve this buyer before incumbents lock the budget?"
        if article["signal_type"] in {"risk", "supply"}:
            return "Which portfolio theses become more valuable if this bottleneck persists?"
        if article["signal_type"] == "technology":
            return "Which pre-seed teams can commercialize this technical shift fastest?"
        return "Does this signal change the timing, entry price, or founder outreach priority?"

    def _sector_scores(self, articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for article in articles:
            grouped.setdefault(article["category"], []).append(article)
        return sorted(
            [
                {
                    "sector": category,
                    "demand": self._average([article["impact_score"] for article in group], 55),
                    "supply_constraint": self._average(
                        [
                            article["impact_score"]
                            for article in group
                            if article["signal_type"] in {"risk", "supply"}
                        ],
                        45,
                    ),
                    "opportunity": self._average([article["impact_score"] for article in group], 55),
                    "signal_count": len(group),
                }
                for category, group in grouped.items()
            ],
            key=lambda item: item["opportunity"],
            reverse=True,
        )

    def _signals_from_articles(self, articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "id": "sig_" + article["id"].removeprefix("article_"),
                "source_type": "news",
                "title": article["title"],
                "source": article["source"],
                "url": article["url"],
                "published_at": article["published_at"],
                "geography": article.get("source_country", "Global"),
                "source_country": article.get("source_country", "Global"),
                "source_country_code": article.get("source_country_code", "GLOBAL"),
                "source_language": article.get("source_language", "en"),
                "translation_status": article.get("translation_status", "not_required"),
                "entity": ", ".join(article["entities"]) if article["entities"] else article["source"],
                "sector": article["category"],
                "signal_type": article["signal_type"]
                if article["signal_type"] in {"demand", "supply", "risk", "procurement"}
                else "demand",
                "impact_score": article["impact_score"],
                "confidence": article["confidence"],
                "summary": article["summary"],
                "evidence": article["evidence"],
            }
            for article in articles
        ]

    def _infer_signal_type(self, text: str) -> str:
        lower = text.lower()
        if any(term in lower for term in ["contract", "award", "procurement", "solicitation"]):
            return "procurement"
        if any(term in lower for term in ["合同", "采购", "招标", "中标"]):
            return "procurement"
        if any(term in lower for term in ["shortage", "risk", "delay", "tariff", "attack"]):
            return "risk"
        if any(term in lower for term in ["风险", "延误", "短缺", "制裁"]):
            return "risk"
        if any(term in lower for term in ["supply", "production", "factory", "manufacturing"]):
            return "supply"
        if any(term in lower for term in ["供应链", "生产", "制造", "工厂"]):
            return "supply"
        if any(term in lower for term in ["research", "breakthrough", "technology", "robot", "semiconductor"]):
            return "technology"
        if any(term in lower for term in ["研究", "突破", "技术", "机器人", "半导体", "人工智能"]):
            return "technology"
        return "demand"

    def _valid_signal_type(self, value: str) -> str:
        lowered = value.lower()
        if lowered in {"demand", "supply", "risk", "procurement", "technology"}:
            return lowered
        return self._infer_signal_type(value)

    def _extract_json(self, text: str) -> Any:
        stripped = text.strip()
        fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, flags=re.DOTALL)
        if fenced:
            stripped = fenced.group(1).strip()
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass
        starts = [pos for pos in [stripped.find("{"), stripped.find("[")] if pos >= 0]
        if not starts:
            raise ValueError("no JSON object found")
        start = min(starts)
        candidate = stripped[start:]
        end = max(candidate.rfind("}"), candidate.rfind("]"))
        if end < 0:
            raise ValueError("no JSON terminator found")
        return json.loads(candidate[: end + 1])

    def _average(self, values: list[int], default: int) -> int:
        if not values:
            return default
        return int(round(sum(values) / len(values)))
