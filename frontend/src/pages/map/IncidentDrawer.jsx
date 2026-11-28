import { useEffect, useRef, useState } from 'react'
import { ExternalLink, X } from 'lucide-react'
import { getIncident } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ReliabilityBadge from '../../components/ReliabilityBadge.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import { formatDate, formatDateTime, formatRelative } from '../../utils/format.js'
import { headlineOf, placeOf, precisionText } from './mapUtils.js'

const MINUS = '−'
const REASON = /^(.*?)\s*\(([+\-−]\s?\d+)\)\s*$/

function Reason({ text }) {
  const m = REASON.exec(text)
  if (!m) return <li className="text-sm text-slate-700">{text}</li>
  const negative = m[2].startsWith('-') || m[2].startsWith(MINUS)
  return (
    <li className="flex items-start justify-between gap-3 text-sm text-slate-700">
      <span>{m[1]}</span>
      <span
        className={`shrink-0 rounded-md px-1.5 py-0.5 text-xs font-semibold tabular-nums ring-1 ring-inset ${
          negative ? 'bg-danger-50 text-danger-700 ring-danger-600/20' : 'bg-ok-50 text-ok-700 ring-ok-600/20'
        }`}
      >
        {m[2].replace('-', MINUS)}
      </span>
    </li>
  )
}

function Field({ label, children }) {
  if (!children) return null
  return (
    <div className="min-w-0">
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 break-words text-sm text-slate-800">{children}</dd>
    </div>
  )
}

function SectionTitle({ children }) {
  return <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{children}</h3>
}

