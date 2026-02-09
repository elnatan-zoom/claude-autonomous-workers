#!/bin/bash
# monitor-session.sh - Monitor or attach to an autonomous worker session
#
# Usage: ./monitor-session.sh <job-id> [--attach]
#
# By default, shows session status and recent log output.
# With --attach, opens the tmux session interactively (Ctrl+B, D to detach).
#
# IMPORTANT: claude -p mode buffers ALL output until completion.
# The log file will be empty while the job is running.
# Use --attach to see live progress in the tmux session.

set -e

JOB_ID="$1"
ATTACH=false

if [ "$2" = "--attach" ]; then
    ATTACH=true
fi

if [ -z "$JOB_ID" ]; then
    echo "Error: Job ID required"
    echo "Usage: $0 <job-id> [--attach]"
    echo ""
    echo "Options:"
    echo "  --attach  Attach to tmux session interactively"
    echo "            (Press Ctrl+B, D to detach without killing)"
    exit 1
fi

SESSION_NAME="$JOB_ID"
LOG_FILE="/tmp/autonomous-${JOB_ID}.log"

# Check if session exists
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    SESSION_STATUS="running"
else
    SESSION_STATUS="ended"
fi

echo "=== Autonomous Worker Monitor ==="
echo "Job ID: $JOB_ID"
echo "Session: $SESSION_STATUS"
echo "Log file: $LOG_FILE"
echo ""

if [ "$ATTACH" = true ]; then
    if [ "$SESSION_STATUS" = "running" ]; then
        echo "Attaching to tmux session..."
        echo ">>> Press Ctrl+B, then D to detach without killing <<<"
        echo ""
        sleep 1
        tmux attach -t "$SESSION_NAME"
    else
        echo "Error: Session has ended, cannot attach"
        echo ""
        echo "Log file contents:"
        echo "=================="
        if [ -f "$LOG_FILE" ]; then
            cat "$LOG_FILE"
        else
            echo "(log file not found)"
        fi
        exit 1
    fi
else
    # Show status without attaching
    if [ "$SESSION_STATUS" = "running" ]; then
        echo "Status: RUNNING"
        echo ""
        echo "To see live progress, use:"
        echo "  .autonomous-workers/scripts/monitor-session.sh $JOB_ID --attach"
        echo ""
        echo "NOTE: Log file is empty while running (claude -p buffers output)"

        # Show process info
        echo ""
        echo "Process info:"
        ps aux | grep -E "claude.*$JOB_ID|tmux.*$JOB_ID" | grep -v grep || echo "  (no processes found)"

        # Capture pane content (last 20 lines of what's visible in tmux)
        echo ""
        echo "Current tmux pane content (last 20 lines):"
        echo "==========================================="
        tmux capture-pane -t "$SESSION_NAME" -p | tail -20
    else
        echo "Status: ENDED"
        echo ""
        if [ -f "$LOG_FILE" ]; then
            LOG_SIZE=$(wc -c < "$LOG_FILE" | tr -d ' ')
            echo "Log file size: $LOG_SIZE bytes"
            echo ""
            echo "Log contents:"
            echo "============="
            cat "$LOG_FILE"
        else
            echo "(log file not found)"
        fi
    fi
fi
