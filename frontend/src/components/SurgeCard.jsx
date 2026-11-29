import { ArrowRight, TrendingUp } from 'lucide-react'
import Card from './Card.jsx'
import { formatNumber, formatPercent } from '../utils/format.js'

/**
 * A computed surge. Props: label, fromYear, fromValue, toYear, toValue, changePct (percent units, e.g. 601.9).
 * Shows from -> to counts with years and the change as a red pill (surges are warnings).
 */
export default function SurgeCard({ label, fromYear, fromValue, toYear, toValue, changePct }) {
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-slate-700">{label}</p>
        <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-danger-50 px-2 py-0.5 text-xs font-semibold tabular-nums text-danger-700">
          <TrendingUp size={12} aria-hidden="true" />
          {formatPercent(changePct, { signed: true })}
        </span>
      </div>
      <div className="flex items-end gap-2 tabular-nums">
        <div>
          <p className="text-lg font-semibold text-slate-500 sm:text-xl">{formatNumber(fromValue)}</p>
          <p className="text-xs text-slate-500">{fromYear}</p>
        </div>
        <ArrowRight size={16} className="mb-5 shrink-0 text-slate-400" aria-hidden="true" />
        <div>
          <p className="text-2xl font-semibold text-slate-900 sm:text-3xl">{formatNumber(toValue)}</p>
          <p className="text-xs text-slate-500">{toYear}</p>
        </div>
      </div>
    </Card>
  )
}
