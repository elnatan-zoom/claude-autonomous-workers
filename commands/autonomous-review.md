# /autonomous-review

Review changes from a completed autonomous worker before merging.

## Usage

```
/autonomous-review <job-id>
/autonomous-review worker-20260131-1430
/autonomous-review worker-20260131-1430 --diff
/autonomous-review worker-20260131-1430 --files
```

## Description

Shows what an autonomous worker changed, allowing you to review before merging to main.

## Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `job-id` | Yes | The job to review |
| `--diff` | No | Show full git diff |
| `--files` | No | Show only file list |
| `--commits` | No | Show commit history |

## Output Format

```
Reviewing: worker-20260131-1430
==============================

Task: Refactor authentication module
Worker: worker
Duration: 15 minutes (14:30 - 14:45)
Status: completed

Branch: autonomous/worker-20260131-1430
Commits: 3

Commit History:
  abc1234 Refactor auth handler to use middleware pattern
  def5678 Add unit tests for auth module
  ghi9012 Update API documentation

Changed Files (7):
  M src/auth/handler.ts
  M src/auth/middleware.ts
  A src/auth/__tests__/handler.test.ts
  A src/auth/__tests__/middleware.test.ts
  M docs/api.md
  ...

Merge Status: Clean (no conflicts)

Actions:
  /autonomous-merge worker-20260131-1430     Approve & merge to main
  /autonomous-abandon worker-20260131-1430   Discard all changes
  /autonomous-review worker-20260131-1430 --diff   Show full diff
```

## Implementation Steps

### Step 1: Validate Job Exists
Read `.autonomous-workers/data/jobs.json` and verify the job exists.
Check it is in completed/failed state (not running). If running, inform the user.

### Step 2: Get Changed Files
```bash
git diff --name-status main..autonomous/$JOB_ID
```

### Step 3: Get Commit History
```bash
git log --oneline main..autonomous/$JOB_ID
```

### Step 4: Check for Merge Conflicts
```bash
# Dry-run merge to detect conflicts
git merge-tree $(git merge-base main autonomous/$JOB_ID) main autonomous/$JOB_ID
```

### Step 5: Show Diff (if requested)
```bash
git diff main..autonomous/$JOB_ID
```

### Step 6: Format Output
Present summary with actionable next steps.

## Handling Conflicts

If merge conflicts are detected:

```
Merge Status: CONFLICTS DETECTED

Conflicting Files:
  src/auth/handler.ts

Options:
  1. Manually resolve before merging
  2. Use /autonomous-merge --theirs to accept worker's version
  3. Use /autonomous-merge --ours to keep main's version
  4. /autonomous-abandon to discard all changes
```

## Related Commands

- `/autonomous-start` - Launch new worker
- `/autonomous-status` - Check all workers
- `/autonomous-merge` - Merge to main
- `/autonomous-abandon` - Discard changes
