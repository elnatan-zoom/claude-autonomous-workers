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
Read `.autonomous-workers/data/jobs.json` and verify:
- Job exists
- Status is completed (not running)
- Branch exists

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
python .autonomous-workers/scripts/jobs.py update "$JOB_ID" status merged
python .autonomous-workers/scripts/jobs.py update "$JOB_ID" merged_at "$(python -c "from datetime import datetime,timezone; print(datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))")"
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
- `/autonomous-status` - Check all workers
- `/autonomous-review` - Review changes
- `/autonomous-abandon` - Discard changes