function Body({ incident, onSelect }) {
  const place = [placeOf(incident), incident.police_unit, incident.district]
    .filter((v, idx, arr) => v && arr.indexOf(v) === idx)
    .join(', ')
  const reasons = incident.reliability_reasons ?? []
  const sources = incident.sources ?? []
  const related = incident.related ?? []
  const score = incident.reliability_score
  const barColor = { confirmed: 'bg-ok-600', likely: 'bg-warn-600', unverified: 'bg-danger-600' }[incident.reliability_label] ?? 'bg-slate-400'

  return (
    <div className="space-y-5">
      <h2 className="text-base font-semibold leading-snug text-slate-900">
        {incident.url ? (
          <a href={incident.url} target="_blank" rel="noopener noreferrer" className="text-slate-900 hover:text-accent-700 hover:underline">
            {incident.title}
            <ExternalLink size={13} className="ml-1 inline align-baseline text-slate-400" aria-hidden="true" />
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        ) : (
          incident.title
        )}
      </h2>

      {incident.summary_1line && <p className="text-sm leading-relaxed text-slate-700">{incident.summary_1line}</p>}

      {incident.evidence_quote && (
        <figure className="border-l-4 border-accent-200 bg-slate-50 px-3 py-2">
          <blockquote className="text-sm italic leading-relaxed text-slate-700">&ldquo;{incident.evidence_quote}&rdquo;</blockquote>
          <figcaption className="mt-1 text-xs text-slate-500">Quoted from the report as evidence of the incident</figcaption>
        </figure>
      )}

      <dl className="grid grid-cols-2 gap-x-4 gap-y-3">
        <Field label="Publisher">{incident.publisher}</Field>
        <Field label="Incident date">{incident.incident_date ? formatDate(incident.incident_date) : null}</Field>
        <Field label="Reported">{incident.occurred_at ? formatDateTime(incident.occurred_at) : null}</Field>
        <Field label="Category">{incident.crime_category}</Field>
        <Field label="Place">{place}</Field>
        <Field label="Location precision">{precisionText(incident.geo_precision)}</Field>
      </dl>

      <section aria-label="Reliability">
        <SectionTitle>Reliability</SectionTitle>
        <div className="flex flex-wrap items-center gap-3">
          <ReliabilityBadge label={incident.reliability_label} score={score} />
          {incident.cluster_size > 1 && (
            <span className="rounded-full bg-accent-50 px-2 py-0.5 text-xs font-medium text-accent-700">
              Reported by {incident.cluster_size} outlets
            </span>
          )}
          {typeof score === 'number' && (
            <div className="h-2 min-w-24 flex-1 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
              <div className={`h-full rounded-full ${barColor}`} style={{ width: `${Math.min(100, Math.max(0, score))}%` }} />
            </div>
          )}
        </div>
        {reasons.length > 0 && (
          <>
            <p className="mt-3 text-sm font-medium text-slate-800">Why this score</p>
            <ul className="mt-1.5 space-y-1.5">
              {reasons.map((r) => (
                <Reason key={r} text={r} />
              ))}
            </ul>
          </>
        )}
      </section>

      {(incident.summary || incident.crime_detail) && (
        <section aria-label="Summary">
          <SectionTitle>Summary</SectionTitle>
          {incident.summary && incident.summary !== incident.summary_1line && (
            <p className="text-sm leading-relaxed text-slate-700">{incident.summary}</p>
          )}
          {incident.crime_detail && <p className="mt-2 text-sm leading-relaxed text-slate-500">{incident.crime_detail}</p>}
        </section>
      )}

      {sources.length > 0 && (
        <section aria-label="Sources">
          <SectionTitle>{`Sources (${sources.length})`}</SectionTitle>
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {sources.map((s, idx) => (
              <li key={`${s.url ?? s.publisher}-${idx}`} className="px-3 py-2 text-sm">
                <p className="font-medium text-slate-800">
                  {s.url ? (
                    <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-accent-700 hover:underline">
                      {s.publisher || 'Source'}
                      <span className="sr-only"> (opens in a new tab)</span>
                    </a>
                  ) : (
                    s.publisher || 'Source'
                  )}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">
                  {formatDateTime(s.published_at)}
                  {s.region_scoped_feed ? ' · Telangana regional feed' : ''}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {related.length > 0 && (
        <section aria-label="Related stories">
          <SectionTitle>Related stories</SectionTitle>
          <p className="mb-2 text-xs text-slate-500">Other reports of the same event.</p>
          <ul className="space-y-1.5">
            {related.map((r) => (
              <li key={r.id}>
                <button
                  type="button"
                  onClick={() => onSelect(r.id)}
                  className="block w-full rounded-lg border border-slate-200 px-3 py-2 text-left hover:bg-slate-50"
                >
                  <span className="line-clamp-2 text-sm font-medium text-slate-900">{headlineOf(r)}</span>
                  <span className="mt-0.5 block text-xs text-slate-500">
                    {[r.publisher, formatRelative(r.occurred_at)].filter(Boolean).join(' · ')}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

/**
 * Incident detail panel from GET /api/incidents/{id}. A bottom sheet on small screens, an in-column
 * panel from lg up. Esc or the close button calls onClose; focus moves in on open and returns to
 * the element that opened it.
 */
export default function IncidentDrawer({ id, onSelect, onClose }) {
  const { data, loading, error, refetch } = useApi((signal) => getIncident(id, signal), [id])
  const panelRef = useRef(null)
  // The element that had focus when the panel opened, so Esc / close can hand focus back to it.
  const [opener] = useState(() => document.activeElement)

  useEffect(() => {
    return () => {
      if (opener && opener !== document.body && opener.isConnected) opener.focus({ preventScroll: true })
    }
  }, [opener])

  useEffect(() => {
    panelRef.current?.focus({ preventScroll: true })
  }, [id])

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  const current = data && data.id === id ? data : null

  return (
    <>
      <div className="fixed inset-0 z-[1900] bg-slate-900/30 lg:hidden" onClick={onClose} aria-hidden="true" />
      <aside
        ref={panelRef}
        role="dialog"
        aria-label="Incident details"
        tabIndex={-1}
        className="fixed inset-x-0 bottom-0 z-[2000] flex max-h-[85vh] flex-col overflow-hidden rounded-t-2xl border border-slate-200 bg-white shadow-2xl outline-none lg:static lg:z-auto lg:max-h-[46rem] lg:rounded-xl lg:shadow-card"
      >
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-2.5">
          <p className="text-sm font-semibold text-slate-900">Incident details</p>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close incident details"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <div className="overflow-y-auto px-4 py-4">
          {!current && loading && <LoadingState label="Loading incident…" height="min-h-48" />}
          {!current && error && <ErrorState message={error} onRetry={refetch} title="Couldn't load this incident" />}
          {current && <Body incident={current} onSelect={onSelect} />}
        </div>
      </aside>
    </>
  )
}
