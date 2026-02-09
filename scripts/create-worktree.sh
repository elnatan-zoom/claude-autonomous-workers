#!/bin/bash
# create-worktree.sh - Create a git worktree for autonomous worker
#
# Usage: ./create-worktree.sh <job-id>
# Example: ./create-worktree.sh worker-20260131-1430
#
# Creates:
#   - Branch: autonomous/<job-id>
#   - Worktree: ../<repo-name>-<job-id>

set -e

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

BRANCH_NAME="autonomous/$JOB_ID"
WORKTREE_PATH="$PARENT_DIR/${REPO_NAME}-${JOB_ID}"

# Check if worktree already exists
if [ -d "$WORKTREE_PATH" ]; then
    echo "Error: Worktree already exists at $WORKTREE_PATH"
    exit 1
fi

# Check if branch already exists
if git -C "$REPO_ROOT" show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
    echo "Error: Branch $BRANCH_NAME already exists"
    exit 1
fi

# Create the worktree with a new branch
echo "Creating worktree at $WORKTREE_PATH"
echo "Creating branch $BRANCH_NAME"

git -C "$REPO_ROOT" worktree add "$WORKTREE_PATH" -b "$BRANCH_NAME"

# Verify creation
if [ -d "$WORKTREE_PATH" ]; then
    echo "Success: Worktree created"
    echo "  Path: $WORKTREE_PATH"
    echo "  Branch: $BRANCH_NAME"

    # Output JSON for parsing
    echo ""
    echo "JSON_OUTPUT:"
    echo "{\"worktree\": \"$WORKTREE_PATH\", \"branch\": \"$BRANCH_NAME\", \"job_id\": \"$JOB_ID\"}"
else
    echo "Error: Failed to create worktree"
    exit 1
fi
