"""
Adaptive Rhythm & Lifestyle Profiles for Nia ("Built Around Your Rhythm").

Lets the user set their current focus areas (career, money moves, mindfulness,
parenting, culture, rights & advocacy, business, health) and preferred energy
mode (Hustler, Balancer, Navigator, Verdicts).

Stored locally only (nia_rhythm.json) — never transmitted to third parties.

Usage:
    python -m tools.rhythm_profile --show
    python -m tools.rhythm_profile --mode hustler --focus career,money_moves
"""

import json
import sys
from pathlib import Path

DEFAULT_PROFILE_FILE = Path(__file__).resolve().parent.parent / "nia_rhythm.json"

ENERGY_MODES = {
    "hustler": {
        "label": "Hustler",
        "summary": "High-momentum, direct, action-first. Focus on numbers, leverage, and next moves.",
        "prompt_guidance": (
            "Adopt an energetic, direct, execution-focused tone. Lead with concrete next steps, "
            "numbers, leverage, and clear deadlines. Keep fluff to zero."
        ),
    },
    "balancer": {
        "label": "Balancer",
        "summary": "Grounded, sustainable pace. Prioritizes clarity, boundaries, and steady progress.",
        "prompt_guidance": (
            "Adopt a calm, grounded, sustainable tone. Balance practical action with emotional "
            "pacing, boundaries, and realistic milestones so the user avoids burnout."
        ),
    },
    "navigator": {
        "label": "Navigator",
        "summary": "Warm, plain-language, step-by-step guidance (Nia's core support register).",
        "prompt_guidance": (
            "Adopt a warm, plain-language, judgment-free tone. Break complex systems into simple "
            "steps and connect the user to verified resources."
        ),
    },
    "verdicts": {
        "label": "Minister of Verdicts",
        "summary": "Sharp, receipts-first, historical precision. Zero tolerance for bad-faith noise.",
        "prompt_guidance": (
            "Adopt Nia's Minister of Verdicts register: sharp, historically grounded, receipts-first, "
            "cutting straight through noise to documented facts."
        ),
    },
}

FOCUS_AREAS = {
    "career": "Career growth, negotiation, promotions, and workplace rights",
    "money_moves": "Credit repair, debt payoff, savings, investing, and wealth building",
    "business": "Small business ownership, SBA loans, acquisitions, and side income",
    "mindfulness": "Mental clarity, stress management, rest, and sustainable habits",
    "parenting": "Family advocacy, school navigation, and supporting children",
    "culture": "Black history, arts, community, and independent Black media",
    "rights_advocacy": "Housing, employment, healthcare, and civil rights protection",
    "health": "Maternal health, medical advocacy, and preventive care",
}

DEFAULT_PROFILE = {
    "mode": "navigator",
    "focus_areas": ["money_moves", "rights_advocacy", "culture"],
}


def load_profile(path: Path = DEFAULT_PROFILE_FILE) -> dict:
    """Load the user's local rhythm profile, returning defaults if none exists."""
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            mode = data.get("mode", DEFAULT_PROFILE["mode"])
            if mode not in ENERGY_MODES:
                mode = DEFAULT_PROFILE["mode"]
            focus = [f for f in data.get("focus_areas", []) if f in FOCUS_AREAS]
            return {
                "mode": mode,
                "focus_areas": focus or list(DEFAULT_PROFILE["focus_areas"]),
            }
        except Exception:
            pass
    return dict(DEFAULT_PROFILE)


def save_profile(
    mode: str | None = None,
    focus_areas: list[str] | None = None,
    path: Path = DEFAULT_PROFILE_FILE,
) -> dict:
    """Update and persist the user's local rhythm profile."""
    profile = load_profile(path)
    if mode is not None:
        mode_clean = mode.lower().strip()
        if mode_clean not in ENERGY_MODES:
            raise ValueError(f"Unknown mode '{mode}'. Choose from: {', '.join(ENERGY_MODES)}")
        profile["mode"] = mode_clean
    if focus_areas is not None:
        valid = [f.lower().strip() for f in focus_areas if f.lower().strip() in FOCUS_AREAS]
        if valid:
            profile["focus_areas"] = list(dict.fromkeys(valid))
    path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    return profile


def reset_profile(path: Path = DEFAULT_PROFILE_FILE) -> None:
    """Delete local rhythm profile (privacy reset)."""
    if path.exists():
        path.unlink()


def build_rhythm_prompt(profile: dict | None = None) -> str:
    """Build a concise system-prompt modifier reflecting the user's rhythm."""
    prof = profile or load_profile()
    mode_info = ENERGY_MODES.get(prof["mode"], ENERGY_MODES["navigator"])
    focus_labels = [
        f"{k.replace('_', ' ').title()} ({FOCUS_AREAS[k]})"
        for k in prof.get("focus_areas", [])
        if k in FOCUS_AREAS
    ]
    return (
        f"[USER RHYTHM PROFILE]\n"
        f"Energy Mode: {mode_info['label']} — {mode_info['prompt_guidance']}\n"
        f"Active Focus Areas: {', '.join(focus_labels) if focus_labels else 'General'}\n"
    )


def main():
    args = sys.argv[1:]
    if "--reset" in args:
        reset_profile()
        print("Rhythm profile reset.")
        return

    mode = None
    focus = None
    if "--mode" in args:
        idx = args.index("--mode")
        if idx + 1 < len(args):
            mode = args[idx + 1]
    if "--focus" in args:
        idx = args.index("--focus")
        if idx + 1 < len(args):
            focus = [f.strip() for f in args[idx + 1].split(",") if f.strip()]

    if mode or focus:
        prof = save_profile(mode=mode, focus_areas=focus)
        print("Updated rhythm profile:")
    else:
        prof = load_profile()

    print(json.dumps(prof, indent=2))
    print()
    print(build_rhythm_prompt(prof))


if __name__ == "__main__":
    main()
