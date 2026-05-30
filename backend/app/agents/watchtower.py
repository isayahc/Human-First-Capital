from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from backend.app.agents.startup_scout import StartupScoutAgent
from backend.app.models import StartupScoutRequest, ThesisWatchRequest
from backend.app.policy_catalog import policy_signals_for
from backend.app.storage import Storage


class WatchtowerAgent:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.startup_scout = StartupScoutAgent(storage)

    async def run(self, job_id: str, watch: dict[str, Any]) -> dict[str, Any]:
        config = ThesisWatchRequest.model_validate(watch.get("config", {}))
        request_payload = {"kind": "watchtower", "watch_id": watch["id"], **config.model_dump()}

        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "watchtower:start", "percent": 8},
        )
        self.storage.add_event(
            job_id,
            "Watchtower",
            "started",
            "Passive thesis watch started.",
            {
                "watch_id": watch["id"],
                "discovery_mode": config.discovery_mode,
                "themes": config.themes,
            },
        )

        scout_request = StartupScoutRequest(
            thesis=config.thesis,
            sources=["TechCrunch", "Y Combinator"],
            themes=config.themes,
            stage_focus="any",
            discovery_mode=config.discovery_mode,
            max_targets=12,
            live_scrape=config.live_scrape,
            notes=config.notes,
        )

        self.storage.update_job(
            job_id,
            progress={"stage": "watchtower:startup-scout", "percent": 28},
        )
        targets = await self._collect_targets(job_id, scout_request)
        targets.sort(key=lambda item: item["vc_return_score"], reverse=True)
        targets = targets[: scout_request.max_targets]

        self.storage.update_job(
            job_id,
            progress={"stage": "watchtower:policy", "percent": 48},
        )
        policy_signals = policy_signals_for(config.policy_states, config.themes)
        policy_impacts = self._policy_impacts(targets, policy_signals)

        self.storage.update_job(
            job_id,
            progress={"stage": "watchtower:interpret", "percent": 64},
        )
        source_feed = self._source_feed(watch, targets, policy_signals, policy_impacts)
        entity_graph = self._entity_graph(targets, policy_signals, policy_impacts, source_feed)
        alerts = self._alerts(
            watch=watch,
            config=config,
            targets=targets,
            policy_signals=policy_signals,
            policy_impacts=policy_impacts,
        )
        alerts.sort(key=lambda item: item["score"], reverse=True)
        decision_briefs = self._decision_briefs(
            analysis_id="",
            alerts=alerts,
            targets=targets,
            policy_impacts=policy_impacts,
            source_feed=source_feed,
        )

        data = self._synthesize(
            watch=watch,
            config=config,
            targets=targets,
            policy_signals=policy_signals,
            policy_impacts=policy_impacts,
            entity_graph=entity_graph,
            alerts=alerts,
            source_feed=source_feed,
            decision_briefs=decision_briefs,
        )
        analysis = self.storage.create_analysis(
            job_id=job_id,
            title=f"Watchtower: {config.name}",
            summary=data["executive_summary"],
            request=request_payload,
            data=data,
        )

        stored_alerts = []
        for alert in alerts:
            saved = self.storage.create_alert(
                {
                    **alert,
                    "watch_id": watch["id"],
                    "analysis_id": analysis["id"],
                }
            )
            if saved:
                stored_alerts.append(saved)
        data["stored_alerts"] = stored_alerts
        stored_source_events = []
        for event in source_feed:
            saved_event = self.storage.create_source_event(
                {
                    **event,
                    "watch_id": watch["id"],
                    "analysis_id": analysis["id"],
                }
            )
            if saved_event:
                stored_source_events.append(saved_event)
        data["source_feed"] = source_feed
        data["stored_source_events"] = stored_source_events
        data["decision_briefs"] = self._decision_briefs(
            analysis_id=analysis["id"],
            alerts=alerts,
            targets=targets,
            policy_impacts=policy_impacts,
            source_feed=source_feed,
        )
        analysis = self.storage.update_analysis_data(analysis["id"], data) or analysis

        self.storage.update_watch_run(watch["id"], last_analysis_id=analysis["id"])
        self.storage.update_job(
            job_id,
            status="succeeded",
            progress={"stage": "complete", "percent": 100},
            analysis_id=analysis["id"],
        )
        self.storage.add_event(
            job_id,
            "Watchtower",
            "completed",
            "Passive watch completed and alerts were written to the inbox.",
            {"analysis_id": analysis["id"], "alerts": len(stored_alerts)},
        )
        return analysis

    async def _collect_targets(
        self,
        job_id: str,
        scout_request: StartupScoutRequest,
    ) -> list[dict[str, Any]]:
        if scout_request.live_scrape and self.startup_scout._live_agent_available():
            self.storage.add_event(
                job_id,
                "Bright Data Watchtower",
                "live_query",
                "Querying Bright Data through AG2 for fresh startup targets.",
                {"themes": scout_request.themes, "discovery_mode": scout_request.discovery_mode},
            )
            raw_targets = await self.startup_scout._run_live_brightdata_agent(job_id, scout_request)
        else:
            self.storage.add_event(
                job_id,
                "Bright Data Watchtower",
                "seeded_query",
                "Live AG2/Bright Data credentials unavailable; using Bright Data-sourced seed corpus while preserving job tracking.",
                {"themes": scout_request.themes, "discovery_mode": scout_request.discovery_mode},
            )
            raw_targets = self.startup_scout._seeded_targets(scout_request)

        return [self.startup_scout._score_target(target, scout_request) for target in raw_targets]

    def _policy_impacts(
        self,
        targets: list[dict[str, Any]],
        policy_signals: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        impacts = []
        for target in targets:
            target_text = " ".join(
                [
                    target["name"],
                    target["category"],
                    target["return_thesis"],
                    target["why_now"],
                    target.get("discovery_signal", ""),
                ]
            ).lower()
            for policy in policy_signals:
                category_text = " ".join(policy["affected_categories"]).lower()
                overlap = sum(1 for token in self._tokens(category_text) if token in target_text)
                if overlap <= 0:
                    continue
                posture_bonus = {"tailwind": 8, "mixed": 4, "headwind": 6}.get(policy["posture"], 4)
                score = min(100, policy["impact_score"] + overlap * 4 + posture_bonus)
                impacts.append(
                    {
                        "id": self._id("policy_impact", target["id"], policy["id"]),
                        "company": target["name"],
                        "company_id": target["id"],
                        "policy_id": policy["id"],
                        "policy_title": policy["title"],
                        "state": policy["state"],
                        "posture": policy["posture"],
                        "score": score,
                        "summary": policy["opportunity"] if policy["posture"] != "headwind" else policy["risk"],
                    }
                )
        return sorted(impacts, key=lambda item: item["score"], reverse=True)

    def _entity_graph(
        self,
        targets: list[dict[str, Any]],
        policy_signals: list[dict[str, Any]],
        policy_impacts: list[dict[str, Any]],
        source_feed: list[dict[str, Any]],
    ) -> dict[str, Any]:
        nodes: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []

        for target in targets:
            nodes[target["id"]] = {
                "id": target["id"],
                "type": "company",
                "label": target["name"],
                "subtitle": target["category"],
                "score": target["vc_return_score"],
                "url": target["url"],
            }
            for person in target.get("people", []):
                nodes[person["id"]] = {
                    "id": person["id"],
                    "type": "person",
                    "label": person["name"],
                    "subtitle": person["role"],
                    "score": person["outreach_score"],
                    "url": person["linkedin_url"],
                }
                edges.append(
                    {
                        "id": self._id("edge", person["id"], target["id"]),
                        "from": person["id"],
                        "to": target["id"],
                        "label": "founder/operator",
                        "strength": min(100, person["outreach_score"]),
                    }
                )

            for buyer in self._buyer_nodes(target):
                nodes[buyer["id"]] = buyer
                edges.append(
                    {
                        "id": self._id("edge", buyer["id"], target["id"]),
                        "from": buyer["id"],
                        "to": target["id"],
                        "label": "buyer/user signal",
                        "strength": buyer["score"],
                    }
                )

        for policy in policy_signals:
            nodes[policy["id"]] = {
                "id": policy["id"],
                "type": "policy",
                "label": policy["state"],
                "subtitle": policy["title"],
                "score": policy["impact_score"],
                "url": policy["source_url"],
            }

        for impact in policy_impacts:
            edges.append(
                {
                    "id": impact["id"],
                    "from": impact["policy_id"],
                    "to": impact["company_id"],
                    "label": f"{impact['posture']} policy impact",
                    "strength": impact["score"],
                }
            )

        for event in source_feed[:14]:
            event_id = event["id"]
            nodes[event_id] = {
                "id": event_id,
                "type": "event",
                "label": event["title"],
                "subtitle": event["event_type"],
                "score": event["score"],
                "url": event.get("source_url", ""),
            }
            for relationship in event.get("relationships", []):
                to_id = relationship.get("to_id")
                from_id = relationship.get("from_id", event_id)
                if not to_id or to_id not in nodes:
                    continue
                edges.append(
                    {
                        "id": self._id("edge", event_id, to_id, relationship.get("type", "related")),
                        "from": from_id if from_id in nodes else event_id,
                        "to": to_id,
                        "label": relationship.get("type", "event signal"),
                        "strength": min(100, int(relationship.get("strength", event["score"]))),
                    }
                )

        return {
            "nodes": sorted(nodes.values(), key=lambda item: item["score"], reverse=True),
            "edges": sorted(edges, key=lambda item: item["strength"], reverse=True),
        }

    def _buyer_nodes(self, target: dict[str, Any]) -> list[dict[str, Any]]:
        text = " ".join([target.get("traction_signal", ""), " ".join(target.get("evidence", []))]).lower()
        buyers = []
        buyer_terms = [
            ("UK Royal Marine Commandos", "public defense buyer", 92, "royal marine"),
            ("NATO forces", "defense alliance buyer", 90, "nato"),
            ("US brands", "commercial procurement buyer", 78, "40+ brands"),
            ("Oil and gas operators", "industrial buyer", 76, "oil"),
            ("Grocery operators", "industrial buyer", 72, "grocery"),
            ("Defense primes and labs", "defense buyer", 70, "defense autonomy"),
        ]
        for name, role, score, marker in buyer_terms:
            if marker in text:
                buyers.append(
                    {
                        "id": self._id("buyer", name),
                        "type": "buyer",
                        "label": name,
                        "subtitle": role,
                        "score": score,
                        "url": "",
                    }
                )
        return buyers

    def _source_feed(
        self,
        watch: dict[str, Any],
        targets: list[dict[str, Any]],
        policy_signals: list[dict[str, Any]],
        policy_impacts: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        feed: list[dict[str, Any]] = []
        timestamp = datetime.now(timezone.utc).isoformat()

        for target in targets[:10]:
            people_entities = [
                {
                    "id": person["id"],
                    "type": "person",
                    "name": person["name"],
                    "role": person["role"],
                }
                for person in target.get("people", [])[:3]
            ]
            entities = [
                {
                    "id": target["id"],
                    "type": "organization",
                    "name": target["name"],
                    "role": target["category"],
                },
                *people_entities,
            ]
            relationships = [
                {
                    "from_id": person["id"],
                    "to_id": target["id"],
                    "type": "person_to_organization",
                    "label": f"{person['name']} -> {target['name']}",
                    "strength": person["outreach_score"],
                }
                for person in target.get("people", [])[:3]
            ]
            for buyer in self._buyer_nodes(target):
                entities.append(
                    {
                        "id": buyer["id"],
                        "type": "organization",
                        "name": buyer["label"],
                        "role": buyer["subtitle"],
                    }
                )
                relationships.append(
                    {
                        "from_id": buyer["id"],
                        "to_id": target["id"],
                        "type": "organization_to_organization",
                        "label": f"{buyer['label']} -> {target['name']}",
                        "strength": buyer["score"],
                    }
                )

            feed.append(
                {
                    "id": self._id("event", watch["id"], target["id"], "startup_signal"),
                    "watch_id": watch["id"],
                    "analysis_id": None,
                    "created_at": timestamp,
                    "occurred_at": timestamp,
                    "event_type": "startup_signal",
                    "source": target["source"],
                    "source_url": target["url"],
                    "title": f"{target['name']} has an underpriced venture signal",
                    "summary": target.get("undervalued_reason") or target["return_thesis"],
                    "score": max(int(target["vc_return_score"]), int(target.get("pricing_gap_score", 0))),
                    "fingerprint": self._id("source", watch["id"], target["id"], target["funding_maturity"]),
                    "entities": entities,
                    "relationships": relationships,
                    "interpretation": {
                        "decision_relevance": "reach_out" if target.get("pricing_gap_score", 0) >= 85 else "diligence",
                        "why_vc_cares": target["return_thesis"],
                        "next_question": target["diligence_question"],
                        "confidence": target.get("discovery_score", target["vc_return_score"]),
                    },
                    "evidence": target.get("evidence", []),
                }
            )

        for policy in policy_signals:
            feed.append(
                {
                    "id": self._id("event", watch["id"], policy["id"], "policy_signal"),
                    "watch_id": watch["id"],
                    "analysis_id": None,
                    "created_at": timestamp,
                    "occurred_at": self._occurred_at(policy["effective_date"]),
                    "event_type": "policy_signal",
                    "source": policy["source"],
                    "source_url": policy["source_url"],
                    "title": f"{policy['state']}: {policy['title']}",
                    "summary": policy["summary"],
                    "score": policy["impact_score"],
                    "fingerprint": self._id("source", watch["id"], policy["id"], policy["status"]),
                    "entities": [
                        {
                            "id": policy["id"],
                            "type": "policy",
                            "name": policy["state"],
                            "role": policy["policy_area"],
                        }
                    ],
                    "relationships": [],
                    "interpretation": {
                        "decision_relevance": "tailwind" if policy["posture"] == "tailwind" else "risk_check",
                        "why_vc_cares": policy["opportunity"] if policy["posture"] != "headwind" else policy["risk"],
                        "next_question": "Which portfolio candidates are exposed to this state policy path?",
                        "confidence": policy["confidence"],
                    },
                    "evidence": policy["evidence"],
                }
            )

        for impact in policy_impacts[:12]:
            feed.append(
                {
                    "id": self._id("event", watch["id"], impact["id"], "policy_impact"),
                    "watch_id": watch["id"],
                    "analysis_id": None,
                    "created_at": timestamp,
                    "occurred_at": timestamp,
                    "event_type": "policy_impact",
                    "source": "Watchtower Policy Mapper",
                    "source_url": "",
                    "title": f"{impact['policy_title']} impacts {impact['company']}",
                    "summary": impact["summary"],
                    "score": impact["score"],
                    "fingerprint": self._id("source", watch["id"], impact["id"]),
                    "entities": [
                        {
                            "id": impact["company_id"],
                            "type": "organization",
                            "name": impact["company"],
                            "role": "startup",
                        },
                        {
                            "id": impact["policy_id"],
                            "type": "policy",
                            "name": impact["state"],
                            "role": impact["posture"],
                        },
                    ],
                    "relationships": [
                        {
                            "from_id": impact["policy_id"],
                            "to_id": impact["company_id"],
                            "type": "policy_to_organization",
                            "label": f"{impact['state']} policy -> {impact['company']}",
                            "strength": impact["score"],
                        }
                    ],
                    "interpretation": {
                        "decision_relevance": "risk_check" if impact["posture"] == "headwind" else "tailwind",
                        "why_vc_cares": impact["summary"],
                        "next_question": "Does this policy change the go-to-market path, compliance burden, or customer budget?",
                        "confidence": min(100, impact["score"]),
                    },
                    "evidence": [impact["policy_title"], impact["summary"]],
                }
            )

        return sorted(feed, key=lambda item: item["score"], reverse=True)

    def _decision_briefs(
        self,
        *,
        analysis_id: str,
        alerts: list[dict[str, Any]],
        targets: list[dict[str, Any]],
        policy_impacts: list[dict[str, Any]],
        source_feed: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        briefs: list[dict[str, Any]] = []
        top_impacts_by_company: dict[str, list[dict[str, Any]]] = {}
        for impact in policy_impacts:
            top_impacts_by_company.setdefault(impact["company"], []).append(impact)

        for target in targets[:6]:
            company_impacts = top_impacts_by_company.get(target["name"], [])[:3]
            top_alert = next((alert for alert in alerts if alert["entity_name"] == target["name"]), None)
            conviction = max(int(target["vc_return_score"]), int(target.get("pricing_gap_score", 0)))
            decision = "reach_out" if conviction >= 85 else "investigating"
            people = target.get("people", [])[:3]
            risks = [target["diligence_question"]]
            risks.extend(
                f"{impact['state']} {impact['posture']}: {impact['summary']}"
                for impact in company_impacts
                if impact["posture"] in {"headwind", "mixed"}
            )
            briefs.append(
                {
                    "id": self._id("brief", analysis_id or "pending", target["id"]),
                    "analysis_id": analysis_id,
                    "alert_id": top_alert.get("id") if top_alert else None,
                    "entity_name": target["name"],
                    "entity_type": "company",
                    "decision": decision,
                    "conviction": conviction,
                    "recommendation": "Reach out now" if decision == "reach_out" else "Open diligence",
                    "thesis": target["return_thesis"],
                    "rationale": target.get("undervalued_reason") or target["why_now"],
                    "next_action": self._next_action(target, people, company_impacts),
                    "evidence": target.get("evidence", [])[:4],
                    "risks": risks[:4],
                    "people": people,
                    "source": {
                        "target_id": target["id"],
                        "source_url": target["url"],
                        "source_event_ids": [
                            event["id"]
                            for event in source_feed
                            if any(entity.get("id") == target["id"] for entity in event.get("entities", []))
                        ][:5],
                    },
                }
            )
        return sorted(briefs, key=lambda item: item["conviction"], reverse=True)

    def _next_action(
        self,
        target: dict[str, Any],
        people: list[dict[str, Any]],
        policy_impacts: list[dict[str, Any]],
    ) -> str:
        if people:
            return f"Message {people[0]['name']} about: {people[0]['message_angle']}"
        if policy_impacts:
            return f"Validate exposure to {policy_impacts[0]['state']} policy before pricing the deal."
        return f"Run founder/customer diligence on {target['name']}."

    def _alerts(
        self,
        *,
        watch: dict[str, Any],
        config: ThesisWatchRequest,
        targets: list[dict[str, Any]],
        policy_signals: list[dict[str, Any]],
        policy_impacts: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []
        threshold = config.alert_threshold
        for target in targets:
            score = int(target["vc_return_score"])
            pricing_gap = int(target.get("pricing_gap_score", 0))
            if score >= threshold or pricing_gap >= threshold + 8:
                alerts.append(
                    self._alert(
                        watch_id=watch["id"],
                        category="undervalued_company",
                        entity_name=target["name"],
                        severity="critical" if score >= 85 or pricing_gap >= 90 else "high",
                        title=f"Reach out now: {target['name']}",
                        summary=target.get("undervalued_reason") or target["return_thesis"],
                        why=f"Return score {score}, pricing gap {pricing_gap}, maturity {target.get('funding_maturity', 'unknown')}.",
                        score=max(score, pricing_gap),
                        evidence=target.get("evidence", []),
                        payload={"target": target},
                    )
                )

        for impact in policy_impacts[:8]:
            if impact["score"] < threshold:
                continue
            severity = "high" if impact["posture"] in {"headwind", "mixed"} else "medium"
            alerts.append(
                self._alert(
                    watch_id=watch["id"],
                    category="policy_impact",
                    entity_name=impact["company"],
                    severity=severity,
                    title=f"{impact['state']} policy may change {impact['company']}'s path",
                    summary=impact["summary"],
                    why=f"{impact['policy_title']} is a {impact['posture']} signal with impact {impact['score']}.",
                    score=impact["score"],
                    evidence=[impact["policy_title"], impact["summary"]],
                    payload={"policy_impact": impact},
                )
            )

        for policy in policy_signals:
            if policy["impact_score"] < threshold:
                continue
            alerts.append(
                self._alert(
                    watch_id=watch["id"],
                    category="state_policy",
                    entity_name=policy["state"],
                    severity="high" if policy["posture"] == "headwind" else "medium",
                    title=f"Policy watch: {policy['state']} - {policy['policy_area']}",
                    summary=policy["summary"],
                    why=f"{policy['posture'].title()} policy signal for {', '.join(policy['affected_categories'][:3])}.",
                    score=policy["impact_score"],
                    evidence=policy["evidence"],
                    payload={"policy": policy},
                )
            )
        return alerts

    def _alert(
        self,
        *,
        watch_id: str,
        category: str,
        entity_name: str,
        severity: str,
        title: str,
        summary: str,
        why: str,
        score: int,
        evidence: list[str],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        fingerprint = self._id("alert", watch_id, category, entity_name, title)
        timestamp = datetime.now(timezone.utc).isoformat()
        return {
            "id": fingerprint,
            "watch_id": watch_id,
            "analysis_id": None,
            "created_at": timestamp,
            "updated_at": timestamp,
            "severity": severity,
            "status": "open",
            "category": category,
            "entity_name": entity_name,
            "title": title,
            "summary": summary,
            "why": why,
            "score": score,
            "fingerprint": fingerprint,
            "evidence": evidence[:5],
            "payload": payload,
        }

    def _synthesize(
        self,
        *,
        watch: dict[str, Any],
        config: ThesisWatchRequest,
        targets: list[dict[str, Any]],
        policy_signals: list[dict[str, Any]],
        policy_impacts: list[dict[str, Any]],
        entity_graph: dict[str, Any],
        alerts: list[dict[str, Any]],
        source_feed: list[dict[str, Any]],
        decision_briefs: list[dict[str, Any]],
    ) -> dict[str, Any]:
        top_alert = alerts[0] if alerts else None
        top_target = targets[0] if targets else None
        people_intelligence = self._people_intelligence(targets, policy_impacts, source_feed)
        executive_summary = (
            f"Watchtower interpreted {len(source_feed)} source events into "
            f"{len(decision_briefs)} decision briefs and {len(alerts)} alerts for {config.name}. "
            f"Top signal: {top_alert['title']} ({top_alert['score']}/100)."
            if top_alert
            else f"Watchtower found no alerts above threshold for {config.name}."
        )

        return {
            "kind": "watchtower",
            "mode": "passive_seeded",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "watch_id": watch["id"],
            "watch_name": config.name,
            "executive_summary": executive_summary,
            "alerts": alerts,
            "source_feed": source_feed,
            "decision_briefs": decision_briefs,
            "startup_targets": targets,
            "people_to_message": self.startup_scout._people_to_message(targets),
            "people_intelligence": people_intelligence,
            "policy_signals": policy_signals,
            "policy_impacts": policy_impacts,
            "entity_graph": entity_graph,
            "kpis": {
                "demand_index": self._average([item["vc_return_score"] for item in targets], 70),
                "supply_constraint_index": self._average([item.get("pricing_gap_score", 60) for item in targets], 60),
                "procurement_velocity": self._average([item["conviction"] for item in decision_briefs], 60),
                "risk_score": self._average([item["risk_score"] for item in targets], 45),
                "confidence": self._average([item.get("discovery_score", 60) for item in targets], 60),
                "signal_count": len(source_feed) + len(alerts) + len(policy_signals) + len(targets),
            },
            "thesis": [
                "Passive watches should turn source events into explicit reach-out, diligence, watch, pass, or invest decisions.",
                "State policy is now a first-class underwriting variable because procurement rules, AI governance, storage incentives, and data-center restrictions can reroute entire markets.",
                "Founder/buyer/policy graph edges make the next action explicit: who to message, what buyer signal to validate, and what policy risk to underwrite before writing a memo.",
            ],
            "recommended_actions": self._recommended_actions(top_target, top_alert),
            "sector_scores": self.startup_scout._sector_scores(targets),
            "signals": self._signals_from_alerts(alerts),
            "contracts": [],
            "companies": self.startup_scout._companies_from_targets(targets),
        }

    def _people_intelligence(
        self,
        targets: list[dict[str, Any]],
        policy_impacts: list[dict[str, Any]],
        source_feed: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        impacts_by_company: dict[str, list[dict[str, Any]]] = {}
        events_by_company: dict[str, list[dict[str, Any]]] = {}
        for impact in policy_impacts:
            impacts_by_company.setdefault(impact["company"], []).append(impact)
        for event in source_feed:
            company_names = [
                entity.get("name")
                for entity in event.get("entities", [])
                if entity.get("type") in {"organization", "company"}
            ]
            for company in company_names:
                if company:
                    events_by_company.setdefault(company, []).append(event)

        profiles = []
        for target in targets:
            dependencies = [
                {
                    "name": buyer["label"],
                    "type": buyer["type"],
                    "relationship": buyer["subtitle"],
                    "strength": buyer["score"],
                    "why": "Buyer or end-user signal that can validate pull before a priced round.",
                }
                for buyer in self._buyer_nodes(target)
            ]
            dependencies.extend(
                {
                    "name": impact["state"],
                    "type": "policy",
                    "relationship": f"{impact['posture']} policy exposure",
                    "strength": impact["score"],
                    "why": impact["summary"],
                }
                for impact in impacts_by_company.get(target["name"], [])[:3]
            )
            for person in target.get("people", []):
                gravity = min(
                    100,
                    max(int(person.get("outreach_score", 60)), int(target.get("vc_return_score", 60)))
                    + min(10, len(events_by_company.get(target["name"], [])) * 2)
                    + min(8, len(dependencies) * 2),
                )
                profiles.append(
                    {
                        "id": person["id"],
                        "name": person["name"],
                        "role": person["role"],
                        "organization": target["name"],
                        "company_category": target["category"],
                        "linkedin_url": person.get("linkedin_url", ""),
                        "gravity_score": gravity,
                        "outreach_score": person.get("outreach_score", gravity),
                        "what_they_do": f"{person['role']} at {target['name']}, operating in {target['category']}.",
                        "why_gravity": target.get("undervalued_reason") or target["return_thesis"],
                        "underpriced_angle": target.get("undervalued_reason", ""),
                        "message_angle": person.get("message_angle", ""),
                        "next_action": f"Message {person['name']} about: {person.get('message_angle') or target['diligence_question']}",
                        "relies_on": dependencies[:5],
                        "evidence": target.get("evidence", [])[:5],
                        "source_event_ids": [
                            event["id"]
                            for event in events_by_company.get(target["name"], [])[:5]
                        ],
                        "risk": target["diligence_question"],
                    }
                )
        return sorted(profiles, key=lambda item: item["gravity_score"], reverse=True)

    def _recommended_actions(
        self,
        top_target: dict[str, Any] | None,
        top_alert: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        if not top_target or not top_alert:
            return [
                {
                    "priority": "medium",
                    "action": "Lower the alert threshold or broaden the thesis.",
                    "why": "The passive watch did not find a strong enough new signal in the current corpus.",
                }
            ]
        return [
            {
                "priority": "high",
                "action": top_alert["title"],
                "why": top_alert["why"],
            },
            {
                "priority": "high",
                "action": f"Message founders and buyer-adjacent contacts around {top_target['name']}.",
                "why": "The graph links founder outreach to the highest-scoring company and nearby buyer/policy evidence.",
            },
            {
                "priority": "medium",
                "action": "Refresh the watch after new policy or procurement signals land.",
                "why": "State rules can change category timing faster than funding announcements.",
            },
        ]

    def _signals_from_alerts(self, alerts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        signals = []
        for alert in alerts:
            signals.append(
                {
                    "id": self._id("sig", alert["fingerprint"]),
                    "source_type": "news",
                    "title": alert["title"],
                    "source": "Watchtower",
                    "url": alert.get("payload", {}).get("target", {}).get("url")
                    or alert.get("payload", {}).get("policy", {}).get("source_url")
                    or "",
                    "published_at": datetime.now(timezone.utc).date().isoformat(),
                    "geography": alert.get("payload", {}).get("policy", {}).get("state", "United States"),
                    "entity": alert["entity_name"],
                    "sector": alert["category"],
                    "signal_type": "risk" if alert["category"] in {"policy_impact", "state_policy"} else "demand",
                    "impact_score": alert["score"],
                    "confidence": min(100, alert["score"] + 4),
                    "summary": alert["summary"],
                    "evidence": alert.get("evidence", []),
                }
            )
        return signals

    def _average(self, values: list[int], default: int) -> int:
        if not values:
            return default
        return int(round(sum(values) / len(values)))

    def _tokens(self, value: str) -> list[str]:
        return [token for token in value.replace("-", " ").replace("/", " ").split() if len(token) >= 4]

    def _occurred_at(self, value: str) -> str:
        if "T" in value:
            return value
        return f"{value}T00:00:00+00:00"

    def _id(self, prefix: str, *parts: str) -> str:
        digest = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]
        return f"{prefix}_{digest}"
