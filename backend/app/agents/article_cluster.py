from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from backend.app.storage import Storage


ClusterDefinition = dict[str, Any]


CLUSTER_DEFINITIONS: list[ClusterDefinition] = [
    {
        "id": "cluster_defense_procurement",
        "label": "Defense Procurement Demand",
        "keywords": [
            "defense",
            "dod",
            "army",
            "navy",
            "air force",
            "space force",
            "contract",
            "award",
            "procurement",
            "program",
            "munition",
            "missile",
        ],
    },
    {
        "id": "cluster_shipbuilding_industrial_base",
        "label": "Shipbuilding And Industrial Base",
        "keywords": [
            "shipbuilding",
            "submarine",
            "naval",
            "yard",
            "industrial base",
            "manufacturing",
            "production",
            "capacity",
            "supplier",
            "workforce",
        ],
    },
    {
        "id": "cluster_robotics_autonomy",
        "label": "Robotics And Autonomy",
        "keywords": [
            "robot",
            "robotics",
            "autonomy",
            "autonomous",
            "drone",
            "uav",
            "uncrewed",
            "warehouse",
            "manufacturing automation",
        ],
    },
    {
        "id": "cluster_semiconductors_compute",
        "label": "Semiconductors And Compute",
        "keywords": [
            "semiconductor",
            "chip",
            "gpu",
            "compute",
            "datacenter",
            "data center",
            "ai accelerator",
            "foundry",
            "memory",
        ],
    },
    {
        "id": "cluster_energy_critical_minerals",
        "label": "Energy Storage And Critical Minerals",
        "keywords": [
            "battery",
            "lithium",
            "critical mineral",
            "rare earth",
            "grid",
            "energy storage",
            "power",
            "resilience",
            "electrification",
        ],
    },
    {
        "id": "cluster_science_breakthroughs",
        "label": "Science And Technical Breakthroughs",
        "keywords": [
            "research",
            "scientist",
            "university",
            "lab",
            "breakthrough",
            "materials",
            "biology",
            "chemistry",
            "prototype",
            "patent",
        ],
    },
    {
        "id": "cluster_startup_venture",
        "label": "Startup And Venture Formation",
        "keywords": [
            "startup",
            "founder",
            "funding",
            "seed",
            "pre-seed",
            "y combinator",
            "techcrunch",
            "venture",
            "raised",
            "spinout",
        ],
    },
    {
        "id": "cluster_policy_government_spend",
        "label": "Policy And Government Spend",
        "keywords": [
            "policy",
            "regulation",
            "federal",
            "state",
            "city",
            "grant",
            "budget",
            "appropriation",
            "sam.gov",
            "usaspending",
        ],
    },
]


