# /autonomous-abandon

Discard an autonomous worker's changes without merging.

## Usage

```
/autonomous-abandon <job-id>
/autonomous-abandon worker-20260131-1430
/autonomous-abandon worker-20260131-1430 --force
```

## Description

Removes the worktree, deletes the branch, and marks the job as abandoned. All changes are permanently discarded.

## Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `job-id` | Yes | The job to abandon |
| `--force` | No | Skip confirmation prompt |

## What Happens

1. **Confirm**: Ask user to confirm (unless --force)
2. **Remove worktree**: Force remove the directory
3. **Delete branch**: Force delete the branch
4. **Update registry**: Mark job as "abandoned"
5. **Report**: Confirm cleanup complete

## Implementation Steps

### Step 1: Validate Job Exists
Read `.autonomous-workers/data/jobs.json` and verify the job exists.

### Step 2: Confirm (unless --force)
Ask user to confirm they want to discard all changes.

### Step 3: Remove Worktree and Branch
```bash
./.autonomous-workers/scripts/cleanup-worktree.sh "$JOB_ID" --delete-branch --force
```

### Step 4: Update Registry
```bash
python .autonomous-workers/scripts/jobs.py update "$JOB_ID" status abandoned
python .autonomous-workers/scripts/jobs.py update "$JOB_ID" ended_at "$(python -c "from datetime import datetime,timezone; print(datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))")"
```

### Step 5: Report Completion
Confirm all cleanup actions completed.

## Use Cases

### Worker Made Wrong Changes
```
/autonomous-review worker-20260131-1430
# See changes aren't what was expected
/autonomous-abandon worker-20260131-1430
```

### Worker Stuck or Failed
```
/autonomous-status
# See job failed or stuck
/autonomous-abandon worker-20260131-1430 --force
```

### Clean Up Old Jobs
```
/autonomous-status
# See old completed jobs never reviewed
/autonomous-abandon worker-20260115-0900 --force
```

## Related Commands

- `/autonomous-start` - Launch new worker
- `/autonomous-status` - Check all workers
- `/autonomous-review` - Review changes
- `/autonomous-merge` - Merge to main
