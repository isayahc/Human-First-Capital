from __future__ import annotations

from typing import Any


LIVE_SOURCE_CATALOG: list[dict[str, Any]] = [
    {
        "id": "reuters-markets",
        "name": "Reuters Markets",
        "category": "markets",
        "url": "https://www.reuters.com/markets/",
        "feed_url": "",
        "search_query": "site:reuters.com supply chain procurement defense production markets",
        "why": "Market-moving business, commodities, macro, and industrial news.",
    },
    {
        "id": "cnbc-business",
        "name": "CNBC Business",
        "category": "markets",
        "url": "https://www.cnbc.com/business/",
        "feed_url": "https://www.cnbc.com/id/10001147/device/rss/rss.html",
        "search_query": "site:cnbc.com supply chain manufacturing defense energy storage",
        "why": "Public-company, macro, and market intelligence tied to investor decisions.",
    },
    {
        "id": "techcrunch-startups",
        "name": "TechCrunch Startups",
        "category": "technology",
        "url": "https://techcrunch.com/category/startups/",
        "feed_url": "https://techcrunch.com/category/startups/feed/",
        "search_query": "site:techcrunch.com startups funding AI robotics procurement defense",
        "why": "Startup funding and venture-market signal for emerging technology companies.",
    },
    {
        "id": "mit-tech-review",
        "name": "MIT Technology Review",
        "category": "technology",
        "url": "https://www.technologyreview.com/",
        "feed_url": "https://www.technologyreview.com/feed/",
        "search_query": "site:technologyreview.com AI robotics semiconductors energy storage",
        "why": "Applied technology and deep-tech trend signal.",
    },
    {
        "id": "ieee-spectrum",
        "name": "IEEE Spectrum",
        "category": "technology",
        "url": "https://spectrum.ieee.org/",
        "feed_url": "https://spectrum.ieee.org/feeds/feed.rss",
        "search_query": "site:spectrum.ieee.org robotics semiconductors defense AI energy storage",
        "why": "Engineering-heavy coverage of robotics, AI hardware, chips, and energy.",
    },
    {
        "id": "defense-contracts",
        "name": "Defense.gov Contracts",
        "category": "defense",
        "url": "https://www.defense.gov/News/Contracts/",
        "feed_url": "",
        "search_query": "site:defense.gov/News/Contracts award contract production procurement",
        "why": "Official US defense contract awards and supplier demand signal.",
    },
    {
        "id": "defense-news",
        "name": "Defense News",
        "category": "defense",
        "url": "https://www.defensenews.com/",
        "feed_url": "https://www.defensenews.com/arc/outboundfeeds/rss/",
        "search_query": "site:defensenews.com drones munitions shipbuilding production procurement",
        "why": "Defense industry, military procurement, and program coverage.",
    },
    {
        "id": "breaking-defense",
        "name": "Breaking Defense",
        "category": "defense",
        "url": "https://breakingdefense.com/",
        "feed_url": "https://breakingdefense.com/feed/",
        "search_query": "site:breakingdefense.com procurement munitions drones shipbuilding AI",
        "why": "Defense technology, acquisition, and policy signals.",
    },
    {
        "id": "army-news",
        "name": "US Army News",
        "category": "defense",
        "url": "https://www.army.mil/news/",
        "feed_url": "",
        "search_query": "site:army.mil modernization logistics production procurement",
        "why": "Official military modernization and readiness signal.",
    },
    {
        "id": "navy-news",
        "name": "US Navy News",
        "category": "defense",
        "url": "https://www.navy.mil/Press-Office/News-Stories/",
        "feed_url": "https://www.navy.mil/DesktopModules/ArticleCS/RSS.ashx?ContentType=1&Site=1067&max=20",
        "search_query": "site:navy.mil shipbuilding maintenance drones logistics procurement",
        "why": "Official maritime procurement, maintenance, and readiness signal.",
    },
    {
        "id": "space-force-news",
        "name": "US Space Force News",
        "category": "defense",
        "url": "https://www.spaceforce.mil/News/",
        "feed_url": "",
        "search_query": "site:spaceforce.mil satellites launch procurement space systems",
        "why": "Official space systems and national security technology signal.",
    },
    {
        "id": "sam-gov",
        "name": "SAM.gov Opportunities",
        "category": "government",
        "url": "https://sam.gov/content/opportunities",
        "feed_url": "",
        "search_query": "site:sam.gov contract opportunities defense production supply chain",
        "why": "Federal opportunities and early procurement demand.",
    },
    {
        "id": "usaspending",
        "name": "USAspending",
        "category": "government",
        "url": "https://www.usaspending.gov/",
        "feed_url": "",
        "search_query": "site:usaspending.gov awards defense manufacturing technology",
        "why": "Award history and federal spend concentration signal.",
    },
    {
        "id": "phys-org",
        "name": "Phys.org",
        "category": "science",
        "url": "https://phys.org/",
        "feed_url": "https://phys.org/rss-feed/",
        "search_query": "site:phys.org battery materials robotics semiconductors advanced manufacturing",
        "why": "Early science and applied research signals before commercialization.",
    },
    {
        "id": "eurekalert",
        "name": "EurekAlert",
        "category": "science",
        "url": "https://www.eurekalert.org/",
        "feed_url": "",
        "search_query": "site:eurekalert.org battery materials robotics semiconductors manufacturing",
        "why": "University and lab research announcements.",
    },
    {
        "id": "nasa-tech",
        "name": "NASA Technology",
        "category": "science",
        "url": "https://www.nasa.gov/technology/",
        "feed_url": "https://www.nasa.gov/technology/feed/",
        "search_query": "site:nasa.gov/technology robotics materials propulsion autonomy",
        "why": "Public aerospace technology and transfer signal.",
    },
    {
        "id": "doe-news",
        "name": "Department of Energy News",
        "category": "science",
        "url": "https://www.energy.gov/newsroom",
        "feed_url": "https://www.energy.gov/rss.xml",
        "search_query": "site:energy.gov battery critical minerals grid manufacturing funding",
        "why": "Energy, grid, critical minerals, and federal funding signal.",
    },
    {
        "id": "xinhua-tech-business",
        "name": "Xinhua Tech And Business",
        "category": "markets",
        "url": "https://english.news.cn/",
        "feed_url": "",
        "search_query": "site:english.news.cn China robotics semiconductors battery manufacturing procurement",
        "why": "China official news signal for manufacturing, industrial policy, and technology demand.",
    },
    {
        "id": "china-military-online",
        "name": "China Military Online",
        "category": "defense",
        "url": "http://eng.chinamil.com.cn/",
        "feed_url": "",
        "search_query": "site:eng.chinamil.com.cn China drones unmanned systems logistics defense technology",
        "why": "Public Chinese military news for defense technology and operational demand signals.",
    },
    {
        "id": "china-mod",
        "name": "China Ministry Of National Defense",
        "category": "defense",
        "url": "http://eng.mod.gov.cn/",
        "feed_url": "",
        "search_query": "site:eng.mod.gov.cn China defense technology unmanned systems military procurement",
        "why": "Official China defense ministry signal for defense posture and military technology context.",
    },
    {
        "id": "miit-china",
        "name": "China MIIT",
        "category": "government",
        "url": "https://www.miit.gov.cn/",
        "feed_url": "",
        "search_query": "site:miit.gov.cn 新能源汽车 半导体 机器人 产业链 供应链",
        "why": "Chinese industrial policy signal for semiconductors, robotics, vehicles, and supply chains.",
    },
    {
        "id": "mofcom-china",
        "name": "China Ministry Of Commerce",
        "category": "government",
        "url": "https://www.mofcom.gov.cn/",
        "feed_url": "",
        "search_query": "site:mofcom.gov.cn 供应链 半导体 新能源 机器人 出口",
        "why": "Chinese commerce and trade policy signal for supply chains, export controls, and market access.",
    },
    {
        "id": "cas-china",
        "name": "Chinese Academy Of Sciences",
        "category": "science",
        "url": "https://english.cas.cn/newsroom/",
        "feed_url": "",
        "search_query": "site:english.cas.cn robotics battery semiconductor materials AI manufacturing",
        "why": "China science and research signal before commercialization.",
    },
]


