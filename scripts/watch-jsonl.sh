#!/bin/bash
# watch-jsonl.sh - Monitor autonomous worker progress via JSONL file
#
# Usage: ./watch-jsonl.sh <job-id>
#
# This provides real-time visibility into what the worker is doing,
# even though claude -p mode buffers stdout.

set -e

source "$(dirname "$0")/lib.sh"

JOB_ID="$1"

if [ -z "$JOB_ID" ]; then
    echo "Usage: $0 <job-id>"
    echo "Example: $0 worker-20260201-0043"
    exit 1
fi

# Construct the JSONL directory path using derive_jsonl_dir
REPO_NAME="$(basename "$CW_REPO_ROOT")"
PARENT_DIR="$(dirname "$CW_REPO_ROOT")"
WORKTREE_PATH="$PARENT_DIR/${REPO_NAME}-${JOB_ID}"
JSONL_DIR="$(derive_jsonl_dir "$WORKTREE_PATH")"

echo "=== Autonomous Worker Monitor (JSONL) ==="
echo "Job ID: $JOB_ID"
echo "Looking in: $JSONL_DIR"
echo ""

# Wait for JSONL file to appear
echo "Waiting for session to start..."
for i in $(seq 1 30); do
    JSONL_FILE=$(ls "$JSONL_DIR"/*.jsonl 2>/dev/null | head -1)
    if [ -n "$JSONL_FILE" ]; then
        break
    fi
    sleep 1
done

if [ -z "$JSONL_FILE" ]; then
    echo "Error: No JSONL file found after 30 seconds"
    exit 1
fi

echo "Found: $JSONL_FILE"
echo ""
echo "=== Live Progress (Ctrl+C to stop) ==="
echo ""

# Use Python to parse and display JSONL entries as they arrive
tail -f "$JSONL_FILE" 2>/dev/null | python3 -u << 'PYTHON'
import sys
import json

seen_lines = 0
for line in sys.stdin:
    try:
        obj = json.loads(line.strip())
        msg_type = obj.get('type', '')
        timestamp = obj.get('timestamp', '')[:19]
        msg = obj.get('message', {})

        if msg_type == 'assistant':
            content = msg.get('content', [])
            for item in content:
                if item.get('type') == 'tool_use':
                    name = item.get('name', '?')
                    inp = item.get('input', {})

                    # Format based on tool
                    if name == 'Grep':
                        detail = f"pattern='{inp.get('pattern', '?')}'"
                    elif name == 'Read':
                        path = inp.get('file_path', '?')
                        if len(path) > 60:
                            path = '...' + path[-57:]
                        detail = path
                    elif name == 'Write':
                        path = inp.get('file_path', '?')
                        if len(path) > 60:
                            path = '...' + path[-57:]
                        detail = path
                    elif name == 'Bash':
                        cmd = inp.get('command', '?')[:50]
                        detail = cmd
                    elif name == 'Glob':
                        detail = inp.get('pattern', '?')
                    else:
                        detail = str(inp)[:50]

                    print(f"[{timestamp}] tool: {name}: {detail}", flush=True)

                elif item.get('type') == 'text':
                    text = item.get('text', '').strip()
                    if text and len(text) > 10:
                        # Truncate long text
                        if len(text) > 100:
                            text = text[:97] + '...'
                        print(f"[{timestamp}] text: {text}", flush=True)

            # Check for completion
            stop = msg.get('stop_reason')
            if stop == 'end_turn':
                print(f"[{timestamp}] done: Session completed (end_turn)", flush=True)

    except json.JSONDecodeError:
        pass
    except Exception as e:
        pass
PYTHON
