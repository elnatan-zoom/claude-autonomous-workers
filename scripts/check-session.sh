#!/bin/bash
# check-session.sh - Check status of an autonomous worker session
#
# Usage: ./check-session.sh <job-id>
# Example: ./check-session.sh worker-20260131-1430
#
# Returns JSON with session status, commit count, and other info.
# Auto-updates jobs.json when a running job's tmux session has ended.
#
# Lineage support:
#   Reads branch and worktree from jobs.json rather than deriving them
#   from the job ID. This is necessary for child jobs whose branch and
#   worktree are inherited from their parent. Falls back to derivation
#   if the job is not found in jobs.json.

source "$(dirname "$0")/lib.sh"

JOB_ID="$1"

if [ -z "$JOB_ID" ]; then
    echo "Error: Job ID required"
    echo "Usage: $0 <job-id>"
    exit 1
fi

REPO_ROOT="$CW_REPO_ROOT"
REPO_NAME="$(basename "$REPO_ROOT")"
PARENT_DIR="$(dirname "$REPO_ROOT")"

SESSION_NAME="$JOB_ID"
LOG_FILE="/tmp/autonomous-${JOB_ID}.log"

# Read branch and worktree from jobs.json (supports child jobs with inherited paths)
JOBS_FILE="$CW_JOBS_FILE"
BRANCH_NAME=""
WORKTREE_PATH=""
if [ -f "$JOBS_FILE" ]; then
    BRANCH_NAME=$(jq -r ".jobs[\"$JOB_ID\"].branch // \"\"" "$JOBS_FILE" 2>/dev/null)
    WORKTREE_PATH=$(jq -r ".jobs[\"$JOB_ID\"].worktree // \"\"" "$JOBS_FILE" 2>/dev/null)
fi
# Fall back to derived paths if not found in jobs.json
if [ -z "$BRANCH_NAME" ]; then
    BRANCH_NAME="autonomous/$JOB_ID"
fi
if [ -z "$WORKTREE_PATH" ]; then
    WORKTREE_PATH="$PARENT_DIR/${REPO_NAME}-${JOB_ID}"
fi

# Check tmux session status
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    TMUX_STATUS="running"
else
    TMUX_STATUS="ended"
fi

# Check if worktree exists
if [ -d "$WORKTREE_PATH" ]; then
    WORKTREE_EXISTS="true"
else
    WORKTREE_EXISTS="false"
fi

# Check if branch exists and count commits
if git -C "$REPO_ROOT" show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
    BRANCH_EXISTS="true"
    # Count commits ahead of main
    COMMIT_COUNT=$(git -C "$REPO_ROOT" rev-list --count main.."$BRANCH_NAME" 2>/dev/null || echo "0")
    # Get list of changed files
    CHANGED_FILES=$(git -C "$REPO_ROOT" diff --name-only main.."$BRANCH_NAME" 2>/dev/null | wc -l | tr -d ' ')
else
    BRANCH_EXISTS="false"
    COMMIT_COUNT="0"
    CHANGED_FILES="0"
fi

# Check log file
if [ -f "$LOG_FILE" ]; then
    LOG_EXISTS="true"
    LOG_SIZE=$(stat -f%z "$LOG_FILE" 2>/dev/null || stat -c%s "$LOG_FILE" 2>/dev/null || echo "0")
    # Check for exit code in log
    EXIT_CODE=$(grep -o 'EXIT_CODE:[0-9]*' "$LOG_FILE" 2>/dev/null | tail -1 | cut -d: -f2 || echo "")
else
    LOG_EXISTS="false"
    LOG_SIZE="0"
    EXIT_CODE=""
fi

# Determine overall status
if [ "$TMUX_STATUS" = "running" ]; then
    STATUS="running"
elif [ -n "$EXIT_CODE" ]; then
    if [ "$EXIT_CODE" = "0" ]; then
        STATUS="completed"
    else
        STATUS="failed"
    fi
elif [ "$TMUX_STATUS" = "ended" ] && [ "$COMMIT_COUNT" -gt 0 ]; then
    # Session ended with commits - likely completed successfully
    STATUS="completed"
elif [ "$TMUX_STATUS" = "ended" ]; then
    # Session ended but no commits - check if it was running
    STATUS="completed"
else
    STATUS="unknown"
fi

# Auto-update jobs.json (JOBS_FILE already set above)
if [ -f "$JOBS_FILE" ]; then
    STORED_STATUS=$(jq -r ".jobs[\"$JOB_ID\"].status // \"\"" "$JOBS_FILE" 2>/dev/null)
    STORED_COMMITS=$(jq -r ".jobs[\"$JOB_ID\"].commits // 0" "$JOBS_FILE" 2>/dev/null)
    UPDATE_SCRIPT="$CW_SCRIPTS_DIR/update-job.sh"

    if [ -x "$UPDATE_SCRIPT" ]; then
        # Always update commits if they changed (worker may have set status but forgot commits)
        if [ "$COMMIT_COUNT" != "$STORED_COMMITS" ] && [ "$COMMIT_COUNT" -gt 0 ]; then
            "$UPDATE_SCRIPT" "$JOB_ID" commits "$COMMIT_COUNT" >/dev/null 2>&1
        fi

        # Update files_changed if commits exist but files_changed is empty
        STORED_FILES_COUNT=$(jq -r ".jobs[\"$JOB_ID\"].files_changed | length // 0" "$JOBS_FILE" 2>/dev/null)
        if [ "$COMMIT_COUNT" -gt 0 ] && [ "$STORED_FILES_COUNT" = "0" ]; then
            FILES_JSON=$(git -C "$REPO_ROOT" diff --name-only main.."$BRANCH_NAME" 2>/dev/null | jq -R . | jq -s .)
            if [ -n "$FILES_JSON" ] && [ "$FILES_JSON" != "[]" ]; then
                "$UPDATE_SCRIPT" "$JOB_ID" files_changed "$FILES_JSON" >/dev/null 2>&1
            fi
        fi

        # Update status and timestamps if status changed from "running"
        if [ "$STORED_STATUS" = "running" ] && [ "$STATUS" != "running" ]; then
            "$UPDATE_SCRIPT" "$JOB_ID" status "$STATUS" >/dev/null 2>&1
            "$UPDATE_SCRIPT" "$JOB_ID" ended_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >/dev/null 2>&1
            if [ -n "$EXIT_CODE" ]; then
                "$UPDATE_SCRIPT" "$JOB_ID" exit_code "$EXIT_CODE" >/dev/null 2>&1
            fi
        fi
    fi
fi

# Output JSON
cat << EOF
{
  "job_id": "$JOB_ID",
  "status": "$STATUS",
  "tmux_session": "$TMUX_STATUS",
  "worktree_exists": $WORKTREE_EXISTS,
  "worktree_path": "$WORKTREE_PATH",
  "branch_exists": $BRANCH_EXISTS,
  "branch_name": "$BRANCH_NAME",
  "commit_count": $COMMIT_COUNT,
  "changed_files": $CHANGED_FILES,
  "log_file": "$LOG_FILE",
  "log_exists": $LOG_EXISTS,
  "log_size_bytes": $LOG_SIZE,
  "exit_code": ${EXIT_CODE:-null}
}
EOF
