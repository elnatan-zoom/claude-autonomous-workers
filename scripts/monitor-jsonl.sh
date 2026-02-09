#!/bin/bash
# Monitor JSONL output from autonomous worker in real-time
# Usage: ./monitor-jsonl.sh <job-id> [--follow]

set -e

source "$(dirname "$0")/lib.sh"

JOB_ID="${1:-}"
FOLLOW="${2:-}"

if [[ -z "$JOB_ID" ]]; then
    echo "Usage: $0 <job-id> [--follow]"
    echo ""
    echo "Options:"
    echo "  --follow, -f    Continuously follow new output (like tail -f)"
    echo ""
    echo "Examples:"
    echo "  $0 worker-20260201-2139           # Show recent activity"
    echo "  $0 worker-20260201-2139 --follow  # Live follow mode"
    exit 1
fi

# Get JSONL path from jobs.json
JOBS_FILE="$CW_JOBS_FILE"
JSONL_PATH=$(jq -r ".jobs[\"$JOB_ID\"].jsonl_path // empty" "$JOBS_FILE" 2>/dev/null)

if [[ -z "$JSONL_PATH" || ! -f "$JSONL_PATH" ]]; then
    echo "Error: JSONL file not found for job $JOB_ID"
    echo "Path checked: $JSONL_PATH"
    exit 1
fi

# Colors
CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
DIM='\033[2m'
BOLD='\033[1m'
NC='\033[0m' # No Color

format_jsonl() {
    jq -r --unbuffered '
        # Only process messages with content
        select(.message.content) |
        .message.content[] |

        # Format based on content type
        if .type == "text" then
            "TEXT: " + (.text | gsub("\n"; " ") | .[0:200])
        elif .type == "tool_use" then
            "TOOL: " + .name + " → " + (.input | tostring | gsub("\n"; " ") | .[0:120]) + "..."
        elif .type == "tool_result" then
            "RESULT: " + (if .content then (.content | tostring | gsub("\n"; " ") | .[0:100]) + "..." else "(empty)" end)
        else
            empty
        end
    ' 2>/dev/null | while IFS= read -r line; do
        timestamp=$(date +"%H:%M:%S")

        if [[ "$line" == TEXT:* ]]; then
            echo -e "${DIM}[$timestamp]${NC} ${GREEN}${line}${NC}"
        elif [[ "$line" == TOOL:* ]]; then
            echo -e "${DIM}[$timestamp]${NC} ${CYAN}${line}${NC}"
        elif [[ "$line" == RESULT:* ]]; then
            echo -e "${DIM}[$timestamp]${NC} ${DIM}${line}${NC}"
        else
            echo -e "${DIM}[$timestamp]${NC} $line"
        fi
    done
}

echo -e "${BOLD}Monitoring: ${BLUE}$JOB_ID${NC}"
echo -e "${DIM}JSONL: $JSONL_PATH${NC}"
echo -e "${DIM}Size: $(ls -lh "$JSONL_PATH" | awk '{print $5}')${NC}"
echo ""

if [[ "$FOLLOW" == "--follow" || "$FOLLOW" == "-f" ]]; then
    echo -e "${YELLOW}Live mode - Ctrl+C to exit${NC}"
    echo "---"
    # Use tail -f with fswatch fallback for macOS
    tail -f "$JSONL_PATH" 2>/dev/null | format_jsonl
else
    echo -e "${DIM}Showing last 30 entries (use --follow for live mode)${NC}"
    echo "---"
    tail -100 "$JSONL_PATH" | format_jsonl | tail -30
fi
