/**
 * Page-local chart colours, defined once for Trends, Model Lab and Methodology.
 * Categorical hues avoid the status colours (green / amber / red are reserved for status).
 */
export const CATEGORICAL = [
  '#2563eb', // blue
  '#0f766e', // teal
  '#7c3aed', // violet
  '#db2777', // pink
  '#0ea5e9', // sky
  '#334155', // slate
  '#4d7c0f', // olive
  '#a21caf', // magenta
]

/** Residual bucket ("Other") and baselines. */
export const NEUTRAL = '#94a3b8'

/** Fixed meaning for the two sides of the news-vs-official comparison. */
export const SERIES = {
  official: CATEGORICAL[0],
  news: CATEGORICAL[2],
}

/** Colour for the i-th item of a categorical set (wraps around). */
export const colorAt = (i) => CATEGORICAL[((i % CATEGORICAL.length) + CATEGORICAL.length) % CATEGORICAL.length]

/** Shared Recharts styling. */
export const AXIS_TICK = { fontSize: 12, fill: '#475569' }
export const GRID_STROKE = '#e2e8f0'
