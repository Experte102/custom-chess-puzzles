# Agent workflow

## General notes

- Tasks live in `agent_resources/tasks/`. One development cycle should aim to finish one task.
- Always work on an existing task. If none exists for the request, create one first from `example_task.md`.
- Milestone work references requirement IDs from the per-milestone files in [milestones/](milestones/) (index: [milestones_specification.md](milestones_specification.md)). Standalone tasks such as tooling, docs, and maintenance need no milestone.
- Milestones are living guidelines: exploration and testing can change them. Update the relevant milestone file and its changelog when scope changes. Its Related tasks section may list only real tasks (finished ones stay); a planning agent adds planned tasks when breaking the milestone down. Do not pre-list speculative tasks.
- Testing/logging/debugging is high priority. See [testing_logging_debugging.md](testing_logging_debugging.md); create a task whenever tooling needs improvement.
- Agents use brief mode by default; see [AGENTS.md](../AGENTS.md).

## Development cycle

1. Planning — read the task and related docs; agree on scope. Check `agent_resources/comms/channel.md`. Update local `master`/`main` (fetch/pull if remote exists), then create a git worktree+branch from it (e.g. `git worktree add ..\wt-task022 -b task/022-git-workflow master`); do not develop directly on `master`/`main`.
2. Implementation (in your worktree/branch).
3. Testing — run the commands documented in [testing_logging_debugging.md](testing_logging_debugging.md).
4. Review.
5. Fix findings.
6. Testing again.
7. Update relevant documents/readmes and prepend `[Done]` to matched requirement lines in the appropriate `milestones/` file if their acceptance criteria pass. Update a milestone's Related tasks entry if the task is listed there. Update the task status and description with dated log entries.
8. Before merge: check comms, integrate latest `master`/`main` into your branch, resolve conflicts, rerun relevant tests, and review again. Then merge into up-to-date `master`/`main` only after fully complete. Remove the worktree when done (`git worktree remove <path>`).
9. Commit locally. Push only when a remote exists; version control is local for now.
