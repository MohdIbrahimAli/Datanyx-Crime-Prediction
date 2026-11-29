/** Helpers shared by the Alerts page components (no React here). */

/** `year: null` means "use the default year" (latest official year); '' means "All years". */
/** Year-select value for the default view: latest official year plus live news-volume alerts. */
export const CURRENT = 'current'

export const EMPTY_ALERT_FILTERS = { severity: '', kind: '', year: null, watchedOnly: false }

export const KIND_LABELS = {
  official_surge: 'Official surge',
  news_volume: 'News volume',
}

export const SEVERITY_COLORS = {
  high: '#dc2626',
  medium: '#d97706',
}

/** Year an alert belongs to: "2024" -> 2024, "2026-11-22..2026-11-28" -> 2026. */
export function periodYear(period) {
  const year = Number.parseInt(String(period ?? '').slice(0, 4), 10)
  return Number.isFinite(year) ? year : null
}

/** Marker radius in px, growing with the size of the rise (square-root scale, capped). */
export function alertRadius(changePct) {
  const pct = Number.isFinite(changePct) ? Math.max(0, changePct) : 0
  return Math.min(22, 5 + Math.sqrt(pct) * 0.9)
}

/**
 * Extract a readable message from a failed create / delete call. FastAPI sends either a string
 * `detail` or a list of {loc, msg} validation errors.
 */
export function apiErrorText(err, fallback) {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d) => {
        const field = Array.isArray(d.loc) ? d.loc[d.loc.length - 1] : null
        return field && field !== 'body' ? `${field}: ${d.msg}` : d.msg
      })
      .join('. ')
  }
  return fallback
}
