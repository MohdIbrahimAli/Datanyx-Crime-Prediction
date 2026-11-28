# news-extractor agent (workstream C)

A tool-agnostic runbook. Any coding agent with file and terminal access can run it: Claude Code (any account, any device), Codex, Antigravity, Cursor, or a person. It needs no API key; **you, the agent reading this, are the extractor.**

**Job:** turn news articles into validated incident records. Every field must be backed by a verbatim quote from the article.

Read before starting:
- `CLAUDE.md` (hard rules)
- `docs/extraction-schema.md` (**the record format; it wins over anything here**)
- `docs/data-rules.md` (N1–N7)

---

## 0. Setup (once per machine)
```powershell
git pull
python -m venv .venv          # skip if .venv exists
.venv\Scripts\python -m pip install -r requirements.txt
```
On macOS/Linux, use `.venv/bin/python` wherever these instructions say `.venv\Scripts\python`.

## 1. Find work
```powershell
git pull
.venv\Scripts\python scripts/validate_extraction.py batches --size 25
```
- This writes `data/processed/extraction_input/batch_NNN.jsonl` for articles that have no accepted record yet, and prints the paths. If it prints nothing, there is no work, so stop.
- **Only one machine at a time builds batches.** If it created new files, commit and push them immediately (step 4 shows how) before extracting, so other workers see the same batch numbers.
- **Run `batches` only when no batch is pending.** It re-batches every article not yet in `incidents.jsonl`, so running it twice before a merge creates duplicate batches. If that happens, delete the newer unclaimed input files that have no output.
- **Batches include `full_text`** from `data/raw/full_text.jsonl` when its `status` is `ok`. Articles extracted before full text existed are re-extracted under task C-2b, not by this loop.

A batch is **pending** when `data/processed/extraction_input/batch_NNN.jsonl` exists and has no matching `data/processed/extracted/batches/batch_NNN.jsonl` and no claim file.

## 2. Claim a batch (prevents two devices doing the same work)
Create `data/processed/extracted/batches/batch_NNN.claim` containing one line: `<your name or device> <UTC time>`. Then:
```powershell
git add data/processed/extracted/batches/batch_NNN.claim
git commit -m "Claim extraction batch NNN"
git push
```
If the push is rejected, run `git pull` and check whether someone else already claimed that batch. If they did, delete your claim and pick another batch.

## 3. Extract
Read the input file. Each line has `article_id, title, summary, full_text, source_name, url, published_at`. For **each line, in the same order**, write one JSON object on its own line to `data/processed/extracted/batches/batch_NNN.jsonl`, following `docs/extraction-schema.md` exactly.

The rules that cause most rejections:
1. **Evidence is copied, not paraphrased.**
   - `evidence.crime`, `evidence.location` and `evidence.date` must be exact substrings of `title`, `summary` or `full_text`, with the same characters and the same case.
   - If no exact span exists, the field is `null`.
   - `evidence.location` must contain the `locality` string.
2. **No guessing.**
   - If the text doesn't say it, the field is `null`.
   - `police_unit_guess` is null unless the text names the unit.
   - `incident_date` comes from the text; resolve relative days ("on Tuesday") against `published_at` and set `date_precision: "relative"`. Otherwise it is null with `date_precision: "unknown"`.
3. **Not a crime incident** (`is_crime_incident: false` plus a `not_crime_reason`):
   - road accidents with no criminal case
   - speeches, policy, awareness drives
   - statistics roundups
   - court scheduling
   - events outside Telangana (also set `in_telangana: false`)
4. `crime_category` is exactly one of the allowed values in the schema doc.
5. **Privacy:** `summary_1line` is neutral, at most 25 words, and never names a victim of a sexual offence or a minor.
6. `rumour_markers` only lists words that actually appear in the text.
7. **Output only JSONL:** no prose, no markdown fences, one object per input line.

## 4. Validate, retry once, merge
```powershell
.venv\Scripts\python scripts/validate_extraction.py validate data/processed/extracted/batches/batch_NNN.jsonl
```
- **If it reports rejects:** re-extract only those articles once, reading the rejection reasons, and replace their lines. Validate again.
- **If a record still fails:** leave it; merge sends it to `failed.jsonl`. **Never edit a record by hand just to make it pass.**

Then merge:
```powershell
.venv\Scripts\python scripts/validate_extraction.py merge data/processed/extracted/batches/batch_*.jsonl
```
This upserts accepted records into `data/processed/extracted/incidents.jsonl` and writes `validation_report.json` and `failed.jsonl`.

## 5. Spot-check, log, commit
1. **Spot-check:** open 3 random accepted records from your batch next to their articles. Confirm the category, locality and summary are right. Note any error honestly.
2. **Log:** append one line to `docs/progress-log.md`: `YYYY-MM-DD <you>: extraction batch NNN: accepted X, rejected Y, spot-check 3/3 ok (or what was wrong)`.
3. **Commit:**
```powershell
git rm --cached data/processed/extracted/batches/batch_NNN.claim
Remove-Item data/processed/extracted/batches/batch_NNN.claim
git add data/processed/extracted/batches/batch_NNN.jsonl data/processed/extracted/incidents.jsonl data/processed/extracted/validation_report.json data/processed/extracted/failed.jsonl docs/progress-log.md
git commit -m "Extract batch NNN: X accepted, Y failed"
git pull --rebase
git push
```
   - Stage only these paths. Never `git add -A`.
   - Never mention an AI tool in commits.
   - If `incidents.jsonl`, `validation_report.json` or `failed.jsonl` conflicts on pull:
     1. Take the remote copy: `git checkout --theirs <file>`.
     2. Re-run the step 4 `merge` command. It upserts every batch output by `article_id`, so nothing is lost.
     3. `git add` those files, then `git rebase --continue`.
4. **Next:** go back to step 1 until no batch is pending. Then, in `docs/tasks.md`, update the C-2 or C-3 status (and verification note).

## Rules recap
- Edit only these paths:
  - `data/processed/extraction_input/**`
  - `data/processed/extracted/**`
  - your progress-log line
  - your task-board cells
- Report the real counts.
- Accuracy is claimed only from the human-checked gold set (task C-4), never from your own output.
