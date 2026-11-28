import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getCategoryTrends } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ChartCard from '../../components/ChartCard.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { formatCompact } from '../../utils/format.js'
import { AXIS_TICK, GRID_STROKE, NEUTRAL, colorAt } from './common/palette.js'
import { fillYears } from './common/chartData.js'
import { breakMarkers, breaksWithin, normalizeBreaks } from './common/breaks.jsx'
import { ChartTooltip, SelectField } from './common/ui.jsx'

const TOP_N = 8
const OTHER = 'Other categories'

/** Official cases per crime category and year (stacked bars; years without data are left empty). */
export default function CategoryMix({ filters }) {
  const [district, setDistrict] = useState('')
  const { data, loading, error, refetch } = useApi((signal) => getCategoryTrends({ district }, signal), [district])

  const districtOptions = [{ value: '', label: 'All of Telangana' }, ...(filters.districts ?? []).map((d) => ({ value: d, label: d }))]

  const chart = useMemo(() => {
    if (!data?.series?.length) return null
    const cats = data.categories ?? []
    const totals = Object.fromEntries(cats.map((c) => [c, data.series.reduce((s, r) => s + (Number(r[c]) || 0), 0)]))
    const ranked = [...cats].sort((a, b) => totals[b] - totals[a])
    const top = ranked.slice(0, TOP_N)
    const rest = ranked.slice(TOP_N)
    const keys = rest.length ? [...top, OTHER] : top
    const series = data.series.map((r) => {
      const out = { year: r.year }
      for (const c of top) out[c] = r[c] ?? null
      if (rest.length) out[OTHER] = rest.reduce((s, c) => s + (Number(r[c]) || 0), 0)
      return out
    })
    const filled = fillYears(series, keys)
    const breaks = filled.years.length ? breaksWithin(normalizeBreaks(data.breaks), filled.years[0], filled.years[filled.years.length - 1]) : []
    return { ...filled, keys, breaks }
  }, [data])

  return (
    <ChartCard
      title="Category mix over time"
      description="How official recorded cases split across crime categories each year. Subtotal rows are excluded."
    >
      <div className="mb-4 max-w-xs">
        <SelectField label="District (pre-2016 parent district)" value={district} onChange={setDistrict} options={districtOptions} />
      </div>
      {data?.provisional && data?.note && <Disclaimer className="mb-4"><strong className="font-semibold text-slate-700">Provisional data.</strong> {data.note}</Disclaimer>}
      {loading && !data ? (
        <LoadingState label="Loading categories…" height="min-h-72" />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : chart ? (
        <>
          <div className="h-80 w-full sm:h-96" role="img" aria-label="Stacked bar chart of official cases by crime category and year">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart.rows} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
                <CartesianGrid stroke={GRID_STROKE} vertical={false} />
                <XAxis dataKey="year" ticks={chart.years} tick={AXIS_TICK} tickLine={false} minTickGap={6} interval="preserveStartEnd" />
                <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={52} tickFormatter={formatCompact} domain={[0, (max) => Math.ceil(max * 1.18)]} />
                <Tooltip
                  cursor={{ fill: '#f1f5f9' }}
                  content={<ChartTooltip showTotal emptyText="No official data published for this year." />}
                />
                {breakMarkers(chart.breaks, { numeric: false })}
                <Legend verticalAlign="bottom" iconType="square" wrapperStyle={{ fontSize: 12, paddingTop: 8 }} />
                {chart.keys.map((k, i) => (
                  <Bar
                    key={k}
                    dataKey={k}
                    stackId="mix"
                    fill={k === OTHER ? NEUTRAL : colorAt(i)}
                    stroke="#ffffff"
                    strokeWidth={0.5}
                    isAnimationActive={false}
                  />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Disclaimer className="mt-3">
            Categories for 2017 onwards come from different NCRB tables than the years up to 2014, so levels across that break are not strictly comparable. Compare shapes within each period.
          </Disclaimer>
          {chart.gaps.length > 0 && (
            <Disclaimer className="mt-3">No official data for {chart.gaps.join(', ')}; those years are left empty rather than shown as zero.</Disclaimer>
          )}
        </>
      ) : (
        <EmptyState title="No category data" message="No official category records for this district." className="min-h-56" />
      )}
    </ChartCard>
  )
}
