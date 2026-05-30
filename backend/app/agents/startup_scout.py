from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.models import StartupScoutRequest
from backend.app.storage import Storage


PROJECT_ROOT = Path(__file__).resolve().parents[3]


BRIGHTDATA_SEEDED_TARGETS: list[dict[str, Any]] = [
    {
        "name": "qomplement",
        "category": "Agentic ERP for supply chain",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/qomplement",
        "stage": "YC Spring 2026 / pre-seed signal",
        "location": "San Francisco",
        "funding_signal": "YC Spring 2026; no priced round found in the Bright Data seed corpus.",
        "traction_signal": "Bright Data found YC launch signals saying qomplement processes 10,000+ documents per day across 20+ companies and automates 500+ workflows.",
        "discovery_signal": "Tiny, recent YC team with production workflow volume before broad venture press coverage.",
        "undervalued_reason": "The public signal looks more like customer/process proof than funding momentum, which can create an entry point before valuation catches up.",
        "why_now": "Supply-chain teams still coordinate purchase orders, quotes, invoices, and supplier exceptions across PDFs, email, spreadsheets, and ERP screens.",
        "return_thesis": "If qomplement becomes the document-to-action layer inside ERP workflows, it can compound across recurring supply-chain operations before incumbents notice the wedge.",
        "diligence_question": "Are the 20+ company workflows repeatable enough to become a productized ERP layer, or are they custom automation projects?",
        "evidence": [
            "Bright Data YC result: Spring 2026 company page, active, team size 4.",
            "Bright Data YC launch result: 10,000+ documents/day across 20+ companies.",
            "Bright Data YC launch result: 500+ automated workflows in oil and gas plus grocery-adjacent operations.",
        ],
        "people": [
            {
                "name": "Kerim Taray",
                "role": "Co-founder and CEO",
                "linkedin_url": "https://www.linkedin.com/in/kerim-taray/",
                "source_note": "Bright Data YC result: qomplement co-founder and CEO.",
                "message_angle": "Ask which supply-chain document workflows are pulling hardest and whether customers see qomplement as ERP automation or a new system of action.",
                "priority": "high",
            },
            {
                "name": "Andres Garza",
                "role": "Co-founder and CTO",
                "linkedin_url": "https://www.linkedin.com/in/andres-fernando-garza",
                "source_note": "Bright Data YC result: qomplement co-founder and CTO.",
                "message_angle": "Ask about extraction reliability, ERP integration depth, and what proprietary workflow data accrues from 10,000+ daily documents.",
                "priority": "high",
            },
        ],
    },
    {
        "name": "Saudara AI",
        "category": "AI sourcing broker",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/saudara-ai",
        "stage": "YC Spring 2026 / pre-seed signal",
        "location": "New York",
        "funding_signal": "YC Spring 2026; no priced round found in the Bright Data seed corpus.",
        "traction_signal": "Bright Data found YC signals saying Saudara AI sourced $900K+ for 40+ brands in five months.",
        "discovery_signal": "Small team with founder access to overseas manufacturing and early transaction volume, not a heavily funded platform story.",
        "undervalued_reason": "The edge may be relationship/data access rather than obvious software polish, so it can be missed by investors filtering only for AI demos or funding news.",
        "why_now": "Tariff pressure, supplier diversification, and margin compression push brands to find vetted overseas factories faster.",
        "return_thesis": "If Saudara AI converts sourcing conversations into a proprietary supplier graph and transaction workflow, it can sit between brands and factories at a high-friction procurement point.",
        "diligence_question": "Can the company turn service-heavy sourcing into scalable software, repeat supplier data, and defensible gross margin?",
        "evidence": [
            "Bright Data YC result: Spring 2026 company page, active, team size 2.",
            "Bright Data YC launch result: $900K+ sourced for 40+ brands in five months.",
            "Bright Data YC launch result: founder supplier access through manufacturing and logistics networks.",
        ],
        "people": [
            {
                "name": "Edward Haryono",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/edward-haryono-tanuwijaya/",
                "source_note": "Bright Data YC result: Saudara AI founder.",
                "message_angle": "Ask which supplier categories are most urgent for US brands and what data advantage builds after each sourcing transaction.",
                "priority": "high",
            },
            {
                "name": "Jennifer Prasetyo",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/jenniferprasetyo",
                "source_note": "Bright Data YC result: Saudara AI founder.",
                "message_angle": "Ask how inbound brand demand is generated and where sourcing automation can replace manual broker work.",
                "priority": "high",
            },
        ],
    },
    {
        "name": "Seeing Systems",
        "category": "AI-commanded defense drones",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/seeing-systems",
        "stage": "YC Winter 2026 / pre-seed signal",
        "location": "United Kingdom",
        "funding_signal": "YC Winter 2026; no priced round found in the Bright Data seed corpus.",
        "traction_signal": "Bright Data found YC signals referencing prototypes and customers or partners including UK Royal Marine Commandos, several UK units, and NATO forces.",
        "discovery_signal": "Team size 2 with unusually direct defense-user feedback loops before mainstream funding coverage.",
        "undervalued_reason": "Defense adoption evidence can be buried in small YC profiles, while capital markets may still underprice non-US dual-use teams.",
        "why_now": "The Ukraine battlefield and NATO modernization are increasing demand for fast iteration, modular drones, and autonomous mission command.",
        "return_thesis": "If Seeing Systems converts user trials into repeat procurement, it can become a defense autonomy layer for modular drones and mission workflows.",
        "diligence_question": "Which partner/customer references are paid, contracted, or operationally committed versus prototype feedback?",
        "evidence": [
            "Bright Data YC result: Winter 2026 company page, active, team size 2.",
            "Bright Data YC launch result: modular AI-commanded drones for defense.",
            "Bright Data YC launch result: customer/partner references include UK Royal Marine Commandos and NATO forces.",
        ],
        "people": [
            {
                "name": "Matthew Le Maitre",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/mattlemaitre/",
                "source_note": "Bright Data YC result: Seeing Systems founder.",
                "message_angle": "Ask which defense user workflows are most painful and how prototype feedback converts into procurement commitments.",
                "priority": "high",
            },
            {
                "name": "Alexander Le Maitre",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/alexander-le-maitre-a9138a159/",
                "source_note": "Bright Data YC result: Seeing Systems founder.",
                "message_angle": "Ask about autonomy stack defensibility, NATO procurement paths, and how the team plans to bridge field tests to production.",
                "priority": "high",
            },
        ],
    },
    {
        "name": "AICE Power",
        "category": "Submarine drones and energy sensing",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/aice-power",
        "stage": "YC Spring 2026 / pre-seed signal",
        "location": "France / United States",
        "funding_signal": "YC Spring 2026; no priced round found in the Bright Data seed corpus.",
        "traction_signal": "Bright Data found a YC page headline for submarine drones for defense, while the launch text referenced industrial energy monitoring sensors.",
        "discovery_signal": "Ambiguous public positioning around defense and energy creates diligence risk but can also hide a valuable pivot.",
        "undervalued_reason": "The mismatch between page headline and launch content is exactly the kind of messy early signal that generic scanners discard too quickly.",
        "why_now": "Undersea autonomy and industrial energy monitoring both map to security, resilience, and infrastructure budgets that are moving faster than legacy vendors.",
        "return_thesis": "If the team has real sensing or autonomy IP and can focus the wedge, the company could be mispriced while the market still sees an unclear story.",
        "diligence_question": "Is AICE Power actually building defense undersea drones, industrial energy sensors, or a pivot between the two?",
        "evidence": [
            "Bright Data YC result: Spring 2026 company page, active, team size 2.",
            "Bright Data YC result: page headline said submarine drones for defense.",
            "Bright Data YC launch result: content referenced energy monitoring sensors, creating a diligence flag.",
        ],
        "people": [
            {
                "name": "Remi Bouteiller",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/remi-bouteiller/",
                "source_note": "Bright Data YC result: AICE Power founder.",
                "message_angle": "Ask directly about the defense versus energy wedge, customer pull, and what technical asset survives either direction.",
                "priority": "high",
            },
            {
                "name": "Gregoire Chomette",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/gregoirechomette/",
                "source_note": "Bright Data YC result: AICE Power founder.",
                "message_angle": "Ask which end market is showing faster budget urgency and what proof exists beyond the public YC description.",
                "priority": "medium",
            },
        ],
    },
    {
        "name": "Null Labs",
        "category": "Defense autonomy simulation",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/null-labs",
        "stage": "YC Fall 2025 / pre-seed signal",
        "location": "San Francisco",
        "funding_signal": "YC Fall 2025; no priced round found in the Bright Data seed corpus.",
        "traction_signal": "Bright Data found YC signals describing end-to-end simulation for defense autonomy by a team with Stanford and DeepMind-linked backgrounds.",
        "discovery_signal": "Infrastructure wedge for defense autonomy with strong technical founder signal but limited public funding heat.",
        "undervalued_reason": "Simulation infrastructure is less flashy than drones themselves, yet can become the required testing layer for autonomous defense systems.",
        "why_now": "Defense autonomy needs faster, cheaper, and safer validation before hardware, mission software, and procurement teams can scale deployment.",
        "return_thesis": "If Null Labs becomes the simulation and validation layer for defense autonomy, it can monetize every autonomy program rather than betting on a single vehicle platform.",
        "diligence_question": "Can the team turn technical credibility into paid pilots with defense primes, labs, or autonomy startups?",
        "evidence": [
            "Bright Data YC result: Fall 2025 company page, active, team size 2.",
            "Bright Data YC result: end-to-end simulation for defense autonomy.",
            "Bright Data YC result: founders referenced with Stanford and DeepMind-linked backgrounds.",
        ],
        "people": [
            {
                "name": "Kristopher Luo",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/krisluo",
                "source_note": "Bright Data YC result: Null Labs founder.",
                "message_angle": "Ask where defense autonomy teams fail validation today and what Null Labs can simulate better than internal tooling.",
                "priority": "high",
            },
            {
                "name": "Niel Ok",
                "role": "Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/niel-ok/",
                "source_note": "Bright Data YC result: Null Labs founder.",
                "message_angle": "Ask about technical moat, data requirements, and first paid buyer profiles for autonomy simulation.",
                "priority": "high",
            },
        ],
    },
    {
        "name": "Lio",
        "category": "AI procurement",
        "source": "TechCrunch",
        "url": "https://techcrunch.com/2026/03/05/lio-ai-series-a-a16z-30m-raise-automate-enterprise-procurement/",
        "stage": "Series A",
        "location": "US expansion",
        "funding_signal": "$30M Series A led by Andreessen Horowitz; YC participated; $33M total funding.",
        "traction_signal": "TechCrunch reported that Lio manages billions in enterprise spend and automated 75% of outsourced procurement operations for one global manufacturer within six months.",
        "why_now": "Enterprise procurement remains fragmented across ERP, supplier databases, contracts, budgets, email, and compliance checks.",
        "return_thesis": "If agentic procurement shifts budget from BPO and legacy procurement suites into AI labor, Lio can become a control layer over large enterprise spend.",
        "diligence_question": "Does Lio become a system-of-action across SAP/Oracle/Coupa, or does it get boxed into workflow automation?",
        "evidence": [
            "TechCrunch: $30M Series A led by Andreessen Horowitz.",
            "TechCrunch: agents read documents, evaluate suppliers, negotiate terms, and complete transactions.",
            "TechCrunch: company is already helping manage billions in enterprise spend.",
        ],
        "people": [
            {
                "name": "Vladimir Keil",
                "role": "Co-founder and CEO",
                "linkedin_url": "https://de.linkedin.com/in/vladimir-keil",
                "source_note": "Bright Data search result: CEO at Lio, building the future of procurement with AI agents.",
                "message_angle": "Ask about enterprise procurement agent adoption, expansion into the US, and where Lio sees wedge defensibility against SAP/Oracle/Coupa.",
                "priority": "high",
            },
            {
                "name": "Lukas Heinzmann",
                "role": "Co-founder",
                "linkedin_url": "https://de.linkedin.com/in/lukasheinzmann",
                "source_note": "Bright Data search result: Lio profile.",
                "message_angle": "Ask about technical architecture, agent reliability, and how Lio handles procurement compliance across enterprise systems.",
                "priority": "medium",
            },
        ],
    },
    {
        "name": "Firestorm Labs",
        "category": "Defense manufacturing",
        "source": "TechCrunch",
        "url": "https://techcrunch.com/2026/04/29/firestorm-labs-raises-82m-to-take-drone-factories-into-the-field/",
        "stage": "Series B",
        "location": "United States",
        "funding_signal": "$82M Series B led by Washington Harbour Partners; $153M total funding.",
        "traction_signal": "TechCrunch described containerized drone factories designed to bring drone manufacturing closer to the front line.",
        "why_now": "Defense buyers need distributed production, short replenishment cycles, and resilient supply in contested logistics environments.",
        "return_thesis": "A modular manufacturing footprint for drones can compound with defense demand if the company becomes a platform for rapid field production.",
        "diligence_question": "Can Firestorm turn strategic urgency into repeatable procurement volume and gross-margin-positive production?",
        "evidence": [
            "TechCrunch: drone factory inside a shipping container.",
            "TechCrunch: investors include NEA, In-Q-Tel, Lockheed Martin, and Booz Allen Ventures.",
            "TechCrunch: total funding reached $153M.",
        ],
        "people": [
            {
                "name": "Dan Magy",
                "role": "Firestorm Labs founder/operator",
                "linkedin_url": "https://www.linkedin.com/in/danmagy",
                "source_note": "Bright Data search result: Firestorm Labs profile.",
                "message_angle": "Ask about defense procurement repeatability, manufacturing unit economics, and field-deployable drone factory demand.",
                "priority": "high",
            },
            {
                "name": "David Hubler",
                "role": "Director, Army Partnerships",
                "linkedin_url": "https://www.linkedin.com/in/davidhubler",
                "source_note": "Bright Data search result: Director, Army Partnerships at Firestorm Labs.",
                "message_angle": "Ask how Army/customer conversations translate into procurement cycles, pilots, and production commitments.",
                "priority": "high",
            },
        ],
    },
    {
        "name": "SalesPatriot",
        "category": "Defense and industrial sales ops",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/salespatriot",
        "stage": "Seed",
        "location": "San Francisco",
        "funding_signal": "YC Winter 2025; latest YC page links to a $5M seed funding announcement.",
        "traction_signal": "YC says SalesPatriot builds custom AI workflows for sales and supply-chain teams to manage procurement, RFQs, and purchase orders.",
        "why_now": "Defense, aerospace, and industrial suppliers are drowning in fragmented RFQ and ERP workflows while public procurement demand rises.",
        "return_thesis": "If SalesPatriot owns RFQ-to-order workflows for distributors and OEMs, it can become the AI operating layer for industrial revenue capture.",
        "diligence_question": "Does it have a repeatable product, or is revenue still mostly forward-deployed services?",
        "evidence": [
            "YC: AI powered operating system for distributors and OEMs.",
            "YC: manages procurement, RFQs, and purchase orders across email, ERP, CRM, marketplaces, and spreadsheets.",
            "YC: founder page references helping manufacturers win DoD RFQ solicitations.",
        ],
        "people": [
            {
                "name": "Nelson Ray",
                "role": "Founder",
                "linkedin_url": "https://www.linkedin.com/in/nelson-ray",
                "source_note": "Bright Data search result and YC page: SalesPatriot founder.",
                "message_angle": "Ask about DoD RFQ workflow depth, early customer profile, and whether SalesPatriot is becoming a repeatable product or services-heavy deployment.",
                "priority": "high",
            },
            {
                "name": "Ben Rhodes-Kropf",
                "role": "Co-founder and CTO",
                "linkedin_url": "https://www.linkedin.com/in/ben-rhodes-kropf-26b617217/",
                "source_note": "YC page: founder with DARPA synthetic data research background.",
                "message_angle": "Ask about model/data advantages for industrial RFQ automation and how they integrate with fragmented ERP/CRM systems.",
                "priority": "medium",
            },
            {
                "name": "Maciej Szymczyk",
                "role": "Founder",
                "linkedin_url": "https://www.linkedin.com/in/maciej-szymczyk-74392b1b8",
                "source_note": "YC page: SalesPatriot founder.",
                "message_angle": "Ask about go-to-market motion with distributors/OEMs and what buying trigger produces urgency.",
                "priority": "medium",
            },
        ],
    },
    {
        "name": "Candor",
        "category": "Government funding automation",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/candor",
        "stage": "Seed",
        "location": "San Francisco",
        "funding_signal": "YC Winter 2025.",
        "traction_signal": "YC says Candor helps defense and deeptech companies navigate government procurement and funding with AI agents.",
        "why_now": "Federal non-dilutive funding and procurement are increasingly important for defense, energy, biotech, aerospace, and quantum startups.",
        "return_thesis": "If Candor becomes the workflow for opportunity discovery, proposal drafting, compliance, and win-rate improvement, it can tax a large pool of public funding.",
        "diligence_question": "Can Candor prove win-rate lift and expand from grants/SBIR into contract capture workflows?",
        "evidence": [
            "YC: agents surface opportunities and actively pursue them.",
            "YC launch: application process can move from weeks to days.",
            "YC launch: winning can unlock $2M+ in government funding per win.",
        ],
        "people": [
            {
                "name": "Marcus Zimmerman",
                "role": "Co-founder and CEO",
                "linkedin_url": "https://www.linkedin.com/in/marcus-zimmerman-4878ba245",
                "source_note": "Bright Data search result and YC page: Candor founder.",
                "message_angle": "Ask about win-rate lift, pipeline conversion, and expansion from non-dilutive funding into broader contract capture.",
                "priority": "high",
            },
            {
                "name": "Ethne Laude",
                "role": "Co-founder and CTO",
                "linkedin_url": "https://www.linkedin.com/in/ethne-laude-289801224/",
                "source_note": "YC page: Candor co-founder and CTO.",
                "message_angle": "Ask about compliance automation, proposal-quality evaluation, and defensible data from submitted applications.",
                "priority": "medium",
            },
        ],
    },
    {
        "name": "Mandel AI",
        "category": "Manufacturing supply-chain agents",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/mandel-ai",
        "stage": "Seed",
        "location": "Remote/undisclosed",
        "funding_signal": "YC Summer 2023.",
        "traction_signal": "YC says Mandel processed $50M+ in material spend and 40,000+ email threads.",
        "why_now": "Manufacturing procurement teams still coordinate suppliers through email, spreadsheets, PDFs, and ad hoc messages.",
        "return_thesis": "A self-updating procurement coordination layer can become mission-critical if it prevents production delays and captures supplier performance data.",
        "diligence_question": "Is the wedge strong enough to expand from email coordination into supplier system-of-record?",
        "evidence": [
            "YC: procurement teams spend 70% of their day in supplier emails and spreadsheets.",
            "YC: reads supplier emails and extracts POs, quotes, delivery dates, and pricing.",
            "YC: processed $50M+ in material spend and 40,000+ email threads.",
        ],
        "people": [
            {
                "name": "Nick Gospodinov",
                "role": "Founder and CEO",
                "linkedin_url": "https://www.linkedin.com/in/nick-gospodinov",
                "source_note": "Bright Data search result and YC page: CEO at Mandel AI.",
                "message_angle": "Ask about processed-spend growth, supplier email data moat, and expansion from coordination into supplier performance intelligence.",
                "priority": "high",
            },
            {
                "name": "Tsvetomir Bonev",
                "role": "Founding Engineer",
                "linkedin_url": "https://www.linkedin.com/in/invakid404",
                "source_note": "Bright Data search result: Founding Engineer at Mandel AI.",
                "message_angle": "Ask about autonomous supply-chain agent architecture and reliability in production workflows.",
                "priority": "low",
            },
        ],
    },
    {
        "name": "Cofactr",
        "category": "Electronics supply-chain infrastructure",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/cofactr",
        "stage": "Seed/Growth",
        "location": "New York",
        "funding_signal": "YC Winter 2022; YC page says backed by significant venture funding from VCs including Bain Capital Ventures.",
        "traction_signal": "YC describes Cofactr as cloud pre-factory logistics and procurement for electronics teams scaling BOM through production.",
        "why_now": "Hardware, robotics, defense, and space companies need reliable electronics sourcing, traceability, and pre-factory infrastructure.",
        "return_thesis": "If Cofactr owns the electronics pre-production workflow, it can become infrastructure for high-growth hardware categories.",
        "diligence_question": "Does software margin scale with logistics operations, or does working capital and fulfillment complexity cap returns?",
        "evidence": [
            "YC: replaces spreadsheets and shelves with insights and on-demand infrastructure.",
            "YC: used by innovative hardware teams to scale from BOM through production.",
            "YC: backed by Bain Capital Ventures per company profile.",
        ],
        "people": [
            {
                "name": "Matthew Haber",
                "role": "CEO and Co-founder",
                "linkedin_url": "https://www.linkedin.com/in/matthew-haber-",
                "source_note": "Bright Data search result and YC page: Cofactr CEO and co-founder.",
                "message_angle": "Ask about electronics BOM-to-production bottlenecks, defense/space customer pull, and margin structure.",
                "priority": "high",
            },
            {
                "name": "Phillip Gulley",
                "role": "Co-founder and Chief Revenue Officer",
                "linkedin_url": "https://www.linkedin.com/in/phillip-gulley-52801937/",
                "source_note": "YC page: Cofactr co-founder and CRO.",
                "message_angle": "Ask about sales motion, customer concentration, and whether logistics complexity strengthens or dilutes the software business.",
                "priority": "medium",
            },
        ],
    },
    {
        "name": "DigiBuild",
        "category": "Construction supply-chain AI",
        "source": "Y Combinator",
        "url": "https://www.ycombinator.com/companies/digibuild",
        "stage": "Seed",
        "location": "Miami",
        "funding_signal": "YC Summer 2021; YC page lists prior $4M seed and $1.3M seed extension news.",
        "traction_signal": "YC says DigiBuild manages billions in building material volume for top real-estate developers, general contractors, and subcontractors.",
        "why_now": "Construction delays and cost overruns remain heavily tied to material procurement and tracking failures.",
        "return_thesis": "If DigiBuild becomes the buying and tracking layer for building materials, it can monetize a huge, fragmented construction procurement market.",
        "diligence_question": "Is the founding/operating team still focused and scaling the core procurement product?",
        "evidence": [
            "YC: 70% of construction projects finish late or over budget.",
            "YC: procuring and managing building materials is the number one reason.",
            "YC: manages billions in building material volume annually.",
        ],
        "people": [
            {
                "name": "Robert Salvador",
                "role": "Former founder and CEO",
                "linkedin_url": "https://www.linkedin.com/in/robertjsalvador/",
                "source_note": "YC page: DigiBuild former founder and CEO.",
                "message_angle": "Ask for market lessons on construction supply-chain adoption, why deals close, and where the category is still open.",
                "priority": "medium",
            },
            {
                "name": "Ivan Franco",
                "role": "Founder / VP of Engineering",
                "linkedin_url": "https://www.linkedin.com/in/theivanfranco/",
                "source_note": "YC page: DigiBuild founder and VP of Engineering.",
                "message_angle": "Ask about construction material workflow complexity and what data integrations matter most.",
                "priority": "low",
            },
        ],
    },
]


