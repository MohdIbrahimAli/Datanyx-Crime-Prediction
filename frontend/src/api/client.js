import axios from 'axios'

/**
 * API client. One small function per route in docs/api-contract.md.
 * baseURL is "" so the Vite dev proxy (/api and /static -> 127.0.0.1:8000) handles routing.
 * Every function resolves to the parsed JSON body (not the axios response).
 * GET functions accept an optional AbortSignal as the last argument.
 */
export const http = axios.create({ baseURL: '', timeout: 20000 })

const get = (url, params, signal) => http.get(url, { params, signal }).then((r) => r.data)

/** Drop null / undefined / '' / empty arrays; join arrays with commas (the contract uses comma lists). */
export function cleanParams(params = {}) {
  const out = {}
  for (const [k, v] of Object.entries(params)) {
    if (v === null || v === undefined || v === '') continue
    if (Array.isArray(v)) {
      if (v.length === 0) continue
      out[k] = v.join(',')
    } else {
      out[k] = v
    }
  }
  return out
}

const q = cleanParams

// Health, overview, filters
export const getHealth = (signal) => get('/api/health', undefined, signal)
// Cited (not computed) reference figures: [{metric, area, period_from, period_to, value_from, value_to, change_pct, source_name, source_url, note}]
export const getOfficialReference = (signal) => get('/api/official-reference', undefined, signal)
export const getOverview = (signal) => get('/api/overview', undefined, signal)
export const getFilters = (signal) => get('/api/filters', undefined, signal)

// Incidents. params: district, category, reliability (array|string), date_from, date_to, geolocated, q, limit
export const getIncidents = (params, signal) => get('/api/incidents', q(params), signal)
export const getIncident = (id, signal) => get(`/api/incidents/${id}`, undefined, signal)

// Map. hexes params: source ('news'|'official'), year, category. districts params: year, head
export const getMapHexes = (params, signal) => get('/api/map/hexes', q(params), signal)
export const getMapDistricts = (params, signal) => get('/api/map/districts', q(params), signal)

// Trends
export const getOfficialTrends = (params, signal) => get('/api/trends/official', q(params), signal) // unit, heads
export const getCategoryTrends = (params, signal) => get('/api/trends/categories', q(params), signal) // district, from_year
export const getSurges = (params, signal) => get('/api/trends/surges', q(params), signal) // from_year, to_year, head, min_value, limit
export const getNewsVsOfficial = (signal) => get('/api/trends/news-vs-official', undefined, signal)

// Alerts. params: severity, kind, scope_name, year, watched_only, limit
export const getAlerts = (params, signal) => get('/api/alerts', q(params), signal)

// Watch zones
export const getWatchZones = (signal) => get('/api/watch-zones', undefined, signal)
export const createWatchZone = (body) => http.post('/api/watch-zones', body).then((r) => r.data) // {name, district, h3_cell?, categories?}
export const deleteWatchZone = (id) => http.delete(`/api/watch-zones/${id}`).then(() => true)

// Models
export const getModels = (signal) => get('/api/models', undefined, signal)
export const getModel = (name, signal) => get(`/api/models/${name}`, undefined, signal)
export const getPredictions = (params, signal) => get('/api/models/predictions', q(params), signal) // model, eval_set
export const getFeatures = (params, signal) => get('/api/models/features', q(params), signal) // top, sort
export const getAreaPerformance = (params, signal) => get('/api/models/area-performance', q(params), signal) // model

// Artifacts and docs
export const getArtifacts = (params, signal) => get('/api/artifacts', q(params), signal) // stage
export const getDocs = (signal) => get('/api/docs', undefined, signal)
export const getDoc = (slug, signal) => get(`/api/docs/${slug}`, undefined, signal)

/** Short human message from an axios error. */
export function errorMessage(err) {
  if (!err) return 'Something went wrong.'
  if (err.response && [502, 503, 504].includes(err.response.status)) {
    return 'Could not reach the data service. Is the backend running?'
  }
  if (err.response) {
    const detail = err.response.data?.detail
    return typeof detail === 'string' ? detail : `The server responded with ${err.response.status}.`
  }
  if (err.code === 'ECONNABORTED') return 'The request timed out.'
  return 'Could not reach the data service. Is the backend running?'
}
