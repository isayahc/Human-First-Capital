from __future__ import annotations

from typing import Any


POLICY_SIGNALS: list[dict[str, Any]] = [
    {
        "id": "policy_ca_ai_procurement_2026",
        "state": "California",
        "policy_area": "AI procurement",
        "title": "California AI procurement certification and responsible-use standards",
        "source": "California Governor / Executive Order N-5-26",
        "source_url": "https://www.gov.ca.gov/2026/03/30/as-trump-rolls-back-protections-governor-newsom-signs-first-of-its-kind-executive-order-to-strengthen-ai-protections-and-responsible-use/",
        "status": "active executive order",
        "effective_date": "2026-03-30",
        "posture": "mixed",
        "impact_score": 86,
        "confidence": 88,
        "affected_categories": [
            "AI procurement",
            "government workflows",
            "privacy and security",
            "public-sector AI vendors",
        ],
        "summary": "California is using state purchasing power to raise procurement standards for AI vendors, including responsible-use, privacy, and security expectations.",
        "opportunity": "Creates demand for compliance-ready AI vendors, model evaluation, auditability, public-sector procurement tooling, and responsible AI infrastructure.",
        "risk": "Can slow sales cycles or disqualify AI vendors without certification, risk frameworks, security posture, and documentation.",
        "evidence": [
            "Bright Data/web search found California's March 30, 2026 AI procurement executive order.",
            "The order directs agencies to strengthen state procurement processes for AI-enabled products and services.",
            "California's market size can turn procurement requirements into de facto national vendor expectations.",
        ],
    },
    {
        "id": "policy_tx_traiga_2026",
        "state": "Texas",
        "policy_area": "AI governance",
        "title": "Texas Responsible Artificial Intelligence Governance Act",
        "source": "Texas Legislature HB 149",
        "source_url": "https://capitol.texas.gov/billlookup/BillSummary.aspx?Bill=HB149&LegSess=89R",
        "status": "effective",
        "effective_date": "2026-01-01",
        "posture": "mixed",
        "impact_score": 82,
        "confidence": 88,
        "affected_categories": [
            "AI procurement",
            "government workflows",
            "healthcare AI",
            "regulated AI systems",
        ],
        "summary": "Texas created a statewide AI regulatory framework with government-use obligations, prohibited uses, attorney general enforcement, and an AI sandbox posture.",
        "opportunity": "Supports governance, compliance, monitoring, and regulatory-sandbox oriented AI companies selling into Texas public and private markets.",
        "risk": "Creates legal exposure for companies deploying AI systems that touch Texas residents without clear governance, disclosure, and abuse-prevention controls.",
        "evidence": [
            "Bright Data/web search found Texas HB 149 effective January 1, 2026.",
            "Search results describe TRAIGA as regulating AI use in Texas and adding civil penalties.",
            "The law is relevant to companies selling AI systems into Texas government, healthcare, and regulated commercial markets.",
        ],
    },
    {
        "id": "policy_co_admt_2027",
        "state": "Colorado",
        "policy_area": "Automated decision-making",
        "title": "Colorado ADMT law replacing the Colorado AI Act",
        "source": "Colorado General Assembly SB26-189",
        "source_url": "https://leg.colorado.gov/bills/sb26-189",
        "status": "signed; future effective date",
        "effective_date": "2027-01-01",
        "posture": "headwind",
        "impact_score": 79,
        "confidence": 86,
        "affected_categories": [
            "high-risk AI",
            "HR technology",
            "financial services AI",
            "insurance AI",
            "AI compliance",
        ],
        "summary": "Colorado replaced its earlier AI Act with an ADMT framework for consequential decisions, requiring developer documentation and deployer controls starting in 2027.",
        "opportunity": "Creates pull for AI audit, documentation, model-risk workflows, human-review tooling, and compliance infrastructure.",
        "risk": "Raises go-to-market friction for startups using automated decision-making in employment, lending, insurance, housing, and similar consequential decisions.",
        "evidence": [
            "Bright Data/web search found Colorado SB26-189 signed in May 2026.",
            "The official bill page says covered ADMT developer obligations begin January 1, 2027.",
            "Violations are enforced through Colorado consumer protection authority.",
        ],
    },
    {
        "id": "policy_ny_storage_procurement_2030",
        "state": "New York",
        "policy_area": "Energy storage",
        "title": "New York energy storage deployment and competitive procurement policy",
        "source": "New York Public Service Law / NYSERDA",
        "source_url": "https://newyork.public.law/laws/n.y._public_service_law_section_74",
        "status": "active",
        "effective_date": "2026-01-01",
        "posture": "tailwind",
        "impact_score": 76,
        "confidence": 78,
        "affected_categories": [
            "energy storage",
            "grid resilience",
            "battery supply chain",
            "distributed energy",
        ],
        "summary": "New York storage deployment policy supports competitive procurement of qualified storage systems and state-backed deployment goals.",
        "opportunity": "Can accelerate demand for battery storage, grid software, interconnection analytics, safety monitoring, and energy procurement companies.",
        "risk": "Procurement timing, interconnection constraints, safety standards, and incentive eligibility can make or break storage startup sales forecasts.",
        "evidence": [
            "Bright Data/web search found New York energy storage deployment policy and procurement language.",
            "Search results also surfaced NYSERDA utility procurement programs and bulk storage incentive structures.",
            "State procurement and incentive rules directly shape project pipelines and customer budgets.",
        ],
    },
    {
        "id": "policy_ma_energy_storage_10x",
        "state": "Massachusetts",
        "policy_area": "Energy resilience",
        "title": "Massachusetts 10X energy plan and storage incentives",
        "source": "Mass.gov",
        "source_url": "https://www.mass.gov/info-details/executive-order-to-secure-massachusetts-energy-future",
        "status": "active executive order and programs",
        "effective_date": "2026-03-01",
        "posture": "tailwind",
        "impact_score": 74,
        "confidence": 77,
        "affected_categories": [
            "energy storage",
            "grid resilience",
            "long-duration storage",
            "community resilience",
        ],
        "summary": "Massachusetts is pursuing new energy resources, customer savings, and additional storage, with program lanes for storage, resilience, and demand reduction.",
        "opportunity": "Creates a state-level demand lane for long-duration storage, resilience projects, grid services, and energy software.",
        "risk": "Startups need to map product timing to incentive windows, procurement rules, and utility approval cycles.",
        "evidence": [
            "Bright Data/web search found the Massachusetts energy executive order and storage program pages.",
            "Search results referenced a 10 GW new energy resources plan and additional storage goals.",
            "Program deadlines and incentive structures can affect startup revenue timing.",
        ],
    },
    {
        "id": "policy_data_center_moratoria_2026",
        "state": "Multi-state",
        "policy_area": "AI infrastructure",
        "title": "State data-center moratorium and grid-cost backlash",
        "source": "NCSL data-center policy tracking",
        "source_url": "https://www.ncsl.org/fiscal/which-states-are-banning-data-centers",
        "status": "active legislative watch",
        "effective_date": "2026-04-27",
        "posture": "headwind",
        "impact_score": 83,
        "confidence": 82,
        "affected_categories": [
            "AI infrastructure",
            "data centers",
            "energy storage",
            "grid software",
            "power procurement",
        ],
        "summary": "Several states are considering or tracking data-center moratoriums, permitting pauses, interconnection limits, or ratepayer-protection measures.",
        "opportunity": "Creates demand for grid-enhancing technologies, behind-the-meter power, storage, permitting intelligence, and siting/risk analytics.",
        "risk": "Can break AI infrastructure, compute, storage, and power-intensive startup plans if expansion depends on constrained states or local approvals.",
        "evidence": [
            "Bright Data/web search found NCSL data-center moratorium tracking updated in April 2026.",
            "Search results cited proposals in states including Georgia, Maine, Virginia, New York, Maryland, Oklahoma, and others.",
            "Permitting and interconnection policy can directly affect AI infrastructure and energy startup growth assumptions.",
        ],
    },
]


def policy_signals_for(states: list[str], themes: list[str]) -> list[dict[str, Any]]:
    selected_states = {state.lower() for state in states}
    theme_text = " ".join(themes).lower()
    matches = []
    for signal in POLICY_SIGNALS:
        state_match = (
            not selected_states
            or signal["state"].lower() in selected_states
            or signal["state"].lower() == "multi-state"
        )
        category_text = " ".join(signal["affected_categories"]).lower()
        theme_match = not theme_text or any(
            token in category_text or token in signal["summary"].lower()
            for token in _tokens(theme_text)
        )
        if state_match and theme_match:
            matches.append(signal)
    return sorted(matches or POLICY_SIGNALS, key=lambda item: item["impact_score"], reverse=True)


def _tokens(value: str) -> list[str]:
    return [token for token in value.replace("-", " ").split() if len(token) >= 4]
