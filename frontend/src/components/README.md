# Shared components

Import from `../components/X.jsx`. Tokens live in `src/index.css` (`accent-*` blue, `ok-*` green, `warn-*` amber, `danger-*` red, `shadow-card`). Helpers: `utils/format.js`, `utils/filters.js`, `utils/geo.js`; data: `api/client.js`, `hooks/useApi.js`, `hooks/useFilters.js`.

- `AppShell` (no props): layout route; sidebar nav (drawer under 768 px), top bar with "Last ingested <relative> · N new today" from `/api/health` (falls back to `built_at`), renders `<Outlet />`.
- `PageHeader` `{title, subtitle?, actions?}`: page title block; `actions` is a right-aligned node slot.
- `Card` `{as?='div', padded?=true, className?}`: white rounded-xl bordered surface.
- `KpiCard` `{label, value, sublabel?, icon?, tone?='neutral'|'accent'|'ok'|'warn'|'danger'}`: headline number; `value` is pre-formatted.
- `SurgeCard` `{label, fromYear, fromValue, toYear, toValue, changePct}`: from -> to counts with years and a red change pill.
- `ReliabilityBadge` `{label:'confirmed'|'likely'|'unverified', score?}`: green/amber/red pill with icon and optional score.
- `SeverityBadge` `{severity:'high'|'medium'}`: red/amber pill.
- `FilterBar` `{value, onChange, fields?=['district','category','reliability','dateRange']}`: controlled; `value` = `{district, category, reliability:[], date_from, date_to}` (start from `EMPTY_FILTERS` in `utils/filters.js`); options cached from `/api/filters`; pass the value straight to `getIncidents` (arrays are comma-joined).
- `CitedBadge` `{source, url?, className?}`: dashed "Cited: <source>" tag (new-tab link when `url`); put next to any figure from `/api/official-reference`. Cited = dashed neutral, computed = solid accent (see Overview).
- `ChartCard` `{title, description?, actions?, className?}`: titled card around a chart/table; give the chart its own height.
- `DataTable` `{columns, rows, rowKey?='id', initialSort?, onRowClick?, emptyMessage?, caption?}`: compact sortable table; column = `{key, header, render?(row), sortable?, sortValue?(row), numeric?, align?, className?, width?}`; scrolls horizontally inside itself.
- `MarkdownView` `{markdown | children, className?}`: GitHub-flavoured markdown (tables) with prose styling; raw HTML not rendered.
- `BaseMap` `{height?='28rem', center?, zoom?, className?, ariaLabel?, scrollWheelZoom?=false, children}`: react-leaflet map on Esri Light Gray Canvas centred on Telangana; put `GeoJSON`/`CircleMarker` layers as children (default marker PNGs are not bundled, so avoid `Marker` without a custom icon).
- `LoadingState` `{label?, height?='min-h-40', className?}`: spinner with `role="status"`.
- `ErrorState` `{message?, onRetry?, title?, className?}`: error panel with retry button; pass `refetch` from `useApi`.
- `EmptyState` `{title?, message?, icon?, action?, className?}`: empty / placeholder panel.
- `Disclaimer` `{children, className?}`: small muted info note for provenance and caveats.

## Hooks and helpers
- `useApi(fn, deps, {enabled?})` -> `{data, loading, error, refetch}`; `fn(signal)` should return an `api/client.js` call, e.g. `useApi((s) => getIncidents(filters, s), [filters])`.
- `useFilters()` -> `{filters, loading, error}` (cached `/api/filters`).
- `format.js`: `formatNumber` (en-IN grouping), `formatCompact`, `formatPercent(v, {digits, signed})`, `formatDate`, `formatDateTime`, `formatRelative`, `formatPeriod` (all dates in Asia/Kolkata; null -> em dash).
