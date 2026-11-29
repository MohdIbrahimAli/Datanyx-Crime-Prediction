---
name: project-guardrails
description: Use at the start of any work in this repo and before stating any result, number, status or "done". Prevents shallow, invented or overstated work, such as unverified numbers, placeholders reported as finished, or fixing a narrow prompt without checking the system around it. Also use when briefing or reviewing a subagent.
---

# Project guardrails

The goal is a demo judges can trust. One invented number or overstated claim costs more than a missing feature.

## Before you start
1. Read `CLAUDE.md`, then the relevant section of `docs/PLAN.md` and your row in `docs/tasks.md`. Check that your files are yours in `docs/ownership.md`.
2. **Widen a narrow prompt.** Find the requirement in `docs/PLAN.md` that the request serves. Read the code paths and data the change touches, both upstream and downstream, before editing. If the request conflicts with the plan or the data rules, say so before you build.
3. Look for existing code to reuse (`backend/constants.py`, `backend/ingestion/common.py`, `frontend/src/components/`, `frontend/src/api/client.js`) before writing new code.

## While working
- **Numbers:** every figure you write must come from a file or command you ran in this session. Quote the source, for example "`official_crime_stats_clean.csv`, state-total row, 2024". If you didn't compute it, don't state it. Label estimates as estimates.
- **Code claims:** cite `path:line` for any claim about how the code behaves, and read the code before claiming.
- **Data:** follow `docs/data-rules.md`. Never impute timestamps or counts, never sum across datasets or parent+child heads, never present the cited police-review numbers as our computation.
- **No placeholders passed off as finished:** a stub, a TODO, a mocked response, hard-coded demo data or a skipped test is "not done". Say exactly which part is missing.
- **Fail loudly:** don't swallow exceptions or quietly drop rows. Count what you dropped and why, and report it.

## Before saying "done"
1. **Run it.** Run the tests, the script, the page in the browser, or the endpoint with curl/TestClient. Paste the key output.
2. **Re-read the task's "Done when" column** and confirm each part, or name the part that isn't met.
3. Run `scripts/check.ps1` before pushing.
4. **Report weak results plainly**, e.g. "macro-F1 0.31, no better than the persistence baseline". Don't soften them, and don't tune until the numbers look good.
5. Update `docs/tasks.md` and append to `docs/progress-log.md` (see the `handoff` skill).

## Subagents
- **A brief must contain:** the goal, the plan requirement it serves, the files it owns, the files it must not touch, the data rules that apply, a done-checklist, and the verification command.
- **Treat a subagent's report as a claim, not proof.** Open the diff, rerun its verification command, and spot-check its numbers against the data before accepting.
- **LLM-extracted fields** must have an `evidence_quote` that appears verbatim in the source text. Reject anything else; never "fix up" missing evidence by hand.

## Red flags: stop and check
- "This should work" without running it.
- A metric that improved suspiciously after a change to the evaluation code.
- Totals that don't match the official `total_*` heads.
- Copy written for the UI or slides that includes a number you didn't trace.
- Editing a file outside your workstream "just a little".
