import { RotateCcw } from 'lucide-react'
import { CURRENT, EMPTY_ALERT_FILTERS } from './alertUtils.js'

const selectCls =
  'h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-800 shadow-card focus:border-accent-700'
const labelCls = 'mb-1 block text-xs font-medium text-slate-500'

/** Controlled filter row for the alert feed: severity, kind, year, "only my watch zones". */
export default function AlertFilters({ value, onChange, years, defaultYear }) {
  const set = (patch) => onChange({ ...value, ...patch })
  const dirty = value.severity || value.kind || value.watchedOnly || String(value.year) !== String(defaultYear ?? '')

  return (
    <div
      role="group"
      aria-label="Alert filters"
      className="flex flex-wrap items-end gap-x-3 gap-y-3 rounded-xl border border-slate-200 bg-white p-3 shadow-card sm:p-4"
    >
      <div className="min-w-32 flex-1 sm:flex-none">
        <label htmlFor="alert-severity" className={labelCls}>Severity</label>
        <select id="alert-severity" className={selectCls} value={value.severity} onChange={(e) => set({ severity: e.target.value })}>
          <option value="">All severities</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
        </select>
      </div>

      <div className="min-w-40 flex-1 sm:flex-none">
        <label htmlFor="alert-kind" className={labelCls}>Kind</label>
        <select id="alert-kind" className={selectCls} value={value.kind} onChange={(e) => set({ kind: e.target.value })}>
          <option value="">All kinds</option>
          <option value="official_surge">Official surge</option>
          <option value="news_volume">News volume</option>
        </select>
      </div>

      <div className="min-w-28 flex-1 sm:flex-none">
        <label htmlFor="alert-year" className={labelCls}>Year</label>
        <select id="alert-year" className={selectCls} value={value.year ?? ''} onChange={(e) => set({ year: e.target.value })}>
          <option value={CURRENT}>Current (latest year + live news)</option>
          <option value="">All years</option>
          {years.map((y) => (
            <option key={y} value={y}>{y}</option>
          ))}
        </select>
      </div>

      <label className="flex h-9 cursor-pointer items-center gap-2 text-sm font-medium text-slate-700">
        <input
          type="checkbox"
          checked={value.watchedOnly}
          onChange={(e) => set({ watchedOnly: e.target.checked })}
          className="h-4 w-4 rounded border-slate-300 accent-accent-700"
        />
        Only my watch zones
      </label>

      {dirty ? (
        <button
          type="button"
          onClick={() => onChange({ ...EMPTY_ALERT_FILTERS })}
          className="inline-flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium text-accent-700 hover:bg-accent-50"
        >
          <RotateCcw size={14} aria-hidden="true" />
          Reset
        </button>
      ) : null}
    </div>
  )
}
