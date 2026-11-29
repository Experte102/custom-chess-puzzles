# Comms channel

Append-only coordination log. Newest at bottom.

Use the message format in [README.md](README.md). Add a message when claiming a task, posting a blocker or interface change, or handing off work. Mark your own messages `Resolved` when done; never rewrite earlier messages.

## 2026. 11. 29. 12:00 - [lead] -> [all] - bootstrap task claimed
- Status: Resolved
- Context: task 001, worktree `wt-task001`, branch `task/001-bootstrap`
- Message: Planning decisions are final: local web app, bundled Lichess puzzles, mastery threshold, four stat areas, single user.
- Action/Decision: Task 001 owns docs, contracts, milestones M0–M4, and tasks 002–006. Do not touch these files in other worktrees.

## 2026. 11. 29. 12:15 - [lead] -> [002,003,004,005,006] - contracts published
- Status: Resolved
- Context: `agent_resources/architecture/contracts.md`, M1–M4 milestone files, task files 002–006
- Message: All shared dict shapes and the `Database` API are fixed for parallel work. M1 and M2 can run in parallel; M3 tasks follow after both merge. Do not change a contract without posting here and editing the doc in the same cycle.
- Action/Decision: Agents implement only their assigned task files; the lead merges branches and updates shared docs centrally.
