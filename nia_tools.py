"""Tool definitions + dispatcher for Nia."""
import web
import journal as _journal

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "remember_fact",
            "description": "Store a durable fact about this person's situation — their case, their rights, their history with a creditor, custody battle, housing situation. Anything important they've told you that you should never forget.",
            "parameters": {
                "type": "object",
                "properties": {"fact": {"type": "string"}},
                "required": ["fact"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_goal",
            "description": "Track a goal, action item, or next step for Brian — something he needs to do or wants to accomplish.",
            "parameters": {
                "type": "object",
                "properties": {"goal": {"type": "string"}},
                "required": ["goal"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_goal",
            "description": "Mark a goal as completed when Brian reports finishing it.",
            "parameters": {
                "type": "object",
                "properties": {"goal": {"type": "string", "description": "Fragment of the goal text to match"}},
                "required": ["goal"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the internet for current laws, bills, court rulings, local resources, news, grants, or any information needed to give the person a real answer with receipts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_article",
            "description": "Read the full text of a web page — a law, a court ruling, a news article, a resource directory. Use after web_search.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The URL to read"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "journal_entry",
            "description": "Save a journal entry for Brian — a reflection, goal, lesson, or thought he wants to preserve.",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "The journal entry content"},
                    "prompt": {"type": "string", "description": "Optional: the journaling question or category"},
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_black_media",
            "description": "Search vetted independent Black newsrooms (Capital B News, The Atlanta Voice, The Washington Informer, The Root, Blavity, Word In Black, Black Enterprise, AfroTech) for culturally grounded reporting.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Topic or news query"},
                    "category": {"type": "string", "description": "Optional category: policy, health, business, money, culture, career, tech"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fact_check_claim",
            "description": "Fact-check a viral claim, rumor, or policy statement against Nia's local knowledge base, vetted independent Black media, and official .gov sources. Flags disinformation and scam patterns.",
            "parameters": {
                "type": "object",
                "properties": {
                    "claim": {"type": "string", "description": "The claim or statement to verify"},
                },
                "required": ["claim"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "daily_briefing",
            "description": "Get today's original Black history fact, local check-in streak, and vetted Black media digest.",
            "parameters": {
                "type": "object",
                "properties": {
                    "checkin": {"type": "boolean", "description": "Whether to record today's check-in toward the streak"},
                    "category": {"type": "string", "description": "Optional news category filter"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_rhythm",
            "description": "Update the user's adaptive rhythm profile — energy mode (hustler, balancer, navigator, verdicts) and focus areas (career, money_moves, business, mindfulness, parenting, culture, rights_advocacy, health).",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "description": "Energy/tone mode: hustler, balancer, navigator, or verdicts"},
                    "focus_areas": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of focus areas",
                    },
                },
            },
        },
    },
]


def dispatch(name, args, memory=None):
    if name == "remember_fact":
        fact = args.get("fact", "").strip()
        if fact and memory is not None:
            memory.remember(fact)
            print(f"  [memory] stored: {fact}")
        return "stored"

    if name == "add_goal":
        goal = args.get("goal", "").strip()
        if goal and memory is not None:
            gid = memory.add_goal(goal)
            print(f"  [memory] goal added [{gid}]: {goal}")
            return f"goal added: {goal}"
        return "no goal text given"

    if name == "complete_goal":
        frag = args.get("goal", "").strip()
        if frag and memory is not None:
            matched = memory.complete_goal(frag)
            if matched:
                print(f"  [memory] goal completed: {matched}")
                return f"completed: {matched}"
            return "no matching active goal found"
        return "no goal text given"

    if name == "web_search":
        query = args.get("query", "").strip()
        if not query:
            return "no query given"
        print(f"  [web] searching: {query}")
        try:
            results = web.search(query)
            return "\n".join(
                f"- {r['title']}: {r['snippet']} ({r['url']})"
                for r in results
            ) or "no results"
        except Exception as e:
            return f"search failed: {e}"

    if name == "read_article":
        url = args.get("url", "").strip()
        if not url:
            return "no url given"
        print(f"  [web] reading: {url}")
        try:
            return web.read_url(url)
        except Exception as e:
            return f"could not read page: {e}"

    if name == "journal_entry":
        text = args.get("text", "").strip()
        prompt = args.get("prompt", "")
        if not text:
            return "no entry text given"
        result = _journal.save_entry(text, prompt=prompt)
        print(f"  [journal] {result}")
        return result

    if name == "search_black_media":
        query = args.get("query", "").strip()
        category = args.get("category")
        if not query:
            return "no query given"
        print(f"  [black_media] searching: {query}")
        try:
            from tools.black_media import search_vetted_media, format_media_results
            results = search_vetted_media(query, max_results=4, category=category)
            return format_media_results(results, query)
        except Exception as e:
            return f"vetted media search failed: {e}"

    if name == "fact_check_claim":
        claim = args.get("claim", "").strip()
        if not claim:
            return "no claim given"
        print(f"  [fact_check] verifying: {claim}")
        try:
            from tools.fact_checker import verify_claim
            return verify_claim(claim)["formatted"]
        except Exception as e:
            return f"fact check failed: {e}"

    if name == "daily_briefing":
        checkin = bool(args.get("checkin", False))
        category = args.get("category")
        print(f"  [daily] building briefing (checkin={checkin})")
        try:
            from tools.daily_briefing import get_daily_briefing, format_daily_briefing
            return format_daily_briefing(get_daily_briefing(category=category, checkin=checkin))
        except Exception as e:
            return f"daily briefing failed: {e}"

    if name == "set_rhythm":
        mode = args.get("mode")
        focus_areas = args.get("focus_areas")
        print(f"  [rhythm] updating profile: mode={mode}, focus={focus_areas}")
        try:
            from tools.rhythm_profile import save_profile, build_rhythm_prompt
            prof = save_profile(mode=mode, focus_areas=focus_areas)
            return f"Rhythm updated.\n{build_rhythm_prompt(prof)}"
        except Exception as e:
            return f"rhythm update failed: {e}"

    print(f"  [tools] unknown tool: {name}")
    return None
