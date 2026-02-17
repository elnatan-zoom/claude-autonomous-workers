#!/bin/bash
# update-job.sh - Update job status in jobs.json
#
# Usage: ./update-job.sh <job-id> <field> <value>
# Example: ./update-job.sh worker-20260131-1430 status completed
#
# Supported fields:
#   String:  status, task, persona, branch, worktree, tmux_session, jsonl_path, parent_id
#   Date:    ended_at, merged_at, created_at, started_at
#   Integer: exit_code, commits, generation
#   Array:   files_changed, children

set -e

source "$(dirname "$0")/lib.sh"

JOB_ID="$1"
FIELD="$2"
VALUE="$3"

if [ -z "$JOB_ID" ] || [ -z "$FIELD" ] || [ -z "$VALUE" ]; then
    echo "Error: Missing required arguments"
    echo "Usage: $0 <job-id> <field> <value>"
    exit 1
fi

JOBS_FILE="$CW_JOBS_FILE"

if [ ! -f "$JOBS_FILE" ]; then
    echo "Error: Jobs file not found at $JOBS_FILE"
    exit 1
fi

# Check if jq is available
if ! command -v jq &> /dev/null; then
    echo "Error: jq is required but not installed"
    exit 1
fi

# Check if job exists
if ! jq -e ".jobs[\"$JOB_ID\"]" "$JOBS_FILE" > /dev/null 2>&1; then
    echo "Error: Job $JOB_ID not found"
    exit 1
fi

# Update the field based on type
case "$FIELD" in
    status|task|persona|branch|worktree|tmux_session|jsonl_path|parent_id)
        # String fields
        jq ".jobs[\"$JOB_ID\"].$FIELD = \"$VALUE\"" "$JOBS_FILE" > "${JOBS_FILE}.tmp"
        ;;
    ended_at|merged_at|created_at|started_at)
        # Date fields (strings)
        jq ".jobs[\"$JOB_ID\"].$FIELD = \"$VALUE\"" "$JOBS_FILE" > "${JOBS_FILE}.tmp"
        ;;
    exit_code|commits|generation)
        # Integer fields
        jq ".jobs[\"$JOB_ID\"].$FIELD = $VALUE" "$JOBS_FILE" > "${JOBS_FILE}.tmp"
        ;;
    files_changed|children)
        # Array field - expect JSON array
        jq ".jobs[\"$JOB_ID\"].$FIELD = $VALUE" "$JOBS_FILE" > "${JOBS_FILE}.tmp"
        ;;
    *)
        echo "Error: Unknown field: $FIELD"
        echo "Supported: status, ended_at, exit_code, commits, files_changed, etc."
        exit 1
        ;;
esac

mv "${JOBS_FILE}.tmp" "$JOBS_FILE"
echo "Updated $JOB_ID.$FIELD = $VALUE"

# If status was updated, recalculate statistics
if [ "$FIELD" = "status" ]; then
    TOTAL=$(jq '.jobs | length' "$JOBS_FILE")
    MERGED=$(jq '[.jobs[] | select(.status == "merged")] | length' "$JOBS_FILE")
    ABANDONED=$(jq '[.jobs[] | select(.status == "abandoned")] | length' "$JOBS_FILE")
    FAILED=$(jq '[.jobs[] | select(.status == "failed")] | length' "$JOBS_FILE")

    jq ".statistics.total_jobs = $TOTAL | .statistics.successful_merges = $MERGED | .statistics.abandoned = $ABANDONED | .statistics.failed = $FAILED" "$JOBS_FILE" > "${JOBS_FILE}.tmp"
    mv "${JOBS_FILE}.tmp" "$JOBS_FILE"
fi
