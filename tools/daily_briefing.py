"""
Daily Engagement Dashboard for Nia.

Provides:
  1. Original Daily Black History Fact (curated, date-indexed, offline-ready)
  2. Privacy-first local check-in streak tracker (stored locally, never shared)
  3. Daily vetted Black media digest (via tools.black_media)

Usage:
    python -m tools.daily_briefing
    python -m tools.daily_briefing --checkin
    python -m tools.daily_briefing --offline
"""

import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.black_media import get_daily_news_digest

DEFAULT_STREAK_FILE = Path(__file__).resolve().parent.parent / "nia_streak.json"

BLACK_HISTORY_FACTS = [
    {
        "title": "The Freedman's Bank & Early Black Financial Institutions (1865)",
        "fact": (
            "Chartered in 1865, the Freedman's Savings and Trust Company grew to 37 branches "
            "holding over $57 million in deposits from newly emancipated Black families before "
            "mismanagement by white trustees collapsed it in 1874 — a foundational lesson in "
            "why Black-owned credit unions and financial sovereignty matter."
        ),
        "category": "money_moves",
    },
    {
        "title": "Maggie Lena Walker — First Black Woman Bank President (1903)",
        "fact": (
            "In 1903, Maggie Lena Walker chartered the St. Luke Penny Savings Bank in Richmond, "
            "Virginia, becoming the first Black woman to charter and serve as president of a "
            "U.S. bank. Her bank survived the Great Depression and financed hundreds of Black homes."
        ),
        "category": "business",
    },
    {
        "title": "The Negro Motorist Green Book (1936–1966)",
        "fact": (
            "Harlem postal worker Victor Hugo Green published The Negro Motorist Green Book "
            "for 30 years — a crowdsourced survival guide listing safe hotels, restaurants, "
            "and gas stations for Black travelers during Jim Crow. It remains the blueprint "
            "for community-built information networks."
        ),
        "category": "culture",
    },
    {
        "title": "Ida B. Wells & Data-Driven Investigative Journalism (1892)",
        "fact": (
            "Ida B. Wells pioneered investigative data journalism in 'Southern Horrors' (1892) "
            "and 'The Red Record' (1895), using verified statistics and primary newspaper records "
            "to dismantle racist myths and expose lynching nationwide."
        ),
        "category": "rights_advocacy",
    },
    {
        "title": "The Fair Housing Act & Shirley Chisholm's Historic Election (1968)",
        "fact": (
            "In 1968, Congress passed the Fair Housing Act banning racial discrimination in "
            "housing, and Shirley Chisholm became the first Black woman elected to Congress — "
            "running on the slogan 'Unbought and Unbossed.'"
        ),
        "category": "rights_advocacy",
    },
    {
        "title": "Dr. Charles Drew & Modern Blood Banking (1940)",
        "fact": (
            "Surgeon and researcher Dr. Charles Drew developed techniques for long-term blood "
            "plasma preservation and organized the first large-scale blood banks, saving "
            "countless lives — then resigned from the Red Cross in protest when it segregated "
            "Black donors' blood."
        ),
        "category": "health",
    },
    {
        "title": "Gladys West — The Mathematician Behind GPS (1970s–1980s)",
        "fact": (
            "Mathematician Dr. Gladys West modeled the exact shape of the Earth (the geoid) "
            "at the Naval Surface Warfare Center, creating the mathematical foundation that "
            "modern GPS navigation relies on every day."
        ),
        "category": "career",
    },
    {
        "title": "The Black Panther Party's Free Breakfast for Children Program (1969)",
        "fact": (
            "Launched in Oakland in January 1969, the Black Panther Party's Free Breakfast "
            "for School Children program fed tens of thousands of kids nationwide and directly "
            "pressured the federal government to expand the national School Breakfast Program."
        ),
        "category": "parenting",
    },
    {
        "title": "Tulsa's Greenwood District — Black Wall Street (1906–1921)",
        "fact": (
            "Founded by O.W. Gurley and J.B. Stradford, Tulsa's Greenwood District featured "
            "hundreds of Black-owned businesses, banks, theaters, and clinics where a dollar "
            "circulated dozens of times within the community before the 1921 Tulsa Race Massacre."
        ),
        "category": "business",
    },
    {
        "title": "Fannie Lou Hamer & the Mississippi Freedom Democratic Party (1964)",
        "fact": (
            "Sharecropper-turned-organizer Fannie Lou Hamer testified before the 1964 Democratic "
            "National Convention credentials committee, exposing violent voter suppression in "
            "Mississippi and accelerating passage of the Voting Rights Act of 1965."
        ),
        "category": "rights_advocacy",
    },
    {
        "title": "Madam C.J. Walker's Training & Distribution Network (1910s)",
        "fact": (
            "Beyond building a hair-care empire, Madam C.J. Walker trained and employed over "
            "20,000 Black women as independent sales agents and organized them into national "
            "conventions advocating for economic independence and anti-lynching legislation."
        ),
        "category": "money_moves",
    },
    {
        "title": "The Freedom House Ambulance Service (1967)",
        "fact": (
            "In Pittsburgh's Hill District, Freedom House Enterprise trained Black men and women "
            "as the nation's first modern paramedics — inventing emergency pre-hospital care "
            "protocols that became the national EMS standard."
        ),
        "category": "health",
    },
]


