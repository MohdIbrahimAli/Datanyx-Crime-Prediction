# Workflow

Rules for a team where several people and agents work at the same time.
Conventions: [conventions.md](conventions.md). Task list: [tasks.md](tasks.md). Owners: [ownership.md](ownership.md).

## Branches

- Base branch today: `feature/app-dashboard`. After the merge PR it becomes `main`.
- Work branches: `ws-<letter>/<short-slug>`, for example `ws-b/gdelt-backfill`. Letters are the workstream IDs in `docs/tasks.md`.
- Small PRs. One task per PR where possible.
- Rebase on the base branch before opening a PR.
- Never force-push a shared branch (the base branch or anyone else's branch). Force-push only your own unmerged work branch, if needed.

## Shared checkout rules (agents in the same folder)

Several agents can share one working folder. To avoid wiping each other's work:

- Never run `git add -A` or `git add .`. Stage explicit paths only, for example `git add backend/nlp/reliability.py tests/test_reliability.py`.
- Never switch branches, reset, stash or clean in a shared folder.
- Edit only files your task owns (see `docs/ownership.md`). If you need a change in someone else's file, ask the owner or write it in `docs/tasks.md`.
- Before committing, run `git status` and `git diff --staged --stat` and check that every staged path is yours.
- Commit often. Uncommitted work can be lost.

## Claiming a task

1. Open `docs/tasks.md`. Pick a task with status `todo`.
2. Set the status to `doing`, add your name or handle, and commit that one-line change first so others see it.
3. When finished set `done` and add the PR link or commit hash.
4. If blocked, set `blocked` and write the reason in the task row.

## Definition of Done

- [ ] `scripts/check.ps1` passes (tests, ruff, lint, build, attribution scan).
- [ ] Docs updated: `docs/api-contract.md` if the API changed, `docs/architecture.md` if the data flow changed, an ADR if you made a design decision.
- [ ] Entry added to `docs/progress-log.md`.
- [ ] Every number you show was checked against its file or table.
- [ ] Nothing placeholder is presented as done. Planned work is labelled "planned".
- [ ] No AI or assistant attribution in commits, code or docs.

## Review checklist

- [ ] Matches the task and touches only related files.
- [ ] Follows `docs/conventions.md` and `docs/data-rules.md`.
- [ ] Contract and code agree (routes, field names, nulls, dates).
- [ ] Tests exist for new logic and run offline.
- [ ] No hand-edited data files, no secrets, no large generated files committed by mistake.
- [ ] UI has loading, empty and error states, works at 375px, and uses colour tokens.
- [ ] Commit messages are imperative and say what was verified.

## Handoff at end of session

Do this before you stop, so the next person needs no chat history. The `handoff` skill (`.claude/skills/handoff`) has the same steps.

1. Update task statuses in `docs/tasks.md`.
2. Append a `docs/progress-log.md` entry: date, what was done, how it was verified, what is next.
3. List the files you own that are uncommitted and commit them with explicit paths.
4. Write open questions in `docs/tasks.md`.
