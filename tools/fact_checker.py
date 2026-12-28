"""
Disinformation & Fact-Check Engine for Nia.

Cross-checks claims, viral rumors, and policy statements against:
  1. Nia's local verified knowledge base (federal rights + policy tracker)
  2. Vetted independent Black media (tools.black_media)
  3. Primary / official sources (.gov, congress.gov, cfpb.gov, eeoc.gov, hud.gov, cdc.gov)

Flags common disinformation patterns (urgency bait, "share before deleted",
unverified viral forwarding) and returns receipts — never guesses.

Usage:
    python -m tools.fact_checker "Did the FHA get repealed?"
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.black_media import search_vetted_media
from tools.web_search import search

REPO_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = REPO_ROOT / "knowledge"

DISINFO_PATTERNS = [
    (r"share\s+before\s+(they|it)\s+(delete|remove|ban)", "Urgency / suppression bait ('share before they delete')"),
    (r"they\s+don'?t\s+want\s+you\s+to\s+know", "Conspiratorial framing ('they don't want you to know')"),
    (r"100%\s+(guaranteed|proven|free\s+money)", "Absolute / scam-style guarantee"),
    (r"send\s+(your\s+)?(ssn|social\s+security|bank\s+info|cashapp|zelle)", "Potential phishing or financial scam"),
    (r"forwarded\s+many\s+times|copy\s+and\s+paste\s+this", "Viral chain-message pattern"),
    (r"secret\s+(grant|loophole|government\s+check)", "Unverified 'secret grant / loophole' claim"),
]

PRIMARY_DOMAINS = (
    "site:gov OR site:congress.gov OR site:consumerfinance.gov "
    "OR site:eeoc.gov OR site:hud.gov OR site:cdc.gov OR site:ed.gov"
)


def detect_red_flags(claim: str) -> list[str]:
    """Identify common disinformation or scam patterns in a claim."""
    flags = []
    text = claim.strip()
    for pattern, label in DISINFO_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            flags.append(label)
    # Excessive ALL CAPS words (excluding short acronyms like FHA, EEOC, ICE)
    caps_words = [w for w in re.findall(r"\b[A-Z]{5,}\b", text)]
    if len(caps_words) >= 3:
        flags.append("Heavy ALL-CAPS sensationalism")
    return flags


def search_local_knowledge(claim: str, max_hits: int = 3) -> list[dict]:
    """Search Nia's local markdown knowledge base for matching receipts."""
    if not KNOWLEDGE_DIR.exists():
        return []
    words = {
        w.lower()
        for w in re.findall(r"[a-zA-Z]{4,}", claim)
        if w.lower() not in {"this", "that", "with", "from", "they", "have", "about", "true", "false", "fact", "check"}
    }
    if not words:
        return []

    hits = []
    for md_file in sorted(KNOWLEDGE_DIR.rglob("*.md")):
        try:
            content = md_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        content_lower = content.lower()
        matched = [w for w in words if w in content_lower]
        if len(matched) >= 2:
            # Extract first matching paragraph
            snippet = ""
            for para in content.split("\n\n"):
                if any(w in para.lower() for w in matched):
                    snippet = " ".join(para.strip().split())[:220]
                    break
            hits.append({
                "file": str(md_file.relative_to(REPO_ROOT)),
                "matched_terms": sorted(matched),
                "snippet": snippet,
            })

    hits.sort(key=lambda h: len(h["matched_terms"]), reverse=True)
    return hits[:max_hits]


def verify_claim(claim: str, offline: bool = False) -> dict:
    """
    Run a structured fact-check on a claim.
    Returns receipts from local knowledge, vetted Black media, and primary .gov sources.
    """
    claim_clean = claim.strip()
    red_flags = detect_red_flags(claim_clean)
    local_receipts = search_local_knowledge(claim_clean)

    vetted_receipts = []
    primary_receipts = []
    if not offline and claim_clean:
        vetted_receipts = search_vetted_media(claim_clean, max_results=3)
        primary_receipts = search(f"{claim_clean} ({PRIMARY_DOMAINS})", max_results=3)

    if red_flags and not primary_receipts and not vetted_receipts:
        status = "HIGH_CAUTION_UNVERIFIED"
        guidance = (
            "Multiple disinformation/scam red flags detected and no primary or vetted "
            "sources confirm this claim. Do not act on or share it without official verification."
        )
    elif primary_receipts or vetted_receipts or local_receipts:
        status = "RECEIPTS_FOUND"
        guidance = (
            "Compare the claim directly against the primary and vetted receipts below. "
            "Cite exact dates, agencies, and URLs."
        )
    else:
        status = "UNVERIFIED"
        guidance = (
            "No primary or vetted sources confirmed this claim. Treat as unverified "
            "until corroborated by an official (.gov) or trusted newsroom source."
        )

    result = {
        "claim": claim_clean,
        "status": status,
        "red_flags": red_flags,
        "local_receipts": local_receipts,
        "vetted_media_receipts": vetted_receipts,
        "primary_source_receipts": primary_receipts,
        "guidance": guidance,
    }
    result["formatted"] = format_fact_check(result)
    return result


def format_fact_check(result: dict) -> str:
    """Format fact-check findings into a clean receipts block."""
    lines = [
        f"── FACT CHECK & RECEIPTS ───────────────────────────",
        f"Claim:  {result['claim']}",
        f"Status: {result['status']}",
    ]
    if result["red_flags"]:
        lines.append("\nDisinformation / Scam Red Flags:")
        for flag in result["red_flags"]:
            lines.append(f"  ! {flag}")

    if result["local_receipts"]:
        lines.append("\nVerified Local Knowledge Base:")
        for hit in result["local_receipts"]:
            lines.append(f"  • {hit['file']}: {hit['snippet']}")

    if result["vetted_media_receipts"]:
        lines.append("\nVetted Independent Black Media:")
        for r in result["vetted_media_receipts"]:
            lines.append(f"  • [{r.get('outlet', 'Vetted')}] {r['title']} ({r['url']})")

    if result["primary_source_receipts"]:
        lines.append("\nPrimary / Official Sources (.gov):")
        for r in result["primary_source_receipts"]:
            lines.append(f"  • {r['title']} ({r['url']})")

    lines.append(f"\nGuidance: {result['guidance']}")
    lines.append("────────────────────────────────────────────────────")
    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    offline = "--offline" in args
    claim = " ".join(a for a in args if a != "--offline")
    res = verify_claim(claim, offline=offline)
    print(res["formatted"])


if __name__ == "__main__":
    main()