def get_daily_fact(date: datetime.date | None = None) -> dict:
    """Return a deterministic Black history fact for the given date (defaults to today)."""
    target = date or datetime.date.today()
    day_of_year = target.timetuple().tm_yday
    item = dict(BLACK_HISTORY_FACTS[day_of_year % len(BLACK_HISTORY_FACTS)])
    item["date"] = target.isoformat()
    return item


def _load_streak(path: Path = DEFAULT_STREAK_FILE) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "current_streak": 0,
        "longest_streak": 0,
        "total_checkins": 0,
        "last_checkin_date": None,
    }


def record_checkin(
    today: datetime.date | None = None,
    path: Path = DEFAULT_STREAK_FILE,
    persist: bool = True,
) -> dict:
    """Record a local daily check-in and update streak counts."""
    target = today or datetime.date.today()
    data = _load_streak(path)
    last_str = data.get("last_checkin_date")

    if last_str == target.isoformat():
        return data

    if last_str:
        try:
            last_date = datetime.date.fromisoformat(last_str)
            delta = (target - last_date).days
            if delta == 1:
                data["current_streak"] = data.get("current_streak", 0) + 1
            else:
                data["current_streak"] = 1
        except ValueError:
            data["current_streak"] = 1
    else:
        data["current_streak"] = 1

    data["total_checkins"] = data.get("total_checkins", 0) + 1
    data["longest_streak"] = max(data.get("longest_streak", 0), data["current_streak"])
    data["last_checkin_date"] = target.isoformat()

    if persist:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def get_daily_briefing(
    category: str | None = None,
    checkin: bool = False,
    offline: bool = False,
    streak_path: Path = DEFAULT_STREAK_FILE,
) -> dict:
    """Assemble the complete daily dashboard payload."""
    fact = get_daily_fact()
    streak = record_checkin(path=streak_path) if checkin else _load_streak(streak_path)
    news = get_daily_news_digest(category=category, max_items=5, offline=offline)
    return {
        "date": fact["date"],
        "history_fact": fact,
        "streak": streak,
        "news": news,
    }


def format_daily_briefing(briefing: dict) -> str:
    """Format the daily briefing for terminal or agent output."""
    fact = briefing["history_fact"]
    streak = briefing["streak"]
    news = briefing["news"]

    lines = [
        f"── NIA DAILY BRIEFING ({briefing['date']}) ────────────────",
        f"Streak: {streak['current_streak']} day(s) | Longest: {streak['longest_streak']} | Total check-ins: {streak['total_checkins']}",
        "",
        f"TODAY IN BLACK HISTORY — {fact['title']}",
        f"  {fact['fact']}",
        "",
    ]
    if news.get("headlines"):
        lines.append("VETTED BLACK MEDIA HEADLINES:")
        for h in news["headlines"]:
            lines.append(f"  • [{h['outlet']}] {h['title']}")
            lines.append(f"    {h['url']}")
    else:
        lines.append("VETTED BLACK MEDIA OUTLETS:")
        for o in news.get("outlets", [])[:4]:
            lines.append(f"  • {o['name']} — {o['url']}")
    lines.append("────────────────────────────────────────────────────")
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    checkin = "--checkin" in args
    offline = "--offline" in args
    briefing = get_daily_briefing(checkin=checkin, offline=offline)
    print(format_daily_briefing(briefing))


if __name__ == "__main__":
    main()
