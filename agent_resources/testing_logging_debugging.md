# Testing, logging, and debugging

**High priority.** This environment must be easy to use and must stay maintained. If a test is awkward to write, a failure is hard to reproduce, or logs are missing, any agent may create a task in `agent_resources/tasks/`, improve the setup, update this file, and commit it. Do not work around bad tooling in silence.

## Current setup

TODO: fill in once the stack is chosen.

- Language/runtime and version:
- Test runner and version:
- Dependency/environment manager:
- Canonical build, test, and smoke commands:
- Headless or non-UI verification mode, if applicable:

## Commands

TODO: replace with real commands for the chosen stack.

```text
<install / environment setup command>
<full test command>
<targeted test command>
<any smoke or QA command>
```

From a clean checkout, these commands must work as written. Keep this section in sync with the root `README.md`.

## Conventions to follow

- One test file per module or feature area; test names state the behaviour, not the implementation.
- Deterministic tests: seed any randomness, pass time/step counts explicitly, and record the seed in failure notes.
- Prefer testing pure logic over UI, network, or rendering. Use a headless/dummy mode only for integration checks.
- Use the standard logging facility of the chosen language (`logger = logging.getLogger(__name__)` in Python). Configure handlers in one place at startup, not inside individual modules.
- Log levels: `DEBUG` for detailed state useful when reproducing a bug, `INFO` for significant events, `WARNING` for recoverable problems, `ERROR` for failures. Avoid `print()` in committed code.
- Include relevant state (for example seed and current step) in debug logs so a failure can be replayed as a test.
- Debug overlays and verbose logging must be toggleable and must not change product rules.

## Maintenance rule

- Any agent can add a task for test/log/debug improvements; treat it as high-priority work, not optional polish.
- When improving the environment: add or update tests, update this document and root `README.md` if commands change, update the related milestone's task list, then commit.
- Keep this document accurate: if a command or convention stops working, fix it in the same task.

## Changelog

- YYYY. MM. DD. — Version 1: template placeholder created.
