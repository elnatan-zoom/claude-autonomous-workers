#!/bin/bash
# uninstall.sh - Remove claude-autonomous-workers from a target repo
#
# Usage:
#   ./uninstall.sh                   # Uninstall from current directory
#   ./uninstall.sh /path/to/repo     # Uninstall from specific repo
#
# What it does:
#   1. Removes .autonomous-workers/ directory
#   2. Removes autonomous-*.md from .claude/commands/
#   3. Leaves CLAUDE.md section (manual removal recommended)

set -e

TARGET_DIR="${1:-.}"
TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"

CW_DIR="$TARGET_DIR/.autonomous-workers"

if [ ! -d "$CW_DIR" ]; then
    echo "Error: No .autonomous-workers/ found in $TARGET_DIR"
    echo "Nothing to uninstall."
    exit 1
fi

echo "Uninstalling claude-autonomous-workers from $TARGET_DIR"
echo ""

# Check for running jobs
if [ -f "$CW_DIR/data/jobs.json" ]; then
    RUNNING=$(jq -r '[.jobs[] | select(.status == "running")] | length' "$CW_DIR/data/jobs.json" 2>/dev/null || echo "0")
    if [ "$RUNNING" -gt 0 ]; then
        echo "WARNING: $RUNNING job(s) are still running!"
        echo "Consider using /autonomous-abandon to clean them up first."
        read -p "Continue anyway? (y/N): " confirm
        if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
            echo "Aborted."
            exit 0
        fi
    fi
fi

# 1. Remove .autonomous-workers/
echo "Removing .autonomous-workers/..."
rm -rf "$CW_DIR"

# 2. Remove slash commands
echo "Removing slash commands..."
rm -f "$TARGET_DIR/.claude/commands/autonomous-start.md"
rm -f "$TARGET_DIR/.claude/commands/autonomous-status.md"
rm -f "$TARGET_DIR/.claude/commands/autonomous-review.md"
rm -f "$TARGET_DIR/.claude/commands/autonomous-merge.md"
rm -f "$TARGET_DIR/.claude/commands/autonomous-abandon.md"

# 3. Note about CLAUDE.md
echo ""
echo "Uninstall complete!"
echo ""
echo "NOTE: The 'Autonomous Workers' section in CLAUDE.md was NOT removed."
echo "To remove it manually, delete the '### Autonomous Workers' section from:"
echo "  $TARGET_DIR/CLAUDE.md"
