# Project template — agentic workflow

A language-agnostic starting point for projects that use a task-driven, multi-agent workflow. No implementation stack is prescribed: add source, tests, scripts, and dependency configuration when the project's stack is chosen.

The rules are in [AGENTS.md](AGENTS.md); the full setup instructions are in [TEMPLATE_GUIDE.md](TEMPLATE_GUIDE.md).

## Layout

```text
AGENTS.md                       mandatory rules for every agent
TEMPLATE_GUIDE.md               how to turn this template into a project
agent_resources/
  README.md                     index of agent resources
  agent_workflow.md             development cycle for each task
  project_specification.md      product direction (fill in)
  milestones_specification.md   milestone index and governance rules
  milestones/                   one living requirements file per milestone
  tasks/                        all work items, with example_task.md as template
  architecture/                 module boundaries, coding guidelines, contracts
  comms/                        append-only cross-agent coordination channel
  testing_logging_debugging.md  high-priority test/log/debug environment
```

## Quick start

1. Copy this directory to your new project folder.
2. Follow [TEMPLATE_GUIDE.md](TEMPLATE_GUIDE.md) to fill in the placeholders, define milestones, and create the first real task.

## Development workflow

All work is task-driven and follows [agent_workflow.md](agent_resources/agent_workflow.md). Tasks are tracked in `agent_resources/tasks/`. Agents answer in brief mode by default; see [AGENTS.md](AGENTS.md). Parallel agents work in separate git worktrees and coordinate through `agent_resources/comms/channel.md`.
