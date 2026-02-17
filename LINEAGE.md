# Job Lineage Guide

When a worker completes, its worktree and branch persist until you merge or abandon. With `/autonomous-continue`, you can send another worker back into that same worktree to iterate on the work — fixing issues, adding tests, refining output, or extending functionality. Each continuation creates a parent-child relationship tracked across the entire system.

## Concepts

**Root job**: A job created by `/autonomous-start`. Has its own worktree and branch. `generation: 0`.

**Child job**: A job created by `/autonomous-continue`. Reuses its parent's worktree and branch. `generation: parent.generation + 1`.

**Lineage chain**: The sequence of jobs from a root through its children and grandchildren, all sharing the same worktree and branch.

## Data Model

Every job in `jobs.json` carries three lineage fields:

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `parent_id` | string or null | `null` | ID of the parent job (null for root jobs) |
| `children` | string[] | `[]` | IDs of child jobs spawned from this job |
| `generation` | int | `0` | Depth in lineage tree (0 = root, 1 = child, 2 = grandchild) |

Example `jobs.json` entry for a child job:

```json
{
  "id": "worker-20260206-1445-add-validation-cont1",
  "parent_id": "worker-20260206-1430-build-api",
  "children": ["worker-20260206-1500-add-tests-cont2"],
  "generation": 1,
  "branch": "autonomous/worker-20260206-1430-build-api",
  "worktree": "/Users/me/projects/myrepo-worker-20260206-1430-build-api",
  ...
}
```

Note: `branch` and `worktree` match the root parent's values — child jobs do not create their own.

## Workflows

### Basic Continue

```
/autonomous-start "Build the payment module"
# Worker completes with 5 commits

/autonomous-continue worker-20260206-1430-build-payment "Add Stripe integration"
# Child worker picks up in the same worktree, sees the 5 existing commits
# Makes 3 more commits on the same branch
```

### Multi-Step Chain

```
/autonomous-start "Design the API schema"
/autonomous-continue <job-1> "Implement the endpoints"
/autonomous-continue <job-2> "Add input validation"
/autonomous-continue <job-3> "Write integration tests"
/autonomous-merge <job-4>    # Merges everything at once
```

Each child sees all previous work via `git log --oneline main..HEAD`.

### Continue After Failure

```
/autonomous-start "Refactor the auth system"
# Worker fails partway through

/autonomous-continue <failed-job> "The previous attempt failed at X. Pick up from there and fix Y."
```

The child worker can inspect the partial work and resume.

### Different Persona

```
/autonomous-start --persona coder "Build the feature"
/autonomous-continue <job-id> "Review and improve code quality" --persona reviewer
```

Child jobs can use a different persona while sharing the same worktree.

## Merge Behavior

When you merge a child job, the system walks up the parent chain and marks all `completed` ancestors as `merged` too — since they all share the same branch and their commits are included in the merge.

```
/autonomous-merge worker-20260206-1500-add-tests-cont2
# Also marks worker-20260206-1445-add-validation-cont1 as merged (if completed)
# Also marks worker-20260206-1430-build-api as merged (if completed)
```

**Blocked merge**: If a job has any children with status `running`, the merge is blocked. Wait for them to finish or abandon them first.

## Abandon Behavior

Abandoning a child job is safe — it won't destroy the parent's worktree:

- **Child job abandoned**: Worktree is preserved (parent or other siblings may still need it). Branch is preserved (belongs to the root lineage).
- **Root job abandoned**: Worktree is removed only if no other active jobs share it. Branch is deleted only if no children exist.
- **All jobs in chain abandoned**: Once every job sharing the worktree is abandoned/merged, the worktree and branch are cleaned up.

```
/autonomous-abandon <child-job>
# Worktree: preserved (parent exists)
# Branch: preserved (owned by root)

/autonomous-abandon <root-job>
# If child still exists: worktree preserved, branch preserved
# If no other jobs: worktree removed, branch deleted
```

## One-at-a-Time Enforcement

Only one job can run in a worktree at a time. `/autonomous-continue` checks this and blocks if a sibling or the parent is still `running`:

```
/autonomous-continue <completed-job> "do more work"
# Error: Another job is still running in worktree /path/to/worktree
```

Wait for the running job to finish, or abandon it, before continuing.

## Dashboard

The dashboard reflects lineage throughout:

- **Status line**: Shows count of active lineage chains
- **Needs Review cards**: Display lineage breadcrumb (`root -> child -> grandchild`), generation badges, and a "continue" button
- **Timeline**: Child job bars have dashed borders; tooltips show parent ID
- **History table**: Job IDs show `gen N` badges for children and `N children` badges for parents. Child rows are indented. Detail panels show Parent, Children, and Generation fields.

## Job ID Convention

Child job IDs include a `contN` suffix indicating generation:

```
worker-20260206-1430-build-api              # Root (gen 0)
worker-20260206-1445-add-validation-cont1   # Child (gen 1)
worker-20260206-1500-add-tests-cont2        # Grandchild (gen 2)
```

## Edge Cases

**Worktree deleted manually**: If someone deletes the worktree directory outside the tool, `/autonomous-continue` will fail with "worktree not found". Re-create it manually or abandon the chain.

**Abandoned parent, completed child**: The child can still be merged or continued. The worktree persists because the child is active.

**Multiple children from same parent**: Allowed, but only one can run at a time (worktree lock). Each child sees the parent's commits plus any earlier sibling's commits (since they're all on the same branch).

**Deep chains**: No hard limit on generation depth. The `contN` suffix in the job ID keeps them identifiable.
