# Bootstrap the project from the template

- Created at: 2026. 11. 29.
- Status: Finished
- Updated at: 2026. 11. 29.

## Short description

Turn the copied agentic workflow template into a ready project: fill in the placeholders, choose the stack, document verification commands, and define the first milestone. This task establishes the environment agents will work in; it does not implement product features.

## Long description

Scope: M0.1–M0.5 in [M0_project_foundation.md](../milestones/M0_project_foundation.md).

Acceptance criteria quoted from the milestone:

- A git repository exists with `AGENTS.md` and the `agent_resources/` index in place; a new agent can find the task folder, workflow, milestone index, comms channel, and test commands from the root README.
- Tasks use `example_task.md`, numbered filenames, documented statuses, and dated logs; at least one real task exists.
- `project_specification.md` and the `architecture/` docs describe purpose, boundaries, and conventions, with no `TODO` placeholders once the stack and scope are chosen.
- Documented test/log/debug commands work from a clean checkout; logging and deterministic-test conventions are in place.
- The milestone index links only to real milestone files and records scope changes in its changelog.

Out of scope: product feature implementation and domain-specific tooling beyond the basic verification commands.

## Acceptance criteria

- All `TODO` placeholders in the template docs are resolved or explicitly deferred with a dated task log entry.
- A clean checkout can run the documented verification commands.
- The first real product milestone exists as a file and is linked in `milestones_specification.md`.

## Logs

- 2026. 11. 29. [Comment] Task seeded by the template.
- 2026. 11. 29. [Status, Backlog -> In progress] Bootstrap started in worktree `wt-task001` on branch `task/001-bootstrap`.
- 2026. 11. 29. [Comment] User decisions applied: local web app, bundled Lichess puzzles, mastery-threshold repetition, four stat areas, single user. M1–M4 and tasks 002–006 created; contracts published.
- 2026. 11. 29. [Comment] Verification: `pytest` (3 passed) and `ruff check .` (all checks passed) in the task worktree with Python 3.14.3; venv install from pyproject succeeded.
- 2026. 11. 29. [Status, In progress -> Finished] M0 requirements marked Done after acceptance checks passed.

## Comments

- Adapt or close this task if the project is an exact copy of an existing stack and no bootstrapping is needed.
