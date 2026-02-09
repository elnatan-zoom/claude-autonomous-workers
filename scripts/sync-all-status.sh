#!/bin/bash
# sync-all-status.sh - Sync status for all jobs marked as "running"
#
# Usage: ./sync-all-status.sh
#
# Checks each job marked as "running" in jobs.json and updates
# the status if the tmux session has ended.

source "$(dirname "$0")/lib.sh"

JOBS_FILE="$CW_JOBS_FILE"
CHECK_SCRIPT="$CW_SCRIPTS_DIR/check-session.sh"

if [ ! -f "$JOBS_FILE" ]; then
    echo "No jobs.json found"
    exit 0
fi

# Get all job IDs with status "running"
RUNNING_JOBS=$(jq -r '.jobs | to_entries[] | select(.value.status == "running") | .key' "$JOBS_FILE" 2>/dev/null)

if [ -z "$RUNNING_JOBS" ]; then
    echo "No running jobs to sync"
    exit 0
fi

SYNCED=0
for JOB_ID in $RUNNING_JOBS; do
    # check-session.sh now auto-updates if status changed
    RESULT=$("$CHECK_SCRIPT" "$JOB_ID" 2>/dev/null)
    NEW_STATUS=$(echo "$RESULT" | jq -r '.status' 2>/dev/null)

    if [ "$NEW_STATUS" != "running" ]; then
        echo "Updated $JOB_ID: running -> $NEW_STATUS"
        SYNCED=$((SYNCED + 1))
    fi
done

if [ "$SYNCED" -eq 0 ]; then
    echo "All running jobs still active"
else
    echo "Synced $SYNCED job(s)"
fi
