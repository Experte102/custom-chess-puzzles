# Agent instructions

These rules apply to every agent working in this repository.

## Communication

- **Brief mode is the default.** Answer shortly and directly. Give detailed explanations only when the user explicitly asks for detail or the deliverable itself requires it (plans, task files, documentation).
- Report at the end of a work session: what changed, what verification ran, what is left.

## Task-first work

- Always work on an existing task in `agent_resources/tasks/`. Do not make ad-hoc changes outside a task.
- If no task covers the request, create one there first (use `agent_resources/tasks/example_task.md` as the template), then start work on it.
- When work maps to a milestone requirement, reference its ID from the per-milestone files under `agent_resources/milestones/` (linked from `agent_resources/milestones_specification.md`). Not all tasks belong to a milestone: tooling, docs, and maintenance can be standalone tasks.
- When starting a task, set its `Status` to `In progress` and add a dated log entry.
- Follow the development cycle in `agent_resources/agent_workflow.md`.
- Before finishing, update the relevant documentation/readmes and the task file (status, logs, description if needed).
- Commit locally at the end of a cycle. Push only when a remote is configured; version control is local for now.

## Git workflow (parallel development)

- Use **git worktrees** for real parallelism (one branch cannot be checked out in two worktrees). Before starting, update local `master`/`main` (fetch/pull if a remote exists), then create a worktree+branch: `git worktree add ..\<wt-name> -b task/<id>-<slug> master` (or switch to an existing branch in a dedicated worktree). Do not develop directly on `master`/`main`.
- Keep work scoped to the task/branch/worktree. Commit locally on your branch. Use per-worktree environments/dependencies as needed; do not break other worktrees.
- Do not run `pip install -e` from a worktree into a shared `.venv`: it rewrites `__editable__*.pth` to point at the worktree and breaks `import chess_puzzles` once the worktree is removed. Use `PYTHONPATH=src` or a dedicated worktree venv. If a shared `.venv` was overwritten, restore it from the main checkout (`pip install -e ".[dev]"`) and verify with `scripts/check_env.py`.
- Check `agent_resources/comms/channel.md` at cycle start and before merge-back; post cross-team blockers/interface changes.
- Before merging back, integrate latest `master`/`main` into your branch, resolve any conflicts, rerun relevant tests, and review again. Then merge into up-to-date `master`/`main` only after fully complete. Remove the worktree when done (`git worktree remove <path>`).
- Do not merge with unresolved conflicts or unverified conflict resolution.

## Milestones are living guidelines

- Milestone requirements can and will change as exploration and testing reveal what works. Treat them as useful guidelines, not fixed contracts; stay flexible and update the relevant milestone file and its changelog when scope changes.
- Every milestone has its own file in `agent_resources/milestones/`. Its Related tasks section may list only tasks that actually exist; finished tasks stay listed. A planning agent adds planned tasks when breaking a milestone down; do not pre-list speculative tasks.

## Testing, logging, debugging (high priority)

- The test/log/debug environment must stay easy to use and maintained: `agent_resources/testing_logging_debugging.md`.
- If any agent needs better testing or debugging tooling, add a task and improve the environment. Do not work around poor tooling in silence.

## Project basics

- Stack: Python 3.11+, FastAPI + Jinja2 server-rendered UI, SQLite, `python-chess`; no frontend build step.
- Layout: `src/chess_puzzles/{core,data,web}` (pure rules / persistence + bundled data / web adapters), `data/puzzles.csv.zst` (bundled curated puzzles), `tests/`.
- Product direction: `agent_resources/project_specification.md`. Architecture contracts: `agent_resources/architecture/`.
- Canonical build/test/smoke commands: `agent_resources/testing_logging_debugging.md` and the root `README.md`.
- Document the canonical build/test/smoke commands in `agent_resources/testing_logging_debugging.md` and the root `README.md`.
