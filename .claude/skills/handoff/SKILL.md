---
name: handoff
description: Use at the end of a work session, or when stopping, switching tasks or handing work to another person or agent. Records state in docs so the next session needs no chat history, and commits the files you own.
---

# End-of-session handoff

Do all steps. Do not rely on chat history; the next person will not have it.

1. **Tasks.** In `docs/tasks.md`, set the status of every task you touched (`todo`, `doing`, `blocked`, `done`). Add the PR link or commit hash to finished ones.
2. **Progress log.** Append an entry at the bottom of `docs/progress-log.md` with: date, what was done, how it was verified (commands and key results), and what is next.
3. **Open questions.** Write unresolved questions and blockers in `docs/tasks.md` under the relevant task.
4. **Uncommitted files.** Run `git status`. List the files you own that are uncommitted. Do not touch files owned by others.
5. **Commit.** Stage explicit paths only (never `git add -A` or `git add .`). Check `git diff --staged --stat`. Commit with an imperative subject of at most 72 characters and a body that says what was verified. No AI or assistant attribution.
6. **Check.** Run `scripts/check.ps1` before the commit and report the result honestly in the log, including failures you did not cause.
7. **No placeholder claims.** Anything not built or not verified is written as "planned" or "not verified". Never describe it as done.
