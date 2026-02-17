# claude-autonomous-workers

Turn one Claude Code session into an entire team — for code, research, writing, or any kind of work.

![Dashboard Overview](assets/dashboard-overview.png)

## Why

Claude Code is powerful, but it's linear — one thing, then the next. Need more done? Open another terminal. Then another. Soon you've got a dozen sessions scattered across tabs — no way to track what's running, what's finished, or what needs review. This tool changes that. Autonomous workers run in the background, each safely isolated in their own workspace. Solo agents or full coordinated teams, all running in parallel, all tracked from one dashboard. You stay focused; they report back when they're done.

**Key properties:**
- **Isolated**: Each worker gets its own worktree and branch. No conflicts with your work or other workers.
- **Crash-safe**: tmux sessions survive if the launcher crashes.
- **Reviewable**: All changes require human review before merging to main.
- **Parallel**: Run multiple workers simultaneously without interference.
- **Iterable**: Continue work on any completed job — child workers reuse the same worktree and branch, with full lineage tracking.
- **Teams**: Launch a team leader that coordinates multiple sub-agents using Claude Code's [agent teams](https://code.claude.com/docs/en/agent-teams). Run multiple teams in parallel, each in its own worktree.

## The Bottleneck Shifts

When you can spin up ten workers at once, execution is no longer the bottleneck. The bottleneck shifts to two things: defining the work precisely, and reviewing the results efficiently. Your role changes — less time doing, more time directing. Write clear, specific prompts. Break big goals into focused tasks. And when the results come back, the dashboard and review commands help you move through them fast.

## Requirements

- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code) (`claude` command)
- `tmux` - terminal multiplexer
- `jq` - JSON processor
- `git` - version control
- `python3` - for dashboard (stdlib only, no pip packages)

## Quickstart

### Install into your repo

```bash
git clone https://github.com/ak-9701-d/claude-autonomous-workers.git
cd claude-autonomous-workers
./install.sh /path/to/your/repo
```

This copies everything into `.autonomous-workers/` in your repo and sets up the slash commands.

### Launch a worker

Inside Claude Code in your repo:
```
/autonomous-start "Refactor the auth module and add unit tests"
```

### Monitor progress

```
/autonomous-status
```

Or use the real-time JSONL monitor:
```bash
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id> --follow
```

### Review and merge

```
/autonomous-review <job-id>    # See what changed
/autonomous-merge <job-id>     # Merge to main
/autonomous-abandon <job-id>   # Discard changes
```

### Iterate on completed work

```
/autonomous-continue <job-id> "fix the edge cases and add tests"
```

This spawns a child worker in the same worktree and branch. Chain as many iterations as needed — lineage is tracked automatically.

## Updating

Update to the latest version from within any repo where it's installed:

```bash
./.autonomous-workers/update.sh
```

This pulls the latest from GitHub and updates scripts, dashboard, templates, and slash commands in place. Your jobs.json and config.json are preserved.

## Single Workers & Teams

The same `/autonomous-start` command supports both solo workers and full agent teams — just change the prompt.

### Single Workers

Launch independent workers for focused tasks. Each worker handles one job in its own worktree.

```
/autonomous-start "Add comprehensive unit tests for the payment processing module"
```

### Agent Teams

Launch a team leader that spawns teammates using Claude Code's [agent teams](https://code.claude.com/docs/en/agent-teams) feature. The leader coordinates sub-agents within its isolated worktree.

```
/autonomous-start "Create an agent team to redesign the API layer: one teammate on endpoint design, one on database schema, one on integration tests. Coordinate and merge their work."
```

### Multiple Teams in Parallel

You can launch several teams simultaneously, each in its own worktree with its own leader and specialists. Just run `/autonomous-start` multiple times with different team-oriented prompts:

```
/autonomous-start "Lead a team to overhaul the authentication system: one agent on OAuth integration, one on session management, one on security tests."
```
```
/autonomous-start "Lead a team to build the new reporting dashboard: one agent on data aggregation queries, one on chart components, one on export functionality."
```

Each team runs independently in its own worktree and branch — no interference between teams or with your main session.

