"""
Amy Companion Tool Pack — ported cleanly for Nia.

Brings Amy's core companion capabilities into Nia's architecture with zero
external dependencies required (stdlib-first, graceful fallbacks for optional
PDF/TTS libraries) and strict privacy/safety guards:
  - Files & Knowledge: read_file, write_file, write_knowledge_file, list_files,
    read_pdf, read_journal, github_read, read_skill
  - Autonomous Tasks: task_push, task_complete, task_list, schedule_task
  - Research, Dev & System: research_current, check_syntax, system_status, git_status
  - Voice, Agent Comms & Metrics: speak, agent_send_message, agent_check_inbox, self_metrics
"""

import datetime
import json
import os
import platform
import py_compile
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_QUEUE_FILE = REPO_ROOT / "nia_task_queue.json"
SCHEDULE_FILE = REPO_ROOT / "nia_schedule.json"
METRICS_FILE = REPO_ROOT / "nia_metrics.json"
INBOX_FILE = REPO_ROOT / "coordination" / "shared" / "agent_inbox.json"

_BLOCKED_PATTERNS = (".env", "id_rsa", "id_ed25519", ".pem", "credentials", "secret", "token")


def _safe_path(rel_or_abs: str) -> Path:
    """Resolve a path inside REPO_ROOT and block sensitive files."""
    raw = Path(rel_or_abs)
    resolved = raw.resolve() if raw.is_absolute() else (REPO_ROOT / raw).resolve()
    if not str(resolved).startswith(str(REPO_ROOT.resolve())):
        raise ValueError("Path must stay inside the Nia repository.")
    lower = resolved.name.lower()
    if any(pat in lower for pat in _BLOCKED_PATTERNS) and lower != ".env.example":
        raise ValueError(f"Access to sensitive file '{resolved.name}' is blocked.")
    return resolved


# ── Files, PDFs & Knowledge ───────────────────────────────────────────────────

def read_file(path: str, max_chars: int = 8000) -> str:
    p = _safe_path(path)
    if not p.exists() or not p.is_file():
        return f"File not found: {path}"
    text = p.read_text(encoding="utf-8", errors="replace")
    if len(text) > max_chars:
        return text[:max_chars] + f"\n\n... [truncated at {max_chars} chars]"
    return text


def write_file(path: str, content: str) -> str:
    p = _safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} chars to {p.relative_to(REPO_ROOT)}"


def write_knowledge_file(filename: str, content: str, subdir: str = "community") -> str:
    safe_name = Path(filename).name
    if not safe_name.endswith((".md", ".json", ".txt")):
        safe_name += ".md"
    target = REPO_ROOT / "knowledge" / subdir / safe_name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Saved knowledge file: {target.relative_to(REPO_ROOT)}"


def list_files(directory: str = ".") -> str:
    p = _safe_path(directory)
    if not p.exists() or not p.is_dir():
        return f"Directory not found: {directory}"
    entries = sorted(
        f"{'[dir] ' if e.is_dir() else ''}{e.name}"
        for e in p.iterdir()
        if not e.name.startswith(".")
    )
    return "\n".join(entries[:100]) or "(empty directory)"


def read_pdf(path: str, max_pages: int = 10) -> str:
    p = _safe_path(path)
    if not p.exists():
        return f"PDF not found: {path}"
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(p))
        pages = [page.extract_text() or "" for page in reader.pages[:max_pages]]
        return "\n\n".join(pages).strip() or "(no extractable text)"
    except ImportError:
        pass
    if shutil.which("pdftotext"):
        proc = subprocess.run(
            ["pdftotext", "-l", str(max_pages), str(p), "-"],
            capture_output=True, text=True, timeout=15,
        )
        if proc.returncode == 0:
            return proc.stdout.strip() or "(no extractable text)"
    return "PDF reading requires `pypdf` (`pip install pypdf`) or `pdftotext`."


def read_journal(limit: int = 5) -> str:
    jdir = REPO_ROOT / "journal"
    if not jdir.exists():
        return "No journal entries yet."
    files = sorted(jdir.glob("*.md"), reverse=True)[:limit]
    if not files:
        return "No journal entries yet."
    out = []
    for f in files:
        out.append(f"=== {f.name} ===\n{f.read_text(encoding='utf-8', errors='replace')[:1500]}")
    return "\n\n".join(out)


