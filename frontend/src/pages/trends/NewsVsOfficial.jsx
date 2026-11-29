import { useMemo } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { getNewsVsOfficial } from '../../api/client.js'
import { useApi } from '../../hooks/useApi.js'
import ChartCard from '../../components/ChartCard.jsx'
import DataTable from '../../components/DataTable.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import Disclaimer from '../../components/Disclaimer.jsx'
import { formatNumber, formatPercent } from '../../utils/format.js'
import { AXIS_TICK, GRID_STROKE, SERIES } from './common/palette.js'
import { truncate } from './common/chartData.js'
import { ChartTooltip } from './common/ui.jsx'
import { useNarrow } from './common/useNarrow.js'

/** Share of crime categories in news coverage vs in official records. Shows coverage bias, not crime rates. */
export default function NewsVsOfficial() {
  const { data, loading, error, refetch } = useApi((signal) => getNewsVsOfficial(signal), [])
  const narrow = useNarrow()

  const rows = useMemo(() => [...(data?.rows ?? [])].sort((a, b) => (b.official_share_pct ?? 0) - (a.official_share_pct ?? 0)), [data])
  const year = data?.official_year
  const newsTotal = rows.reduce((s, r) => s + (r.news_count || 0), 0)

  const columns = [
    { key: 'category', header: 'Category', className: 'font-medium text-slate-900' },
    { key: 'news_count', header: 'News reports', numeric: true, render: (r) => formatNumber(r.news_count) },
    { key: 'news_share_pct', header: 'News share', numeric: true, render: (r) => formatPercent(r.news_share_pct) },
    { key: 'official_cases', header: `Official cases${year ? ` (${year})` : ''}`, numeric: true, render: (r) => formatNumber(r.official_cases) },
    { key: 'official_share_pct', header: 'Official share', numeric: true, render: (r) => formatPercent(r.official_share_pct) },
  ]

  return (
    <ChartCard
      title="News vs official"
      description="Each category's share of news reports compared with its share of official cases."
    >
      <p className="mb-4 rounded-lg bg-accent-50 px-3 py-2 text-sm text-accent-900">
        News here covers only a few days, while official figures are for a full year, so this shows what the media cover, not how often crimes occur.
      </p>
      {loading && !data ? (
        <LoadingState label="Comparing sources…" height="min-h-72" />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={refetch} />
      ) : rows.length ? (
        <>
          <div
            className="w-full"
            style={{ height: Math.max(280, rows.length * (narrow ? 64 : 54) + 70) }}
            role="img"
            aria-label="Grouped bar chart comparing each category's share of news reports and of official cases"
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rows} layout="vertical" margin={{ top: 8, right: 24, bottom: 4, left: 0 }} barCategoryGap="22%">
                <CartesianGrid stroke={GRID_STROKE} horizontal={false} />
                <XAxis type="number" tick={AXIS_TICK} tickLine={false} tickFormatter={(v) => `${formatNumber(v)}%`} />
                <YAxis
                  type="category"
                  dataKey="category"
                  width={narrow ? 104 : 170}
                  tick={{ ...AXIS_TICK, fontSize: narrow ? 11 : 12 }}
                  tickLine={false}
                  tickFormatter={(v) => truncate(v, narrow ? 16 : 26)}
                />
                <Tooltip
                  cursor={{ fill: '#f1f5f9' }}
                  content={
                    <ChartTooltip
                      formatValue={(v) => formatPercent(v)}
                      renderExtra={(r) => `${formatNumber(r.news_count)} news reports · ${formatNumber(r.official_cases)} official cases`}
                    />
                  }
                />
                <Legend verticalAlign="top" height={32} iconType="square" wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="official_share_pct" name={`Official share${year ? ` (${year})` : ''}`} fill={SERIES.official} radius={[0, 3, 3, 0]} isAnimationActive={false} />
                <Bar dataKey="news_share_pct" name="News share" fill={SERIES.news} radius={[0, 3, 3, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          {data.note && <Disclaimer className="mt-3">{data.note}</Disclaimer>}
          <details className="mt-4">
            <summary className="cursor-pointer text-sm font-medium text-accent-700 hover:underline">Show the underlying counts ({formatNumber(newsTotal)} news reports)</summary>
            <div className="mt-3">
              <DataTable caption="News and official counts by category" columns={columns} rows={rows} rowKey="category" initialSort={{ key: 'official_share_pct', dir: 'desc' }} />
            </div>
          </details>
        </>
      ) : (
        <EmptyState title="Nothing to compare yet" message="News and official categories appear here once both are loaded." className="min-h-56" />
      )}
    </ChartCard>
  )
}
