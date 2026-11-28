import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage } from '../api/client.js'

/**
 * Fetch data with loading / error state.
 *
 *   const { data, loading, error, refetch } = useApi((signal) => getOverview(signal), [])
 *   const { data } = useApi((signal) => getIncidents(filters, signal), [filters])
 *
 * `fn` receives an AbortSignal; pass it to the api function so stale requests are cancelled.
 * Re-runs when `deps` change (compare objects by reference: memoise filter objects or use primitives).
 * `error` is a short human-readable string or null. Stale responses are ignored.
 * Pass `{ enabled: false }` to skip fetching (e.g. while a required input is missing).
 */
export function useApi(fn, deps = [], { enabled = true } = {}) {
  const [state, setState] = useState({ data: null, loading: enabled, error: null })
  const [tick, setTick] = useState(0)
  const fnRef = useRef(fn)

  useEffect(() => {
    fnRef.current = fn
  })

  useEffect(() => {
    if (!enabled) return undefined
    const controller = new AbortController()
    let active = true
    Promise.resolve()
      .then(() => {
        if (active) setState((s) => (s.loading && !s.error ? s : { ...s, loading: true, error: null }))
        return fnRef.current(controller.signal)
      })
      .then((data) => {
        if (active) setState({ data, loading: false, error: null })
      })
      .catch((err) => {
        if (!active || err?.code === 'ERR_CANCELED') return
        setState((s) => ({ ...s, loading: false, error: errorMessage(err) }))
      })
    return () => {
      active = false
      controller.abort()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- deps are supplied by the caller
  }, [...deps, enabled, tick])

  const refetch = useCallback(() => setTick((t) => t + 1), [])
  return { ...state, refetch }
}