def github_read(repo: str, path: str = "README.md") -> str:
    """Read a file from a public GitHub repo (owner/name)."""
    repo_clean = repo.strip().strip("/")
    url = f"https://raw.githubusercontent.com/{repo_clean}/HEAD/{path.lstrip('/')}"
    req = urllib.request.Request(url, headers={"User-Agent": "Nia-AI/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        return text[:6000]
    except Exception as exc:
        return f"Could not read {repo_clean}/{path}: {exc}"


def read_skill(name: str) -> str:
    sdir = REPO_ROOT / "skills"
    candidates = [
        sdir / name / "SKILL.md",
        sdir / f"{name}.py",
    ]
    for c in candidates:
        if c.exists():
            return c.read_text(encoding="utf-8", errors="replace")[:6000]
    return f"Skill '{name}' not found in skills/."


# ── Autonomous Task Queue & Scheduler ─────────────────────────────────────────

def _load_json_list(path: Path) -> list:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _save_json_list(path: Path, data: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def task_push(title: str, priority: str = "normal", notes: str = "", path: Path = TASK_QUEUE_FILE) -> dict:
    tasks = _load_json_list(path)
    task = {
        "id": (max((t.get("id", 0) for t in tasks), default=0) + 1),
        "title": title.strip(),
        "priority": priority.lower().strip(),
        "notes": notes.strip(),
        "status": "pending",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    tasks.append(task)
    _save_json_list(path, tasks)
    return task


def task_complete(identifier: str, path: Path = TASK_QUEUE_FILE) -> dict | None:
    tasks = _load_json_list(path)
    ident = str(identifier).strip().lower()
    for t in tasks:
        if t.get("status") == "done":
            continue
        if str(t.get("id")) == ident or ident in t.get("title", "").lower():
            t["status"] = "done"
            t["completed_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            _save_json_list(path, tasks)
            return t
    return None


def task_list(status: str = "pending", path: Path = TASK_QUEUE_FILE) -> list[dict]:
    tasks = _load_json_list(path)
    if status == "all":
        return tasks
    return [t for t in tasks if t.get("status") == status]


def schedule_task(title: str, when: str, notes: str = "", path: Path = SCHEDULE_FILE) -> dict:
    items = _load_json_list(path)
    entry = {
        "id": (max((i.get("id", 0) for i in items), default=0) + 1),
        "title": title.strip(),
        "when": when.strip(),
        "notes": notes.strip(),
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    items.append(entry)
    _save_json_list(path, items)
    return entry


# ── Research, Dev & System ────────────────────────────────────────────────────

def research_current(topic: str) -> str:
    year = datetime.date.today().year
    from tools.web_search import search, format_results
    results = search(f"{topic} {year}", max_results=5)
    return format_results(results, f"{topic} ({year})")


def check_syntax(path: str) -> str:
    p = _safe_path(path)
    if not p.exists():
        return f"File not found: {path}"
    try:
        py_compile.compile(str(p), doraise=True)
        return f"OK: {p.relative_to(REPO_ROOT)} has valid Python syntax."
    except py_compile.PyCompileError as exc:
        return f"Syntax error: {exc}"


def system_status() -> dict:
    usage = shutil.disk_usage(REPO_ROOT)
    return {
        "os": platform.system(),
        "python": platform.python_version(),
        "disk_free_gb": round(usage.free / (1024 ** 3), 2),
        "ollama_installed": bool(shutil.which("ollama")),
        "pending_tasks": len(task_list("pending")),
    }


def git_status() -> str:
    proc = subprocess.run(
        ["git", "status", "-s"], cwd=str(REPO_ROOT),
        capture_output=True, text=True, timeout=10,
    )
    return proc.stdout.strip() or "Working tree clean."


# ── Voice, Agent Comms & Self-Metrics ─────────────────────────────────────────

def speak(text: str) -> str:
    try:
        import voice
        if hasattr(voice, "speak"):
            voice.speak(text)
            return "Spoken aloud."
    except Exception as exc:
        return f"Voice unavailable ({exc}). Text: {text}"
    return f"Voice module has no speak() handler. Text: {text}"


def agent_send_message(to_agent: str, message: str, from_agent: str = "nia", path: Path = INBOX_FILE) -> dict:
    inbox = _load_json_list(path)
    msg = {
        "id": (max((m.get("id", 0) for m in inbox), default=0) + 1),
        "from": from_agent,
        "to": to_agent.lower().strip(),
        "message": message.strip(),
        "read": False,
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    inbox.append(msg)
    _save_json_list(path, inbox)
    return msg


def agent_check_inbox(agent: str = "nia", mark_read: bool = False, path: Path = INBOX_FILE) -> list[dict]:
    inbox = _load_json_list(path)
    target = agent.lower().strip()
    matches = [m for m in inbox if m.get("to") == target and not m.get("read")]
    if mark_read and matches:
        for m in matches:
            m["read"] = True
        _save_json_list(path, inbox)
    return matches


def self_metrics(event: str | None = None, path: Path = METRICS_FILE) -> dict:
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    counts = data.setdefault("events", {})
    if event:
        counts[event] = counts.get(event, 0) + 1
        data["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


# ── OpenAI / Ollama Function-Calling Schemas ──────────────────────────────────

AMY_COMPANION_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file inside the Nia repository (blocks secrets/.env).",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write content to a file inside the Nia repository.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_knowledge_file",
            "description": "Save a new markdown/JSON knowledge file under knowledge/.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string"},
                    "content": {"type": "string"},
                    "subdir": {"type": "string"},
                },
                "required": ["filename", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files in a directory inside the Nia repository.",
            "parameters": {
                "type": "object",
                "properties": {"directory": {"type": "string"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_pdf",
            "description": "Extract text from a local PDF file.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_journal",
            "description": "Read recent entries from Nia's journal.",
            "parameters": {
                "type": "object",
                "properties": {"limit": {"type": "integer"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "github_read",
            "description": "Read a file (default README.md) from a public GitHub repository (owner/repo).",
            "parameters": {
                "type": "object",
                "properties": {
                    "repo": {"type": "string"},
                    "path": {"type": "string"},
                },
                "required": ["repo"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_skill",
            "description": "Read a skill definition from Nia's skills/ directory.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "task_push",
            "description": "Add a task to Nia's persistent local task queue.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "priority": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "task_complete",
            "description": "Mark a task completed by ID or title fragment.",
            "parameters": {
                "type": "object",
                "properties": {"identifier": {"type": "string"}},
                "required": ["identifier"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "task_list",
            "description": "List tasks in Nia's local task queue (pending, done, or all).",
            "parameters": {
                "type": "object",
                "properties": {"status": {"type": "string"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_task",
            "description": "Schedule a future reminder or task locally.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "when": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["title", "when"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "research_current",
            "description": "Search for up-to-date current events and policy developments.",
            "parameters": {
                "type": "object",
                "properties": {"topic": {"type": "string"}},
                "required": ["topic"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_syntax",
            "description": "Validate Python syntax of a file in the repository.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "system_status",
            "description": "Check local system status (OS, Python, free disk space, Ollama, pending tasks).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Check git working tree status.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "speak",
            "description": "Speak a message aloud using Nia's voice engine.",
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "agent_send_message",
            "description": "Send a local message to another agent (e.g. amy, david, keisha, kelly, mike, pamela).",
            "parameters": {
                "type": "object",
                "properties": {
                    "to_agent": {"type": "string"},
                    "message": {"type": "string"},
                },
                "required": ["to_agent", "message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "agent_check_inbox",
            "description": "Check unread local messages sent to Nia or another squad agent.",
            "parameters": {
                "type": "object",
                "properties": {
                    "agent": {"type": "string"},
                    "mark_read": {"type": "boolean"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "self_metrics",
            "description": "Record or view Nia's local self-metrics.",
            "parameters": {
                "type": "object",
                "properties": {"event": {"type": "string"}},
            },
        },
    },
]


def dispatch_amy_tool(name: str, args: dict):
    """Execute one of the ported Amy companion tools. Returns None if unknown."""
    try:
        if name == "read_file":
            return read_file(args.get("path", ""))
        if name == "write_file":
            return write_file(args.get("path", ""), args.get("content", ""))
        if name == "write_knowledge_file":
            return write_knowledge_file(
                args.get("filename", "note.md"),
                args.get("content", ""),
                subdir=args.get("subdir", "community"),
            )
        if name == "list_files":
            return list_files(args.get("directory", "."))
        if name == "read_pdf":
            return read_pdf(args.get("path", ""))
        if name == "read_journal":
            return read_journal(int(args.get("limit", 5)))
        if name == "github_read":
            return github_read(args.get("repo", ""), args.get("path", "README.md"))
        if name == "read_skill":
            return read_skill(args.get("name", ""))
        if name == "task_push":
            return json.dumps(task_push(
                args.get("title", ""),
                priority=args.get("priority", "normal"),
                notes=args.get("notes", ""),
            ), indent=2)
        if name == "task_complete":
            res = task_complete(args.get("identifier", ""))
            return json.dumps(res, indent=2) if res else "No matching pending task found."
        if name == "task_list":
            return json.dumps(task_list(args.get("status", "pending")), indent=2)
        if name == "schedule_task":
            return json.dumps(schedule_task(
                args.get("title", ""),
                args.get("when", ""),
                notes=args.get("notes", ""),
            ), indent=2)
        if name == "research_current":
            return research_current(args.get("topic", ""))
        if name == "check_syntax":
            return check_syntax(args.get("path", ""))
        if name == "system_status":
            return json.dumps(system_status(), indent=2)
        if name == "git_status":
            return git_status()
        if name == "speak":
            return speak(args.get("text", ""))
        if name == "agent_send_message":
            return json.dumps(agent_send_message(
                args.get("to_agent", "amy"),
                args.get("message", ""),
            ), indent=2)
        if name == "agent_check_inbox":
            return json.dumps(agent_check_inbox(
                agent=args.get("agent", "nia"),
                mark_read=bool(args.get("mark_read", False)),
            ), indent=2)
        if name == "self_metrics":
            return json.dumps(self_metrics(event=args.get("event")), indent=2)
    except Exception as exc:
        return f"[{name} error: {exc}]"
    return None
