# Team comms channel

File-based coordination for parallel agents/teams working in separate git worktrees.

## Rules

- Check `channel.md` at planning/start of each cycle and before merge-back.
- Post cross-team blockers, interface changes, handoffs, and decisions.
- Keep messages short; link task IDs and files.
- Append new messages; do not rewrite history. Mark your message `Resolved` when done.
- Stable contracts belong in `agent_resources/architecture/` or task files; comms only coordinates.

## Message format

```md
## YYYY. MM. DD. HH:MM - [from] -> [to/all] - topic
- Status: Open | Resolved
- Context: task/milestone/files
- Message: ...
- Action/Decision: ...
```
