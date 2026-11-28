import { useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getOfficialTrends } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ChartCard from '../../components/ChartCard.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { formatCompact, formatNumber } from '../../utils/format.js'
import { AXIS_TICK, GRID_STROKE, colorAt } from './common/palette.js'
import { fillYears, indexSeries } from './common/chartData.js'
import { breakMarkers, breaksWithin, normalizeBreaks } from './common/breaks.jsx'
import { ChartTooltip, ChipSelect, Segmented, SelectField } from './common/ui.jsx'

const DEFAULT_UNIT = 'Telangana (state total)'
const DEFAULT_HEADS = ['ndps_drug_cases', 'cyber_crimes_total', 'crimes_against_women_total']

const MODES = [
  { value: 'absolute', label: 'Absolute cases' },
  { value: 'indexed', label: 'Indexed (first year = 100)' },
]

/** Official yearly counts for one police unit and several crime heads. Missing years stay as visible breaks. */
export default function UnitTrend({ filters }) {
  const [unit, setUnit] = useState(DEFAULT_UNIT)
  const [heads, setHeads] = useState(DEFAULT_HEADS)
  const [mode, setMode] = useState('absolute')

  const tracked = useMemo(() => filters.tracked_heads ?? [], [filters.tracked_heads])
  const headKey = heads.join(',')
  const { data, loading, error, refetch } = useApi(
    (signal) => getOfficialTrends({ unit, heads }, signal),
    [unit, headKey],
    { enabled: heads.length > 0 },
  )

  const colorByKey = useMemo(() => Object.fromEntries(tracked.map((h, i) => [h.key, colorAt(i)])), [tracked])
  const unitOptions = useMemo(() => {
    const units = filters.police_units ?? []
    return (units.includes(DEFAULT_UNIT) ? units : [DEFAULT_UNIT, ...units]).map((u) => ({ value: u, label: u }))
  }, [filters.police_units])

  const chart = useMemo(() => {
    if (!data?.series) return null
    const keys = (data.heads ?? []).map((h) => h.key)
    const hasData = (r) => keys.some((k) => r[k] !== null && r[k] !== undefined)
    // Trim leading / trailing years where none of the selected heads has any figure.
    const first = data.series.findIndex(hasData)
    const last = data.series.findLastIndex(hasData)
    const trimmed = first === -1 ? [] : data.series.slice(first, last + 1)
    const filled = fillYears(trimmed, keys)
    const rows = mode === 'indexed' ? indexSeries(filled.rows, keys) : filled.rows
    const emptyHeads = (data.heads ?? []).filter((h) => !filled.rows.some((r) => r[h.key] !== null && r[h.key] !== undefined))
    // Heads whose official figures cover only part of the shown range.
    const partial = (data.heads ?? [])
      .filter((h) => !emptyHeads.includes(h))
      .map((h) => {
        const have = filled.rows.filter((r) => r[h.key] !== null && r[h.key] !== undefined).map((r) => r.year)
        return { label: h.label, from: have[0], to: have[have.length - 1], complete: have.length === filled.years.length }
      })
      .filter((h) => !h.complete)
    const years = filled.years.filter((y) => filled.rows.some((r) => r.year === y && hasData(r)))
    const breaks = filled.years.length ? breaksWithin(normalizeBreaks(data.breaks), filled.years[0], filled.years[filled.years.length - 1]) : []
    return { ...filled, years, rows, keys, emptyHeads, partial, breaks }
  }, [data, mode])

  const indexed = mode === 'indexed'
  const formatValue = (v) => (indexed ? formatNumber(v, 1) : formatNumber(v))

  return (
    <ChartCard
      title="Unit trend"
      description="Official yearly counts from NCRB for one police unit. Pick several crime heads to compare their direction."
    >
      <div className="mb-4 grid grid-cols-1 gap-4 lg:grid-cols-[18rem_1fr_auto] lg:items-end">
        <SelectField label="Police unit" value={unit} onChange={setUnit} options={unitOptions} />
        <ChipSelect
          legend="Crime heads"
          options={tracked.map((h) => ({ value: h.key, label: h.label, color: colorByKey[h.key] }))}
          value={heads}
          onChange={setHeads}
        />
        <Segmented label="Scale" value={mode} onChange={setMode} options={MODES} />
      </div>

      {heads.length === 0 ? (
        <EmptyState title="Choose at least one crime head" message="Select a head above to draw its trend." className="min-h-56" />
      ) : loading && !data ? (
        <LoadingState label="Loading trend…" height="min-h-72" />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : chart && chart.rows.length ? (
        <>
          <div className="h-72 w-full sm:h-96" role="img" aria-label={`Line chart of official yearly counts for ${unit}`}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chart.rows} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
                <CartesianGrid stroke={GRID_STROKE} vertical={false} />
                <XAxis
                  dataKey="year"
                  type="number"
                  domain={['dataMin', 'dataMax']}
                  ticks={chart.years}
                  tick={AXIS_TICK}
                  tickLine={false}
                  minTickGap={6}
                  interval="preserveStartEnd"
                  allowDecimals={false}
                  padding={{ left: 12, right: 16 }}
                />
                <YAxis
                  tick={AXIS_TICK}
                  tickLine={false}
                  axisLine={false}
                  width={52}
                  tickFormatter={(v) => (indexed ? formatNumber(v) : formatCompact(v))}
                />
                <Tooltip
                  content={
                    <ChartTooltip
                      formatValue={formatValue}
                      formatLabel={(y) => (chart.gaps.includes(y) ? `${y}` : `Year ${y}`)}
                      emptyText="No official data published for this year."
                    />
                  }
                />
                {breakMarkers(chart.breaks, { numeric: true })}
                <Legend verticalAlign="top" height={32} iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
                {(data.heads ?? []).map((h) => (
                  <Line
                    key={h.key}
                    type="linear"
                    dataKey={h.key}
                    name={h.label}
                    stroke={colorByKey[h.key] ?? colorAt(0)}
                    strokeWidth={2}
                    dot={{ r: 3 }}
                    activeDot={{ r: 5 }}
                    connectNulls={false}
                    isAnimationActive={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 space-y-1">
            {chart.gaps.length > 0 && (
              <Disclaimer>
                Lines break where official data is missing ({chart.gaps.join(', ')}). Missing years are gaps, not zero cases.
              </Disclaimer>
            )}
            {indexed && <Disclaimer>Indexed view rebases each line to 100 at its first year with a non-zero count, so heads of very different size can be compared by growth.</Disclaimer>}
            {chart.partial.length > 0 && (
              <Disclaimer>
                Official figures cover only part of this range for some heads ({chart.partial.map((h) => `${h.label}: ${h.from}–${h.to}`).join('; ')}). Years outside
                that are blank, not zero.
              </Disclaimer>
            )}
            {chart.emptyHeads.length > 0 && (
              <Disclaimer>No official figures for this unit: {chart.emptyHeads.map((h) => h.label).join(', ')}.</Disclaimer>
            )}
          </div>
        </>
      ) : (
        <EmptyState title="No official data for this unit" message="Try another police unit or crime head." className="min-h-56" />
      )}
    </ChartCard>
  )
}
