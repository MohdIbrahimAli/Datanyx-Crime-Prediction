import { FlaskConical } from 'lucide-react'
import { Pill } from '../trends/common/ui.jsx'

/**
 * Honest, neutral verdict (ADR 0006). Deliberately calm styling: the rigour is the strength,
 * so this is not an alarm.
 */
export default function VerdictPanel({ verdict }) {
  if (!verdict) return null
  return (
    <section aria-labelledby="verdict-title" className="rounded-xl border border-accent-200 bg-accent-50/60 p-4 shadow-card sm:p-6">
      <div className="flex items-start gap-3 sm:gap-4">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-white text-accent-700 ring-1 ring-accent-200" aria-hidden="true">
          <FlaskConical size={20} />
        </span>
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-accent-700">Our verdict</p>
            <Pill tone="neutral">{verdict.deployable ? 'Deployment-ready' : 'Not deployment-ready'}</Pill>
          </div>
          <h2 id="verdict-title" className="mt-1 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{verdict.headline}</h2>
          {verdict.points?.length > 0 && (
            <ul className="mt-3 space-y-1.5 text-sm leading-relaxed text-slate-700 sm:text-[15px]">
              {verdict.points.map((p) => (
                <li key={p} className="flex gap-2">
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent-500" aria-hidden="true" />
                  <span>{p}</span>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-4 text-xs leading-relaxed text-slate-600">
            Reporting results plainly is deliberate: the pipeline uses chronological splits, a leakage audit, baselines and per-area error analysis.
            Live warnings on this site come from surge and news alerts, never from this model.
          </p>
        </div>
      </div>
    </section>
  )
}
