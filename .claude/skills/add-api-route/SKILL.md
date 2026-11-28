---
name: add-api-route
description: Use when adding or changing a FastAPI route under /api in this repo (new endpoint, new query parameter, new response field). Walks through the contract-first steps from docs/api-contract.md to the frontend client and tests.
---

# Add an API route

Contract first. Do the steps in order.

Ownership: files in `backend/api/` and `backend/database/` belong to workstream A (app). Check `docs/ownership.md` and `docs/tasks.md` and coordinate with the owner before editing them. Stage explicit paths only.

1. **Contract.** Edit `docs/api-contract.md`: add the route to the table (method, path, query/body, returns) and any new shared object. Rules: all paths under `/api`, ISO-8601 dates, JSON `null` never `NaN`, errors as 404/422.
2. **Schema.** Add the response model in `backend/database/schemas.py`. Optional fields default to `None`.
3. **Router.** Add a function in the matching module in `backend/api/` (or a new module with `router = APIRouter()`). Keep it thin: query the database, shape the result, return. Put calculations in `backend/analytics/`. Respect `docs/data-rules.md` (state-total row, no double counting, exclude `is_crime == false`).
4. **Register.** If you added a new module, import it and add it to the `include_router` loop in `backend/main.py`.
5. **Test.** Add a test in `tests/test_api.py` using FastAPI `TestClient` against the temporary database that file already sets up. Check status code, field names, and that missing values are `null`.
6. **Client.** Add a function in `frontend/src/api/client.js` next to the related ones, taking `(params, signal)`. Never call axios from components.
7. **Verify.** Run `scripts/check.ps1`. Fix failures that come from your change.
8. **Log.** Add an entry to `docs/progress-log.md` and update the task in `docs/tasks.md`.

If a new column is needed, follow the "Add a DB column" recipe in `docs/conventions.md` (the seed rebuilds the database).
