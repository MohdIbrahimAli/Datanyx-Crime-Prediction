import { ReferenceArea } from 'recharts'

/**
 * Series breaks in the official data, defined once. Used when the API does not send its own `breaks` array.
 * `from` and `to` are the last year before and the first year after the break.
 */
export const DEFAULT_BREAKS = [
  { from: 2014, to: 2017, label: 'No data 2015–16 · districts reorganised' },
  { from: 2022, to: 2024, label: 'No data 2023 · IPC → BNS' },
]

const num = (v) => (v === null || v === undefined || v === '' ? NaN : Number(v))

/** Accept the API's `breaks` array in a few plausible shapes; fall back to DEFAULT_BREAKS. */
export function normalizeBreaks(apiBreaks) {
  if (!Array.isArray(apiBreaks) || !apiBreaks.length) return DEFAULT_BREAKS
  const out = apiBreaks
    .map((b) => ({
      from: num(b.from ?? b.from_year ?? b.after ?? b.start),
      to: num(b.to ?? b.to_year ?? b.before ?? b.end),
      label: b.label ?? b.note ?? b.reason ?? 'Series break',
    }))
    .filter((b) => Number.isFinite(b.from) && Number.isFinite(b.to) && b.to > b.from)
  return out.length ? out : DEFAULT_BREAKS
}

/** Keep only breaks that sit inside the year range being drawn. */
export const breaksWithin = (breaks, firstYear, lastYear) => breaks.filter((b) => b.from >= firstYear && b.to <= lastYear)

/** Multi-line, centred label for a break marker (split on " · "). */
function renderBreakLabel(viewBox, label) {
  if (!viewBox) return null
  const lines = String(label).split(' · ')
  const cx = viewBox.x + viewBox.width / 2
  return (
    <text x={cx} y={viewBox.y + 14} textAnchor="middle" fontSize={10} fill="#64748b">
      {lines.map((line, i) => (
        <tspan key={line} x={cx} dy={i === 0 ? 0 : 12}>
          {line}
        </tspan>
      ))}
    </text>
  )
}

/**
 * Shaded marker plus label for each break. `numeric` = true for a numeric year axis (spans from → to);
 * false for a categorical axis where the missing years are empty slots (spans from+1 → to-1).
 */
export function breakMarkers(breaks, { numeric }) {
  return breaks
    .map((b) => {
      const x1 = numeric ? b.from : b.from + 1
      const x2 = numeric ? b.to : b.to - 1
      if (x2 < x1) return null
      return (
        <ReferenceArea
          key={`${b.from}-${b.to}`}
          x1={x1}
          x2={x2}
          fill="#e2e8f0"
          fillOpacity={0.55}
          stroke="#cbd5e1"
          strokeDasharray="3 3"
          ifOverflow="visible"
          label={(props) => renderBreakLabel(props.viewBox, b.label)}
        />
      )
    })
    .filter(Boolean)
}
