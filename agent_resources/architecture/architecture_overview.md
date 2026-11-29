# Architecture overview

TODO: describe the actual modules and data flow once the stack and product scope are chosen. Keep the separation between pure rules/state and side-effectful adapters wherever the stack permits.

## Module boundaries

| Layer | Responsibility | Depends on |
| --- | --- | --- |
| TODO: core logic | TODO: rules, state transitions, pure computation | nothing UI/IO-specific |
| TODO: adapters | TODO: UI, input, persistence, network, external services | core logic |
| TODO: tooling | TODO: scripts, QA harnesses, generators | as needed |

## Data flow

TODO: describe the main flow, for example:

`input/adapter -> pure state transition -> side-effect adapters (render/persist/notify) -> debug/log hooks`

Rules:

- Core rules must not depend on UI or external services; this keeps them testable headlessly.
- Time and randomness are injected explicitly so tests are deterministic.
- Rendering, logging, and debug overlays must not change rules or state.

## Extension points

TODO: list the places future milestones extend (for example data-driven configuration, new entity types, new input sources, new adapters).
