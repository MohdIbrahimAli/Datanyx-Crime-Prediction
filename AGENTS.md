# Agent instructions

All project instructions for AI coding tools (Claude Code, Codex, Antigravity, Cursor, …) live in [`CLAUDE.md`](CLAUDE.md). Read it first, then `docs/PLAN.md` and `docs/tasks.md`. The same hard rules apply whatever tool you use.

## Runnable agents
Tool-agnostic runbooks. Any agent can execute them; tell your tool "Follow `<path>`".

| Agent | Runbook | Job |
|---|---|---|
| news-extractor | [`agents/news-extractor/AGENT.md`](agents/news-extractor/AGENT.md) | Turn news articles into validated, evidence-backed incident records (workstream C) |

In Claude Code, the same agents are also registered as subagents in `.claude/agents/` (e.g. "use the news-extractor agent").
