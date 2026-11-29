# Template guide

This template contains the workflow framework only — no source code, tests, or toolchain config. Use it as the starting commit for a new project.

## 1. Create the project

- Copy this directory to the new project folder (or clone the template repo and remove its remote).
- Ensure the folder is a git repository with an initial commit on `master` or `main`.
- Rename the root `README.md` intro to describe the actual project.

## 2. Fill in the placeholders

Search for `TODO` and replace every placeholder:

| File | Fill in |
| --- | --- |
| `AGENTS.md` → Project basics | Stack, layout, and pointers to project docs. |
| `agent_resources/project_specification.md` | What the project is, goals, non-goals, constraints. |
| `agent_resources/testing_logging_debugging.md` | Real build/test/smoke commands and conventions for the chosen stack. |
| `agent_resources/architecture/*.md` | Module boundaries, coding guidelines, and stable contracts. |
| `README.md` | Setup and run instructions for the project. |

Keep the workflow rules themselves intact — they are the reason for using this template.

## 3. Define milestones

- Copy `agent_resources/milestones/_MILESTONE_TEMPLATE.md` to `M1_<short_name>.md` (and further numbers as needed).
- Give every requirement a stable ID (`M<n>.<r>`) and testable acceptance criteria.
- Keep `Related tasks` empty until a planning agent breaks the milestone into real tasks; list only tasks that actually exist.
- Add each milestone to the index table in `agent_resources/milestones_specification.md` and record the change in its changelog.
- Treat milestones as living guidelines: when scope changes, edit the milestone file and changelog first, then adjust tasks.

## 4. Start the task pipeline

- `001_bootstrap_project.md` is seeded as the first task; adapt it to the real setup work or close it and create new tasks.
- Name tasks `001_short_name.md`, `002_short_name.md`, and so on. IDs must be unique.
- Use `agent_resources/tasks/example_task.md` as the template: short description, long description with acceptance criteria, status, and dated logs.
- Statuses: `Backlog` → `In progress` → `Finished` / `Closed`.

## 5. Add tooling as tasks, not ad-hoc changes

- Test/log/debug tooling is high priority. When the stack is chosen, create a task to set up the test runner, smoke commands, and logging conventions, then update `testing_logging_debugging.md`.
- Any workflow helper scripts (for example a task lister) belong in `scripts/` and should be introduced by a task with tests.

## 6. Run a development cycle

Follow [agent_resources/agent_workflow.md](agent_resources/agent_workflow.md):

1. Read the task and related docs; check `agent_resources/comms/channel.md`.
2. Update `master`/`main`, create a git worktree + branch for the task.
3. Implement, test, review, fix findings, test again.
4. Update docs, milestone `[Done]` markers, and the task's status/logs.
5. Check comms, integrate latest `master`/`main`, rerun tests, review, merge when complete, remove the worktree.
6. Commit locally; push only when a remote is configured.

## Workflow invariants to preserve

- Task-first: no ad-hoc changes outside a task.
- One worktree/branch per task; never develop directly on `master`/`main`.
- Append-only comms channel; post blockers and interface changes, mark messages resolved.
- Milestones are living guidelines with changelogs; `[Done]` only when acceptance criteria pass.
- Standalone tasks (tooling, docs, maintenance) are valid without a milestone.
- Deterministic, headless-first tests; logging over `print()`; debug toggles never change rules.
- Report what changed, what verification ran, and what is left at the end of each session.
