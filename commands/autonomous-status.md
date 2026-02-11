# /autonomous-status

Check the status of all autonomous workers.

## Usage

```
/autonomous-status
/autonomous-status worker-20260131-1430
```

## Description

Shows the current state of autonomous workers:
- Running jobs (JSONL recently modified)
- Completed jobs (ready for review)
- Failed jobs (with error info)

## Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `job-id` | No | Specific job to check (shows all if omitted) |

## Output Format

```
Autonomous Workers Status
=========================

RUNNING (1):
  worker-20260131-1430
    Task: Refactor authentication module
    Started: 2026-01-31 14:30 (15 min ago)
    Commits: 3
    Files changed: 7

COMPLETED (2):
  worker-20260131-1200
    Task: Email triage for this week
    Duration: 8 min
    Commits: 5
    Files changed: 12
    Ready for review

FAILED (0):
  (none)

Commands:
  /autonomous-review <job-id>   Review changes
  /autonomous-merge <job-id>    Merge to main
  /autonomous-abandon <job-id>  Discard changes
```

## Implementation Steps

### Step 1: Sync All Running Jobs (CRITICAL - DO THIS FIRST)
**Before reading or displaying anything**, sync status for all running jobs:
```bash
python .autonomous-workers/scripts/jobs.py sync
```
This detects completed sessions (via JSONL mtime) and auto-updates `jobs.json`.

### Step 2: Read Jobs Registry
Read `.autonomous-workers/data/jobs.json` using the Read tool.

### Step 3: Categorize Jobs
- **Running**: status = running
- **Completed**: status = completed
- **Failed**: status = failed
- **Merged**: status = merged
- **Abandoned**: status = abandoned

### Step 4: Format Output
Display categorized jobs with key metrics.

## Detailed View

For a specific job:
```
/autonomous-status worker-20260131-1430
```

Shows:
- Full task description
- All timestamps (created, started, ended)
- Complete file change list
- Commit messages
- JSONL path for monitoring

## Debugging & Monitoring

### Real-time JSONL Monitoring (RECOMMENDED)
```bash
# Follow live output
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id> --follow

# Show recent activity
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id>
```
Colorized output: TEXT (green), TOOL (cyan), RESULT (dim). Works immediately while the job runs.

## Related Commands

- `/autonomous-start` - Launch new worker
- `/autonomous-review` - Review changes
- `/autonomous-merge` - Merge to main
- `/autonomous-abandon` - Discard changes
