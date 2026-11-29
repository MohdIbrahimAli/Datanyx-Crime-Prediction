import { useEffect, useState } from 'react'
import { getFilters } from '../api/client.js'

/**
 * Loads GET /api/filters once per page load and caches it at module level.
 * Returns { filters, loading, error }. `filters` is the raw contract object:
 * {districts, police_units, categories, reliability_labels, official_years, news_date_range, tracked_heads}.
 */
let cache = null
let inflight = null

function load() {
  if (cache) return Promise.resolve(cache)
  if (!inflight) {
    inflight = getFilters()
      .then((data) => {
        cache = data
        return data
      })
      .finally(() => {
        inflight = null
      })
  }
  return inflight
}

export function useFilters() {
  const [state, setState] = useState({ filters: cache, loading: !cache, error: null })

  useEffect(() => {
    if (cache) return undefined
    let active = true
    load()
      .then((filters) => active && setState({ filters, loading: false, error: null }))
      .catch(() => active && setState({ filters: null, loading: false, error: 'Could not load filter options.' }))
    return () => {
      active = false
    }
  }, [])

  return state
}
