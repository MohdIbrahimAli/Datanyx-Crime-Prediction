---
name: run-extraction-batch
description: Use when asked to run, continue, validate or merge news extraction (workstream C): turning collected articles into evidence-backed incident records. Points to the portable news-extractor runbook.
---

# Run news extraction

Extraction is done by the portable **news-extractor** agent so that any device or tool can run it.

- **Runbook (single source of truth):** `agents/news-extractor/AGENT.md`
- **Record format:** `docs/extraction-schema.md`
- **Tooling:** `scripts/validate_extraction.py batches | validate | merge`

How to run it from Claude Code:
- Delegate with "use the news-extractor agent to process all pending batches". That is the subagent in `.claude/agents/news-extractor.md`, which runs on Haiku.
- Or follow the runbook yourself, step by step.
- To speed up on one machine, run several news-extractor subagents at once, **each on a different claimed batch** (runbook step 2).

Never hand-edit a record to make it pass validation. Report the real accepted and failed counts.
