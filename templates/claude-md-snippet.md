### Autonomous Workers

Run Claude Code agents in isolated git worktrees for parallel, conflict-free background task execution.

| Command | Purpose |
|---------|---------|
| `/autonomous-start "task"` | Launch background worker in isolated worktree |
| `/autonomous-continue <job-id> "task"` | Continue work on existing job (reuses worktree/branch) |
| `/autonomous-status` | Check status of all workers |
| `/autonomous-review <job-id>` | Review changes before merging |
| `/autonomous-merge <job-id>` | Merge approved changes to main |
| `/autonomous-abandon <job-id>` | Discard changes and cleanup |

**How It Works:**
1. Creates separate git worktree (sibling directory to your repo)
2. Creates dedicated branch (`autonomous/{job-id}`)
3. Launches Claude in tmux session (survives if launcher crashes)
4. All changes isolated until explicitly merged

**Example:**
```bash
/autonomous-start "Refactor the authentication module and add tests"
# ... worker runs in background ...
/autonomous-status                    # Check progress
/autonomous-review worker-20260131-1430   # Review changes
/autonomous-merge worker-20260131-1430    # Approve & merge
```

**Natural Language Triggers:**
When a user says things like "run this in the background", "give this to a worker",
"spawn an autonomous task", or "handle this asynchronously", suggest using `/autonomous-start`.
When a user says "continue this job", "iterate on the result", "do another pass",
or "send another worker to finish this", suggest using `/autonomous-continue`.

**Key Files:**
- State: `.autonomous-workers/data/jobs.json`
- Scripts: `.autonomous-workers/scripts/`
- Logs: `/tmp/autonomous-{job-id}.log`
