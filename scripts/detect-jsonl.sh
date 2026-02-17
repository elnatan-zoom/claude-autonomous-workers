#!/bin/bash
# detect-jsonl.sh - Find and store the JSONL file path for a job
#
# Usage: ./detect-jsonl.sh <job-id> [--wait]
#
# Finds the JSONL conversation log for an autonomous job and updates jobs.json.
# With --wait, waits up to 30 seconds for the file to appear.
#
# The JSONL path pattern is:
#   ~/.claude/projects/<mangled-worktree-path>/<session-uuid>.jsonl
#
# Lineage support:
#   Reads the worktree path from jobs.json rather than deriving it from the
#   job ID. This is necessary for child jobs whose worktree is inherited from
#   their parent. Uses `ls -t` (most recent first) so a child picks up its
#   own new JSONL session file, not an older parent's file.

set -e

source "$(dirname "$0")/lib.sh"

JOB_ID="$1"
WAIT_MODE=false

if [ "$2" = "--wait" ]; then
    WAIT_MODE=true
fi

if [ -z "$JOB_ID" ]; then
    echo "Usage: $0 <job-id> [--wait]"
    exit 1
fi

# Read worktree from jobs.json (supports child jobs whose worktree differs from ID)
JOBS_FILE="$CW_JOBS_FILE"
WORKTREE_PATH=""
if [ -f "$JOBS_FILE" ]; then
    WORKTREE_PATH=$(jq -r ".jobs[\"$JOB_ID\"].worktree // \"\"" "$JOBS_FILE" 2>/dev/null)
fi
# Fall back to derived path if not found in jobs.json
if [ -z "$WORKTREE_PATH" ]; then
    REPO_NAME="$(basename "$CW_REPO_ROOT")"
    PARENT_DIR="$(dirname "$CW_REPO_ROOT")"
    WORKTREE_PATH="$PARENT_DIR/${REPO_NAME}-${JOB_ID}"
fi
JSONL_DIR="$(derive_jsonl_dir "$WORKTREE_PATH")"

# Find the JSONL file (most recent first, so child picks up its own session)
find_jsonl() {
    ls -t "$JSONL_DIR"/*.jsonl 2>/dev/null | head -1
}

JSONL_FILE=$(find_jsonl)

# If wait mode, poll for up to 30 seconds
if [ -z "$JSONL_FILE" ] && [ "$WAIT_MODE" = true ]; then
    echo "Waiting for JSONL file to appear..."
    for i in $(seq 1 30); do
        sleep 1
        JSONL_FILE=$(find_jsonl)
        if [ -n "$JSONL_FILE" ]; then
            break
        fi
    done
fi

if [ -z "$JSONL_FILE" ]; then
    echo "Error: No JSONL file found in $JSONL_DIR"
    exit 1
fi

echo "Found: $JSONL_FILE"

# Update jobs.json with the JSONL path
"$CW_SCRIPTS_DIR/update-job.sh" "$JOB_ID" jsonl_path "$JSONL_FILE"

# Output for scripting
echo ""
echo "JSON_OUTPUT:"
echo "{\"job_id\": \"$JOB_ID\", \"jsonl_path\": \"$JSONL_FILE\"}"
