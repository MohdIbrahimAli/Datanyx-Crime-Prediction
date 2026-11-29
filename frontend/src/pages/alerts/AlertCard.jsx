import { ArrowRight, History, MapPin, Newspaper, TrendingUp } from 'lucide-react'
import Card from '../../components/Card.jsx'
import SeverityBadge from '../../components/SeverityBadge.jsx'
import { formatNumber, formatPercent, formatPeriod } from '../../utils/format.js'
import { KIND_LABELS, periodYear } from './alertUtils.js'

/** One alert in the feed: what rose, by how much, and (for official surges) when it was first flagged. */
export default function AlertCard({ alert }) {
  const a = alert
  const isNews = a.kind === 'news_volume'
  const year = periodYear(a.period)
  const early = !isNews && a.first_flagged != null && year != null && a.first_flagged < year
  const KindIcon = isNews ? Newspaper : TrendingUp
  const place = [a.scope_name, a.district && a.district !== a.scope_name ? a.district : null].filter(Boolean).join(' · ')

  return (
    <Card as="article" aria-label={a.message} className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
        <SeverityBadge severity={a.severity} />
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
          <KindIcon size={12} aria-hidden="true" />
          {KIND_LABELS[a.kind] ?? a.kind}
        </span>
        <span className="text-xs tabular-nums text-slate-500">{formatPeriod(a.period)}</span>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-5">
        <div className="min-w-0">
          <h3 className="flex flex-wrap items-center gap-x-1.5 text-base font-semibold leading-snug text-slate-900">
            <MapPin size={14} className="shrink-0 text-slate-400" aria-hidden="true" />
            <span>{place || 'Telangana'}</span>
          </h3>
          {a.crime_label && <p className="mt-0.5 text-sm font-medium text-slate-600">{a.crime_label}</p>}
          <p className="mt-2 text-sm leading-relaxed text-slate-700">{a.message}</p>
        </div>

        <div className="shrink-0 sm:text-right">
          <p className="text-3xl font-semibold leading-none tabular-nums text-danger-700">
            {formatPercent(a.change_pct, { digits: 0, signed: true })}
          </p>
          <p className="mt-1.5 flex items-center gap-1.5 text-sm tabular-nums text-slate-600 sm:justify-end">
            <span>{formatNumber(a.baseline)}</span>
            <ArrowRight size={13} className="text-slate-400" aria-hidden="true" />
            <span className="font-semibold text-slate-900">{formatNumber(a.value)}</span>
          </p>
          {a.zscore != null && (
            <p className="mt-0.5 text-xs text-slate-500" title="How many standard deviations above the recent average">
              z-score {formatNumber(a.zscore, 1)}
            </p>
          )}
        </div>
      </div>

      {early && (
        <p className="flex items-start gap-2 rounded-lg border border-accent-200 bg-accent-50 px-3 py-2 text-sm text-accent-900">
          <History size={16} className="mt-0.5 shrink-0 text-accent-700" aria-hidden="true" />
          <span>
            <strong className="font-semibold">First flagged in {a.first_flagged}</strong>
            {` — the system would have raised this ${year - a.first_flagged} ${year - a.first_flagged === 1 ? 'year' : 'years'} before this alert.`}
          </span>
        </p>
      )}
    </Card>
  )
}
