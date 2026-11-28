import { CircleCheck, CircleHelp, Newspaper, TriangleAlert } from 'lucide-react'
import KpiCard from '../../components/KpiCard.jsx'
import { formatNumber } from '../../utils/format.js'

/** Counts for the current filter: shown, confirmed, likely, unverified. */
export default function SummaryStrip({ total, counts, loading, unverifiedHidden }) {
  const sub = loading ? 'Updating…' : undefined
  return (
    <section aria-label="Summary of incidents shown" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <KpiCard label="Shown" value={formatNumber(total)} sublabel={sub ?? 'Reports matching filters'} icon={Newspaper} tone="accent" />
      <KpiCard label="Confirmed" value={formatNumber(counts.confirmed)} sublabel={sub ?? 'Corroborated'} icon={CircleCheck} tone="ok" />
      <KpiCard label="Likely" value={formatNumber(counts.likely)} sublabel={sub ?? 'Awaiting corroboration'} icon={CircleHelp} tone="warn" />
      <KpiCard
        label="Unverified"
        value={unverifiedHidden ? '—' : formatNumber(counts.unverified)}
        sublabel={unverifiedHidden ? 'Hidden by default' : (sub ?? 'Single or weak source')} icon={TriangleAlert}
        tone="danger"
      />
    </section>
  )
}
