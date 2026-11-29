# Coding guidelines

Stack-specific rules can be appended here by a task once the stack is chosen.

- Prefer small functions with explicit inputs and outputs; pass state, time, and randomness in rather than reading hidden globals.
- Keep side effects (UI, filesystem, network, clock, randomness) at adapter boundaries so core logic stays deterministic and testable.
- Use data-driven configuration for values that tuning will change; record changes in the relevant milestone changelog.
- Tests describe behaviour, not implementation. Seed randomness, pass time explicitly, and add smoke tests for new tooling.
- Use the standard logging facility, not direct console prints. Configure handlers in one place at startup.
- Debug toggles must be non-invasive: they expose information without changing product rules.
- When a contract changes, update the relevant architecture doc, the task, and the comms channel in the same cycle.
