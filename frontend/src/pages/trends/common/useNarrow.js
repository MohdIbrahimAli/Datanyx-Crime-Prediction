import { useSyncExternalStore } from 'react'

const QUERY = '(max-width: 639px)'

const subscribe = (cb) => {
  const m = window.matchMedia(QUERY)
  m.addEventListener('change', cb)
  return () => m.removeEventListener('change', cb)
}

/** True under Tailwind's `sm` breakpoint; used to size chart axes. */
export function useNarrow() {
  return useSyncExternalStore(subscribe, () => window.matchMedia(QUERY).matches, () => false)
}
