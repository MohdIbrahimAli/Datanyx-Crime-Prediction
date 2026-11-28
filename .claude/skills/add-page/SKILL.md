---
name: add-page
description: Use when adding a new page or route to the React frontend in frontend/src (new screen, new nav entry), or when restructuring a page into parts. Covers route, nav, data fetching, UI states and the 375px check.
---

# Add a page

Frontend files belong to workstream A (see `docs/ownership.md`). Coordinate before editing shared files such as `App.jsx` and `components/AppShell.jsx`. Stage explicit paths only.

1. **Data first.** If the page needs new data, add the API route first (skill `add-api-route`) and its function in `frontend/src/api/client.js`.
2. **Page file.** Create `frontend/src/pages/<Name>.jsx`, one component per file, PascalCase, default export. Put its parts in `frontend/src/pages/<name>/` (lower case folder) and helpers in a `.js` file there. Start the page with `PageHeader` from `components/`.
3. **Route.** In `frontend/src/App.jsx` import the page and add a `<Route path="..." element={<Name />} />` inside the `AppShell` route.
4. **Nav.** Add an entry `{ to, label, icon }` to the `NAV` array in `frontend/src/components/AppShell.jsx`. Icons come from `lucide-react`.
5. **Fetch.** Use `useApi((signal) => getX(params, signal), [deps])` from `src/hooks/useApi.js`. Memoise filter objects or use primitives as deps.
6. **States.** Always render all three: `LoadingState` while loading, `ErrorState` on error (with retry via `refetch`), `EmptyState` when the data is empty. Components are in `frontend/src/components/`.
7. **Style.** Tailwind utility classes only. Colours only from the tokens in `src/index.css`. Status colours: green confirmed, amber likely/medium, red unverified/high. Reuse `Card`, `ChartCard`, `KpiCard`, `DataTable`, `FilterBar`, `ReliabilityBadge`, `SeverityBadge` where they fit.
8. **Numbers.** Show nothing hard-coded. Every number comes from the API.
9. **375px check.** Resize the browser to 375px wide. No horizontal scroll, tap targets usable, tables scroll inside their card.
10. **Verify.** Run `scripts/check.ps1` (lint and build must pass). Add a progress-log entry and update `docs/tasks.md`.
