#!/usr/bin/env python3
"""One-line installer for autonomous workers on any platform.

Usage:
    python .autonomous-workers/install.py

No pip install, no jq, no tmux, no external dependencies.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AW_DIR = Path(__file__).resolve().parent
REPO_ROOT = AW_DIR.parent
DATA_DIR = AW_DIR / "data"
JOBS_FILE = DATA_DIR / "jobs.json"
SCRIPTS_DIR = AW_DIR / "scripts"

PASS = "[OK]"
FAIL = "[FAIL]"


def check_python() -> bool:
    v = sys.version_info
    ok = v >= (3, 11)
    tag = PASS if ok else FAIL
    print(f"  {tag} Python {v.major}.{v.minor}.{v.micro} {'(3.11+ required)' if not ok else ''}")
    return ok


def check_git() -> bool:
    if not shutil.which("git"):
        print(f"  {FAIL} git not found on PATH")
        return False
    result = subprocess.run(["git", "--version"], capture_output=True, text=True)
    print(f"  {PASS} {result.stdout.strip()}")
    return True


def check_claude() -> bool:
    if shutil.which("claude"):
        print(f"  {PASS} claude CLI found")
        return True
    print(f"  [WARN] claude CLI not found (needed for launching workers)")
    return True  # non-fatal


def ensure_data_dir() -> bool:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not JOBS_FILE.exists():
        initial = {
            "version": 1,
            "jobs": {},
            "statistics": {"total_jobs": 0, "successful_merges": 0, "abandoned": 0, "failed": 0},
        }
        with open(JOBS_FILE, "w", encoding="utf-8") as f:
            json.dump(initial, f, indent=2)
            f.write("\n")
        print(f"  {PASS} Created {JOBS_FILE.relative_to(REPO_ROOT)}")
    else:
        print(f"  {PASS} {JOBS_FILE.relative_to(REPO_ROOT)} exists")
    return True


def make_scripts_executable() -> bool:
    if sys.platform == "win32":
        print(f"  {PASS} Windows — chmod not needed")
        return True
    count = 0
    for sh in SCRIPTS_DIR.glob("*.sh"):
        os.chmod(sh, 0o755)
        count += 1
    print(f"  {PASS} Made {count} scripts executable")
    return True


def self_test() -> bool:
    result = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "jobs.py"), "list"],
        capture_output=True, text=True, cwd=str(REPO_ROOT),
    )
    if result.returncode == 0:
        print(f"  {PASS} jobs.py list — works")
        return True
    print(f"  {FAIL} jobs.py list failed: {result.stderr.strip()}")
    return False


def main() -> None:
    print("Autonomous Workers — Setup\n")
    print(f"Repo root: {REPO_ROOT}\n")

    print("Checking prerequisites:")
    ok = True
    ok = check_python() and ok
    ok = check_git() and ok
    check_claude()

    print("\nSetting up:")
    ok = ensure_data_dir() and ok
    ok = make_scripts_executable() and ok
    ok = self_test() and ok

    print()
    if ok:
        print("Setup complete! Usage:")
        print("  /autonomous-start \"your task description\"")
        print("  /autonomous-status")
        print("  /autonomous-review <job-id>")
        print("  /autonomous-merge <job-id>")
    else:
        print("Setup had errors — check output above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
