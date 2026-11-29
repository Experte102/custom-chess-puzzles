# M0 — Project foundation

- Status: Done
- Goal: A repository where agents can work in a task-driven, testable way.

This is a living guideline, not a contract. Requirements may change; update this file and its changelog first when scope changes.

## Requirements

- [Done] **M0.1 — Repository and workflow rules.** The project has a git repository, [AGENTS.md](../../AGENTS.md) with mandatory agent rules, and the `agent_resources/` index in place.
  - Acceptance: rules are present and readable; a new agent can find the task folder, workflow, milestone index, comms channel, and test commands from the root README.
- [Done] **M0.2 — Task tracking.** Tasks use [example_task.md](../tasks/example_task.md), numbered filenames, the documented statuses, and dated logs.
  - Acceptance: at least one real task exists and its fields follow the template.
- [Done] **M0.3 — Product and architecture direction.** [project_specification.md](../project_specification.md) and the [architecture/](../architecture/) docs describe the project's purpose, boundaries, and conventions.
  - Acceptance: no `TODO` placeholders remain in these docs once the stack and scope are chosen.
- [Done] **M0.4 — Testing, logging, debugging environment (high priority).** Verification commands work from a clean checkout and are documented in [testing_logging_debugging.md](../testing_logging_debugging.md).
  - Acceptance: documented commands run successfully; logging and deterministic-test conventions are in place. Any agent may extend this via a task.
- [Done] **M0.5 — Milestone governance.** [milestones_specification.md](../milestones_specification.md) indexes the milestones and defines requirement IDs, `[Done]` marking, and task-creation rules.
  - Acceptance: the index links only to real milestone files; changelog entries record any scope changes.

## Related tasks

- [001_bootstrap_project.md](../tasks/001_bootstrap_project.md) — M0.1–M0.5.

## Out of scope

- Implementation of product features.

## Changelog

- 2026. 11. 29. — Version 2: stack and product direction chosen; verification commands documented; M1–M4 added to the index.
- 2026. 11. 29. — Version 1: foundation requirements from the template.
