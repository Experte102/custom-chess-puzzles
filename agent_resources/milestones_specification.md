# Milestones specification (index)

Version 3 (2026. 11. 29). This file is the entry point for milestone scope; the requirements themselves live in one file per milestone under [milestones/](milestones/).

## Mindset: living guidelines, not contracts

- Milestones and their requirements **can and will change** as exploration and testing show what works. Treat every requirement as a good guideline for the future, not a fixed promise.
- Agents must stay flexible. If implementation or testing reveals a better direction, update the relevant milestone file and the changelog with the reason instead of forcing an outdated requirement.
- Do not silently ignore a requirement: change it in writing, then work from the updated version.
- Every milestone has its own file. Its **Related tasks** section lists only tasks that actually exist; finished tasks stay listed. A dedicated planning agent adds planned tasks when breaking the milestone down; do not pre-list speculative tasks.
- **Not all tasks belong to a milestone.** Tooling, documentation, and maintenance can be standalone tasks. Only a planning agent assigns tasks to a milestone.

## Milestone index

| Milestone | Goal | Status | File |
| --- | --- | --- | --- |
| M0 | Project foundation and agent environment | Done | [M0_project_foundation.md](milestones/M0_project_foundation.md) |
| M1 | Bundled puzzle data and storage | Done | [M1_puzzle_data.md](milestones/M1_puzzle_data.md) |
| M2 | Solving core logic | Done | [M2_solving_core.md](milestones/M2_solving_core.md) |
| M3 | Local web application | Done | [M3_web_application.md](milestones/M3_web_application.md) |
| M4 | Verification and documentation | Done | [M4_verification_and_docs.md](milestones/M4_verification_and_docs.md) |
| M5 | Usability and interaction | Done | [M5_usability_and_interaction.md](milestones/M5_usability_and_interaction.md) |
| M6 | Desktop app pivot | In progress | [M6_desktop_app.md](milestones/M6_desktop_app.md) |

## Cross-cutting priority: testing, logging, debugging

The testing/logging/debugging environment is **high priority** and must stay easy to use. See [testing_logging_debugging.md](testing_logging_debugging.md) for commands, conventions, and the right to create improvement tasks. Any agent who needs a better setup should add a task and improve it; do not work around bad tooling in silence.

## How to read the requirements

- Each requirement has a stable ID (`M<milestone>.<requirement>`), a testable statement, and acceptance criteria in its milestone file.
- A requirement is done only when its acceptance criteria pass and automatic tests exist for logic that can be tested without external services or a UI. Mark it by prepending `[Done]` to its line in the milestone file; an unmarked requirement is not done. Record deferrals in the milestone changelog.
- Numeric values are initial targets. Changing a target requires a changelog entry with the reason.
- "Out of scope" items must not be added to a milestone task; create a new requirement instead.

## Creating tasks from milestones

1. A planning agent breaks a milestone into individual tasks and adds them to that milestone's **Related tasks** section. Until then, only tasks that actually exist (for example finished setup work) may be listed; no speculative tasks.
2. Other agents create numbered tasks in `agent_resources/tasks/` using `example_task.md`. When the work maps to milestone requirements, list their IDs, quote the acceptance criteria, and link the milestone file.
3. Work that does not map to a requirement is still valid as a standalone task (for example tooling, docs, or maintenance). Do not invent a milestone requirement just to justify it.
4. Work follows [agent_workflow.md](agent_workflow.md). When a task finishes, mark matched requirements Done in the milestone file; update its Related tasks entry if the task is listed there.
5. Never implement a later milestone's requirement inside an earlier milestone's task.
6. If a requirement changes during testing, update its milestone file first; the planning agent then adjusts the related task list.

## Changelog

- 2026. 11. 29. ? Version 4: added M6 desktop pivot (pygame + python-chess), keeping core/data contracts compatible; web UI retained as legacy.
- 2026. 11. 29. — Final verification passed: 67 pytest tests and ruff clean; M1–M4 marked Done in the index.
- 2026. 11. 29. — M5 completed after tasks 009–011 and final verification (81 tests passed, ruff clean).
- 2026. 11. 29. — Version 3: added M5 for usability and interaction improvements requested by the user; tasks 008–011 created.
- 2026. 11. 29. — Version 2: added milestones M1–M4 for bundled data, core rules, web UI, and verification; product direction from user decisions.
- 2026. 11. 29. — Version 1: template placeholder created with M0 foundation milestone.
