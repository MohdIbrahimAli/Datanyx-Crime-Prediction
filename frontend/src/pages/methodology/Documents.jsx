import { useMemo, useRef, useState } from 'react'
import { getDoc, getDocs } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import Card from '../../components/Card.jsx'
import MarkdownView from '../../components/MarkdownView.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import EmptyState from '../../components/EmptyState.jsx'

const GROUPS = [
  { kind: 'adr', title: 'Decisions (ADRs)' },
  { kind: 'report', title: 'Reports' },
  { kind: 'plan', title: 'Plan' },
]

const isDesktop = () => window.matchMedia('(min-width: 1024px)').matches

/** Decision records and reports: a list on the left, the selected document on the right. */
export default function Documents() {
  const docsState = useApi((signal) => getDocs(signal), [])
  const [picked, setPicked] = useState(null)
  const paneRef = useRef(null)

  const docs = useMemo(() => docsState.data ?? [], [docsState.data])
  const grouped = useMemo(() => {
    const known = GROUPS.map((g) => ({ ...g, items: docs.filter((d) => d.kind === g.kind) }))
    const other = docs.filter((d) => !GROUPS.some((g) => g.kind === d.kind))
    return other.length ? [...known, { kind: 'other', title: 'Other', items: other }] : known
  }, [docs])

  const defaultDoc = docs.find((d) => d.slug?.includes('0001') || d.title?.includes('0001')) ?? docs.find((d) => d.kind === 'adr') ?? docs[0]
  const slug = picked ?? defaultDoc?.slug ?? null
  const docState = useApi((signal) => getDoc(slug, signal), [slug], { enabled: Boolean(slug) })

  const select = (s) => {
    setPicked(s)
    if (!isDesktop()) setTimeout(() => paneRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
  }

  if (docsState.loading && !docsState.data) return <Card><LoadingState label="Loading documents…" height="min-h-48" /></Card>
  if (docsState.error && !docsState.data) return <Card><ErrorState message={docsState.error} onRetry={docsState.refetch} /></Card>
  if (!docs.length) return <Card><EmptyState title="No documents yet" message="Decision records and reports will be listed here." /></Card>

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[18rem_minmax(0,1fr)] lg:items-start">
      <Card as="nav" aria-label="Decisions and reports" className="max-h-80 overflow-y-auto lg:sticky lg:top-4 lg:max-h-[75vh]">
        {grouped.map((g) =>
          g.items.length ? (
            <div key={g.kind} className="mb-4 last:mb-0">
              <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">{g.title}</h3>
              <ul className="space-y-0.5">
                {g.items.map((d) => {
                  const active = d.slug === slug
                  return (
                    <li key={d.slug}>
                      <button
                        type="button"
                        onClick={() => select(d.slug)}
                        aria-current={active ? 'true' : undefined}
                        className={`w-full rounded-lg px-2.5 py-1.5 text-left text-sm leading-snug ${
                          active ? 'bg-accent-50 font-medium text-accent-800' : 'text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        {d.title}
                      </button>
                    </li>
                  )
                })}
              </ul>
            </div>
          ) : null,
        )}
      </Card>

      <Card as="article" ref={paneRef} aria-label="Selected document" className="min-w-0 scroll-mt-4">
        {docState.loading && !docState.data ? (
          <LoadingState label="Loading document…" height="min-h-48" />
        ) : docState.error && !docState.data ? (
          <ErrorState message={docState.error} onRetry={docState.refetch} />
        ) : docState.data ? (
          <MarkdownView markdown={docState.data.markdown} />
        ) : (
          <EmptyState title="Select a document" message="Choose a decision or report from the list." />
        )}
      </Card>
    </div>
  )
}
