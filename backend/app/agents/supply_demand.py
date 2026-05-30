from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.app.models import AnalysisRequest
from backend.app.storage import Storage


PROJECT_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class SourceAgent:
    key: str
    label: str
    focus: str
    source_hint: str


SOURCE_AGENTS = [
    SourceAgent(
        key="news",
        label="News Scout",
        focus="news sites covering defense, infrastructure, industrial supply chains, earnings, and commodities",
        source_hint="credible news and trade publications",
    ),
    SourceAgent(
        key="public_military",
        label="Public Military Scout",
        focus="public military sites, budget releases, program announcements, base modernization notices, and command updates",
        source_hint="defense.gov, army.mil, navy.mil, af.mil, marines.mil, spaceforce.mil, and other public military pages",
    ),
    SourceAgent(
        key="city_contracts",
        label="City Contract Scout",
        focus="city, county, port, transit, airport, and municipal procurement pages",
        source_hint="public city and local government RFP or procurement portals",
    ),
    SourceAgent(
        key="federal_contracts",
        label="Federal Contract Scout",
        focus="federal contract opportunities, awards, notices, and spend data",
        source_hint="SAM.gov, USAspending.gov, agency acquisition pages, and public award notices",
    ),
]


class SupplyDemandAgent:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    async def run(self, job_id: str, request: AnalysisRequest) -> dict[str, Any]:
        request_payload = request.model_dump()
        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "starting", "percent": 8},
        )
        self.storage.add_event(
            job_id,
            "orchestrator",
            "started",
            "Supply and demand intelligence run started.",
            {"live_scrape": request.live_scrape},
        )

        selected_agents = [
            agent
            for agent in SOURCE_AGENTS
            if getattr(request.source_mix, agent.key, False)
        ]
        if not selected_agents:
            selected_agents = SOURCE_AGENTS

        live_available = self._live_agent_available()
        mode = "live" if request.live_scrape and live_available else "demo"
        if mode == "demo":
            self.storage.add_event(
                job_id,
                "orchestrator",
                "mode",
                "Using demo fixtures because live Bright Data/LLM credentials are not fully configured.",
                {"live_requested": request.live_scrape, "live_available": live_available},
            )

        observations: list[dict[str, Any]] = []
        for index, source_agent in enumerate(selected_agents, start=1):
            percent = 10 + int((index - 1) / max(len(selected_agents), 1) * 55)
            self.storage.update_job(
                job_id,
                progress={
                    "stage": f"collecting:{source_agent.key}",
                    "percent": percent,
                    "agent": source_agent.label,
                },
            )
            self.storage.add_event(
                job_id,
                source_agent.label,
                "collecting",
                f"Collecting {source_agent.focus}.",
                {"source": source_agent.key},
            )

            if mode == "live":
                found = await self._run_live_source_agent(job_id, source_agent, request)
            else:
                found = self._demo_observations(source_agent, request)

            observations.extend(found)
            self.storage.add_event(
                job_id,
                source_agent.label,
                "collected",
                f"Collected {len(found)} structured signals.",
                {"source": source_agent.key, "count": len(found)},
            )

        self.storage.update_job(
            job_id,
            progress={"stage": "synthesizing", "percent": 78},
        )
        self.storage.add_event(
            job_id,
            "Synthesis Agent",
            "synthesizing",
            "Combining web signals into a VC-facing intelligence object.",
            {"signals": len(observations)},
        )

        analysis_data = self._synthesize(request, observations, mode=mode)
        title = self._title(request)
        summary = analysis_data["executive_summary"]
        analysis = self.storage.create_analysis(
            job_id=job_id,
            title=title,
            summary=summary,
            request=request_payload,
            data=analysis_data,
        )
        self.storage.update_job(
            job_id,
            status="succeeded",
            progress={"stage": "complete", "percent": 100},
            analysis_id=analysis["id"],
        )
        self.storage.add_event(
            job_id,
            "orchestrator",
            "completed",
            "Analysis completed and stored.",
            {"analysis_id": analysis["id"]},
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

    async def _run_live_source_agent(
        self,
        job_id: str,
        source_agent: SourceAgent,
        request: AnalysisRequest,
    ) -> list[dict[str, Any]]:
        try:
            from ag2_brightdata_agent import DEFAULT_MCP_WRAPPER, DEFAULT_MODEL, build_agent

            agent = build_agent(
                model=os.getenv("OPENAI_MODEL", DEFAULT_MODEL),
                mcp_wrapper=DEFAULT_MCP_WRAPPER,
            )
            response = await agent.ask(self._live_prompt(source_agent, request))
            content = response.content or response.body or ""
            payload = self._extract_json(content)
            signals = payload.get("signals", payload if isinstance(payload, list) else [])
            if not isinstance(signals, list):
                raise ValueError("live response did not include a signals list")
            return [self._normalize_signal(signal, source_agent, request) for signal in signals[:8]]
        except Exception as exc:
            self.storage.add_event(
                job_id,
                source_agent.label,
                "fallback",
                "Live collection failed, falling back to deterministic demo signals.",
                {"error": str(exc)},
            )
            await asyncio.sleep(0)
            return self._demo_observations(source_agent, request)

    def _live_prompt(self, source_agent: SourceAgent, request: AnalysisRequest) -> str:
        return f"""
Use Bright Data search and scraping tools to collect current public web signals for a VC supply/demand dashboard.

Source lane: {source_agent.label}
Focus: {source_agent.focus}
Preferred sources: {source_agent.source_hint}
Sectors: {", ".join(request.sectors)}
Geographies: {", ".join(request.geographies)}
Keywords: {", ".join(request.keywords)}
Decision horizon: {request.horizon}
Investor notes: {request.notes or "None"}

Return strict JSON only. Do not include markdown. Shape:
{{
  "signals": [
    {{
      "source_type": "{source_agent.key}",
      "title": "short headline",
      "source": "publisher or public agency",
      "url": "https://...",
      "published_at": "ISO date if available",
      "geography": "place",
      "entity": "company, agency, program, or market",
      "sector": "sector",
      "signal_type": "demand|supply|risk|procurement",
      "impact_score": 0-100,
      "confidence": 0-100,
      "summary": "one sentence",
      "evidence": ["specific observed fact", "specific observed fact"]
    }}
  ]
}}

Prefer facts that indicate demand pull, supply bottlenecks, procurement velocity, vendor risk, or investable company exposure.
""".strip()

    def _extract_json(self, text: str) -> Any:
        stripped = text.strip()
        fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, flags=re.DOTALL)
        if fenced:
            stripped = fenced.group(1).strip()

        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass

        object_start = stripped.find("{")
        array_start = stripped.find("[")
        starts = [pos for pos in [object_start, array_start] if pos >= 0]
        if not starts:
            raise ValueError("no JSON object found in live response")
        start = min(starts)
        candidate = stripped[start:]
        end = max(candidate.rfind("}"), candidate.rfind("]"))
        if end < 0:
            raise ValueError("no JSON terminator found in live response")
        return json.loads(candidate[: end + 1])

    def _demo_observations(
        self,
        source_agent: SourceAgent,
        request: AnalysisRequest,
    ) -> list[dict[str, Any]]:
        seed_text = "|".join(request.sectors + request.geographies + request.keywords + [source_agent.key])
        digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()
        base = int(digest[:6], 16)
        now = datetime.now(timezone.utc)
        sector = request.sectors[base % len(request.sectors)] if request.sectors else "industrial base"
        geography = request.geographies[base % len(request.geographies)] if request.geographies else "United States"
        keyword = request.keywords[base % len(request.keywords)] if request.keywords else "procurement"

        templates: dict[str, list[dict[str, Any]]] = {
            "news": [
                {
                    "title": f"Industrial lead times tighten around {sector}",
                    "source": "Demo trade news fixture",
                    "url": "https://www.reuters.com/",
                    "signal_type": "supply",
                    "entity": "Tier-2 manufacturers",
                    "summary": f"Trade coverage points to constrained capacity and longer lead times for {keyword}-linked suppliers.",
                },
                {
                    "title": f"Buyers expand budgets for {sector}",
                    "source": "Demo market news fixture",
                    "url": "https://www.defensenews.com/",
                    "signal_type": "demand",
                    "entity": "Strategic buyers",
                    "summary": f"Reported budget expansion suggests higher near-term demand in {geography}.",
                },
            ],
            "public_military": [
                {
                    "title": f"Public military modernization language references {keyword}",
                    "source": "Demo public military fixture",
                    "url": "https://www.defense.gov/News/Contracts/",
                    "signal_type": "procurement",
                    "entity": "Defense acquisition offices",
                    "summary": f"Public military updates indicate modernization pull for {sector} capabilities.",
                },
                {
                    "title": f"Readiness notices increase demand for resilient {sector}",
                    "source": "Demo service branch fixture",
                    "url": "https://www.army.mil/",
                    "signal_type": "demand",
                    "entity": "Service readiness programs",
                    "summary": "Readiness language raises the value of suppliers that can deliver quickly under constrained logistics.",
                },
            ],
            "city_contracts": [
                {
                    "title": f"Municipal RFPs cluster around resilient infrastructure in {geography}",
                    "source": "Demo city procurement fixture",
                    "url": "https://www.nyc.gov/site/mocs/index.page",
                    "signal_type": "procurement",
                    "entity": "City procurement offices",
                    "summary": f"Local buyers show recurring demand for {sector} and adjacent installation services.",
                },
                {
                    "title": f"Transit and port buyers seek vendors tied to {keyword}",
                    "source": "Demo local contracts fixture",
                    "url": "https://sam.gov/",
                    "signal_type": "demand",
                    "entity": "Municipal infrastructure buyers",
                    "summary": "Local contract language indicates a market for fast qualification and compliance tooling.",
                },
            ],
            "federal_contracts": [
                {
                    "title": f"Federal opportunities show demand for {sector}",
                    "source": "Demo federal contracts fixture",
                    "url": "https://sam.gov/",
                    "signal_type": "procurement",
                    "entity": "Federal acquisition offices",
                    "summary": "Opportunity patterns point to recurring federal demand and budget-backed market pull.",
                },
                {
                    "title": f"Award history highlights concentration risk in {keyword}",
                    "source": "Demo federal spend fixture",
                    "url": "https://www.usaspending.gov/",
                    "signal_type": "risk",
                    "entity": "Incumbent vendors",
                    "summary": "Spend concentration suggests room for challengers, but buyer qualification cycles remain a barrier.",
                },
            ],
        }

        observations = []
        for index, template in enumerate(templates[source_agent.key], start=1):
            score = 58 + ((base + index * 13) % 34)
            confidence = 62 + ((base + index * 7) % 26)
            published_at = now - timedelta(days=((base + index * 3) % 21) + 1)
            observations.append(
                self._normalize_signal(
                    {
                        **template,
                        "source_type": source_agent.key,
                        "published_at": published_at.date().isoformat(),
                        "geography": geography,
                        "sector": sector,
                        "impact_score": score,
                        "confidence": confidence,
                        "evidence": [
                            f"Keyword overlap: {keyword}",
                            f"Detected lane: {source_agent.label}",
                        ],
                    },
                    source_agent,
                    request,
                )
            )
        return observations

    def _normalize_signal(
        self,
        signal: dict[str, Any],
        source_agent: SourceAgent,
        request: AnalysisRequest,
    ) -> dict[str, Any]:
        impact_score = self._bounded_int(signal.get("impact_score"), 65)
        confidence = self._bounded_int(signal.get("confidence"), 60)
        signal_type = str(signal.get("signal_type") or "demand").lower()
        if signal_type not in {"demand", "supply", "risk", "procurement"}:
            signal_type = "demand"

        title = str(signal.get("title") or f"{source_agent.label} signal").strip()
        source_type = str(signal.get("source_type") or source_agent.key).strip()
        source = str(signal.get("source") or source_agent.source_hint).strip()
        evidence = signal.get("evidence")
        if not isinstance(evidence, list):
            evidence = [str(evidence)] if evidence else []

        signal_id = "sig_" + hashlib.sha1(
            f"{source_type}|{title}|{signal.get('url', '')}".encode("utf-8")
        ).hexdigest()[:10]

        return {
            "id": signal_id,
            "source_type": source_type,
            "title": title,
            "source": source,
            "url": str(signal.get("url") or ""),
            "published_at": str(signal.get("published_at") or datetime.now(timezone.utc).date()),
            "geography": str(signal.get("geography") or (request.geographies[0] if request.geographies else "Global")),
            "entity": str(signal.get("entity") or "Unknown entity"),
            "sector": str(signal.get("sector") or (request.sectors[0] if request.sectors else "Industrial base")),
            "signal_type": signal_type,
            "impact_score": impact_score,
            "confidence": confidence,
            "summary": str(signal.get("summary") or title),
            "evidence": [str(item) for item in evidence[:4]],
        }

    def _synthesize(
        self,
        request: AnalysisRequest,
        observations: list[dict[str, Any]],
        *,
        mode: str,
    ) -> dict[str, Any]:
        if not observations:
            observations = self._demo_observations(SOURCE_AGENTS[0], request)

        demand_scores = [
            signal["impact_score"]
            for signal in observations
            if signal["signal_type"] in {"demand", "procurement"}
        ]
        supply_scores = [
            signal["impact_score"]
            for signal in observations
            if signal["signal_type"] in {"supply", "risk"}
        ]
        confidence_scores = [signal["confidence"] for signal in observations]
        demand_index = self._average(demand_scores, 64)
        supply_constraint_index = self._average(supply_scores, 58)
        confidence = self._average(confidence_scores, 61)
        procurement_velocity = min(
            96,
            int(demand_index * 0.7 + len([s for s in observations if s["signal_type"] == "procurement"]) * 7),
        )
        risk_score = min(96, int(supply_constraint_index * 0.75 + (100 - confidence) * 0.25))

        sectors = self._sector_scores(request, observations)
        companies = self._company_exposures(observations)
        contracts = self._contract_objects(observations)
        recommendations = self._recommendations(
            demand_index=demand_index,
            supply_constraint_index=supply_constraint_index,
            procurement_velocity=procurement_velocity,
            risk_score=risk_score,
            sectors=sectors,
        )

        top_sector = sectors[0]["sector"] if sectors else (request.sectors[0] if request.sectors else "target markets")
        executive_summary = (
            f"{top_sector} shows demand index {demand_index}/100 with procurement velocity "
            f"{procurement_velocity}/100. Supply constraint risk is {supply_constraint_index}/100, "
            f"so the strongest VC angle is companies that unlock capacity, compliance, or delivery speed."
        )

        return {
            "mode": mode,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "executive_summary": executive_summary,
            "kpis": {
                "demand_index": demand_index,
                "supply_constraint_index": supply_constraint_index,
                "procurement_velocity": procurement_velocity,
                "risk_score": risk_score,
                "confidence": confidence,
                "signal_count": len(observations),
            },
            "thesis": [
                "Demand is most investable where public budgets create repeatable pull and qualification barriers protect early winners.",
                "Supply tightness increases upside for workflow, compliance, manufacturing, and logistics software that compresses delivery cycles.",
                "Signals from military, federal, and municipal buyers should be monitored together because local infrastructure demand often previews federal scale-up.",
            ],
            "sector_scores": sectors,
            "signals": sorted(observations, key=lambda item: item["impact_score"], reverse=True),
            "contracts": contracts,
            "companies": companies,
            "recommended_actions": recommendations,
        }

    def _sector_scores(
        self, request: AnalysisRequest, observations: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        sectors = request.sectors or sorted({signal["sector"] for signal in observations})
        scored = []
        for sector in sectors:
            matches = [
                signal
                for signal in observations
                if sector.lower() in signal["sector"].lower()
                or sector.lower() in signal["summary"].lower()
                or sector.lower() in signal["title"].lower()
            ]
            if not matches:
                matches = observations[:2]
            demand = self._average(
                [signal["impact_score"] for signal in matches if signal["signal_type"] in {"demand", "procurement"}],
                58,
            )
            supply = self._average(
                [signal["impact_score"] for signal in matches if signal["signal_type"] in {"supply", "risk"}],
                51,
            )
            scored.append(
                {
                    "sector": sector,
                    "demand": demand,
                    "supply_constraint": supply,
                    "opportunity": min(98, int(demand * 0.62 + supply * 0.38)),
                    "signal_count": len(matches),
                }
            )
        return sorted(scored, key=lambda item: item["opportunity"], reverse=True)

    def _company_exposures(self, observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        entities: dict[str, list[dict[str, Any]]] = {}
        for signal in observations:
            entities.setdefault(signal["entity"], []).append(signal)

        exposures = []
        for entity, signals in entities.items():
            demand = self._average(
                [signal["impact_score"] for signal in signals if signal["signal_type"] in {"demand", "procurement"}],
                54,
            )
            risk = self._average(
                [signal["impact_score"] for signal in signals if signal["signal_type"] in {"supply", "risk"}],
                42,
            )
            exposures.append(
                {
                    "name": entity,
                    "role": self._role_for_entity(entity, signals),
                    "demand_score": demand,
                    "supply_risk": risk,
                    "mentions": len(signals),
                    "rationale": signals[0]["summary"],
                }
            )
        return sorted(exposures, key=lambda item: (item["demand_score"], item["mentions"]), reverse=True)[:8]

    def _contract_objects(self, observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        contract_signals = [
            signal
            for signal in observations
            if signal["source_type"] in {"city_contracts", "federal_contracts", "public_military"}
            or signal["signal_type"] == "procurement"
        ]
        contracts = []
        for index, signal in enumerate(contract_signals[:8], start=1):
            due = datetime.now(timezone.utc) + timedelta(days=14 + index * 9)
            value_band = ["<$1M", "$1M-$10M", "$10M-$50M", "$50M+"][index % 4]
            contracts.append(
                {
                    "buyer": signal["entity"],
                    "agency": signal["source"],
                    "title": signal["title"],
                    "value_band": value_band,
                    "status": "monitor",
                    "due_date": due.date().isoformat(),
                    "place": signal["geography"],
                    "related_sector": signal["sector"],
                    "source_url": signal["url"],
                    "impact_score": signal["impact_score"],
                }
            )
        return contracts

    def _recommendations(
        self,
        *,
        demand_index: int,
        supply_constraint_index: int,
        procurement_velocity: int,
        risk_score: int,
        sectors: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        top_sector = sectors[0]["sector"] if sectors else "target sector"
        return [
            {
                "priority": "high",
                "action": f"Source startups selling into {top_sector} with proof of public-sector qualification.",
                "why": f"Demand index is {demand_index}/100 and procurement velocity is {procurement_velocity}/100.",
            },
            {
                "priority": "medium",
                "action": "Map supplier concentration and dual-source options before diligence.",
                "why": f"Supply constraint index is {supply_constraint_index}/100 with risk score {risk_score}/100.",
            },
            {
                "priority": "medium",
                "action": "Build a watchlist of contract language that repeats across city and federal buyers.",
                "why": "Repeated buyer language is a strong early indicator of budget-backed market formation.",
            },
        ]

    def _role_for_entity(self, entity: str, signals: list[dict[str, Any]]) -> str:
        source_types = {signal["source_type"] for signal in signals}
        if "federal_contracts" in source_types or "public_military" in source_types:
            return "public-sector demand node"
        if "city_contracts" in source_types:
            return "municipal buyer segment"
        if "vendor" in entity.lower() or "manufacturer" in entity.lower():
            return "supplier exposure"
        return "market signal cluster"

    def _title(self, request: AnalysisRequest) -> str:
        sectors = ", ".join(request.sectors[:2]) if request.sectors else "Supply Demand"
        geography = ", ".join(request.geographies[:2]) if request.geographies else "Global"
        return f"{sectors} in {geography}"

    def _bounded_int(self, value: Any, default: int) -> int:
        try:
            parsed = int(float(value))
        except (TypeError, ValueError):
            parsed = default
        return max(0, min(100, parsed))

    def _average(self, values: list[int], default: int) -> int:
        if not values:
            return default
        return int(round(sum(values) / len(values)))

