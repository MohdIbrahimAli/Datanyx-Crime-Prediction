# Contributing

Project: Problem 1702, spatio-temporal pattern detection and early-warning for urban crime in Telangana. Read first:

- `CLAUDE.md` - rules for agents and people working in this repo
- `docs/PLAN.md` - the plan
- `docs/tasks.md` - open tasks (claim one before starting)
- `docs/workflow.md` and `docs/conventions.md` - how we work

## New machine setup (Windows, PowerShell)

Prerequisites: Python 3.12 or newer (the current venv uses 3.14), Node 20 or newer, Git.

```powershell
git clone <repo-url> datanyx-crime-prediction
cd datanyx-crime-prediction
git checkout feature/app-dashboard

python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
npm --prefix frontend ci
```

`scripts/setup.ps1` does the same steps and is safe to re-run.

Build the database. Do this only once the seed exists (`backend/database/seed.py`). The API also seeds on first start if `data/app.db` is missing.

```powershell
.venv\Scripts\python -m backend.database.seed
```

Run the app (API on http://127.0.0.1:8000, web on http://localhost:5173):

```powershell
scripts/dev.ps1
```

Run all checks before every PR:

```powershell
scripts/check.ps1
```

If PowerShell blocks scripts, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Secrets

- Copy `.env.example` to `.env` and fill only what you need. `.env` is git-ignored. Never commit it.
- Kaggle token: put `kaggle.json` in `%USERPROFILE%\.kaggle\`. Never commit it or paste it in chat.
- If a secret is committed by mistake, tell the team at once so it can be rotated.

## Rules in one list

- Stage explicit paths only. No `git add -A`.
- Contract first for API changes.
- Never edit `data/official/` or `data/raw/` by hand.
- No AI or assistant attribution in commits, code, docs or PRs.
