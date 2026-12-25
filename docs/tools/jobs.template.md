# Jobs

The project's own jobs and its Cycle-End Binding. **Project-owned.** The jobs the standard ships are in [STANDARD_JOBS.md](STANDARD_JOBS.md), which also explains the trigger classes. `/maintain` dispatches from both tables; add project jobs here with their trigger class, never to the skill. A check that can fail mechanically is a script that exits non-zero ([Script or Agent](../CREATING_AGENTS.md#script-or-agent)).

## Cycle-End Binding

Full maintenance (`/maintain full`) fires on a real project event, never a calendar date:

- **Cycle-end event:** [Focus close (see `issue-tracker.md`) | release milestone close | pre-release]

## Project Jobs

| Job | Command | Trigger class | Runs when |
|-----|---------|---------------|-----------|
| [Example job — placeholder, replace or delete](#example-job) | `python docs/tools/example.py` | per-change | any change under `src/` |

## Job Details

### Example job

[What the job checks, in one or two sentences.]

1. Run `python docs/tools/example.py`
2. Output: [what a good run prints and what to do with a failure]
