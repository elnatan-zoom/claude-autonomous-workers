# /autonomous-start

Launch an autonomous Claude Code worker in an isolated git worktree.

## Usage

```
/autonomous-start "task description"
/autonomous-start --persona charlie "strategic analysis task"
/autonomous-start --max-turns 30 "quick task"
```

## Description

This command launches a background Claude Code process that:

1. Runs in a separate git worktree (full isolation)
2. Commits changes to a dedicated branch
3. Executes independently via tmux session
4. Survives if this session crashes

## Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `task` | Yes | Description of what the autonomous worker should do |
| `--persona` | No | Worker name (default: worker) |
| `--max-turns` | No | Maximum agent turns (default: 300) |

## What Happens

When you run `/autonomous-start "Refactor auth module"`:

1. **Generate Job ID**: `worker-20260131-1430-refactor-auth-module` (name-date-time-description)
2. **Create Worktree**: Sibling directory to current repo
3. **Create Branch**: `autonomous/worker-20260131-1430-refactor-auth-module`
4. **Register Job**: Add to `.autonomous-workers/data/jobs.json`
5. **Launch tmux**: Start Claude Code in background
6. **Return Immediately**: You can continue working

## Examples

### Basic Usage
```
/autonomous-start "Refactor the authentication module and add unit tests"
```

### With Specific Worker Name
```
/autonomous-start --persona analyst "Analyze this week's data for patterns and create summary"
```

### Quick Task with Fewer Turns
```
/autonomous-start --max-turns 20 "Update all README files with new API endpoints"
```

## Monitoring

After launching:

```bash
# Check status
/autonomous-status

# Real-time JSONL monitoring (RECOMMENDED)
./.autonomous-workers/scripts/monitor-jsonl.sh worker-20260131-1430-refactor-auth --follow

# Show recent activity (last 30 entries)
./.autonomous-workers/scripts/monitor-jsonl.sh worker-20260131-1430-refactor-auth

# Attach to tmux (alternative - requires Ctrl+B, D to detach)
tmux attach -t worker-20260131-1430-refactor-auth
```

## After Completion

```
# Review changes
/autonomous-review worker-20260131-1430-refactor-auth

# If approved, merge to main
/autonomous-merge worker-20260131-1430-refactor-auth

# Or iterate — send another worker to continue the work
/autonomous-continue worker-20260131-1430-refactor-auth "fix failing tests and add edge cases"

# Or discard changes
/autonomous-abandon worker-20260131-1430-refactor-auth
```

## Important Notes

- **Isolation**: Changes are on a separate branch until merged
- **Crash Safe**: tmux session survives if this Claude session crashes
- **Parallel OK**: Multiple autonomous workers can run simultaneously
- **Review Required**: Always review changes before merging

## Critical: Worktree Isolation Rules

**The prompt MUST include these rules to ensure proper isolation:**

### READ from main (allowed)
Workers can READ files from the main worktree using absolute paths.
Use this for: source files, protocols, templates, reference data.

### WRITE to worktree only (required)
All file creation/modification must use paths in the WORKER'S worktree:
```
# CORRECT - relative path (worker starts in its worktree)
src/auth/handler.ts

# WRONG - main repo path (violates isolation!)
/path/to/main-repo/src/auth/handler.ts
```

### GIT operations - worktree only
Never `cd` to main for git operations:
```bash
# CORRECT - git in current directory (worktree)
git add . && git commit -m "message"

# WRONG - commits to main!
cd /path/to/main-repo && git commit
```

## Implementation Steps

When Claude receives this command, execute these steps:

### Step 1: Parse Arguments
- Extract task description (required)
- Extract persona (default: worker)
- Extract max-turns (default: 300)

### Step 2: Generate Job ID
Derive 3-4 short descriptive words from the task (kebab-case) and append to the timestamp:
```bash
JOB_ID="${PERSONA}-$(date +%Y%m%d-%H%M)-${DESCRIPTION_WORDS}"
```
Examples:
- Task: "Process David transcript" -> `worker-20260206-1332-process-david-transcript`
- Task: "Update transcript protocols" -> `worker-20260206-1351-update-protocol`
- Task: "Restructure arc files" -> `worker-20260206-1351-restructure-arcs`

The descriptive suffix makes it easy to identify jobs without checking jobs.json.

### Step 3: Create Worktree
```bash
./.autonomous-workers/scripts/create-worktree.sh "$JOB_ID"
```

### Step 4: Construct Prompt
Build a prompt using the template at `.autonomous-workers/templates/worker-prompt.md`.

Read the template and replace these placeholders:
- `{TASK}` - The task description
- `{REPO_ROOT}` - Absolute path to the main repo (where .autonomous-workers/ lives)
- `{WORKTREE}` - Absolute path to the worker's worktree
- `{JOB_ID}` - The generated job ID
- `{ADDITIONAL_CONTEXT}` - Any extra context (persona identity, project conventions, etc.)

Save to a temp file:
```bash
PROMPT_FILE="/tmp/prompt-${JOB_ID}.txt"
echo "$PROMPT" > "$PROMPT_FILE"
```

### Step 5: Register Job (with prompt for audit)
```bash
./.autonomous-workers/scripts/register-job.sh "$JOB_ID" "$PERSONA" "$TASK_SUMMARY" "autonomous/$JOB_ID" "$WORKTREE_PATH" "$PROMPT_FILE"
```
This stores the full prompt in jobs.json for debugging/auditing.

### Step 6: Update Job Status
```bash
./.autonomous-workers/scripts/update-job.sh "$JOB_ID" status running
./.autonomous-workers/scripts/update-job.sh "$JOB_ID" started_at "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

### Step 7: Launch Session
```bash
./.autonomous-workers/scripts/launch-session.sh "$JOB_ID" "$WORKTREE_PATH" "$PROMPT" "$MAX_TURNS"
```

### Step 8: Detect and Store JSONL Path
Wait a few seconds for the session to start, then detect the JSONL conversation log:
```bash
sleep 3
./.autonomous-workers/scripts/detect-jsonl.sh "$JOB_ID" --wait
```
This stores the JSONL path in jobs.json for monitoring and debugging.

### Step 9: Report Success
Output:
- Job ID
- Worktree path
- tmux session name
- JSONL path (if detected)
- Commands to monitor/review:
  - `./.autonomous-workers/scripts/monitor-jsonl.sh {job-id} --follow` (recommended)
  - `/autonomous-status`
  - `/autonomous-review {job-id}` (when complete)

## Related Commands

- `/autonomous-continue` - Continue work on a completed job
- `/autonomous-status` - Check all worker status
- `/autonomous-review` - Review job changes
- `/autonomous-merge` - Merge and cleanup
- `/autonomous-abandon` - Discard changes
