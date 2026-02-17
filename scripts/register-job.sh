#!/bin/bash
# register-job.sh - Register a new autonomous job in jobs.json
#
# Usage: ./register-job.sh <job-id> <persona> <task-summary> <branch> <worktree> [prompt-file] [parent-id]
#
# Examples:
#   # Root job (new worktree)
#   ./register-job.sh worker-20260131-1430 worker "Process transcripts" \
#       autonomous/worker-20260131-1430 /path/to/worktree /tmp/prompt.txt
#
#   # Child job (reuses parent's worktree and branch)
#   ./register-job.sh worker-20260131-1500-cont1 worker "Fix tests" \
#       autonomous/worker-20260131-1430 /path/to/parent-worktree /tmp/prompt.txt \
#       worker-20260131-1430
#
# Arguments:
#   job-id       Unique job identifier
#   persona      Worker name (default: worker)
#   task-summary Short description for display
#   branch       Git branch name (for child jobs, use parent's branch)
#   worktree     Path to worktree (for child jobs, use parent's worktree)
#   prompt-file  Optional: file containing the full prompt (stored in jobs.json)
#   parent-id    Optional: ID of parent job (for continuation jobs)
#
# Lineage fields added to every job:
#   parent_id    null for root jobs, parent's ID for children
#   children     [] initially, populated when children are registered
#   generation   0 for root, parent.generation + 1 for children

set -e

source "$(dirname "$0")/lib.sh"

JOB_ID="$1"
PERSONA="$2"
TASK="$3"
BRANCH="$4"
WORKTREE="$5"
PROMPT_FILE="$6"
PARENT_ID="$7"

if [ -z "$JOB_ID" ] || [ -z "$PERSONA" ] || [ -z "$TASK" ]; then
    echo "Error: Missing required arguments"
    echo "Usage: $0 <job-id> <persona> <task-summary> <branch> <worktree> [prompt-file] [parent-id]"
    exit 1
fi

# Read prompt from file if provided
PROMPT=""
if [ -n "$PROMPT_FILE" ] && [ -f "$PROMPT_FILE" ]; then
    PROMPT=$(cat "$PROMPT_FILE")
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

# Check if job already exists
if jq -e ".jobs[\"$JOB_ID\"]" "$JOBS_FILE" > /dev/null 2>&1; then
    echo "Error: Job $JOB_ID already exists"
    exit 1
fi

# Handle parent lineage
GENERATION=0
if [ -n "$PARENT_ID" ]; then
    # Validate parent exists
    if ! jq -e ".jobs[\"$PARENT_ID\"]" "$JOBS_FILE" > /dev/null 2>&1; then
        echo "Error: Parent job $PARENT_ID not found"
        exit 1
    fi
    # Compute generation
    PARENT_GEN=$(jq -r ".jobs[\"$PARENT_ID\"].generation // 0" "$JOBS_FILE")
    GENERATION=$((PARENT_GEN + 1))
    # Append child ID to parent's children array
    jq ".jobs[\"$PARENT_ID\"].children = (.jobs[\"$PARENT_ID\"].children // []) + [\"$JOB_ID\"]" "$JOBS_FILE" > "${JOBS_FILE}.tmp"
    mv "${JOBS_FILE}.tmp" "$JOBS_FILE"
fi

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
TMUX_SESSION="$JOB_ID"

# Create the job entry
jq --arg id "$JOB_ID" \
   --arg persona "$PERSONA" \
   --arg task "$TASK" \
   --arg branch "$BRANCH" \
   --arg worktree "$WORKTREE" \
   --arg tmux "$TMUX_SESSION" \
   --arg created "$TIMESTAMP" \
   --arg prompt "$PROMPT" \
   --arg parent_id "$PARENT_ID" \
   --argjson generation "$GENERATION" \
   '.jobs[$id] = {
      "id": $id,
      "persona": $persona,
      "task": $task,
      "status": "pending",
      "branch": $branch,
      "worktree": $worktree,
      "tmux_session": $tmux,
      "created_at": $created,
      "started_at": null,
      "ended_at": null,
      "merged_at": null,
      "exit_code": null,
      "commits": 0,
      "files_changed": [],
      "prompt": $prompt,
      "parent_id": (if $parent_id == "" then null else $parent_id end),
      "children": [],
      "generation": $generation
    } | .statistics.total_jobs += 1' "$JOBS_FILE" > "${JOBS_FILE}.tmp"

mv "${JOBS_FILE}.tmp" "$JOBS_FILE"
echo "Registered job: $JOB_ID"
echo "Persona: $PERSONA"
echo "Task: $TASK"
if [ -n "$PARENT_ID" ]; then
    echo "Parent: $PARENT_ID (generation $GENERATION)"
fi
if [ -n "$PROMPT" ]; then
    echo "Prompt: stored ($(echo "$PROMPT" | wc -c | tr -d ' ') bytes)"
fi
