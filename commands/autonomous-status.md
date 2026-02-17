# /autonomous-status

Check the status of all autonomous workers.

## Usage

```
/autonomous-status
/autonomous-status worker-20260131-1430
```

## Description

Shows the current state of autonomous workers:
- Running jobs (with tmux session active)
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
    tmux: active

COMPLETED (2):
  worker-20260131-1200
    Task: Email triage for this week
    Duration: 8 min
    Commits: 5
    Files changed: 12
    Ready for review
  worker-20260206-1445-add-tests-cont1 [child gen 1]
    Task: Add unit tests for the endpoint
    Parent: worker-20260206-1430-build-api
    Duration: 5 min
    Commits: 8 (total on branch)
    Files changed: 4
    Ready for review

FAILED (0):
  (none)

Commands:
  /autonomous-review <job-id>     Review changes
  /autonomous-merge <job-id>      Merge to main
  /autonomous-continue <job-id>   Continue work on this job
  /autonomous-abandon <job-id>    Discard changes
```

## Implementation Steps

### Step 1: Sync All Running Jobs (CRITICAL - DO THIS FIRST)
**Before reading or displaying anything**, sync status for all running jobs:
```bash
./.autonomous-workers/scripts/sync-all-status.sh
```
This detects completed tmux sessions and auto-updates `jobs.json`.

### Step 2: Read Jobs Registry
```bash
cat .autonomous-workers/data/jobs.json
```

### Step 3: Categorize Jobs
- **Running**: tmux session active
- **Completed**: tmux ended, exit_code = 0
- **Failed**: tmux ended, exit_code != 0
- **Merged**: Already merged to main
- **Abandoned**: Discarded by user

### Step 4: Format Output
Display categorized jobs with key metrics.

**Lineage display rules:**
- Child jobs (those with `parent_id`) show a `[child gen N]` suffix after the job ID
- In the detailed view, child jobs show `Parent: <parent-id>`
- Root jobs with children show their children count
- Child jobs are indented under their parent when both appear in the same status category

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
- Log file tail
- Parent job ID (if child)
- Children job IDs (if any)
- Generation depth

## Debugging & Monitoring

### Real-time JSONL Monitoring (RECOMMENDED)
```bash
# Follow live output
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id> --follow

# Show recent activity
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id>
```
Colorized output: TEXT (green), TOOL (cyan), RESULT (dim). Works immediately while the job runs.

### Attach to tmux Session (Alternative)
```bash
tmux attach -t <job-id>
```
**Press Ctrl+B, then D** to detach without killing the session.

**Note**: The log file (`/tmp/autonomous-<job-id>.log`) is often **empty while running** due to buffering.

## Related Commands

- `/autonomous-start` - Launch new worker
- `/autonomous-continue` - Continue work on existing job
- `/autonomous-review` - Review changes
- `/autonomous-merge` - Merge to main
- `/autonomous-abandon` - Discard changes
