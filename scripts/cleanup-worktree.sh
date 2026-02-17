#!/bin/bash
# cleanup-worktree.sh - Remove a git worktree and optionally its branch
#
# Usage: ./cleanup-worktree.sh <job-id> [--delete-branch] [--force]
# Example: ./cleanup-worktree.sh worker-20260131-1430 --delete-branch
#
# Options:
#   --delete-branch  Also delete the autonomous branch
#   --force          Force delete even if branch is not merged
#
# Lineage safety:
#   Reads branch, worktree, and parent_id from jobs.json so child jobs
#   resolve to the correct (inherited) paths.
#
#   Before removing a worktree: checks if any other job shares it and is
#   still active (running/completed/pending). If so, skips removal.
#
#   Before deleting a branch: skips if the job has a parent_id (branch
#   belongs to the root lineage). Also skips if other active jobs share
#   the worktree.

set -e

source "$(dirname "$0")/lib.sh"

JOB_ID="$1"
DELETE_BRANCH=false
FORCE=false

# Parse arguments
shift || true
while [ $# -gt 0 ]; do
    case "$1" in
        --delete-branch)
            DELETE_BRANCH=true
            ;;
        --force)
            FORCE=true
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
    shift
done

if [ -z "$JOB_ID" ]; then
    echo "Error: Job ID required"
    echo "Usage: $0 <job-id> [--delete-branch] [--force]"
    exit 1
fi

REPO_ROOT="$CW_REPO_ROOT"
REPO_NAME="$(basename "$REPO_ROOT")"
PARENT_DIR="$(dirname "$REPO_ROOT")"
JOBS_FILE="$CW_JOBS_FILE"

# Read branch and worktree from jobs.json (supports child jobs with inherited paths)
BRANCH_NAME=""
WORKTREE_PATH=""
JOB_PARENT_ID=""
if [ -f "$JOBS_FILE" ]; then
    BRANCH_NAME=$(jq -r ".jobs[\"$JOB_ID\"].branch // \"\"" "$JOBS_FILE" 2>/dev/null)
    WORKTREE_PATH=$(jq -r ".jobs[\"$JOB_ID\"].worktree // \"\"" "$JOBS_FILE" 2>/dev/null)
    JOB_PARENT_ID=$(jq -r ".jobs[\"$JOB_ID\"].parent_id // \"\"" "$JOBS_FILE" 2>/dev/null)
    # Normalize "null" string to empty
    [ "$JOB_PARENT_ID" = "null" ] && JOB_PARENT_ID=""
fi
# Fall back to derived paths if not found in jobs.json
if [ -z "$BRANCH_NAME" ]; then
    BRANCH_NAME="autonomous/$JOB_ID"
fi
if [ -z "$WORKTREE_PATH" ]; then
    WORKTREE_PATH="$PARENT_DIR/${REPO_NAME}-${JOB_ID}"
fi

# Check if other jobs share this worktree and are still active
worktree_in_use() {
    if [ ! -f "$JOBS_FILE" ]; then
        echo "false"
        return
    fi
    local count
    count=$(jq -r "[.jobs[] | select(.worktree == \"$WORKTREE_PATH\" and .id != \"$JOB_ID\" and (.status == \"running\" or .status == \"completed\" or .status == \"pending\"))] | length" "$JOBS_FILE" 2>/dev/null)
    if [ "$count" -gt 0 ]; then
        echo "true"
    else
        echo "false"
    fi
}

# Remove worktree if it exists
if [ -d "$WORKTREE_PATH" ]; then
    if [ "$(worktree_in_use)" = "true" ]; then
        echo "Warning: Worktree at $WORKTREE_PATH is shared with other active jobs — skipping removal"
    else
        echo "Removing worktree at $WORKTREE_PATH"
        if [ "$FORCE" = true ]; then
            git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_PATH"
        else
            git -C "$REPO_ROOT" worktree remove "$WORKTREE_PATH"
        fi
        echo "Worktree removed"
    fi
else
    echo "Worktree not found at $WORKTREE_PATH (already removed?)"
fi

# Prune stale worktree references
git -C "$REPO_ROOT" worktree prune

# Delete branch if requested
if [ "$DELETE_BRANCH" = true ]; then
    # Skip branch deletion if this job has a parent (branch belongs to parent lineage)
    if [ -n "$JOB_PARENT_ID" ]; then
        echo "Skipping branch deletion — branch belongs to parent lineage ($JOB_PARENT_ID)"
    elif [ "$(worktree_in_use)" = "true" ]; then
        echo "Warning: Branch $BRANCH_NAME is shared with other active jobs — skipping deletion"
    elif git -C "$REPO_ROOT" show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
        echo "Deleting branch $BRANCH_NAME"
        if [ "$FORCE" = true ]; then
            git -C "$REPO_ROOT" branch -D "$BRANCH_NAME"
        else
            git -C "$REPO_ROOT" branch -d "$BRANCH_NAME" || {
                echo "Warning: Branch not fully merged. Use --force to delete anyway."
                exit 1
            }
        fi
        echo "Branch deleted"
    else
        echo "Branch $BRANCH_NAME not found (already deleted?)"
    fi
fi

echo "Cleanup complete for job $JOB_ID"