class StartupScoutAgent:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    async def run(self, job_id: str, request: StartupScoutRequest) -> dict[str, Any]:
        request_payload = request.model_dump()
        self.storage.update_job(
            job_id,
            status="running",
            progress={"stage": "brightdata:start", "percent": 8},
        )
        self.storage.add_event(
            job_id,
            "Startup Scout",
            "started",
            "Bright Data startup scout started for TechCrunch and YC.",
            {
                "sources": request.sources,
                "themes": request.themes,
                "discovery_mode": request.discovery_mode,
            },
        )

        live_available = self._live_agent_available()
        mode = "live" if request.live_scrape and live_available else "brightdata_seeded"

        if mode == "live":
            targets = await self._run_live_brightdata_agent(job_id, request)
        else:
            self.storage.add_event(
                job_id,
                "Bright Data Scout",
                "seeded_sources",
                "Using Bright Data-scraped TechCrunch and YC source corpus captured for this product path.",
                {"live_requested": request.live_scrape, "live_available": live_available},
            )
            targets = self._seeded_targets(request)

        self.storage.update_job(
            job_id,
            progress={"stage": "scoring", "percent": 72},
        )
        scored_targets = [
            self._score_target(target, request)
            for target in targets
        ]
        scored_targets.sort(key=lambda item: item["vc_return_score"], reverse=True)
        scored_targets = scored_targets[: request.max_targets]

        data = self._synthesize(request, scored_targets, mode)
        analysis = self.storage.create_analysis(
            job_id=job_id,
            title=f"Startup Scout: {request.discovery_mode.title()}",
            summary=data["executive_summary"],
            request=request_payload,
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
            "Startup Scout",
            "completed",
            "Startup scout completed and stored.",
            {"analysis_id": analysis["id"], "targets": len(scored_targets)},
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
        request: StartupScoutRequest,
    ) -> list[dict[str, Any]]:
        try:
            from ag2_brightdata_agent import DEFAULT_MCP_WRAPPER, DEFAULT_MODEL, build_agent

            self.storage.add_event(
                job_id,
                "Bright Data Scout",
                "scraping",
                "Calling AG2 with Bright Data MCP search and scrape tools.",
                {"sources": request.sources},
            )
            agent = build_agent(
                model=os.getenv("OPENAI_MODEL", DEFAULT_MODEL),
                mcp_wrapper=DEFAULT_MCP_WRAPPER,
            )
            response = await agent.ask(self._live_prompt(request))
            content = response.content or response.body or ""
            payload = self._extract_json(content)
            targets = payload.get("startup_targets", payload if isinstance(payload, list) else [])
            if not isinstance(targets, list):
                raise ValueError("live response did not include startup_targets")
            return [self._normalize_target(target) for target in targets]
        except Exception as exc:
            self.storage.add_event(
                job_id,
                "Bright Data Scout",
                "fallback",
                "Live Bright Data/AG2 scout failed; using Bright Data-scraped seed corpus.",
                {"error": str(exc)},
            )
            await asyncio.sleep(0)
            return self._seeded_targets(request)

    def _live_prompt(self, request: StartupScoutRequest) -> str:
        return f"""
Use Bright Data MCP tools, specifically search_engine or discover plus scrape_as_markdown, to research TechCrunch and Y Combinator.

Goal: {request.thesis}
Sources: {", ".join(request.sources)}
Themes: {", ".join(request.themes)}
Stage focus: {request.stage_focus}
Discovery mode: {request.discovery_mode}
Investor notes: {request.notes or "None"}

Required process:
1. Search TechCrunch for recent startup/funding articles in the themes.
2. Search or scrape YC company pages and YC industry directories for matching startups.
3. If discovery mode is undervalued, actively search for tiny teams, YC batch pages, launch posts, obscure technical wedges, no disclosed priced round, pre-seed/seed status, customer pilots, prototype usage, and founder/operator credibility. Do not over-rank companies merely because they raised large rounds or have TechCrunch coverage.
4. If discovery mode is momentum, prefer funding velocity, press momentum, revenue/usage scale, and obvious expansion signals.

Return strict JSON only:
{{
  "startup_targets": [
    {{
      "name": "Startup name",
      "category": "market category",
      "source": "TechCrunch|Y Combinator|Both",
      "url": "https://...",
      "stage": "seed|Series A|Series B|growth|unknown",
      "location": "city or market",
      "funding_signal": "specific source-backed funding or YC signal",
      "traction_signal": "specific source-backed traction",
      "discovery_signal": "why this is early, overlooked, mispriced, or high-momentum",
      "undervalued_reason": "why a VC could still have a non-obvious entry point",
      "why_now": "market timing",
      "return_thesis": "why this can produce VC-scale returns",
      "diligence_question": "most important investor diligence question",
      "evidence": ["source-backed fact", "source-backed fact", "source-backed fact"]
    }}
  ]
}}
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
        starts = [pos for pos in [stripped.find("{"), stripped.find("[")] if pos >= 0]
        if not starts:
            raise ValueError("no JSON object found")
        start = min(starts)
        candidate = stripped[start:]
        end = max(candidate.rfind("}"), candidate.rfind("]"))
        if end < 0:
            raise ValueError("no JSON terminator found")
        return json.loads(candidate[: end + 1])

    def _seeded_targets(self, request: StartupScoutRequest) -> list[dict[str, Any]]:
        candidates = BRIGHTDATA_SEEDED_TARGETS
        if request.themes:
            themes = " ".join(request.themes).lower()
            matching = [
                target
                for target in BRIGHTDATA_SEEDED_TARGETS
                if any(
                    token in " ".join(
                        [
                            target["name"],
                            target["category"],
                            target["return_thesis"],
                            target["why_now"],
                            target.get("discovery_signal", ""),
                        ]
                    ).lower()
                    for token in self._theme_tokens(themes)
                )
            ]
            candidates = matching or BRIGHTDATA_SEEDED_TARGETS

        return sorted(
            candidates,
            key=lambda target: self._seed_priority(target, request.discovery_mode),
            reverse=True,
        )

    def _theme_tokens(self, themes: str) -> list[str]:
        tokens = [
            token
            for token in re.split(r"[^a-z0-9]+", themes)
            if len(token) >= 4
        ]
        return tokens or ["procurement", "defense", "supply", "robotics"]

    def _target_text(self, target: dict[str, Any]) -> str:
        fields = [
            "name",
            "category",
            "source",
            "stage",
            "location",
            "funding_signal",
            "traction_signal",
            "discovery_signal",
            "undervalued_reason",
            "why_now",
            "return_thesis",
            "diligence_question",
        ]
        evidence = target.get("evidence", [])
        evidence_text = " ".join(str(item) for item in evidence) if isinstance(evidence, list) else str(evidence)
        return " ".join(str(target.get(field, "")) for field in fields).lower() + " " + evidence_text.lower()

    def _term_score(
        self,
        text: str,
        terms: list[str],
        points: int,
        cap: int,
    ) -> int:
        return min(cap, sum(points for term in terms if term in text))

    def _seed_priority(self, target: dict[str, Any], discovery_mode: str) -> int:
        text = self._target_text(target)
        early = self._term_score(
            text,
            [
                "pre-seed",
                "preseed",
                "yc spring 2026",
                "yc winter 2026",
                "yc fall 2025",
                "team size 2",
                "no priced round",
                "no disclosed",
                "prototype",
                "founder access",
            ],
            6,
            34,
        )
        traction = self._term_score(
            text,
            [
                "customer",
                "customers",
                "partners",
                "processed",
                "10,000",
                "$900k",
                "nato",
                "royal marine",
                "workflows",
                "docs",
                "sourced",
            ],
            5,
            32,
        )
        momentum = self._term_score(
            text,
            [
                "series a",
                "series b",
                "growth",
                "$30m",
                "$82m",
                "$153m",
                "significant venture",
                "techcrunch",
                "a16z",
            ],
            6,
            36,
        )
        if discovery_mode == "momentum":
            return 50 + momentum + traction
        if discovery_mode == "balanced":
            return 50 + early + traction + (momentum // 2)
        return 60 + early + traction - momentum

    def _normalize_target(self, target: dict[str, Any]) -> dict[str, Any]:
        name = str(target.get("name") or "Unknown startup").strip()
        url = str(target.get("url") or "").strip()
        evidence = target.get("evidence")
        if not isinstance(evidence, list):
            evidence = [str(evidence)] if evidence else []
        return {
            "id": "startup_" + hashlib.sha1(f"{name}|{url}".encode("utf-8")).hexdigest()[:10],
            "name": name,
            "category": str(target.get("category") or "Industrial AI").strip(),
            "source": str(target.get("source") or "Bright Data").strip(),
            "url": url,
            "stage": str(target.get("stage") or "unknown").strip(),
            "location": str(target.get("location") or "Unknown").strip(),
            "funding_signal": str(target.get("funding_signal") or "No funding signal extracted.").strip(),
            "traction_signal": str(target.get("traction_signal") or "No traction signal extracted.").strip(),
            "discovery_signal": str(target.get("discovery_signal") or "No discovery signal extracted.").strip(),
            "undervalued_reason": str(target.get("undervalued_reason") or "").strip(),
            "why_now": str(target.get("why_now") or "Market timing needs validation.").strip(),
            "return_thesis": str(target.get("return_thesis") or "Needs return thesis validation.").strip(),
            "diligence_question": str(target.get("diligence_question") or "What proves repeatable sales motion?").strip(),
            "evidence": [str(item) for item in evidence[:5]],
        }

    def _score_target(
        self,
        target: dict[str, Any],
        request: StartupScoutRequest,
    ) -> dict[str, Any]:
        normalized = self._normalize_target(target)
        text = self._target_text(normalized)
        digest = hashlib.sha1(normalized["name"].encode("utf-8")).hexdigest()
        noise = int(digest[:2], 16) % 8

        market_bonus = self._term_score(
            text,
            [
                "procurement",
                "supply",
                "industrial",
                "defense",
                "autonomy",
                "robot",
                "government",
                "erp",
                "sourcing",
                "simulation",
                "undersea",
                "drone",
            ],
            5,
            34,
        )
        traction_bonus = self._term_score(
            text,
            [
                "customer",
                "customers",
                "partners",
                "processed",
                "manages",
                "automated",
                "10,000",
                "500+",
                "$900k",
                "40+ brands",
                "nato",
                "royal marine",
                "workflows",
                "prototype",
                "paid",
            ],
            5,
            38,
        )
        timing_bonus = self._term_score(
            text,
            [
                "defense",
                "government",
                "tariff",
                "resilience",
                "ukraine",
                "nato",
                "mission",
                "supplier",
                "energy",
                "2026",
            ],
            4,
            28,
        )
        early_bonus = self._term_score(
            text,
            [
                "pre-seed",
                "preseed",
                "no priced round",
                "no disclosed",
                "yc spring 2026",
                "yc winter 2026",
                "yc fall 2025",
                "team size 2",
                "team size 4",
                "tiny",
                "obscure",
                "prototype",
            ],
            5,
            40,
        )
        momentum_bonus = self._term_score(
            text,
            [
                "series a",
                "series b",
                "growth",
                "$30m",
                "$82m",
                "$153m",
                "significant venture",
                "a16z",
                "andreessen",
                "techcrunch",
                "backed by",
            ],
            5,
            40,
        )
        maturity_penalty = self._term_score(
            text,
            [
                "series a",
                "series b",
                "$30m",
                "$82m",
                "$153m",
                "significant venture",
                "growth",
            ],
            5,
            35,
        )

        stage_bonus = self._stage_focus_bonus(request.stage_focus, normalized["stage"])
        yc_only_bonus = 8 if normalized["source"] == "Y Combinator" else 0
        no_priced_bonus = 10 if any(term in text for term in ["no priced round", "no disclosed"]) else 0

        market_score = self._clamp(50 + market_bonus + stage_bonus + noise)
        traction_score = self._clamp(42 + traction_bonus + (noise // 2))
        timing_score = self._clamp(48 + timing_bonus + (5 if "2026" in text else 0) + (noise // 2))
        momentum_score = self._clamp(34 + momentum_bonus + (traction_bonus // 3) + (8 if normalized["source"] == "TechCrunch" else 0))
        pricing_gap_score = self._clamp(
            38
            + early_bonus
            + yc_only_bonus
            + no_priced_bonus
            + (traction_bonus // 2)
            + (market_bonus // 3)
            - maturity_penalty
            + (noise // 2)
        )
        discovery_score = self._clamp(
            int(pricing_gap_score * 0.62 + traction_score * 0.23 + timing_score * 0.15)
        )

        if request.discovery_mode == "momentum":
            score = self._clamp(
                int(market_score * 0.3 + traction_score * 0.3 + timing_score * 0.18 + momentum_score * 0.22)
            )
        elif request.discovery_mode == "balanced":
            score = self._clamp(
                int(
                    market_score * 0.28
                    + traction_score * 0.27
                    + timing_score * 0.18
                    + pricing_gap_score * 0.17
                    + momentum_score * 0.10
                )
            )
        else:
            score = self._clamp(
                int(
                    market_score * 0.25
                    + traction_score * 0.25
                    + timing_score * 0.17
                    + pricing_gap_score * 0.33
                    - max(0, momentum_score - 72) * 0.25
                )
            )

        risk_score = self._clamp(
            66
            - (traction_bonus // 2)
            + (12 if early_bonus >= 18 else 0)
            + (10 if any(term in text for term in ["ambiguous", "mismatch", "service-heavy", "services-heavy"]) else 0)
            + (8 if "no traction signal" in text else 0),
            low=15,
            high=95,
        )
        undervalued_reason = normalized["undervalued_reason"] or self._default_undervalued_reason(
            normalized,
            pricing_gap_score,
            momentum_score,
        )

        normalized.update(
            {
                "vc_return_score": score,
                "market_score": market_score,
                "traction_score": traction_score,
                "timing_score": timing_score,
                "risk_score": risk_score,
                "pricing_gap_score": pricing_gap_score,
                "discovery_score": discovery_score,
                "momentum_score": momentum_score,
                "funding_maturity": self._funding_maturity(text),
                "undervalued_reason": undervalued_reason,
                "people": self._people_for_target(target, score),
            }
        )
        return normalized

    def _stage_focus_bonus(self, stage_focus: str, stage: str) -> int:
        if stage_focus == "any":
            return 0
        stage_text = stage.lower()
        if stage_focus == "seed" and any(term in stage_text for term in ["seed", "pre-seed", "yc"]):
            return 7
        if stage_focus == "series_a" and "series a" in stage_text:
            return 7
        if stage_focus == "growth" and any(term in stage_text for term in ["growth", "series b", "series c"]):
            return 7
        return -4

    def _funding_maturity(self, text: str) -> str:
        if any(term in text for term in ["series b", "$82m", "$153m", "growth"]):
            return "series-b-or-later"
        if any(term in text for term in ["series a", "$30m"]):
            return "series-a"
        if any(term in text for term in ["no priced round", "no disclosed", "pre-seed", "preseed"]):
            return "pre-seed/no disclosed priced round"
        if "yc" in text or "seed" in text:
            return "yc/seed"
        return "unknown"

    def _default_undervalued_reason(
        self,
        target: dict[str, Any],
        pricing_gap_score: int,
        momentum_score: int,
    ) -> str:
        if pricing_gap_score >= 74 and momentum_score < 66:
            return "Strong early signal with limited public funding momentum; this may still be underpriced."
        if pricing_gap_score >= 62:
            return "Early customer or technical evidence is visible before the company has become an obvious momentum trade."
        return "The entry price may already reflect part of the public signal; diligence should focus on whether the wedge is still non-consensus."

    def _clamp(self, value: int | float, low: int = 0, high: int = 100) -> int:
        return max(low, min(high, int(round(value))))

    def _synthesize(
        self,
        request: StartupScoutRequest,
        targets: list[dict[str, Any]],
        mode: str,
    ) -> dict[str, Any]:
        if not targets:
            targets = [self._score_target(target, request) for target in BRIGHTDATA_SEEDED_TARGETS[:3]]

        top = targets[0]
        avg_return = self._average([target["vc_return_score"] for target in targets], 70)
        avg_market = self._average([target["market_score"] for target in targets], 70)
        avg_traction = self._average([target["traction_score"] for target in targets], 65)
        avg_timing = self._average([target["timing_score"] for target in targets], 68)
        avg_risk = self._average([target["risk_score"] for target in targets], 40)
        avg_pricing_gap = self._average([target.get("pricing_gap_score", 60) for target in targets], 60)
        avg_discovery = self._average([target.get("discovery_score", 60) for target in targets], 60)
        signal_count = sum(len(target.get("evidence", [])) for target in targets)

        executive_summary = (
            f"Bright Data startup scout ran in {request.discovery_mode} mode and ranked "
            f"{top['name']} highest at {top['vc_return_score']}/100. "
            f"Pricing gap: {top.get('pricing_gap_score', 0)}/100. "
            f"{top.get('undervalued_reason') or top['return_thesis']}"
        )

        thesis = [
            "Undervalued sourcing should reward small teams, no disclosed priced round, user/prototype evidence, and technical wedges before press momentum appears.",
            "TechCrunch funding signals are useful for momentum, but YC batch and launch pages expose earlier companies before the market fully prices them.",
            "The next diligence step is to separate real customer pull from demos, services-heavy deployments, and ambiguous positioning.",
        ]
        if request.discovery_mode == "momentum":
            thesis = [
                "Momentum mode rewards press, funding velocity, revenue/usage scale, and obvious expansion signals.",
                "The strongest return setup is still a company with both capital momentum and a workflow/control-layer wedge.",
                "Diligence should focus on whether valuation has already priced the next two rounds of growth.",
            ]
        elif request.discovery_mode == "balanced":
            thesis = [
                "Balanced mode mixes funding momentum with pricing-gap signals so the list can include both validated and overlooked companies.",
                "YC pages provide earlier wedges; TechCrunch articles provide external validation and financing velocity.",
                "Diligence should rank companies by entry price, buyer urgency, and repeatable customer acquisition.",
            ]

        return {
            "kind": "startup_scout",
            "mode": mode,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "executive_summary": executive_summary,
            "startup_targets": targets,
            "kpis": {
                "demand_index": avg_return,
                "supply_constraint_index": avg_pricing_gap,
                "procurement_velocity": avg_traction,
                "risk_score": avg_risk,
                "confidence": avg_discovery if request.discovery_mode == "undervalued" else avg_timing,
                "signal_count": signal_count,
            },
            "thesis": thesis,
            "recommended_actions": [
                {
                    "priority": "high",
                    "action": f"Open diligence on {top['name']} first.",
                    "why": f"It has the highest {request.discovery_mode} score, a pricing-gap score of {top.get('pricing_gap_score', 0)}, and a concrete wedge in {top['category']}.",
                },
                {
                    "priority": "medium",
                    "action": "Build a watchlist around tiny YC and pre-seed teams, not just funded press winners.",
                    "why": "Small teams with customer/prototype evidence and no priced round are the highest-leverage outreach targets.",
                },
                {
                    "priority": "medium",
                    "action": "Track founder posts, launch pages, pilots, hiring pages, and new contract/customer language weekly.",
                    "why": "Those signals often move before funding announcements and can reveal mispriced companies.",
                },
            ],
            "sector_scores": self._sector_scores(targets),
            "signals": self._signals_from_targets(targets),
            "contracts": [],
            "companies": self._companies_from_targets(targets),
            "people_to_message": self._people_to_message(targets),
        }

    def _sector_scores(self, targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_category: dict[str, list[dict[str, Any]]] = {}
        for target in targets:
            by_category.setdefault(target["category"], []).append(target)
        scores = []
        for category, category_targets in by_category.items():
            demand = self._average([target["vc_return_score"] for target in category_targets], 70)
            market = self._average([target["market_score"] for target in category_targets], 70)
            scores.append(
                {
                    "sector": category,
                    "demand": demand,
                    "supply_constraint": market,
                    "opportunity": min(100, int(demand * 0.65 + market * 0.35)),
                    "signal_count": len(category_targets),
                }
            )
        return sorted(scores, key=lambda item: item["opportunity"], reverse=True)

    def _signals_from_targets(self, targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        signals = []
        for target in targets:
            signals.append(
                {
                    "id": "sig_" + target["id"].removeprefix("startup_"),
                    "source_type": "techcrunch" if target["source"] == "TechCrunch" else "yc",
                    "title": f"{target['name']}: {target['category']}",
                    "source": target["source"],
                    "url": target["url"],
                    "published_at": datetime.now(timezone.utc).date().isoformat(),
                    "geography": target["location"],
                    "entity": target["name"],
                    "sector": target["category"],
                    "signal_type": "demand",
                    "impact_score": target["vc_return_score"],
                    "confidence": target["timing_score"],
                    "summary": target["return_thesis"],
                    "evidence": target["evidence"],
                }
            )
        return signals

    def _companies_from_targets(self, targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "name": target["name"],
                "role": target["category"],
                "demand_score": target["vc_return_score"],
                "supply_risk": target["risk_score"],
                "mentions": len(target.get("evidence", [])),
                "rationale": target["return_thesis"],
            }
            for target in targets
        ]

    def _people_for_target(
        self,
        target: dict[str, Any],
        target_score: int,
    ) -> list[dict[str, Any]]:
        people = target.get("people", [])
        if not isinstance(people, list):
            return []

        normalized_people = []
        for person in people:
            if not isinstance(person, dict):
                continue
            priority = str(person.get("priority") or "medium").lower()
            priority_bonus = {"high": 10, "medium": 4, "low": -3}.get(priority, 0)
            normalized_people.append(
                {
                    "id": "person_"
                    + hashlib.sha1(
                        f"{target.get('name')}|{person.get('name')}|{person.get('linkedin_url')}".encode("utf-8")
                    ).hexdigest()[:10],
                    "name": str(person.get("name") or "Unknown").strip(),
                    "role": str(person.get("role") or "Operator").strip(),
                    "company": str(target.get("name") or "Unknown startup").strip(),
                    "company_category": str(target.get("category") or "Startup").strip(),
                    "linkedin_url": str(person.get("linkedin_url") or "").strip(),
                    "source_note": str(person.get("source_note") or "").strip(),
                    "message_angle": str(person.get("message_angle") or "").strip(),
                    "priority": priority if priority in {"high", "medium", "low"} else "medium",
                    "outreach_score": max(0, min(100, target_score + priority_bonus)),
                }
            )
        return sorted(normalized_people, key=lambda item: item["outreach_score"], reverse=True)

    def _people_to_message(self, targets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        people: list[dict[str, Any]] = []
        for target in targets:
            people.extend(target.get("people", []))
        deduped: dict[str, dict[str, Any]] = {}
        for person in people:
            key = person.get("linkedin_url") or f"{person.get('company')}:{person.get('name')}"
            if key not in deduped or person["outreach_score"] > deduped[key]["outreach_score"]:
                deduped[key] = person
        return sorted(deduped.values(), key=lambda item: item["outreach_score"], reverse=True)

    def _average(self, values: list[int], default: int) -> int:
        if not values:
            return default
        return int(round(sum(values) / len(values)))
