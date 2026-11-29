import { useId } from 'react'
import { formatNumber } from '../../../utils/format.js'

/** Page section with a heading, matching the Overview rhythm. */
export function Section({ id, kicker, title, badge, children, className = 'mt-10' }) {
  return (
    <section aria-labelledby={id} className={className}>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
        <div>
          {kicker && <p className="text-xs font-semibold uppercase tracking-wide text-accent-700">{kicker}</p>}
          <h2 id={id} className="text-xl font-semibold tracking-tight text-slate-900">{title}</h2>
        </div>
        {badge && <p className="text-xs font-medium text-slate-500">{badge}</p>}
      </div>
      {children}
    </section>
  )
}

const controlCls =
  'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 shadow-sm hover:border-slate-400 disabled:opacity-50'

/** Labelled native select. options: [{ value, label }]. */
export function SelectField({ label, value, onChange, options, className = '' }) {
  const id = useId()
  return (
    <div className={`flex min-w-0 flex-col gap-1 ${className}`}>
      <label htmlFor={id} className="text-xs font-medium text-slate-600">{label}</label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)} className={`${controlCls} max-w-full`}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </div>
  )
}

/** Segmented toggle (single choice). options: [{ value, label }]. */
export function Segmented({ label, value, onChange, options, className = '' }) {
  return (
    <div role="group" aria-label={label} className={`inline-flex max-w-full flex-wrap gap-1 rounded-lg bg-slate-100 p-1 ${className}`}>
      {options.map((o) => {
        const active = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(o.value)}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
              active ? 'bg-white text-accent-800 shadow-sm ring-1 ring-slate-200' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            {o.label}
          </button>
        )
      })}
    </div>
  )
}

/** Multi-select as checkbox chips. options: [{ value, label, color? }]; value: array of selected values. */
export function ChipSelect({ legend, options, value, onChange }) {
  const toggle = (v) => {
    const next = value.includes(v) ? value.filter((x) => x !== v) : [...value, v]
    onChange(options.map((o) => o.value).filter((x) => next.includes(x)))
  }
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1 text-xs font-medium text-slate-600">{legend}</legend>
      <div className="flex flex-wrap gap-1.5">
        {options.map((o) => {
          const checked = value.includes(o.value)
          return (
            <label
              key={o.value}
              className={`inline-flex cursor-pointer items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent-700 ${
                checked ? 'border-accent-200 bg-accent-50 text-accent-800' : 'border-slate-200 bg-white text-slate-600 hover:border-slate-300'
              }`}
            >
              <input type="checkbox" className="sr-only" checked={checked} onChange={() => toggle(o.value)} />
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: checked ? o.color : 'transparent', border: `2px solid ${o.color ?? '#94a3b8'}` }}
                aria-hidden="true"
              />
              {o.label}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

/** Small pill. tone: neutral | accent | ok | warn | danger. */
export function Pill({ children, tone = 'neutral', className = '' }) {
  const tones = {
    neutral: 'bg-slate-100 text-slate-700 ring-slate-200',
    accent: 'bg-accent-50 text-accent-800 ring-accent-200',
    ok: 'bg-ok-50 text-ok-700 ring-ok-100',
    warn: 'bg-warn-50 text-warn-700 ring-warn-100',
    danger: 'bg-danger-50 text-danger-700 ring-danger-100',
  }
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${tones[tone]} ${className}`}>
      {children}
    </span>
  )
}

/** Recharts tooltip body. Payload rows with null values are hidden. */
export function ChartTooltip({ active, payload, label, formatValue = formatNumber, formatLabel, emptyText, showTotal = false, renderExtra }) {
  if (!active) return null
  const rows = (payload ?? []).filter((p) => p.value !== null && p.value !== undefined)
  const title = formatLabel ? formatLabel(label, payload) : label
  const total = rows.reduce((s, p) => s + Number(p.value), 0)
  return (
    <div className="max-w-64 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-slate-900">{title}</p>
      {rows.length === 0 ? (
        <p className="text-slate-500">{emptyText ?? 'No data'}</p>
      ) : (
        <ul className="space-y-0.5">
          {[...rows].sort((a, b) => Number(b.value) - Number(a.value)).map((p) => (
            <li key={p.dataKey ?? p.name} className="flex items-center justify-between gap-4">
              <span className="inline-flex items-center gap-1.5 text-slate-600">
                <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: p.color ?? p.payload?.fill }} aria-hidden="true" />
                {p.name}
              </span>
              <span className="font-medium tabular-nums text-slate-900">{formatValue(p.value, p)}</span>
            </li>
          ))}
        </ul>
      )}
      {showTotal && rows.length > 1 && (
        <p className="mt-1 flex justify-between border-t border-slate-100 pt-1 font-medium text-slate-700">
          <span>Total</span>
          <span className="tabular-nums">{formatNumber(total)}</span>
        </p>
      )}
      {renderExtra && payload?.[0]?.payload && <div className="mt-1 border-t border-slate-100 pt-1 text-slate-500">{renderExtra(payload[0].payload)}</div>}
    </div>
  )
}

/** Legend dots for charts where Recharts' own legend does not fit (per-bar colours). */
export function LegendDots({ items }) {
  return (
    <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
      {items.map((it) => (
        <li key={it.label} className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: it.color }} aria-hidden="true" />
          {it.label}
        </li>
      ))}
    </ul>
  )
}
