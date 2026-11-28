/** Chart data helpers shared by the Trends and Model Lab pages. */

/**
 * Turn sparse yearly rows into a continuous year range so missing years show up as breaks,
 * never as zeros. Rows for missing years carry explicit nulls.
 * Returns { rows, gaps (missing years inside the range), years (years that exist) }.
 */
export function fillYears(series, keys) {
  const sorted = [...(series ?? [])].sort((a, b) => a.year - b.year)
  if (!sorted.length) return { rows: [], gaps: [], years: [] }
  const byYear = new Map(sorted.map((r) => [r.year, r]))
  const first = sorted[0].year
  const last = sorted[sorted.length - 1].year
  const rows = []
  const gaps = []
  for (let y = first; y <= last; y++) {
    if (byYear.has(y)) {
      rows.push(byYear.get(y))
    } else {
      gaps.push(y)
      rows.push({ year: y, ...Object.fromEntries(keys.map((k) => [k, null])) })
    }
  }
  return { rows, gaps, years: sorted.map((r) => r.year) }
}

/** Rebase each key so its first non-zero value is 100. Keys with no usable base become all null. */
export function indexSeries(rows, keys) {
  const base = {}
  for (const k of keys) {
    const hit = rows.find((r) => r[k] !== null && r[k] !== undefined && Number(r[k]) !== 0)
    base[k] = hit ? Number(hit[k]) : null
  }
  return rows.map((r) => {
    const out = { year: r.year }
    for (const k of keys) {
      const v = r[k]
      out[k] = v === null || v === undefined || base[k] === null ? null : (Number(v) / base[k]) * 100
    }
    return out
  })
}

/** Shorten long axis labels. */
export const truncate = (text, max) => {
  const s = String(text ?? '')
  return s.length > max ? `${s.slice(0, max - 1)}…` : s
}

/** Fixed-decimal en-IN number; em dash for null. */
export function fixed(value, digits = 3) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return Number(value).toLocaleString('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}
