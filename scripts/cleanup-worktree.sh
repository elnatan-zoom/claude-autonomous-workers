#!/bin/bash
# cleanup-worktree.sh - Remove a git worktree and optionally its branch
#
# Usage: ./cleanup-worktree.sh <job-id> [--delete-branch] [--force]
# Example: ./cleanup-worktree.sh worker-20260131-1430 --delete-branch
#
# Options:
#   --delete-branch  Also delete the autonomous branch
#   --force          Force delete even if branch is not merged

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

BRANCH_NAME="autonomous/$JOB_ID"
WORKTREE_PATH="$PARENT_DIR/${REPO_NAME}-${JOB_ID}"

# Remove worktree if it exists
if [ -d "$WORKTREE_PATH" ]; then
    echo "Removing worktree at $WORKTREE_PATH"
    if [ "$FORCE" = true ]; then
        git -C "$REPO_ROOT" worktree remove --force "$WORKTREE_PATH"
    else
        git -C "$REPO_ROOT" worktree remove "$WORKTREE_PATH"
    fi
    echo "Worktree removed"
else
    echo "Worktree not found at $WORKTREE_PATH (already removed?)"
fi

# Prune stale worktree references
git -C "$REPO_ROOT" worktree prune

# Delete branch if requested
if [ "$DELETE_BRANCH" = true ]; then
    if git -C "$REPO_ROOT" show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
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
