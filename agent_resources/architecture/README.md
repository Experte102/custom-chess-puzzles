# Architecture

Authoritative contracts for the project's foundations. Keep these docs concise and practical; they describe boundaries other agents rely on when working in parallel.

## Documents

- [architecture_overview.md](architecture_overview.md) — module boundaries and data flow.
- [coding_guidelines.md](coding_guidelines.md) — conventions for code, tests, and logging.
- [contracts.md](contracts.md) — stable interfaces and data shapes shared across modules/teams.

## Rules

- If a contract changes, update the relevant document in the same task and post a note in [../comms/channel.md](../comms/channel.md).
- Do not let implementation silently diverge from these docs; fix the docs or the code, never leave them inconsistent.
- Stable contracts belong here, not in the comms channel, which is only for coordination.
