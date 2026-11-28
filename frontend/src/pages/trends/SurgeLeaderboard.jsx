import { useMemo, useState } from 'react'
import { getSurges } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ChartCard from '../../components/ChartCard.jsx'
import DataTable from '../../components/DataTable.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { formatNumber, formatPercent } from '../../utils/format.js'
import { Pill, SelectField } from './common/ui.jsx'

const pickYear = (years, preferred, fallbackIdx) => (years.includes(preferred) ? preferred : (years[fallbackIdx] ?? preferred))

/** Ranked list of police unit x crime head pairs with the sharpest rise between two official years. */
export default function SurgeLeaderboard({ filters }) {
  const years = useMemo(() => filters.official_years ?? [], [filters.official_years])
  const [fromYear, setFromYear] = useState(() => pickYear(years, 2022, Math.max(years.length - 2, 0)))
  const [toYear, setToYear] = useState(() => pickYear(years, 2024, years.length - 1))
  const [head, setHead] = useState('')

  const valid = Number(fromYear) < Number(toYear)
  const { data, loading, error, refetch } = useApi(
    (signal) => getSurges({ from_year: fromYear, to_year: toYear, head, limit: 15 }, signal),
    [fromYear, toYear, head],
    { enabled: valid },
  )

  const yearOptions = years.map((y) => ({ value: String(y), label: String(y) }))
  const headOptions = [{ value: '', label: 'All crime heads' }, ...(filters.tracked_heads ?? []).map((h) => ({ value: h.key, label: h.label }))]

  const rows = useMemo(() => (data ?? []).map((r, i) => ({ ...r, rank: i + 1 })), [data])
  const maxChange = Math.max(1, ...rows.map((r) => Number(r.change_pct) || 0))

  const columns = [
    { key: 'rank', header: '#', numeric: true, width: '3rem' },
    { key: 'police_unit', header: 'Police unit', className: 'font-medium text-slate-900' },
    { key: 'head_label', header: 'Crime head' },
    {
      key: 'from_value',
      header: 'From → to',
      numeric: true,
      sortValue: (r) => r.to_value,
      render: (r) => (
        <span className="whitespace-nowrap">
          {formatNumber(r.from_value)} → <span className="font-medium text-slate-900">{formatNumber(r.to_value)}</span>
        </span>
      ),
    },
    {
      key: 'change_pct',
      header: 'Change',
      align: 'left',
      render: (r) => (
        <div className="flex min-w-44 items-center gap-2">
          <Pill tone={r.change_pct > 0 ? 'danger' : 'neutral'} className="min-w-16 justify-center tabular-nums">
            {formatPercent(r.change_pct, { signed: true })}
          </Pill>
          <span className="hidden h-2 flex-1 overflow-hidden rounded-full bg-slate-100 sm:block" aria-hidden="true">
            <span className="block h-full rounded-full bg-danger-600/70" style={{ width: `${Math.max(2, (Math.max(r.change_pct, 0) / maxChange) * 100)}%` }} />
          </span>
        </div>
      ),
    },
  ]

  return (
    <ChartCard
      title="Surge leaderboard"
      description={`Largest rises in official counts between ${fromYear} and ${toYear}. Units with very small counts are filtered out so tiny numbers do not dominate.`}
    >
      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-[8rem_8rem_18rem]">
        <SelectField label="From year" value={String(fromYear)} onChange={(v) => setFromYear(Number(v))} options={yearOptions} />
        <SelectField label="To year" value={String(toYear)} onChange={(v) => setToYear(Number(v))} options={yearOptions} />
        <SelectField label="Crime head" value={head} onChange={setHead} options={headOptions} className="col-span-2 sm:col-span-1" />
      </div>

      {!valid ? (
        <p role="alert" className="rounded-lg bg-slate-50 px-3 py-6 text-center text-sm text-slate-600">
          Choose a “from” year earlier than the “to” year.
        </p>
      ) : loading && !data ? (
        <LoadingState label="Ranking surges…" height="min-h-56" />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : (
        <DataTable
          caption={`Surge leaderboard from ${fromYear} to ${toYear}`}
          rows={rows}
          columns={columns}
          rowKey={(r) => `${r.police_unit}|${r.head}`}
          initialSort={{ key: 'change_pct', dir: 'desc' }}
          emptyMessage="No surges meet the threshold for this selection."
        />
      )}
      <Disclaimer className="mt-3">
        Percent change is computed from official NCRB counts of registered cases. A rise can reflect better reporting or registration as well as more crime.
      </Disclaimer>
    </ChartCard>
  )
}
