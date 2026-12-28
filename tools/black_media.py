"""
Vetted Independent Black Media & News Tool for Nia.

Prioritizes trusted, independent Black newsrooms and publishers when searching
for news, policy impact, culture, business, and community reporting — giving
Nia culturally grounded receipts instead of generic unfiltered web results.

Usage:
    python -m tools.black_media "maternal health Georgia"
    python -m tools.black_media --digest
    python -m tools.black_media --list-outlets
"""

import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.web_search import HEADERS, TIMEOUT, search

VETTED_OUTLETS = [
    {
        "name": "Capital B News",
        "domain": "capitalbnews.org",
        "rss": "https://capitalbnews.org/feed/",
        "categories": ["policy", "national", "health", "housing", "education"],
        "description": "Black-led, nonprofit local and national news organization.",
    },
    {
        "name": "The Atlanta Voice",
        "domain": "theatlantavoice.com",
        "rss": "https://theatlantavoice.com/feed/",
        "categories": ["local", "politics", "community", "culture"],
        "description": "Historic independent Black newspaper serving Atlanta and Georgia.",
    },
    {
        "name": "The Washington Informer",
        "domain": "washingtoninformer.com",
        "rss": "https://www.washingtoninformer.com/feed/",
        "categories": ["politics", "policy", "national", "community"],
        "description": "Independent Black-owned multimedia news outlet covering DC and national policy.",
    },
    {
        "name": "The Root",
        "domain": "theroot.com",
        "rss": "https://www.theroot.com/rss",
        "categories": ["culture", "politics", "news"],
        "description": "Black news, opinion, politics, and cultural commentary.",
    },
    {
        "name": "Blavity",
        "domain": "blavity.com",
        "rss": "https://blavity.com/feed",
        "categories": ["culture", "tech", "career", "news"],
        "description": "Digital media platform for Black millennials and Gen Z.",
    },
    {
        "name": "Word In Black",
        "domain": "wordinblack.com",
        "rss": "https://wordinblack.com/feed/",
        "categories": ["policy", "education", "health", "climate", "community"],
        "description": "Collaborative of 10 historic Black publishers covering national issues.",
    },
    {
        "name": "TheGrio",
        "domain": "thegrio.com",
        "rss": "https://thegrio.com/feed/",
        "categories": ["news", "politics", "culture", "health"],
        "description": "Breaking news, politics, and culture from a Black perspective.",
    },
    {
        "name": "Black Enterprise",
        "domain": "blackenterprise.com",
        "rss": "https://www.blackenterprise.com/feed/",
        "categories": ["business", "money", "career", "tech"],
        "description": "Wealth building, entrepreneurship, career, and financial literacy.",
    },
    {
        "name": "AfroTech",
        "domain": "afrotech.com",
        "rss": "https://afrotech.com/feed",
        "categories": ["tech", "career", "business", "money"],
        "description": "Black innovation, technology, startups, and career advancement.",
    },
    {
        "name": "New York Amsterdam News",
        "domain": "amsterdamnews.com",
        "rss": "https://amsterdamnews.com/feed/",
        "categories": ["politics", "community", "housing", "health"],
        "description": "One of the oldest and most influential Black newspapers in the US.",
    },
]


def get_outlets(category: str | None = None) -> list[dict]:
    """Return vetted outlets, optionally filtered by category."""
    if not category:
        return list(VETTED_OUTLETS)
    cat = category.lower().strip()
    filtered = [o for o in VETTED_OUTLETS if cat in o["categories"]]
    return filtered or list(VETTED_OUTLETS)


def _match_outlet_name(url: str) -> str:
    url_lower = (url or "").lower()
    for outlet in VETTED_OUTLETS:
        if outlet["domain"] in url_lower:
            return outlet["name"]
    return "Independent Source"


def search_vetted_media(
    query: str,
    max_results: int = 5,
    category: str | None = None,
) -> list[dict]:
    """
    Search vetted independent Black media outlets for a topic.
    Uses domain-scoped queries so trusted outlets are prioritized first.
    """
    outlets = get_outlets(category)[:6]
    site_filter = " OR ".join(f"site:{o['domain']}" for o in outlets)
    scoped_query = f"{query} ({site_filter})"
    raw_results = search(scoped_query, max_results=max_results)

    results = []
    for r in raw_results:
        item = dict(r)
        item["outlet"] = _match_outlet_name(r.get("url", ""))
        item["vetted"] = True
        results.append(item)
    return results


def _fetch_rss_items(outlet: dict, limit: int = 2) -> list[dict]:
    """Fetch recent headlines from a single outlet's RSS feed (stdlib only)."""
    rss_url = outlet.get("rss")
    if not rss_url:
        return []
    try:
        req = urllib.request.Request(rss_url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=min(TIMEOUT, 6)) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        items = []
        for elem in root.findall(".//item")[:limit]:
            title = (elem.findtext("title") or "").strip()
            link = (elem.findtext("link") or "").strip()
            pub_date = (elem.findtext("pubDate") or "").strip()
            if title and link:
                items.append({
                    "title": title,
                    "url": link,
                    "published": pub_date,
                    "outlet": outlet["name"],
                    "categories": outlet["categories"],
                })
        return items
    except Exception:
        return []


def get_daily_news_digest(
    category: str | None = None,
    max_items: int = 6,
    offline: bool = False,
) -> dict:
    """
    Build a daily digest from vetted independent Black newsrooms.
    Falls back cleanly to curated outlet directory when offline.
    """
    outlets = get_outlets(category)
    headlines = []
    if not offline:
        for outlet in outlets[:5]:
            if len(headlines) >= max_items:
                break
            headlines.extend(_fetch_rss_items(outlet, limit=2))
        headlines = headlines[:max_items]

    return {
        "category": category or "all",
        "live": bool(headlines),
        "headlines": headlines,
        "outlets": [
            {"name": o["name"], "url": f"https://{o['domain']}", "description": o["description"]}
            for o in outlets[:6]
        ],
    }


def format_media_results(results: list[dict], query: str = "") -> str:
    """Format vetted media search results for Nia's agents and CLI."""
    if not results:
        return (
            f"No live vetted Black media results found for: {query}\n"
            "Trusted outlets to check directly: Capital B News, The Atlanta Voice, "
            "The Washington Informer, Word In Black, The Root, Blavity."
        )

    lines = [f"── VETTED BLACK MEDIA: {query} ─────────────────────"]
    for i, r in enumerate(results, 1):
        outlet = r.get("outlet", "Vetted Outlet")
        lines.append(f"\n{i}. [{outlet}] {r['title']}")
        lines.append(f"   {r['url']}")
        if r.get("snippet"):
            lines.append(f"   {r['snippet'][:220]}")
    lines.append("\n────────────────────────────────────────────────────")
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)

    if "--list-outlets" in args:
        for o in VETTED_OUTLETS:
            print(f"- {o['name']} (https://{o['domain']}) — {o['description']}")
        return

    if "--digest" in args:
        digest = get_daily_news_digest()
        if digest["headlines"]:
            for h in digest["headlines"]:
                print(f"[{h['outlet']}] {h['title']}\n  {h['url']}")
        else:
            print("Offline or feeds unreachable. Vetted outlets:")
            for o in digest["outlets"]:
                print(f"- {o['name']}: {o['url']}")
        return

    query = " ".join(args)
    results = search_vetted_media(query)
    print(format_media_results(results, query))


if __name__ == "__main__":
    main()
