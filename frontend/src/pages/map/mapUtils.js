/** Helpers shared by the Live Map page components (no React here). */

/** Marker colours follow the status tokens in index.css: green = confirmed, amber = likely, red = unverified. */
export const RELIABILITY_COLORS = {
  confirmed: '#16a34a',
  likely: '#d97706',
  unverified: '#dc2626',
}

export const RELIABILITY_ORDER = ['confirmed', 'likely', 'unverified']

const GOLDEN_ANGLE = 2.399963229728653
/** Spiral step in degrees (about 6 km at the first ring), enough to separate markers at state zoom. */
const JITTER_STEP_DEG = 0.055

const hasCoords = (i) => Number.isFinite(i?.lat) && Number.isFinite(i?.lon) && i?.is_crime !== false

/** Plain-language location precision (geo_precision: locality | unit | district; older builds sent parent_district_centroid). */
export function precisionText(precision) {
  switch (precision) {
    case 'locality':
      return 'Locality named in the report'
    case 'unit':
      return 'Police unit area (approximate)'
    case 'district':
    case 'parent_district_centroid':
      return 'District level (approximate)'
    default:
      return precision ? String(precision).replace(/_/g, ' ') : null
  }
}

/** Headline for list rows: the one-line summary when the extractor produced one, else the article title. */
export const headlineOf = (i) => i.summary_1line || i.title
/** Place label: locality when known, else the place name. */
export const placeOf = (i) => i.locality || i.place_name
/** When it happened: the extracted incident date when present, else when it was published. */
export const whenOf = (i) => i.incident_date || i.occurred_at

/** Only a named locality is precise enough for a pin; unit and district coordinates are area centroids. */
export const isPinnable = (i) => i?.geo_precision === 'locality'

/**
 * Group incidents located only to a district or police unit, one group per centroid.
 * Returns [{key, lat, lon, district, precision, incidents, counts}] sorted largest first.
 */
export function groupAreaIncidents(items) {
  const groups = new Map()
  for (const i of items ?? []) {
    if (!hasCoords(i) || isPinnable(i)) continue
    const key = `${i.lat.toFixed(4)}|${i.lon.toFixed(4)}`
    if (!groups.has(key)) {
      groups.set(key, { key, lat: i.lat, lon: i.lon, district: i.district, precision: i.geo_precision, incidents: [] })
    }
    groups.get(key).incidents.push(i)
  }
  return [...groups.values()]
    .map((g) => ({ ...g, counts: countByReliability(g.incidents) }))
    .sort((a, b) => b.incidents.length - a.incidents.length)
}

/**
 * Place locality-level incidents on the map as pins. Reports can share coordinates, so the nth
 * incident at a given lat/lon is moved along a golden-angle spiral. Deterministic: order is by id.
 * Returns [{incident, position: [lat, lon]}] for incidents that have coordinates.
 */
export function placeIncidents(items) {
  const groups = new Map()
  const placed = []
  const sorted = (items ?? []).filter((i) => hasCoords(i) && isPinnable(i)).sort((a, b) => a.id - b.id)
  for (const incident of sorted) {
    const key = `${incident.lat.toFixed(4)}|${incident.lon.toFixed(4)}`
    const index = groups.get(key) ?? 0
    groups.set(key, index + 1)
    let { lat, lon } = incident
    if (index > 0) {
      const radius = JITTER_STEP_DEG * Math.sqrt(index)
      const angle = index * GOLDEN_ANGLE
      lat += radius * Math.sin(angle)
      // Keep the spiral round on the ground: a degree of longitude is shorter than a degree of latitude.
      lon += (radius * Math.cos(angle)) / Math.cos((lat * Math.PI) / 180)
    }
    placed.push({ incident, position: [lat, lon] })
  }
  return placed
}

/** Newest first; undated reports last. */
export function sortNewest(items) {
  const time = (i) => {
    const t = whenOf(i) ? new Date(whenOf(i)).getTime() : NaN
    return Number.isNaN(t) ? -Infinity : t
  }
  return [...(items ?? [])].sort((a, b) => time(b) - time(a))
}

export function countByReliability(items) {
  const counts = { confirmed: 0, likely: 0, unverified: 0 }
  for (const i of items ?? []) {
    if (i.reliability_label in counts) counts[i.reliability_label] += 1
  }
  return counts
}

export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
}

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

/** Linear interpolation across colour stops; t in [0, 1]. */
export function rampColor(stops, t) {
  const clamped = Math.min(1, Math.max(0, Number.isFinite(t) ? t : 0))
  const pos = clamped * (stops.length - 1)
  const lo = Math.floor(pos)
  const hi = Math.min(stops.length - 1, lo + 1)
  const f = pos - lo
  const a = hexToRgb(stops[lo])
  const b = hexToRgb(stops[hi])
  const mix = a.map((v, i) => Math.round(v + (b[i] - v) * f))
  return `rgb(${mix[0]}, ${mix[1]}, ${mix[2]})`
}

/** Sequential blue for news hexes (light to deep civic blue). */
export const HEX_RAMP = ['#dbeafe', '#93c5fd', '#3b82f6', '#1d4ed8', '#1e3a8a']
/** Quiet slate ramp for the official district choropleth, so it never competes with status colours. */
export const DISTRICT_RAMP = ['#f1f5f9', '#cbd5e1', '#94a3b8', '#64748b', '#334155']
export const NO_DATA_FILL = '#f8fafc'

export function rampGradient(stops) {
  return `linear-gradient(to right, ${stops.join(', ')})`
}

/** [min, max] of a numeric property across GeoJSON features, ignoring nulls. */
export function featureRange(features, prop) {
  let min = Infinity
  let max = -Infinity
  for (const f of features ?? []) {
    const v = f?.properties?.[prop]
    if (typeof v === 'number' && Number.isFinite(v)) {
      min = Math.min(min, v)
      max = Math.max(max, v)
    }
  }
  return min === Infinity ? null : [min, max]
}

/** 0..1 position of value within [min, max]; a flat range maps to the middle. */
export function scaleValue(value, range) {
  if (!range || typeof value !== 'number') return null
  const [min, max] = range
  return max === min ? 0.5 : (value - min) / (max - min)
}

/** Readable label for an official head key such as "total_cognizable_ipc_crimes". */
export function headLabel(key, trackedHeads) {
  if (!key) return ''
  const hit = (trackedHeads ?? []).find((h) => h.key === key)
  if (hit) return hit.label
  const text = String(key).replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}