> **Note:** Agent teams require `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` in your settings or environment. See the [Agent Teams Documentation](https://code.claude.com/docs/en/agent-teams) for setup details.

## Job Lineage (Continue)

When a worker finishes, you don't have to start from scratch. Use `/autonomous-continue` to send another worker into the same worktree to iterate on the result.

```
/autonomous-start "Build the API endpoint"
# ... worker completes ...

/autonomous-continue worker-20260206-1430-build-api "Add input validation"
# ... child worker completes, building on parent's commits ...

/autonomous-continue worker-20260206-1445-add-validation-cont1 "Add unit tests"
# ... grandchild worker adds tests on top of everything ...

/autonomous-merge worker-20260206-1500-add-tests-cont2    # Merges the whole chain
```

**How it works:**
- Child jobs reuse the parent's worktree and branch — no new directories or branches created
- Each job tracks its `parent_id`, `children`, and `generation` depth
- Only one worker can run in a worktree at a time (enforced automatically)
- Merging a child marks all completed ancestors as merged too
- Abandoning a child preserves the worktree if the parent still exists
- The dashboard shows lineage breadcrumbs, generation badges, and dashed timeline bars for children

See [LINEAGE.md](LINEAGE.md) for the full guide.

## Dashboard

```bash
python3 .autonomous-workers/dashboard/dashboard.py
# Opens http://localhost:8420
```

Set a custom port: `CLAUDE_WORKERS_PORT=9000 python3 .autonomous-workers/dashboard/dashboard.py`

### Live Worker Logs

Stream each worker's conversation in real time -- see what the agent is reading, writing, and thinking.

![Live Worker Logs](assets/dashboard-live-logs.png)

### Timeline & Agent Stats

Visual timeline of all jobs by agent, with per-agent breakdowns showing outcomes, commit counts, and average duration.

![Timeline & Agent Stats](assets/dashboard-timeline.png)

### Performance & Job History

Track success rates, filter and search across all jobs, and drill into any worker's details.

![Performance & Job History](assets/dashboard-performance.png)

## Project Structure

```
Your Repo
├── .autonomous-workers/           # Installed by install.sh
│   ├── scripts/                   # Shell scripts (worktree, job, monitoring)
│   │   ├── lib.sh                 # Shared functions and path variables
│   │   ├── create-worktree.sh     # Create isolated git worktree
│   │   ├── launch-session.sh      # Launch tmux + Claude Code
│   │   ├── register-job.sh        # Add job to registry
│   │   ├── update-job.sh          # Update job fields
│   │   ├── check-session.sh       # Query job status
│   │   ├── cleanup-worktree.sh    # Remove worktree + branch
│   │   ├── detect-jsonl.sh        # Find JSONL conversation log
│   │   ├── monitor-jsonl.sh       # Colorized JSONL viewer
│   │   ├── watch-jsonl.sh         # Python-based JSONL monitor
│   │   ├── monitor-session.sh     # tmux session monitor
│   │   └── sync-all-status.sh     # Batch status sync
│   ├── dashboard/
│   │   └── dashboard.py           # Web dashboard (zero dependencies)
│   ├── templates/
│   │   ├── worker-prompt.md           # Prompt template for new jobs
│   │   ├── worker-prompt-continue.md  # Prompt template for continuation jobs
│   │   └── claude-md-snippet.md       # CLAUDE.md documentation block
│   ├── update.sh                      # Self-updater (fetches latest from GitHub)
│   └── data/
│       └── jobs.json              # Job registry (gitignored)
├── .claude/commands/
│   ├── autonomous-start.md        # /autonomous-start slash command
│   ├── autonomous-status.md       # /autonomous-status
│   ├── autonomous-review.md       # /autonomous-review
│   ├── autonomous-continue.md      # /autonomous-continue
│   ├── autonomous-merge.md        # /autonomous-merge
│   └── autonomous-abandon.md      # /autonomous-abandon
└── ...your code...
```

## Job Lifecycle

```mermaid
flowchart TD
    start([/autonomous-start]) --> pending(pending)
    pending --> running(running)
    running --> completed(completed)
    running --> failed(failed)
    completed --> check{ready to review?}
    check -- "no — iterate" --> continue([/autonomous-continue])
    continue --> child_pending(child: pending)
    child_pending --> child_running(child: running)
    child_running --> completed
    check -- yes --> review([/autonomous-review])
    review --> merge([/autonomous-merge]) --> merged(merged)
    review --> abandon([/autonomous-abandon]) --> abandoned(abandoned)
```

After a job completes, the worktree and branch persist. You have three options:
1. **Continue**: `/autonomous-continue <id> "task"` spawns a child worker in the same worktree
2. **Manual edits**: `cd` into the worktree and make changes yourself
3. **Review**: `/autonomous-review <id>` when you're satisfied with the result

## How Workers Stay Isolated

When `/autonomous-start` runs:

1. **Worktree**: `git worktree add ../your-repo-<job-id> -b autonomous/<job-id>` creates a full copy of your repo in a sibling directory with its own branch.

2. **Prompt template** (`templates/worker-prompt.md`) tells the worker:
   - READ from main repo using absolute paths (reference only)
   - WRITE to its own worktree using relative paths
   - Never `cd` to main for git operations

3. **tmux session**: Claude Code runs in a detached tmux session that persists independently.

4. **Exit protocol**: Worker updates `jobs.json` in the main repo with commit count, changed files, and status.

## Configuration

| Environment Variable | Default | Description |
|---------------------|---------|-------------|
| `CLAUDE_WORKERS_PORT` | `8420` | Dashboard HTTP port |

## Slash Commands

| Command | Description |
|---------|-------------|
| `/autonomous-start "task"` | Launch a background worker |
| `/autonomous-continue <id> "task"` | Continue work on a completed job |
| `/autonomous-status` | Check all worker status |
| `/autonomous-review <id>` | Review changes before merge |
| `/autonomous-merge <id>` | Merge and cleanup |
| `/autonomous-abandon <id>` | Discard changes |

## Monitoring

### JSONL Monitor (recommended)
```bash
# Live follow mode
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id> --follow

# Recent activity
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id>
```

### tmux Attach
```bash
tmux attach -t <job-id>
# Ctrl+B, D to detach
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "jq not found" | `brew install jq` (macOS) or `apt install jq` (Linux) |
| "tmux not found" | `brew install tmux` (macOS) or `apt install tmux` (Linux) |
| "claude not found" | Install [Claude Code](https://docs.anthropic.com/en/docs/claude-code) |
| Worker stuck | `tmux kill-session -t <job-id>` then `/autonomous-abandon` |
| JSONL not found | Worker may still be starting -- wait 10-30 seconds |
| Dashboard port in use | `CLAUDE_WORKERS_PORT=9000 python3 .autonomous-workers/dashboard/dashboard.py` |
| Worktree conflicts | `git worktree prune` to clean stale references |
| Continue blocked | Another job is running in the worktree -- wait for it or abandon it |
| Can't abandon child worktree | Worktree is shared with parent/siblings -- abandon all jobs in the chain first |
| Branch not deleted on abandon | Expected for child jobs -- branch belongs to the parent lineage |

## Uninstall

```bash
# From the claude-autonomous-workers source repo:
./uninstall.sh /path/to/your/repo
```

## License

MIT
