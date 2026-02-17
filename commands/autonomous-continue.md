# /autonomous-continue

Continue work on an existing autonomous job by spawning a child worker in the same worktree.

## Usage

```
/autonomous-continue <parent-job-id> "task description"
/autonomous-continue worker-20260131-1430 "iterate on the auth refactor"
/autonomous-continue worker-20260131-1430 "fix the failing tests" --persona analyst
/autonomous-continue worker-20260131-1430 "add error handling" --max-turns 100
```

## Description

Spawns a new "child" job that reuses the parent's worktree and branch, with full lineage tracking. The child picks up where the parent left off — same branch, same worktree, same commit history.

## Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `parent-job-id` | Yes | ID of the parent job to continue |
| `task` | Yes | Description of what the child worker should do |
| `--persona` | No | Worker name (default: inherit from parent) |
| `--max-turns` | No | Maximum agent turns (default: 300) |

## What Happens

1. **Validate Parent**: Check parent exists, is `completed` or `failed`, worktree still exists
2. **Block if Busy**: Check no other job sharing the same worktree has status `running`
3. **Generate Child ID**: `{persona}-{timestamp}-{description}-cont{generation}`
4. **Construct Prompt**: Use `worker-prompt-continue.md` template with parent context
5. **Register Child**: Add to jobs.json with `parent_id`, `generation`, update parent's `children`
6. **Launch Session**: Start Claude in tmux in parent's worktree
7. **Detect JSONL**: Find and store conversation log path

## Implementation Steps

### Step 1: Parse Arguments
- Extract parent job ID (required)
- Extract task description (required)
- Extract persona (default: inherit from parent)
- Extract max-turns (default: 300)

### Step 2: Validate Parent Job
```bash
JOBS_FILE=".autonomous-workers/data/jobs.json"
PARENT_STATUS=$(jq -r ".jobs[\"$PARENT_ID\"].status" "$JOBS_FILE")
PARENT_WORKTREE=$(jq -r ".jobs[\"$PARENT_ID\"].worktree" "$JOBS_FILE")
PARENT_BRANCH=$(jq -r ".jobs[\"$PARENT_ID\"].branch" "$JOBS_FILE")
PARENT_TASK=$(jq -r ".jobs[\"$PARENT_ID\"].task" "$JOBS_FILE")
PARENT_PERSONA=$(jq -r ".jobs[\"$PARENT_ID\"].persona" "$JOBS_FILE")
PARENT_GEN=$(jq -r ".jobs[\"$PARENT_ID\"].generation // 0" "$JOBS_FILE")
```

Verify:
- Parent job exists in jobs.json
- Parent status is `completed` or `failed` (not `running`, `merged`, or `abandoned`)
- Parent worktree directory still exists on disk
- No other job sharing the same worktree has status `running`

**Block check** — one-at-a-time enforcement:
```bash
RUNNING_IN_WORKTREE=$(jq -r "[.jobs[] | select(.worktree == \"$PARENT_WORKTREE\" and .status == \"running\")] | length" "$JOBS_FILE")
if [ "$RUNNING_IN_WORKTREE" -gt 0 ]; then
    echo "Error: Another job is still running in worktree $PARENT_WORKTREE"
    exit 1
fi
```

### Step 3: Generate Child Job ID
Use parent's persona (or override) with a `cont{N}` suffix to indicate generation:
```bash
PERSONA="${OVERRIDE_PERSONA:-$PARENT_PERSONA}"
CHILD_GEN=$((PARENT_GEN + 1))
DESCRIPTION_WORDS="..." # derive from task
JOB_ID="${PERSONA}-$(date +%Y%m%d-%H%M)-${DESCRIPTION_WORDS}-cont${CHILD_GEN}"
```

### Step 4: Construct Prompt
Build prompt using `.autonomous-workers/templates/worker-prompt-continue.md`.

Read the template and replace these placeholders:
- `{TASK}` - The child task description
- `{REPO_ROOT}` - Absolute path to the main repo
- `{WORKTREE}` - Parent's worktree path (reused)
- `{JOB_ID}` - The child job ID
- `{BRANCH_NAME}` - Parent's branch name (reused)
- `{PARENT_JOB_ID}` - The parent job ID
- `{PARENT_TASK}` - The parent's original task description
- `{PARENT_COMMITS}` - Commit count from parent
- `{PARENT_FILES}` - Files changed by parent
- `{ADDITIONAL_CONTEXT}` - Extra context (persona identity, etc.)

Save to temp file:
```bash
PROMPT_FILE="/tmp/prompt-${JOB_ID}.txt"
echo "$PROMPT" > "$PROMPT_FILE"
```

### Step 5: Register Child Job (with parent lineage)
```bash
./.autonomous-workers/scripts/register-job.sh "$JOB_ID" "$PERSONA" "$TASK_SUMMARY" "$PARENT_BRANCH" "$PARENT_WORKTREE" "$PROMPT_FILE" "$PARENT_ID"
```
Note: Uses parent's branch and worktree. The 7th argument is the parent ID for lineage tracking.

### Step 6: Update Job Status
```bash
./.autonomous-workers/scripts/update-job.sh "$JOB_ID" status running
./.autonomous-workers/scripts/update-job.sh "$JOB_ID" started_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

### Step 7: Launch Session (in parent's worktree)
```bash
./.autonomous-workers/scripts/launch-session.sh "$JOB_ID" "$PARENT_WORKTREE" "$PROMPT" "$MAX_TURNS"
```
Note: Uses parent's worktree path. Does NOT create a new worktree or branch.

### Step 8: Detect and Store JSONL Path
```bash
sleep 3
./.autonomous-workers/scripts/detect-jsonl.sh "$JOB_ID" --wait
```

### Step 9: Report Success
Output:
- Child Job ID
- Parent Job ID and generation
- Worktree path (shared with parent)
- Branch name (shared with parent)
- tmux session name
- JSONL path (if detected)
- Commands to monitor/review:
  - `./.autonomous-workers/scripts/monitor-jsonl.sh {job-id} --follow`
  - `/autonomous-status`
  - `/autonomous-review {job-id}` (when complete)

## Examples

### Continue After Completion
```
/autonomous-status
# See worker-20260206-1332-process-data is completed
/autonomous-continue worker-20260206-1332-process-data "review the output and fix formatting issues"
```

### Iterate on Failed Job
```
/autonomous-status
# See worker-20260206-1400-refactor-auth failed
/autonomous-continue worker-20260206-1400-refactor-auth "the tests are failing, fix the auth module"
```

### Chain Multiple Iterations
```
/autonomous-start "build the API endpoint"
# ... worker completes ...
/autonomous-continue worker-20260206-1430-build-api "add input validation"
# ... worker completes ...
/autonomous-continue worker-20260206-1445-add-validation-cont1 "add unit tests for the endpoint"
```

## Related Commands

- `/autonomous-start` - Launch new worker (creates fresh worktree)
- `/autonomous-status` - Check all workers (shows lineage)
- `/autonomous-review` - Review changes
- `/autonomous-merge` - Merge to main (merges entire lineage)
- `/autonomous-abandon` - Discard changes
