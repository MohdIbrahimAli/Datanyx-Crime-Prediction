/** Formatting helpers. All numbers use Indian digit grouping; all dates use Asia/Kolkata. */

const TZ = 'Asia/Kolkata'
const isNil = (v) => v === null || v === undefined || Number.isNaN(v)

/** 1234567 -> "12,34,567". Returns an em dash for null/NaN. */
export function formatNumber(value, maxFractionDigits = 0) {
  if (isNil(value)) return '—'
  return Number(value).toLocaleString('en-IN', { maximumFractionDigits: maxFractionDigits })
}

/** Compact Indian style: 27230 -> "27.2K", 1.2e7 -> "1.2Cr". */
export function formatCompact(value) {
  if (isNil(value)) return '—'
  const n = Number(value)
  const abs = Math.abs(n)
  if (abs >= 1e7) return `${(n / 1e7).toFixed(1)}Cr`
  if (abs >= 1e5) return `${(n / 1e5).toFixed(1)}L`
  if (abs >= 1e3) return `${(n / 1e3).toFixed(1)}K`
  return formatNumber(n)
}

/** Percent from a value already in percent units: 601.9 -> "601.9%". `signed` adds a leading +. */
export function formatPercent(value, { digits = 1, signed = false } = {}) {
  if (isNil(value)) return '—'
  const n = Number(value)
  const sign = signed && n > 0 ? '+' : ''
  return `${sign}${n.toLocaleString('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: 0 })}%`
}

const toDate = (value) => {
  if (isNil(value)) return null
  const d = value instanceof Date ? value : new Date(value)
  return Number.isNaN(d.getTime()) ? null : d
}

/** "29 Nov 2026" in IST. */
export function formatDate(value) {
  const d = toDate(value)
  if (!d) return '—'
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: TZ })
}

/** "29 Nov 2026, 4:12 pm" in IST. */
export function formatDateTime(value) {
  const d = toDate(value)
  if (!d) return '—'
  return d.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
    timeZone: TZ,
  })
}

/** "3 days ago", "2 hours ago", "just now". Falls back to a date after 30 days. */
export function formatRelative(value, now = Date.now()) {
  const d = toDate(value)
  if (!d) return '—'
  const secs = Math.round((now - d.getTime()) / 1000)
  if (secs < 0) return formatDate(d)
  if (secs < 60) return 'just now'
  if (secs >= 86400 * 30) return formatDate(d)
  let label = 'minute'
  let div = 60
  if (secs >= 86400) {
    label = 'day'
    div = 86400
  } else if (secs >= 3600) {
    label = 'hour'
    div = 3600
  }
  const n = Math.floor(secs / div)
  return `${n} ${label}${n === 1 ? '' : 's'} ago`
}

/** Period label: "2024" stays; "2026-11-22..2026-11-28" becomes "22 Nov – 28 Nov 2026". */
export function formatPeriod(period) {
  if (!period) return '—'
  const text = String(period)
  if (!text.includes('..')) return text
  const [a, b] = text.split('..')
  const da = toDate(`${a}T00:00:00+05:30`)
  const db = toDate(`${b}T00:00:00+05:30`)
  if (!da || !db) return text
  const short = da.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', timeZone: TZ })
  return `${short} – ${formatDate(db)}`
}
