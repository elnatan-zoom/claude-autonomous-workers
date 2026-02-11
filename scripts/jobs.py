#!/usr/bin/env python3
"""Cross-platform job management for autonomous workers.

Replaces jq/tmux-dependent bash scripts with pure Python.
No external dependencies — stdlib only.

Usage:
    python jobs.py register <job-id> <persona> <task> <branch> <worktree> [prompt-file]
    python jobs.py update <job-id> <field> <value>
    python jobs.py check <job-id>
    python jobs.py sync
    python jobs.py detect-jsonl <job-id> [--wait]
    python jobs.py list [--status running|completed|pending|merged|abandoned]
"""

import json
import os
import sys
import time
import tempfile
from datetime import datetime, timezone
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────
SCRIPTS_DIR = Path(__file__).resolve().parent
AW_DIR = SCRIPTS_DIR.parent
REPO_ROOT = AW_DIR.parent
DATA_DIR = AW_DIR / "data"
JOBS_FILE = DATA_DIR / "jobs.json"

# ── Helpers ────────────────────────────────────────────────────────────

def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_jobs() -> dict:
    if not JOBS_FILE.exists():
        return {"version": 1, "jobs": {}, "statistics": {"total_jobs": 0, "successful_merges": 0, "abandoned": 0, "failed": 0}}
    with open(JOBS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_jobs(data: dict) -> None:
    """Atomic write: write to temp file then rename."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=str(DATA_DIR), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp_path, str(JOBS_FILE))
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _recalc_stats(data: dict) -> None:
    jobs = data.get("jobs", {})
    data["statistics"] = {
        "total_jobs": len(jobs),
        "successful_merges": sum(1 for j in jobs.values() if j.get("status") == "merged"),
        "abandoned": sum(1 for j in jobs.values() if j.get("status") == "abandoned"),
        "failed": sum(1 for j in jobs.values() if j.get("status") == "failed"),
    }


def _discover_jsonl(job_id: str, worktree: str | None) -> str | None:
    """Auto-discover JSONL conversation log from Claude's projects directory.

    Reuses logic from dashboard.py:_discover_jsonl — handles Windows paths.
    """
    home = Path.home()
    claude_projects = home / ".claude" / "projects"
    if not claude_projects.exists():
        return None

    candidates: list[Path] = []

    # Candidate 1: Build expected directory name from worktree path
    if worktree:
        wt = str(worktree).replace("\\", "/")
        # Remove drive letter colon: C:/... -> C-/...
        if len(wt) > 1 and wt[1] == ":":
            wt = wt[0] + wt[2:]
        dir_name = wt.replace("/", "-")
        candidate = claude_projects / dir_name
        if candidate.exists():
            candidates.append(candidate)

    # Candidate 2: Try matching by job_id suffix in directory names
    if not candidates:
        try:
            for d in claude_projects.iterdir():
                if d.is_dir() and job_id in d.name:
                    candidates.append(d)
        except OSError:
            pass

    # Find latest JSONL file in candidates
    for d in candidates:
        jsonl_files = sorted(d.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        if jsonl_files:
            return str(jsonl_files[0])

    return None


def _check_job_running(job: dict) -> str:
    """Determine if a job is still running by checking JSONL mtime.

    Returns updated status: 'running' if JSONL modified <120s ago, else 'completed'.
    """
    jsonl_path = job.get("jsonl_path")
    if jsonl_path and os.path.exists(jsonl_path):
        mtime = os.path.getmtime(jsonl_path)
        age = time.time() - mtime
        if age < 120:
            return "running"

    # Fallback: check worktree for .git existence (worker still alive)
    worktree = job.get("worktree")
    if worktree and os.path.isdir(worktree):
        # No JSONL or stale — likely completed
        return "completed"

    return "completed"


# ── Subcommands ────────────────────────────────────────────────────────

def cmd_register(args: list[str]) -> None:
    """Register a new job in jobs.json."""
    if len(args) < 5:
        print("Usage: jobs.py register <job-id> <persona> <task> <branch> <worktree> [prompt-file]", file=sys.stderr)
        sys.exit(1)

    job_id, persona, task, branch, worktree = args[0], args[1], args[2], args[3], args[4]
    prompt_file = args[5] if len(args) > 5 else None

    prompt = ""
    if prompt_file and os.path.isfile(prompt_file):
        with open(prompt_file, "r", encoding="utf-8") as f:
            prompt = f.read()

    data = _load_jobs()

    if job_id in data.get("jobs", {}):
        print(f"Error: Job {job_id} already exists", file=sys.stderr)
        sys.exit(1)

    now = _utcnow()
    data.setdefault("jobs", {})[job_id] = {
        "id": job_id,
        "persona": persona,
        "task": task,
        "status": "pending",
        "branch": branch,
        "worktree": worktree,
        "tmux_session": job_id,
        "created_at": now,
        "started_at": None,
        "ended_at": None,
        "merged_at": None,
        "exit_code": None,
        "commits": 0,
        "files_changed": [],
        "prompt": prompt,
    }
    _recalc_stats(data)
    _save_jobs(data)
    print(f"Registered job: {job_id}")


def cmd_update(args: list[str]) -> None:
    """Update a field on an existing job."""
    if len(args) < 3:
        print("Usage: jobs.py update <job-id> <field> <value>", file=sys.stderr)
        sys.exit(1)

    job_id, field, raw_value = args[0], args[1], args[2]

    data = _load_jobs()
    job = data.get("jobs", {}).get(job_id)
    if not job:
        print(f"Error: Job {job_id} not found", file=sys.stderr)
        sys.exit(1)

    # Type coercion
    STRING_FIELDS = {"status", "task", "persona", "branch", "worktree", "tmux_session", "jsonl_path",
                     "ended_at", "merged_at", "created_at", "started_at"}
    INT_FIELDS = {"exit_code", "commits"}
    JSON_FIELDS = {"files_changed"}

    if field in STRING_FIELDS:
        value = raw_value
    elif field in INT_FIELDS:
        try:
            value = int(raw_value)
        except ValueError:
            value = raw_value
    elif field in JSON_FIELDS:
        try:
            value = json.loads(raw_value)
        except json.JSONDecodeError:
            print(f"Error: Invalid JSON for {field}: {raw_value}", file=sys.stderr)
            sys.exit(1)
    else:
        print(f"Error: Unknown field: {field}", file=sys.stderr)
        sys.exit(1)

    job[field] = value

    if field == "status":
        _recalc_stats(data)

    _save_jobs(data)
    print(f"Updated {job_id}.{field} = {value}")


def cmd_check(args: list[str]) -> None:
    """Check if a job is still running (via JSONL mtime, not tmux)."""
    if not args:
        print("Usage: jobs.py check <job-id>", file=sys.stderr)
        sys.exit(1)

    job_id = args[0]
    data = _load_jobs()
    job = data.get("jobs", {}).get(job_id)
    if not job:
        print(f"Error: Job {job_id} not found", file=sys.stderr)
        sys.exit(1)

    status = job.get("status", "unknown")
    updated = False

    if status == "running":
        # Try to discover JSONL if missing
        if not job.get("jsonl_path"):
            jsonl = _discover_jsonl(job_id, job.get("worktree"))
            if jsonl:
                job["jsonl_path"] = jsonl
                updated = True

        new_status = _check_job_running(job)
        if new_status != status:
            job["status"] = new_status
            if new_status == "completed":
                job["ended_at"] = _utcnow()
            _recalc_stats(data)
            updated = True

    if updated:
        _save_jobs(data)

    # Output JSON summary
    result = {
        "job_id": job_id,
        "status": job.get("status"),
        "worktree_exists": os.path.isdir(job.get("worktree", "")),
        "jsonl_path": job.get("jsonl_path"),
        "commits": job.get("commits", 0),
    }
    print(json.dumps(result, indent=2))


def cmd_sync(args: list[str]) -> None:
    """Sync status of all running jobs (replaces sync-all-status.sh)."""
    data = _load_jobs()
    updated = False

    for job_id, job in data.get("jobs", {}).items():
        if job.get("status") != "running":
            continue

        # Try to discover JSONL if missing
        if not job.get("jsonl_path"):
            jsonl = _discover_jsonl(job_id, job.get("worktree"))
            if jsonl:
                job["jsonl_path"] = jsonl
                updated = True

        new_status = _check_job_running(job)
        if new_status != "running":
            job["status"] = new_status
            if new_status == "completed" and not job.get("ended_at"):
                job["ended_at"] = _utcnow()
            updated = True
            print(f"  {job_id}: running -> {new_status}")

    if updated:
        _recalc_stats(data)
        _save_jobs(data)
        print("Sync complete — jobs.json updated")
    else:
        print("Sync complete — no changes")


def cmd_detect_jsonl(args: list[str]) -> None:
    """Detect and store JSONL path for a job (replaces detect-jsonl.sh)."""
    if not args:
        print("Usage: jobs.py detect-jsonl <job-id> [--wait]", file=sys.stderr)
        sys.exit(1)

    job_id = args[0]
    wait = "--wait" in args

    data = _load_jobs()
    job = data.get("jobs", {}).get(job_id)
    if not job:
        print(f"Error: Job {job_id} not found", file=sys.stderr)
        sys.exit(1)

    jsonl_path = None
    max_attempts = 10 if wait else 1

    for attempt in range(max_attempts):
        jsonl_path = _discover_jsonl(job_id, job.get("worktree"))
        if jsonl_path:
            break
        if wait and attempt < max_attempts - 1:
            time.sleep(3)

    if jsonl_path:
        job["jsonl_path"] = jsonl_path
        _save_jobs(data)
        print(json.dumps({"job_id": job_id, "jsonl_path": jsonl_path}, indent=2))
    else:
        print(json.dumps({"job_id": job_id, "jsonl_path": None}, indent=2))
        if wait:
            print("Warning: JSONL not found after waiting", file=sys.stderr)


def cmd_list(args: list[str]) -> None:
    """List jobs, optionally filtered by status."""
    status_filter = None
    if len(args) >= 2 and args[0] == "--status":
        status_filter = args[1]

    data = _load_jobs()
    jobs = data.get("jobs", {})

    if status_filter:
        jobs = {k: v for k, v in jobs.items() if v.get("status") == status_filter}

    if not jobs:
        print("No jobs found.")
        return

    # Group by status
    grouped: dict[str, list] = {}
    for job in jobs.values():
        s = job.get("status", "unknown")
        grouped.setdefault(s, []).append(job)

    order = ["running", "pending", "completed", "merged", "abandoned", "failed"]
    for status in order:
        if status not in grouped:
            continue
        print(f"\n{status.upper()} ({len(grouped[status])}):")
        for job in grouped[status]:
            print(f"  {job['id']}")
            print(f"    Task: {job.get('task', 'N/A')}")
            if job.get("created_at"):
                print(f"    Created: {job['created_at']}")
            if job.get("commits"):
                print(f"    Commits: {job['commits']}")

    # Print remaining statuses not in order
    for status, items in grouped.items():
        if status not in order:
            print(f"\n{status.upper()} ({len(items)}):")
            for job in items:
                print(f"  {job['id']}: {job.get('task', 'N/A')}")


# ── Main ───────────────────────────────────────────────────────────────

def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(1)

    cmd = sys.argv[1]
    rest = sys.argv[2:]

    commands = {
        "register": cmd_register,
        "update": cmd_update,
        "check": cmd_check,
        "sync": cmd_sync,
        "detect-jsonl": cmd_detect_jsonl,
        "list": cmd_list,
    }

    if cmd in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    if cmd not in commands:
        print(f"Error: Unknown command: {cmd}", file=sys.stderr)
        print(f"Available: {', '.join(commands.keys())}", file=sys.stderr)
        sys.exit(1)

    commands[cmd](rest)


if __name__ == "__main__":
    main()
