#!/bin/bash
# lib.sh - Shared functions and variables for claude-autonomous-workers
#
# Source this file at the top of every script:
#   source "$(dirname "$0")/lib.sh"
#
# Provides:
#   CW_SCRIPTS_DIR  - Absolute path to the scripts/ directory
#   CW_DIR          - Absolute path to .autonomous-workers/ (parent of scripts/)
#   CW_REPO_ROOT    - Absolute path to the repo root (parent of .autonomous-workers/)
#   CW_JOBS_FILE    - Absolute path to data/jobs.json
#   CW_DATA_DIR     - Absolute path to data/
#   derive_jsonl_dir - Convert repo path to Claude's JSONL directory name

# Resolve paths
CW_SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CW_DIR="$(cd "$CW_SCRIPTS_DIR/.." && pwd)"
CW_REPO_ROOT="$(cd "$CW_DIR/.." && pwd)"
CW_DATA_DIR="$CW_DIR/data"
CW_JOBS_FILE="$CW_DATA_DIR/jobs.json"

# derive_jsonl_dir - Compute Claude's JSONL project directory for a given path
#
# Claude Code stores conversation logs in:
#   ~/.claude/projects/<mangled-path>/<session-uuid>.jsonl
#
# The mangled path replaces "/" with "-" in the absolute path.
# Example: /Users/alice/myrepo -> -Users-alice-myrepo
#
# Usage: derive_jsonl_dir "/path/to/repo"
# Returns: The expected directory under ~/.claude/projects/
derive_jsonl_dir() {
    local repo_path="$1"
    # Replace all "/" with "-"
    local mangled="${repo_path//\//-}"
    echo "$HOME/.claude/projects/$mangled"
}