class ArticleClusterAgent:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    async def run(self, job_id: str) -> dict[str, Any]:
        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "collecting_articles", "percent": 12},
        )
        self.storage.add_event(
            job_id,
            "Article Cluster Agent",
            "started",
            "Clustering stored articles and source events.",
        )

        articles = self._collect_articles()
        self.storage.add_event(
            job_id,
            "Article Cluster Agent",
            "collected",
            f"Collected {len(articles)} unique article/source-event records for clustering.",
            {"article_count": len(articles)},
        )
        self.storage.update_job(
            job_id,
            progress={"stage": "clustering", "percent": 48},
        )

        clusters, cluster_edges = self._cluster_articles(articles)
        people_rankings = self._rank_people(clusters)
        data = self._synthesize(articles, clusters, cluster_edges, people_rankings)

        self.storage.update_job(
            job_id,
            progress={"stage": "persisting_clusters", "percent": 86},
        )
        analysis = self.storage.create_analysis(
            job_id=job_id,
            title="Article Clusters",
            summary=data["executive_summary"],
            request={"kind": "article_clusters", "autopilot": True},
            data=data,
        )
        self.storage.update_job(
            job_id,
            status="succeeded",
            progress={"stage": "complete", "percent": 100},
            analysis_id=analysis["id"],
        )
        self.storage.add_event(
            job_id,
            "Article Cluster Agent",
            "completed",
            "Article clustering completed and stored.",
            {
                "analysis_id": analysis["id"],
                "clusters": len(clusters),
                "articles_clustered": len(articles),
            },
        )
        return analysis

    def _collect_articles(self) -> list[dict[str, Any]]:
        collected: dict[str, dict[str, Any]] = {}
        for analysis in self.storage.list_analyses(limit=60):
            data = analysis.get("data", {})
            if data.get("kind") == "article_clusters":
                continue
            for article in data.get("articles", []) or []:
                normalized = self._article_from_analysis(article, analysis)
                collected[self._fingerprint(normalized)] = normalized

        for event in self.storage.list_source_events(limit=160):
            normalized = self._article_from_source_event(event)
            key = self._fingerprint(normalized)
            current = collected.get(key)
            if current:
                current["people"] = self._merge_people(current["people"], normalized["people"])
                current["entities"] = sorted(set(current["entities"] + normalized["entities"]))
                current["score"] = max(current["score"], normalized["score"])
                continue
            collected[key] = normalized

        return sorted(
            collected.values(),
            key=lambda item: (item.get("published_at") or "", item.get("score") or 0),
            reverse=True,
        )[:120]

    def _article_from_analysis(
        self,
        article: dict[str, Any],
        analysis: dict[str, Any],
    ) -> dict[str, Any]:
        people = []
        for person in article.get("people", []) or []:
            if not isinstance(person, dict) or not person.get("name"):
                continue
            people.append(
                {
                    "name": str(person.get("name") or "").strip(),
                    "role": str(person.get("role") or "Person mentioned").strip(),
                    "organization": str(person.get("organization") or "").strip(),
                    "why": str(
                        person.get("gravity_signal")
                        or person.get("reason_mentioned")
                        or article.get("why_it_matters")
                        or article.get("summary")
                        or ""
                    ).strip(),
                }
            )
        return {
            "id": str(article.get("id") or self._fallback_id(article)),
            "title": str(article.get("title") or "Untitled article").strip(),
            "source": str(article.get("source") or "Unknown source").strip(),
            "url": str(article.get("url") or "").strip(),
            "category": str(article.get("category") or "news").strip(),
            "published_at": str(article.get("published_at") or analysis.get("created_at") or ""),
            "summary": str(article.get("summary") or article.get("why_it_matters") or "").strip(),
            "signal_type": str(article.get("signal_type") or "signal").strip(),
            "score": int(article.get("impact_score") or article.get("score") or 50),
            "entities": [str(entity) for entity in article.get("entities", []) or []],
            "people": people,
            "evidence": [str(item) for item in article.get("evidence", []) or []],
            "analysis_id": analysis.get("id"),
        }

    def _article_from_source_event(self, event: dict[str, Any]) -> dict[str, Any]:
        entities: list[str] = []
        people: list[dict[str, str]] = []
        for entity in event.get("entities", []) or []:
            name = str(entity.get("name") or "").strip()
            if not name:
                continue
            if entity.get("type") == "person":
                people.append(
                    {
                        "name": name,
                        "role": str(entity.get("role") or "Person mentioned").strip(),
                        "organization": str(entity.get("organization") or "").strip(),
                        "why": str(
                            entity.get("gravity_signal")
                            or event.get("interpretation", {}).get("why_vc_cares")
                            or event.get("summary")
                            or ""
                        ).strip(),
                    }
                )
            else:
                entities.append(name)
        return {
            "id": str(event.get("id") or self._fallback_id(event)),
            "title": str(event.get("title") or "Untitled source event").strip(),
            "source": str(event.get("source") or "Unknown source").strip(),
            "url": str(event.get("source_url") or "").strip(),
            "category": str(event.get("event_type") or "source_event").strip(),
            "published_at": str(event.get("occurred_at") or event.get("created_at") or ""),
            "summary": str(event.get("summary") or "").strip(),
            "signal_type": str(event.get("event_type") or "signal").strip(),
            "score": int(event.get("score") or 50),
            "entities": entities,
            "people": people,
            "evidence": [str(item) for item in event.get("evidence", []) or []],
            "analysis_id": event.get("analysis_id"),
        }

    def _cluster_articles(
        self,
        articles: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        cluster_edges: list[dict[str, Any]] = []

        for article in articles:
            cluster_id, strength, matched_terms = self._best_cluster(article)
            enriched_article = {**article, "matched_terms": matched_terms}
            grouped[cluster_id].append(enriched_article)
            cluster_edges.append(
                {
                    "cluster_id": cluster_id,
                    "article_id": article["id"],
                    "strength": strength,
                    "matched_terms": matched_terms,
                }
            )

        clusters = []
        definitions_by_id = {definition["id"]: definition for definition in CLUSTER_DEFINITIONS}
        for cluster_id, items in grouped.items():
            definition = definitions_by_id.get(
                cluster_id,
                {
                    "id": cluster_id,
                    "label": self._title_from_cluster_id(cluster_id),
                    "keywords": [],
                },
            )
            clusters.append(self._build_cluster(definition, items))

        clusters.sort(
            key=lambda cluster: (
                cluster["score"],
                cluster["people_count"],
                cluster["article_count"],
            ),
            reverse=True,
        )
        return clusters[:10], cluster_edges

    def _best_cluster(self, article: dict[str, Any]) -> tuple[str, int, list[str]]:
        text = self._article_text(article)
        best_definition = CLUSTER_DEFINITIONS[0]
        best_score = -1
        best_terms: list[str] = []
        for definition in CLUSTER_DEFINITIONS:
            terms = [term for term in definition["keywords"] if term in text]
            score = len(terms) * 12
            if article.get("category") in {"defense", "government"} and "defense" in definition["id"]:
                score += 10
            if article.get("source", "").lower() in {"techcrunch", "y combinator"} and "startup" in definition["id"]:
                score += 14
            if score > best_score:
                best_definition = definition
                best_score = score
                best_terms = terms

        if best_score <= 0:
            fallback = self._fallback_cluster_id(article)
            return fallback, 35, []
        return best_definition["id"], max(45, min(100, 48 + best_score)), best_terms[:8]

    def _build_cluster(
        self,
        definition: ClusterDefinition,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        article_ids = [item["id"] for item in items]
        people = self._people_for_items(items)
        sources = sorted({item["source"] for item in items if item.get("source")})
        keywords = self._top_terms(items, definition.get("keywords", []))
        average_score = round(sum(int(item["score"]) for item in items) / max(1, len(items)))
        source_bonus = min(8, len(sources) * 2)
        people_bonus = min(12, len(people) * 3)
        article_bonus = min(12, len(items) * 2)
        score = max(0, min(100, average_score + source_bonus + people_bonus + article_bonus - 8))
        evidence_items = sorted(items, key=lambda item: item["score"], reverse=True)[:4]
        evidence = [
            {
                "article_id": item["id"],
                "title": item["title"],
                "source": item["source"],
                "url": item["url"],
                "score": item["score"],
                "summary": item["summary"],
            }
            for item in evidence_items
        ]
        top_people = people[:6]
        summary = self._cluster_summary(definition["label"], items, top_people, sources)
        return {
            "id": definition["id"],
            "label": definition["label"],
            "summary": summary,
            "score": score,
            "article_count": len(items),
            "people_count": len(people),
            "article_ids": article_ids,
            "people": top_people,
            "sources": sources[:8],
            "keywords": keywords,
            "evidence": evidence,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    def _people_for_items(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        people: dict[str, dict[str, Any]] = {}
        for item in items:
            for person in item.get("people", []):
                name = person.get("name", "").strip()
                if not name:
                    continue
                person_id = self._stable_person_id(name)
                current = people.get(person_id)
                if not current:
                    people[person_id] = {
                        "id": person_id,
                        "name": name,
                        "role": person.get("role") or "Person mentioned",
                        "organization": person.get("organization") or "",
                        "gravity": int(item["score"]),
                        "article_ids": [item["id"]],
                        "why": person.get("why") or item.get("summary") or "",
                    }
                    continue
                current["gravity"] = max(int(current["gravity"]), int(item["score"]))
                current["article_ids"] = sorted(set(current["article_ids"] + [item["id"]]))
                current["role"] = current["role"] or person.get("role") or ""
                current["organization"] = current["organization"] or person.get("organization") or ""
                current["why"] = current["why"] or person.get("why") or item.get("summary") or ""

        ranked = sorted(
            people.values(),
            key=lambda person: (person["gravity"], len(person["article_ids"])),
            reverse=True,
        )
        return [
            {
                **person,
                "gravity": min(100, int(person["gravity"]) + min(12, len(person["article_ids"]) * 3)),
            }
            for person in ranked
        ]

    def _rank_people(self, clusters: list[dict[str, Any]]) -> list[dict[str, Any]]:
        people: dict[str, dict[str, Any]] = {}
        for cluster in clusters:
            for person in cluster["people"]:
                current = people.get(person["id"])
                if not current:
                    people[person["id"]] = {
                        **person,
                        "cluster_ids": [cluster["id"]],
                        "cluster_labels": [cluster["label"]],
                    }
                    continue
                current["gravity"] = max(current["gravity"], person["gravity"])
                current["article_ids"] = sorted(set(current["article_ids"] + person["article_ids"]))
                current["cluster_ids"] = sorted(set(current["cluster_ids"] + [cluster["id"]]))
                current["cluster_labels"] = sorted(set(current["cluster_labels"] + [cluster["label"]]))
        ranked = sorted(
            people.values(),
            key=lambda person: (person["gravity"], len(person["article_ids"]), len(person["cluster_ids"])),
            reverse=True,
        )
        return ranked[:20]

    def _synthesize(
        self,
        articles: list[dict[str, Any]],
        clusters: list[dict[str, Any]],
        cluster_edges: list[dict[str, Any]],
        people_rankings: list[dict[str, Any]],
    ) -> dict[str, Any]:
        top_cluster = clusters[0] if clusters else None
        top_person = people_rankings[0] if people_rankings else None
        executive_summary = f"Clustered {len(articles)} stored article/source-event records into {len(clusters)} live themes."
        if top_cluster:
            executive_summary += f" Highest-gravity theme: {top_cluster['label']} at {top_cluster['score']}/100."
        if top_person:
            executive_summary += f" Highest-gravity person: {top_person['name']}."

        average_score = round(
            sum(cluster["score"] for cluster in clusters) / max(1, len(clusters))
        )
        return {
            "kind": "article_clusters",
            "mode": "scheduled",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "executive_summary": executive_summary,
            "kpis": {
                "demand_index": average_score,
                "supply_constraint_index": self._cluster_score(clusters, "supply"),
                "procurement_velocity": self._cluster_score(clusters, "procurement"),
                "risk_score": self._cluster_score(clusters, "risk"),
                "confidence": min(95, 52 + len(articles)),
                "signal_count": len(articles),
            },
            "thesis": [
                "Article clusters identify converging demand, supply, policy, and technical signals.",
                "People attached to multiple high-scoring clusters should be investigated before the market fully prices them.",
            ],
            "sector_scores": [
                {
                    "sector": cluster["label"],
                    "demand": cluster["score"],
                    "supply_constraint": self._supply_proxy(cluster),
                    "opportunity": min(100, cluster["score"] + cluster["people_count"] * 2),
                    "signal_count": cluster["article_count"],
                }
                for cluster in clusters
            ],
            "signals": [],
            "contracts": [],
            "companies": [],
            "recommended_actions": [
                {
                    "priority": "high" if (top_cluster and top_cluster["score"] >= 80) else "medium",
                    "action": "Open the highest-gravity cluster and inspect the people attached to the evidence articles.",
                    "why": "The cluster job is converting raw article intake into themes VCs can act on.",
                }
            ],
            "clusters": clusters,
            "cluster_edges": cluster_edges,
            "people_rankings": people_rankings,
            "articles_clustered": len(articles),
            "people_seen": len(people_rankings),
        }

    def _cluster_score(self, clusters: list[dict[str, Any]], needle: str) -> int:
        matched = [
            cluster["score"]
            for cluster in clusters
            if needle in " ".join(cluster.get("keywords", []) + [cluster.get("label", "")]).lower()
        ]
        if not matched:
            return round(sum(cluster["score"] for cluster in clusters) / max(1, len(clusters)))
        return round(sum(matched) / len(matched))

    def _supply_proxy(self, cluster: dict[str, Any]) -> int:
        text = " ".join(cluster.get("keywords", []) + [cluster.get("summary", "")]).lower()
        supply_terms = ["supply", "capacity", "shortage", "industrial", "minerals", "production"]
        hits = sum(1 for term in supply_terms if term in text)
        return min(100, max(35, cluster["score"] - 12 + hits * 8))

    def _cluster_summary(
        self,
        label: str,
        items: list[dict[str, Any]],
        people: list[dict[str, Any]],
        sources: list[str],
    ) -> str:
        top_article = max(items, key=lambda item: item["score"]) if items else None
        person_text = (
            f" People to inspect: {', '.join(person['name'] for person in people[:3])}."
            if people
            else " No named people have been extracted for this theme yet."
        )
        source_text = f" Sources: {', '.join(sources[:3])}." if sources else ""
        article_text = f" Lead evidence: {top_article['title']}." if top_article else ""
        return f"{label} is forming from {len(items)} recent article/source-event records.{article_text}{person_text}{source_text}"

    def _top_terms(self, items: list[dict[str, Any]], seed_terms: list[str]) -> list[str]:
        text = " ".join(self._article_text(item) for item in items)
        terms = [term for term in seed_terms if term in text]
        tokens = [
            token
            for token in re.findall(r"[a-z][a-z0-9-]{3,}", text)
            if token
            not in {
                "with",
                "from",
                "that",
                "this",
                "will",
                "have",
                "into",
                "over",
                "more",
                "said",
                "their",
            }
        ]
        counts: dict[str, int] = defaultdict(int)
        for token in tokens:
            counts[token] += 1
        ranked_tokens = [
            token for token, _ in sorted(counts.items(), key=lambda item: item[1], reverse=True)
        ]
        return list(dict.fromkeys(terms + ranked_tokens))[:10]

    def _article_text(self, article: dict[str, Any]) -> str:
        return " ".join(
            [
                str(article.get("title") or ""),
                str(article.get("source") or ""),
                str(article.get("category") or ""),
                str(article.get("summary") or ""),
                str(article.get("signal_type") or ""),
                " ".join(str(entity) for entity in article.get("entities", []) or []),
                " ".join(str(item) for item in article.get("evidence", []) or []),
            ]
        ).lower()

    def _fallback_cluster_id(self, article: dict[str, Any]) -> str:
        category = re.sub(r"[^a-z0-9]+", "_", str(article.get("category") or "general").lower())
        return f"cluster_{category.strip('_') or 'general'}"

    def _title_from_cluster_id(self, cluster_id: str) -> str:
        return cluster_id.replace("cluster_", "").replace("_", " ").title()

    def _fingerprint(self, article: dict[str, Any]) -> str:
        identity = article.get("url") or f"{article.get('title')}|{article.get('source')}"
        return hashlib.sha1(str(identity).lower().encode("utf-8")).hexdigest()

    def _fallback_id(self, item: dict[str, Any]) -> str:
        title = str(item.get("title") or item.get("summary") or "article")
        source = str(item.get("source") or "")
        return "article_" + hashlib.sha1(f"{title}|{source}".encode("utf-8")).hexdigest()[:10]

    def _stable_person_id(self, name: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        return f"person_{slug or 'unknown'}"

    def _merge_people(
        self,
        left: list[dict[str, Any]],
        right: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        people: dict[str, dict[str, Any]] = {}
        for person in left + right:
            name = str(person.get("name") or "").strip()
            if not name:
                continue
            people[self._stable_person_id(name)] = {**people.get(self._stable_person_id(name), {}), **person}
        return list(people.values())
