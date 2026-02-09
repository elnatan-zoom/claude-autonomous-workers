#!/bin/bash
# launch-session.sh - Launch a tmux session for autonomous Claude Code
#
# Usage: ./launch-session.sh <job-id> <worktree-path> "<prompt>" [max-turns]
# Example: ./launch-session.sh worker-20260131-1430 /path/to/worktree "Process transcripts"
#
# Creates a detached tmux session running Claude Code with the given prompt.
# Output is logged to /tmp/autonomous-<job-id>.log

set -e

JOB_ID="$1"
WORKTREE_PATH="$2"
PROMPT="$3"
MAX_TURNS="${4:-300}"

if [ -z "$JOB_ID" ] || [ -z "$WORKTREE_PATH" ] || [ -z "$PROMPT" ]; then
    echo "Error: Missing required arguments"
    echo "Usage: $0 <job-id> <worktree-path> \"<prompt>\" [max-turns]"
    exit 1
fi

if [ ! -d "$WORKTREE_PATH" ]; then
    echo "Error: Worktree path does not exist: $WORKTREE_PATH"
    exit 1
fi

SESSION_NAME="$JOB_ID"
LOG_FILE="/tmp/autonomous-${JOB_ID}.log"

# Check if session already exists
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    echo "Error: tmux session '$SESSION_NAME' already exists"
    exit 1
fi

# Create the command to run
# Note: We use a heredoc-style approach to handle complex prompts
# --strict-mcp-config with no config disables MCP servers for faster startup
CLAUDE_CMD="cd '$WORKTREE_PATH' && claude -p --dangerously-skip-permissions --verbose --max-turns $MAX_TURNS --strict-mcp-config"

# Write prompt to a temp file to avoid shell escaping issues
PROMPT_FILE="/tmp/autonomous-${JOB_ID}-prompt.txt"
echo "$PROMPT" > "$PROMPT_FILE"

# Build the full command
FULL_CMD="$CLAUDE_CMD \"\$(cat '$PROMPT_FILE')\" 2>&1 | tee '$LOG_FILE'; echo ''; echo 'EXIT_CODE:'\$?; echo 'Session ended at '\$(date)"

echo "Launching tmux session: $SESSION_NAME"
echo "Worktree: $WORKTREE_PATH"
echo "Log file: $LOG_FILE"
echo "Max turns: $MAX_TURNS"

# Launch detached tmux session
tmux new-session -d -s "$SESSION_NAME" "$FULL_CMD"

# Verify session started
sleep 1
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    echo "Success: tmux session '$SESSION_NAME' started"
    echo ""
    echo "Commands:"
    echo "  Attach:  tmux attach -t $SESSION_NAME"
    echo "  Detach:  Ctrl+B, D"
    echo "  Monitor: tail -f $LOG_FILE"
    echo ""
    echo "JSON_OUTPUT:"
    echo "{\"session\": \"$SESSION_NAME\", \"log_file\": \"$LOG_FILE\", \"status\": \"running\"}"
else
    echo "Error: Failed to start tmux session"
    exit 1
fi