SOURCE_COUNTRY_METADATA: dict[str, dict[str, Any]] = {
    "reuters-markets": {
        "country_code": "GLOBAL",
        "country_name": "Global",
        "language": "en",
        "translation_required": False,
    },
    "phys-org": {
        "country_code": "GLOBAL",
        "country_name": "Global",
        "language": "en",
        "translation_required": False,
    },
}

US_SOURCE_IDS = {
    "cnbc-business",
    "techcrunch-startups",
    "mit-tech-review",
    "ieee-spectrum",
    "defense-contracts",
    "defense-news",
    "breaking-defense",
    "army-news",
    "navy-news",
    "space-force-news",
    "sam-gov",
    "usaspending",
    "eurekalert",
    "nasa-tech",
    "doe-news",
}

CHINA_SOURCE_IDS = {
    "xinhua-tech-business",
    "china-military-online",
    "china-mod",
    "miit-china",
    "mofcom-china",
    "cas-china",
}

for source in LIVE_SOURCE_CATALOG:
    if source["id"] in US_SOURCE_IDS:
        source.update(
            {
                "country_code": "US",
                "country_name": "United States",
                "language": "en",
                "translation_required": False,
            }
        )
    elif source["id"] in CHINA_SOURCE_IDS:
        source.update(
            {
                "country_code": "CN",
                "country_name": "China",
                "language": "zh" if source["id"] in {"miit-china", "mofcom-china"} else "en",
                "translation_required": source["id"] in {"miit-china", "mofcom-china"},
            }
        )
    else:
        source.update(
            SOURCE_COUNTRY_METADATA.get(
                source["id"],
                {
                    "country_code": "GLOBAL",
                    "country_name": "Global",
                    "language": "en",
                    "translation_required": False,
                },
            )
        )


def source_catalog_for_categories(
    categories: list[str],
    countries: list[str] | None = None,
) -> list[dict[str, Any]]:
    selected = set(categories)
    selected_countries = {country.upper() for country in (countries or []) if country}
    return [
        source
        for source in LIVE_SOURCE_CATALOG
        if source["category"] in selected
        and (not selected_countries or source.get("country_code", "GLOBAL").upper() in selected_countries)
    ]
