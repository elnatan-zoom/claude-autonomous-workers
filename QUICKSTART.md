# Quickstart

## Install

```bash
git clone https://github.com/ak-9701-d/claude-autonomous-workers.git
cd claude-autonomous-workers
./install.sh /path/to/your/repo
```

## Commands

```
/autonomous-start "task"         Launch worker
/autonomous-status               Check all workers
/autonomous-review <job-id>      Review changes
/autonomous-merge <job-id>       Merge to main
/autonomous-abandon <job-id>     Discard changes
```

## Job ID Format

```
{name}-{YYYYMMDD}-{HHMM}-{description-words}
```

Example: `worker-20260131-1430-refactor-auth-module`

## Monitor

```bash
# JSONL monitor (recommended - works while running)
./.autonomous-workers/scripts/monitor-jsonl.sh <job-id> --follow

# tmux attach (interactive)
tmux attach -t <job-id>
# Ctrl+B, D to detach

# Dashboard
python3 .autonomous-workers/dashboard/dashboard.py
```

## Key Locations

| What | Where |
|------|-------|
| Job registry | `.autonomous-workers/data/jobs.json` |
| Scripts | `.autonomous-workers/scripts/` |
| Worker prompt | `.autonomous-workers/templates/worker-prompt.md` |
| Slash commands | `.claude/commands/autonomous-*.md` |
| Log files | `/tmp/autonomous-<job-id>.log` |
| Worktrees | `../<repo-name>-<job-id>/` |

## Requirements

- `claude` (Claude Code CLI)
- `tmux`
- `jq`
- `git`
- `python3` (for dashboard, stdlib only)

## Worker Isolation Rules

Workers operate in separate git worktrees:

- **READ** from main repo: absolute paths (reference only)
- **WRITE** to worktree: relative paths (all modifications)
- **GIT** in worktree only: never `cd` to main for git ops
- All commits go to `autonomous/<job-id>` branch, not main
