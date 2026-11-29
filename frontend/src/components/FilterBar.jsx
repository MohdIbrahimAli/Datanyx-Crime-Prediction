import { RotateCcw } from 'lucide-react'
import { useFilters } from '../hooks/useFilters.js'
import { EMPTY_FILTERS } from '../utils/filters.js'

const RELIABILITY_FALLBACK = ['confirmed', 'likely', 'unverified']
const RELIABILITY_ACTIVE = {
  confirmed: 'border-ok-600/40 bg-ok-50 text-ok-700',
  likely: 'border-warn-600/40 bg-warn-50 text-warn-700',
  unverified: 'border-danger-600/40 bg-danger-50 text-danger-700',
}

const selectCls =
  'h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-800 shadow-card focus:border-accent-700'
const labelCls = 'mb-1 block text-xs font-medium text-slate-500'

/**
 * Controlled filter row. Options come from GET /api/filters (loaded once, cached).
 *
 * Props:
 *  - value: {district, category, reliability: string[], date_from, date_to} (initial value: EMPTY_FILTERS from utils/filters.js)
 *  - onChange(nextValue): called with a full new value object
 *  - fields: which controls to show, any of "district" | "category" | "reliability" | "dateRange"
 *    (default: all four)
 *  - className
 * The value object maps straight onto /api/incidents params (arrays are comma-joined by api/client.js).
 */
export default function FilterBar({
  value,
  onChange,
  fields = ['district', 'category', 'reliability', 'dateRange'],
  className = '',
}) {
  const { filters } = useFilters()
  const show = (f) => fields.includes(f)
  const set = (patch) => onChange({ ...value, ...patch })
  const labels = filters?.reliability_labels?.length ? filters.reliability_labels : RELIABILITY_FALLBACK
  const range = filters?.news_date_range ?? {}
  const dateOnly = (v) => (v ? String(v).slice(0, 10) : undefined)

  const dirty =
    (show('district') && value.district) ||
    (show('category') && value.category) ||
    (show('reliability') && value.reliability?.length) ||
    (show('dateRange') && (value.date_from || value.date_to))

  const toggleReliability = (label) => {
    const cur = value.reliability ?? []
    set({ reliability: cur.includes(label) ? cur.filter((l) => l !== label) : [...cur, label] })
  }

  return (
    <div
      role="group"
      aria-label="Filters"
      className={`flex flex-wrap items-end gap-x-3 gap-y-3 rounded-xl border border-slate-200 bg-white p-3 shadow-card sm:p-4 ${className}`}
    >
      {show('district') && (
        <div className="min-w-36 flex-1 sm:flex-none">
          <label htmlFor="filter-district" className={labelCls}>District</label>
          <select id="filter-district" className={selectCls} value={value.district ?? ''} onChange={(e) => set({ district: e.target.value })}>
            <option value="">All districts</option>
            {(filters?.districts ?? []).map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
        </div>
      )}

      {show('category') && (
        <div className="min-w-44 flex-1 sm:flex-none">
          <label htmlFor="filter-category" className={labelCls}>Crime category</label>
          <select id="filter-category" className={selectCls} value={value.category ?? ''} onChange={(e) => set({ category: e.target.value })}>
            <option value="">All categories</option>
            {(filters?.news_categories ?? filters?.categories ?? []).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>
      )}

      {show('reliability') && (
        <fieldset className="min-w-0">
          <legend className={labelCls}>Verification</legend>
          <div className="flex flex-wrap gap-1.5">
            {labels.map((l) => {
              const on = (value.reliability ?? []).includes(l)
              return (
                <button
                  key={l}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggleReliability(l)}
                  className={`h-9 rounded-lg border px-3 text-sm font-medium capitalize shadow-card ${
                    on ? (RELIABILITY_ACTIVE[l] ?? 'border-accent-700/40 bg-accent-50 text-accent-700') : 'border-slate-300 bg-white text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {l}
                </button>
              )
            })}
          </div>
        </fieldset>
      )}

      {show('dateRange') && (
        <div className="flex min-w-0 flex-1 items-end gap-2 sm:flex-none">
          <div className="min-w-0 flex-1">
            <label htmlFor="filter-from" className={labelCls}>From</label>
            <input
              id="filter-from"
              type="date"
              className={selectCls}
              value={value.date_from ?? ''}
              min={dateOnly(range.min)}
              max={value.date_to || dateOnly(range.max)}
              onChange={(e) => set({ date_from: e.target.value })}
            />
          </div>
          <div className="min-w-0 flex-1">
            <label htmlFor="filter-to" className={labelCls}>To</label>
            <input
              id="filter-to"
              type="date"
              className={selectCls}
              value={value.date_to ?? ''}
              min={value.date_from || dateOnly(range.min)}
              max={dateOnly(range.max)}
              onChange={(e) => set({ date_to: e.target.value })}
            />
          </div>
        </div>
      )}

      {dirty ? (
        <button
          type="button"
          onClick={() => onChange({ ...EMPTY_FILTERS })}
          className="inline-flex h-9 items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium text-accent-700 hover:bg-accent-50"
        >
          <RotateCcw size={14} aria-hidden="true" />
          Reset
        </button>
      ) : null}
    </div>
  )
}
