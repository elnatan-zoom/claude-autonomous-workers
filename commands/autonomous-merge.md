# /autonomous-merge

Merge approved autonomous worker changes to main and clean up.

## Usage

```
/autonomous-merge <job-id>
/autonomous-merge worker-20260131-1430
/autonomous-merge worker-20260131-1430 --squash
```

## Description

Merges the autonomous worker's branch into main, then cleans up the worktree and branch.

## Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `job-id` | Yes | The job to merge |
| `--squash` | No | Squash all commits into one |
| `--theirs` | No | On conflict, prefer worker's changes |
| `--ours` | No | On conflict, prefer main's changes |

## What Happens

1. **Switch to main**: Ensure we're on main branch
2. **Pull latest**: Get any recent changes
3. **Merge branch**: `git merge autonomous/$JOB_ID`
4. **Handle conflicts**: If any, use specified strategy or abort
5. **Remove worktree**: Clean up the sibling worktree directory
6. **Delete branch**: `git branch -d autonomous/$JOB_ID`
7. **Update registry**: Mark job as "merged"
8. **Report success**: Show merged commit info

## Implementation Steps

### Step 1: Validate Job
```bash
./.autonomous-workers/scripts/check-session.sh "$JOB_ID"
```
Verify:
- Job exists
- Status is completed (not running)
- Branch exists

**Lineage check**: If job has children, verify none are `running`:
```bash
CHILDREN=$(jq -r ".jobs[\"$JOB_ID\"].children // [] | .[]" .autonomous-workers/data/jobs.json)
for CHILD in $CHILDREN; do
    CHILD_STATUS=$(jq -r ".jobs[\"$CHILD\"].status" .autonomous-workers/data/jobs.json)
    if [ "$CHILD_STATUS" = "running" ]; then
        echo "Error: Child job $CHILD is still running. Wait for it to complete or abandon it first."
        exit 1
    fi
done
```

### Step 2: Ensure Clean Main
```bash
git status --porcelain
```
If dirty, warn user to commit or stash first.

### Step 3: Switch to Main
```bash
git checkout main
```

### Step 4: Merge Branch
```bash
# Standard merge
git merge autonomous/$JOB_ID -m "Merge autonomous/$JOB_ID: $TASK"

# Or squash merge
git merge --squash autonomous/$JOB_ID
git commit -m "Autonomous: $TASK (squashed from $JOB_ID)"
```

### Step 5: Handle Conflicts (if any)
If conflicts:
- With `--theirs`: `git checkout --theirs . && git add .`
- With `--ours`: `git checkout --ours . && git add .`
- Otherwise: Abort and tell user to resolve manually

### Step 6: Cleanup Worktree
```bash
./.autonomous-workers/scripts/cleanup-worktree.sh "$JOB_ID" --delete-branch
```

### Step 7: Update Registry
```bash
./.autonomous-workers/scripts/update-job.sh "$JOB_ID" status merged
./.autonomous-workers/scripts/update-job.sh "$JOB_ID" merged_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

**Lineage cascade**: Walk up the parent chain. For each ancestor with status `completed`, mark as `merged`:
```bash
CURRENT="$JOB_ID"
while true; do
    PARENT=$(jq -r ".jobs[\"$CURRENT\"].parent_id // \"\"" .autonomous-workers/data/jobs.json)
    if [ -z "$PARENT" ] || [ "$PARENT" = "null" ]; then break; fi
    PARENT_STATUS=$(jq -r ".jobs[\"$PARENT\"].status" .autonomous-workers/data/jobs.json)
    if [ "$PARENT_STATUS" = "completed" ]; then
        ./.autonomous-workers/scripts/update-job.sh "$PARENT" status merged
        ./.autonomous-workers/scripts/update-job.sh "$PARENT" merged_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    fi
    CURRENT="$PARENT"
done
```

### Step 8: Report Success
Show merge summary and confirmation.

## Conflict Resolution

### Auto-resolve with Worker's Version
```
/autonomous-merge worker-20260131-1430 --theirs
```
Uses worker's version for all conflicts.

### Auto-resolve with Main's Version
```
/autonomous-merge worker-20260131-1430 --ours
```
Uses main's version for all conflicts.

### Manual Resolution
If conflicts and no auto-resolve flag:
1. Command aborts
2. User manually resolves in main worktree
3. User commits resolution
4. User runs `/autonomous-merge` again (will skip merge, just cleanup)

## Related Commands

- `/autonomous-start` - Launch new worker
- `/autonomous-continue` - Continue work on existing job
- `/autonomous-status` - Check all workers
- `/autonomous-review` - Review changes
- `/autonomous-abandon` - Discard changes
